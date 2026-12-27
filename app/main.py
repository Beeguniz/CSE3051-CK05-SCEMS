"""SCEMS read-only HTTP API.

The API is intentionally thin: business rules remain in ``app.queries`` and
the production SQLite database is never initialized or modified by GET routes.
"""

from datetime import date, datetime, timedelta
import json
from functools import lru_cache
from pathlib import Path
import re
from typing import Any
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, HTTPException, Query, Request as FastAPIRequest
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from app.queries import alert_queries, building_queries, energy_queries, waste_queries
from app import db as db_module
from app.queries.occupancy_queries import get_occupancy_summary
from app.queries.waste_queries import (
    detect_events,
    get_waste_by_building,
    get_waste_by_room,
    get_waste_summary,
)
from app.reports import weekly_report
from app import auth, llm, rag
from app.automation.weekly_report import run_weekly_report
from app.agent import run_tool


app = FastAPI(
    title="SCEMS API",
    version="0.1.0",
    description="Read-only API for campus energy and comfort analytics.",
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app.mount("/dashboard", StaticFiles(directory=WEB_DIR, html=True), name="dashboard")


@app.middleware("http")
async def security_headers(request: FastAPIRequest, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'"
    )
    return response


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse(url="/dashboard/", status_code=307)


class AlertCreate(BaseModel):
    room_id: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    start_time: str = Field(min_length=1)
    end_time: str | None = None
    severity: str
    detected_by: str = Field(min_length=1)
    description: str | None = None


class AlertStatusUpdate(BaseModel):
    status: str


class AlertDetailsUpdate(BaseModel):
    severity: str | None = None
    description: str | None = None
    end_time: str | None = None


class AlertSyncRequest(BaseModel):
    start_time: str | None = None
    end_time: str | None = None
    building_id: str | None = None


class WeeklyAssistantRequest(BaseModel):
    week_start: str = Field(min_length=1)
    building_id: str | None = None


class AlertAssistantRequest(BaseModel):
    alert_id: int = Field(gt=0)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    start_time: str | None = None
    end_time: str | None = None
    building_id: str | None = None
    room_id: str | None = None
    week_start: str | None = None
    context_topics: list[str] = Field(default_factory=list, max_length=5)
    context_building_id: str | None = None
    context_room_id: str | None = None


class RagRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=3, ge=1, le=5)


class WeeklyAutomationRequest(BaseModel):
    week_start: str = Field(min_length=1)
    building_id: str | None = None


class AgentToolRequest(BaseModel):
    tool: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    confirm: bool = False


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)
    otp: str | None = Field(default=None, min_length=6, max_length=6)


def _filters(start_time: str | None, end_time: str | None) -> dict[str, str | None]:
    if start_time and end_time and start_time >= end_time:
        raise HTTPException(status_code=422, detail="start_time must be before end_time")
    return {"start_time": start_time, "end_time": end_time}


def _database_version() -> int:
    """Return a cache version that changes whenever SQLite is replaced/updated."""
    try:
        return db_module.DATABASE_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        return 0


@lru_cache(maxsize=128)
def _cached_occupancy_summary(
    database_version: int,
    start_time: str | None,
    end_time: str | None,
    building_id: str | None,
) -> dict[str, Any]:
    return get_occupancy_summary(start_time, end_time, building_id)


@lru_cache(maxsize=128)
def _cached_daily_energy(
    database_version: int,
    start_time: str | None,
    end_time: str | None,
    room_id: str | None,
    building_id: str | None,
) -> list[dict[str, Any]]:
    return energy_queries.get_daily_energy(
        start_time=start_time,
        end_time=end_time,
        room_id=room_id,
        building_id=building_id,
    )


@lru_cache(maxsize=128)
def _cached_waste_summary(
    database_version: int,
    start_time: str | None,
    end_time: str | None,
    building_id: str | None,
) -> dict[str, Any]:
    return get_waste_summary(start_time, end_time, building_id)


@lru_cache(maxsize=128)
def _cached_waste_events(
    database_version: int,
    event_type: str,
    start_time: str | None,
    end_time: str | None,
    room_id: str | None,
    building_id: str | None,
) -> list[dict[str, Any]]:
    if room_id is None:
        # Reuse the detector cache populated by waste summary. This prevents
        # the dashboard from scanning all sensor rows twice on first load.
        events = waste_queries._get_cached_events(
            start_time=start_time,
            end_time=end_time,
            building_id=building_id,
        )
        return events.get(event_type, [])
    return detect_events(
        event_type,
        start_time=start_time,
        end_time=end_time,
        room_id=room_id,
        building_id=building_id,
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/auth/login")
def login(payload: LoginRequest) -> dict[str, Any]:
    user = auth.authenticate(payload.username, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if auth.mfa_enabled(user["username"], user["role"]) and not auth.verify_totp(payload.otp or ""):
        raise HTTPException(status_code=401, detail="MFA code required or invalid")
    return {"access_token": auth.create_access_token(user), "token_type": "bearer", "user": user}


@app.post("/api/auth/logout")
def logout(
    credentials=Depends(auth.bearer),
    user: dict[str, str] = Depends(auth.current_user),
) -> dict[str, str]:
    del credentials
    auth.revoke_token(user.get("jti", ""))
    return {"status": "logged_out"}


@app.get("/api/auth/me")
def me(user: dict[str, str] = Depends(auth.current_user)) -> dict[str, str]:
    return user


@app.get("/api/buildings")
def list_buildings() -> list[dict[str, Any]]:
    return building_queries.get_building_overview()


@app.get("/api/buildings/{building_id}")
def building_details(building_id: str) -> dict[str, Any]:
    result = building_queries.get_building_details(building_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Building not found")
    return {**result, "rooms": building_queries.get_rooms_by_building(building_id)}


@app.get("/api/energy/summary")
def energy_summary(
    start_time: str | None = None,
    end_time: str | None = None,
) -> dict[str, Any]:
    return energy_queries.get_energy_summary(**_filters(start_time, end_time))


@app.get("/api/energy/daily")
def daily_energy(
    start_time: str | None = None,
    end_time: str | None = None,
    room_id: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    filtered = _filters(start_time, end_time)
    return _cached_daily_energy(
        _database_version(),
        filtered["start_time"],
        filtered["end_time"],
        room_id,
        building_id,
    )


@app.get("/api/energy/rooms")
def room_energy(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    return energy_queries.get_room_energy(
        **_filters(start_time, end_time), building_id=building_id
    )


@app.get("/api/energy/buildings")
def building_energy(
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict[str, Any]]:
    return energy_queries.get_building_energy(**_filters(start_time, end_time))


@app.get("/api/occupancy/summary")
def occupancy_summary(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> dict[str, Any]:
    return _cached_occupancy_summary(
        _database_version(), start_time, end_time, building_id
    )


@app.get("/api/waste/events")
def waste_events(
    event_type: str = Query("AC_WASTE"),
    start_time: str | None = None,
    end_time: str | None = None,
    room_id: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    try:
        event_type = event_type.upper()
        if event_type not in waste_queries.VALID_EVENT_TYPES:
            raise ValueError("Invalid event type")
        filtered = _filters(start_time, end_time)
        return _cached_waste_events(
            _database_version(),
            event_type,
            filtered["start_time"],
            filtered["end_time"],
            room_id,
            building_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/waste/summary")
def waste_summary(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> dict[str, Any]:
    return _cached_waste_summary(
        _database_version(), start_time, end_time, building_id
    )


@app.get("/api/waste/rooms")
def waste_rooms(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    return get_waste_by_room(
        **_filters(start_time, end_time), building_id=building_id
    )


@app.get("/api/waste/buildings")
def waste_buildings(
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict[str, Any]]:
    return get_waste_by_building(**_filters(start_time, end_time))


@app.get("/api/alerts")
def list_alerts(
    status: str | None = None,
    severity: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    try:
        return alert_queries.get_all_alerts(status, severity, limit, offset)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/alerts/summary")
def alerts_summary() -> dict[str, Any]:
    return alert_queries.get_alert_summary()


@app.get("/api/alerts/{alert_id}")
def alert_details(alert_id: int) -> dict[str, Any]:
    result = alert_queries.get_alert_by_id(alert_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return result


@app.get("/api/reports/weekly")
def weekly_report_endpoint(
    week_start: str,
    building_id: str | None = None,
) -> dict[str, Any]:
    try:
        return weekly_report(week_start, building_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/assistant/weekly-summary")
def assistant_weekly_summary(
    payload: WeeklyAssistantRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    try:
        report = weekly_report(payload.week_start, payload.building_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    content = _authoritative_chat_content("weekly", {"weekly_report": report})
    return {
        "status": "ok",
        "source": "deterministic_template",
        "content": content,
        "context": report,
        "limitations": content["limitations"],
    }


@app.post("/api/assistant/alert-explanation")
def assistant_alert_explanation(
    payload: AlertAssistantRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    alert = alert_queries.get_alert_by_id(payload.alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return llm.generate_text(
        "Giải thích cảnh báo cho người vận hành",
        {"alert": alert, "is_simulated_data": True},
    )


# A status probe must answer quickly even when the generation timeout is long.
OLLAMA_STATUS_PROBE_MAX_SECONDS = 2.0


def _installed_model_names(body: Any) -> set[str]:
    models = body.get("models") if isinstance(body, dict) else None
    names: set[str] = set()
    if isinstance(models, list):
        for item in models:
            if isinstance(item, dict):
                for key in ("name", "model"):
                    if isinstance(item.get(key), str):
                        names.add(item[key])
    return names


def _model_is_installed(model: str, installed: set[str]) -> bool:
    # Ollama stores "llama3" as "llama3:latest".
    return model in installed or (":" not in model and f"{model}:latest" in installed)


def _ollama_status() -> dict[str, Any]:
    """Probe Ollama with GET /api/tags; never raises, never calls the model."""
    settings = llm.LLMSettings.from_environment()
    status: dict[str, Any] = {
        "status": "fallback",
        "ollama_running": False,
        "model": settings.model,
        "model_available": False,
        "timeout_seconds": settings.timeout_seconds,
        "reason": None,
    }
    request = Request(
        f"{settings.base_url}/api/tags",
        headers={"Accept": "application/json"},
        method="GET",
    )
    probe_timeout = min(settings.timeout_seconds, OLLAMA_STATUS_PROBE_MAX_SECONDS)
    try:
        with urlopen(request, timeout=probe_timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        status["reason"] = "Ollama is not reachable"
        return status

    status["ollama_running"] = True
    if not _model_is_installed(settings.model, _installed_model_names(body)):
        status["reason"] = f"Model '{settings.model}' is not installed in Ollama"
        return status

    status["model_available"] = True
    status["status"] = "ready"
    return status


@app.get("/api/assistant/status")
def assistant_status(
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    return _ollama_status()


@app.post("/api/rag/query")
def rag_query(
    payload: RagRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    return rag.answer(payload.question, top_k=payload.top_k)


CHAT_TOPIC_KEYWORDS = {
    "energy": ("điện", "năng lượng", "công suất", "energy", "power", "kwh", "kw"),
    "waste": ("lãng phí", "bất thường", "waste", "ac_waste", "light_waste", "after_hours", "power_spike"),
    "occupancy": ("hiện diện", "sử dụng phòng", "occupancy", "sĩ số", "phòng học"),
    "alerts": ("cảnh báo", "alert", "acknowledged", "resolved", "critical"),
    "weekly": ("báo cáo tuần", "tuần", "weekly report", "weekly"),
}


def _fold_chat_text(question: str) -> str:
    folded = "".join(
        char for char in unicodedata.normalize("NFD", question.casefold())
        if unicodedata.category(char) != "Mn"
    )
    return folded.replace("đ", "d")


CHAT_TOPIC_KEYWORDS_FOLDED = {
    "energy": ("dien", "nang luong", "cong suat", "tieu thu", "su dung dien", "dung dien", "ton dien", "energy", "power", "kwh", "kw"),
    "waste": ("lang phi", "hao phi", "bat thuong", "waste", "anomaly", "ac_waste", "light_waste", "after_hours", "power_spike", "sensor_fault", "loi cam bien", "kiem tra truoc"),
    "occupancy": ("hien dien", "su dung phong", "occupancy", "phong hoc", "nguoi", "co nguoi", "vang nguoi"),
    "alerts": ("canh bao", "bao dong", "alert", "acknowledged", "resolved", "critical"),
    "weekly": ("bao cao tuan", "tong ket tuan", "tuan nay", "tuan truoc", "weekly report", "weekly"),
}


def _chat_topics(question: str, previous_topics: list[str] | None = None) -> list[str]:
    normalized = _fold_chat_text(question)
    topics = [
        topic for topic, keywords in CHAT_TOPIC_KEYWORDS_FOLDED.items()
        if any(keyword in normalized for keyword in keywords)
    ]
    if not topics:
        try:
            return [_legacy_chat_topic(question)]
        except HTTPException:
            topics = [topic for topic in (previous_topics or []) if topic in CHAT_TOPIC_KEYWORDS_FOLDED]
    if not topics:
        raise HTTPException(
            status_code=422,
            detail=(
                "Câu hỏi phải liên quan đến năng lượng, lãng phí/bất thường, "
                "hiện diện, cảnh báo hoặc báo cáo tuần."
            ),
        )
    return topics


def _chat_topic(question: str) -> str:
    """Return the primary topic for backward compatibility."""
    topics = _chat_topics(question)
    return topics[0]


def _building_from_question(question: str) -> str | None:
    """Extract the demo building entity from natural-language questions."""
    folded = _fold_chat_text(question)
    code = re.search(r"\b(b00[1-3])\b", folded)
    if code:
        return code.group(1).upper()
    letter = re.search(r"\btoa\s*(?:nha\s*)?([abc])\b", folded)
    if letter:
        return {"a": "B001", "b": "B002", "c": "B003"}[letter.group(1)]
    return None


def _buildings_from_question(question: str) -> list[str]:
    folded = _fold_chat_text(question)
    codes = [code.upper() for code in re.findall(r"\b(b00[1-3])\b", folded)]
    letters = re.findall(r"\btoa\s*(?:nha\s*)?([abc])\b", folded)
    codes.extend({"a": "B001", "b": "B002", "c": "B003"}[letter] for letter in letters)
    return list(dict.fromkeys(codes))


def _building_for_topic(question: str, topic: str, fallback: str | None = None) -> str | None:
    """Choose the building nearest a topic phrase in a multi-intent question."""
    folded = _fold_chat_text(question)
    mentions: list[tuple[int, str]] = []
    for match in re.finditer(r"\b(b00[1-3])\b", folded):
        mentions.append((match.start(), match.group(1).upper()))
    for match in re.finditer(r"\btoa\s*(?:nha\s*)?([abc])\b", folded):
        mentions.append((match.start(), {"a": "B001", "b": "B002", "c": "B003"}[match.group(1)]))
    if not mentions:
        return fallback
    keywords = CHAT_TOPIC_KEYWORDS_FOLDED.get(topic, ())
    topic_positions = [
        folded.find(keyword) for keyword in keywords if folded.find(keyword) >= 0
    ]
    if not topic_positions:
        return fallback
    return min(
        mentions,
        key=lambda item: min(abs(item[0] - position) for position in topic_positions),
    )[1]


def _chat_intent(question: str) -> str:
    folded = _fold_chat_text(question)
    if any(term in folded for term in ("so sanh", "compare", "khac nhau", "hon")):
        return "compare"
    if any(term in folded for term in ("nhieu nhat", "cao nhat", "lon nhat", "nhat", "top", "highest")):
        return "rank"
    if any(term in folded for term in ("tang", "giam", "xu huong", "trend", "thay doi")):
        return "trend"
    return "summary"


def _room_from_question(question: str) -> str | None:
    match = re.search(r"\b([A-C]\d{3})\b", question.upper())
    if not match:
        return None
    room_id = match.group(1)
    # B001-B003 are building identifiers in SCEMS, not room identifiers.
    return None if room_id in {"B001", "B002", "B003"} else room_id


def _date_filters_from_question(question: str) -> dict[str, str | None]:
    folded = _fold_chat_text(question)
    today = date.today()
    if "hom nay" in folded:
        return {"start_time": f"{today.isoformat()}T00:00:00", "end_time": f"{today.isoformat()}T23:59:59.999999"}
    if "hom qua" in folded:
        previous = today - timedelta(days=1)
        return {"start_time": f"{previous.isoformat()}T00:00:00", "end_time": f"{previous.isoformat()}T23:59:59.999999"}
    match = re.search(r"(\d+)\s*ngay\s*(?:gan day|qua|vua qua)", folded)
    if match:
        days = max(1, min(int(match.group(1)), 90))
        start = today - timedelta(days=days - 1)
        return {"start_time": f"{start.isoformat()}T00:00:00", "end_time": f"{today.isoformat()}T23:59:59.999999"}
    short_dates = re.findall(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d{2}))?\b", question)
    if short_dates:
        parsed = []
        for day, month, year in short_dates:
            parsed.append(datetime(int(year or 2026), int(month), int(day)))
        if len(parsed) >= 2:
            end = parsed[1] + timedelta(days=1)
            return {"start_time": f"{parsed[0].date().isoformat()}T00:00:00", "end_time": end.isoformat()}
        value = parsed[0]
        return {"start_time": f"{value.date().isoformat()}T00:00:00", "end_time": f"{value.date().isoformat()}T23:59:59.999999"}
    dates = re.findall(r"\b(20\d{2}-\d{2}-\d{2})\b", question)
    if len(dates) >= 2:
        # Query functions use a half-open interval [start, end), so a natural
        # language range ending on 2026-11-08 must include that whole day.
        end = datetime.strptime(dates[1], "%Y-%m-%d") + timedelta(days=1)
        return {"start_time": f"{dates[0]}T00:00:00", "end_time": end.isoformat()}
    if len(dates) == 1:
        return {"start_time": f"{dates[0]}T00:00:00", "end_time": f"{dates[0]}T23:59:59.999999"}
    return {"start_time": None, "end_time": None}


def _legacy_chat_topic(question: str) -> str:
    """Keep the old matcher available for compatibility with old imports."""
    normalized = question.casefold()
    for topic, keywords in CHAT_TOPIC_KEYWORDS.items():
        if any(keyword in normalized for keyword in keywords):
            return topic
    raise HTTPException(
        status_code=422,
        detail=(
            "Câu hỏi phải thuộc một trong các nhóm: năng lượng, lãng phí/bất thường, "
            "hiện diện, cảnh báo hoặc báo cáo tuần."
        ),
    )


def _display_metric(value: Any, digits: int = 2) -> str:
    if value is None:
        return "chưa có dữ liệu"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return str(value)


def _authoritative_chat_content(topic: str, context: dict[str, Any]) -> dict[str, Any]:
    """Build facts from backend data; never copy numeric claims from the LLM."""
    if topic == "energy":
        energy = context.get("energy", {})
        comparison = context.get("energy_comparison")
        if isinstance(comparison, list) and comparison:
            ordered = sorted(
                comparison,
                key=lambda item: float(item.get("total_energy_kwh") or 0),
                reverse=True,
            )
            return {
                "summary": "So sánh điện năng theo tòa: " + "; ".join(
                    f"{item.get('building_id')}: {item.get('total_energy_kwh', 0)} kWh"
                    for item in ordered
                ),
                "findings": [
                    f"Tòa tiêu thụ nhiều hơn trong phạm vi so sánh: {ordered[0].get('building_id')}.",
                    *[
                        f"{item.get('building_id')}: {item.get('total_readings', 0)} mẫu đo, công suất đỉnh {item.get('peak_power_kw', 0)} kW."
                        for item in ordered
                    ],
                ],
                "recommendations": ["Kiểm tra cùng khoảng thời gian và số mẫu trước khi kết luận chênh lệch vận hành."],
                "limitations": ["Số liệu là dữ liệu mô phỏng và được tổng hợp từ backend."],
            }
        ranked = context.get("energy_by_building") or context.get("energy_by_room")
        if isinstance(ranked, list) and ranked:
            ordered = sorted(
                ranked,
                key=lambda item: float(item.get("total_energy_kwh") or 0),
                reverse=True,
            )
            name_key = "building_id" if "building_id" in ordered[0] else "room_id"
            return {
                "summary": f"{ordered[0].get(name_key)} đứng đầu về điện năng với {ordered[0].get('total_energy_kwh', 0)} kWh.",
                "findings": [
                    f"{item.get(name_key)}: {item.get('total_energy_kwh', 0)} kWh, {item.get('total_readings', 0)} mẫu đo."
                    for item in ordered[:5]
                ],
                "recommendations": ["Đối chiếu cùng khoảng thời gian và số mẫu trước khi kết luận mức tiêu thụ."],
                "limitations": ["Xếp hạng dựa trên tổng energy_kwh do backend tính toán."],
            }
        daily = context.get("energy_daily")
        if isinstance(daily, list) and daily:
            first = daily[0]
            last = daily[-1]
            change = float(last.get("total_energy_kwh") or 0) - float(first.get("total_energy_kwh") or 0)
            direction = "tăng" if change > 0 else "giảm" if change < 0 else "không đổi"
            return {
                "summary": f"Điện năng theo ngày {direction}; chênh lệch từ ngày đầu đến ngày cuối là {round(change, 3)} kWh.",
                "findings": [
                    f"Ngày đầu: {first.get('date')} — {first.get('total_energy_kwh', 0)} kWh.",
                    f"Ngày cuối: {last.get('date')} — {last.get('total_energy_kwh', 0)} kWh.",
                ],
                "recommendations": ["Kiểm tra thêm cùng kỳ tuần trước nếu cần kết luận xu hướng dài hạn."],
                "limitations": ["Xu hướng hiện được tính trên khoảng dữ liệu đang chọn."],
            }
        return {
            "summary": (
                f"Tổng điện năng: {energy.get('total_energy_kwh', 0)} kWh; "
                f"công suất trung bình: {energy.get('average_power_kw', 0)} kW; "
                f"công suất đỉnh: {energy.get('peak_power_kw', 0)} kW."
            ),
            "findings": [f"Số mẫu đo: {energy.get('total_readings', 0)}."],
            "recommendations": ["Đối chiếu khoảng thời gian và tòa nhà trước khi ra quyết định vận hành."],
            "limitations": ["Số liệu được lấy trực tiếp từ backend; dữ liệu hiện là mô phỏng."],
        }
    if topic == "occupancy":
        occupancy = context.get("occupancy", {})
        return {
            "summary": f"Tỷ lệ sử dụng theo lịch: {occupancy.get('occupancy_utilization_pct')}%.",
            "findings": [
                f"Mẫu theo lịch: {occupancy.get('scheduled_readings', 0)}.",
                f"Mẫu hiện diện hợp lệ: {occupancy.get('valid_occupancy_readings', 0)}.",
            ],
            "recommendations": ["Xem occupancy như chỉ báo sàng lọc, không kết luận chắc chắn về lãng phí."],
            "limitations": ["Dữ liệu occupancy được tính theo lịch và dữ liệu mô phỏng."],
        }
    if topic == "alerts":
        summary = context.get("alert_summary", {})
        return {
            "summary": (
                f"Cảnh báo đang mở: {summary.get('open_alerts', 0)}; "
                f"đã xác nhận: {summary.get('acknowledged_alerts', 0)}; "
                f"đã giải quyết: {summary.get('resolved_alerts', 0)}."
            ),
            "findings": [f"Tổng cảnh báo: {summary.get('total_alerts', 0)}."],
            "recommendations": ["Kiểm tra cảnh báo OPEN trước, sau đó xác nhận hoặc giải quyết theo đúng vòng đời."],
            "limitations": ["Chatbot chỉ đọc cảnh báo; không tự thay đổi trạng thái."],
        }
    if topic == "weekly":
        report = context.get("weekly_report", {})
        energy = report.get("energy", {})
        occupancy = report.get("occupancy", {})
        waste = report.get("waste", {}).get("TOTAL", {})
        return {
            "summary": f"Báo cáo tuần ghi nhận {energy.get('total_energy_kwh', 0)} kWh và {waste.get('event_count', 0)} sự kiện.",
            "findings": [
                f"Tỷ lệ hiện diện theo lịch: {occupancy.get('occupancy_utilization_pct')}%.",
                f"Lãng phí ước tính: {waste.get('estimated_waste_kwh', 0)} kWh.",
            ],
            "recommendations": ["Đối chiếu các sự kiện với dashboard trước khi đưa vào báo cáo vận hành."],
            "limitations": ["Báo cáo dùng dataset mô phỏng và không chứng minh quan hệ nhân quả."],
        }
    if topic == "waste" and context.get("room_id") and isinstance(context.get("waste_room_events"), dict):
        room_events = context["waste_room_events"]
        counts = {event_type: len(events) for event_type, events in room_events.items()}
        total = sum(counts.values())
        findings = [
            f"{event_type}: {count} sự kiện."
            for event_type, count in counts.items()
            if count
        ] or ["Không phát hiện sự kiện trong khoảng dữ liệu đang chọn."]
        return {
            "summary": f"Phòng {context['room_id']} có {total} sự kiện bất thường/lãng phí.",
            "findings": findings,
            "recommendations": ["Đối chiếu thời điểm và loại sự kiện trên dashboard trước khi xử lý."],
            "limitations": ["Kết quả đã lọc theo phòng và dùng dữ liệu mô phỏng từ backend."],
        }
    # Waste ranking and totals are already generated from backend facts.
    return llm.deterministic_fallback(context, "Backend verified metrics")


@app.post("/api/assistant/chat")
def assistant_chat(
    payload: ChatRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    """Answer a bounded, read-only SCEMS question using backend facts."""
    folded_question = _fold_chat_text(payload.question)
    if any(term in folded_question for term in ("xoa", "delete", "turn off", "tat dieu hoa", "bat dieu hoa", "dieu khien", "ghi vao", "cap nhat")):
        raise HTTPException(
            status_code=422,
            detail="Chatbot chi ho tro doc va phan tich; khong thuc hien thao tac xoa, ghi hoac dieu khien thiet bi.",
        )
    try:
        topics = _chat_topics(payload.question, payload.context_topics)
    except HTTPException as error:
        # Let the local planner classify natural phrasing that is outside the
        # deterministic vocabulary, while keeping the answer bounded to the
        # same five SCEMS topics.
        planned = llm.plan_question(payload.question)
        planned_topics = [
            task["topic"] for task in planned.get("tasks", [])
            if task.get("topic") in CHAT_TOPIC_KEYWORDS_FOLDED
        ]
        if not planned_topics:
            raise error
        topics = list(dict.fromkeys(planned_topics))
    topic = topics[0]
    mentioned_buildings = _buildings_from_question(payload.question)
    building_id = (
        payload.building_id
        or (mentioned_buildings[0] if mentioned_buildings else None)
        or payload.context_building_id
    )
    waste_building_id = payload.building_id or _building_for_topic(
        payload.question, "waste", building_id
    )
    # Use the semantic planner for ambiguous/multi-scope questions only; simple
    # questions stay fast while complex questions get model-based interpretation.
    question_plan = (
        llm.plan_question(payload.question)
        if len(topics) > 1
        or len(mentioned_buildings) > 1
        else {}
    )
    for task in question_plan.get("tasks", []):
        if task.get("topic") == "waste" and task.get("building_ids"):
            waste_building_id = task["building_ids"][0]
            break
    room_id = payload.room_id or _room_from_question(payload.question) or payload.context_room_id
    intent = _chat_intent(payload.question)
    inferred_dates = _date_filters_from_question(payload.question)
    filters = _filters(
        payload.start_time or inferred_dates["start_time"],
        payload.end_time or inferred_dates["end_time"],
    )
    context: dict[str, Any] = {
        "question": payload.question,
        "topic": topic,
        "intent": intent,
        "building_ids": mentioned_buildings,
        "is_simulated_data": True,
        "filters": {**filters, "building_id": building_id, "room_id": room_id},
        "room_id": room_id,
        "topic_building_ids": {"energy": building_id, "waste": waste_building_id},
        "question_plan": question_plan,
    }

    if topic == "energy":
        context["energy"] = (
            energy_queries.get_total_energy(**filters, room_id=room_id, building_id=building_id)
            if building_id
            else energy_queries.get_energy_summary(**filters)
        )
        if intent == "compare" and len(mentioned_buildings) >= 2:
            context["energy_comparison"] = [
                {
                    "building_id": item,
                    **energy_queries.get_total_energy(**filters, room_id=room_id, building_id=item),
                }
                for item in mentioned_buildings
            ]
        if intent == "rank" and not building_id and not room_id:
            context["energy_by_building"] = energy_queries.get_building_energy(
                filters["start_time"], filters["end_time"]
            )
        if intent == "rank" and room_id is None and building_id:
            context["energy_by_room"] = energy_queries.get_room_energy(
                filters["start_time"], filters["end_time"], building_id
            )
        if intent == "trend":
            context["energy_daily"] = energy_queries.get_daily_energy(
                **filters, room_id=room_id, building_id=building_id
            )
    elif topic == "occupancy":
        context["occupancy"] = _cached_occupancy_summary(
            _database_version(), filters["start_time"], filters["end_time"], building_id
        )
    elif topic == "waste":
        if room_id:
            context["waste_room_events"] = {
                event_type: detect_events(
                    event_type,
                    start_time=filters["start_time"],
                    end_time=filters["end_time"],
                    room_id=room_id,
                    building_id=building_id,
                )
                for event_type in waste_queries.VALID_EVENT_TYPES
            }
        else:
            context["waste"] = _cached_waste_summary(
                _database_version(), filters["start_time"], filters["end_time"], waste_building_id
            )
        if not waste_building_id and not room_id:
            context["waste_by_building"] = get_waste_by_building(
                filters["start_time"], filters["end_time"]
            )
    elif topic == "alerts":
        context["alerts"] = alert_queries.get_all_alerts(limit=20, offset=0)
        context["alert_summary"] = alert_queries.get_alert_summary()
    elif topic == "weekly":
        if not payload.week_start:
            raise HTTPException(status_code=422, detail="week_start is required for a weekly report question")
        try:
            context["weekly_report"] = weekly_report(payload.week_start, building_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # A question may combine intents, for example energy + waste. Load the
    # additional backend facts instead of silently answering only the first one.
    if "waste" in topics and topic != "waste":
        context["waste"] = _cached_waste_summary(
            _database_version(), filters["start_time"], filters["end_time"], waste_building_id
        )
        context["waste_building_id"] = waste_building_id
        if not waste_building_id:
            context["waste_by_building"] = get_waste_by_building(
                filters["start_time"], filters["end_time"]
            )

    result = llm.generate_text(
        f"Trả lời câu hỏi SCEMS sau trong phạm vi dữ liệu backend: {payload.question}",
        context,
    )
    content = result.get("content") if isinstance(result.get("content"), dict) else {
        key: result.get(key, []) for key in ("summary", "findings", "recommendations", "limitations")
    }
    content = _authoritative_chat_content(topic, context)
    scope_building_id = building_id
    if topic == "energy" and isinstance(context.get("waste_by_building"), list):
        ranked_waste = sorted(
            context["waste_by_building"],
            key=lambda item: float(item.get("estimated_waste_kwh") or 0),
            reverse=True,
        )
        if ranked_waste:
            top_waste = ranked_waste[0]
            content["summary"] += (
                f" Tòa có lãng phí ước tính cao nhất là {top_waste.get('building_id')} "
                f"({top_waste.get('estimated_waste_kwh', 0)} kWh)."
            )
            content["findings"].append(
                f"Bất thường/lãng phí: {top_waste.get('building_id')} đứng đầu theo estimated_waste_kwh."
            )
            content["recommendations"].append(
                "Kiểm tra các phòng và loại sự kiện tại tòa nhà đứng đầu trước khi xử lý."
            )
    elif topic == "energy" and "waste" in context and waste_building_id:
        waste_scope_label = waste_building_id
        building_id = waste_scope_label
        waste_items = [
            item for key, item in context["waste"].items()
            if key != "TOTAL"
            if isinstance(item, dict)
        ]
        total_waste = context["waste"].get("TOTAL")
        event_count = (
            int(total_waste.get("event_count") or 0)
            if isinstance(total_waste, dict)
            else sum(int(item.get("event_count") or 0) for item in waste_items)
        )
        content["summary"] += (
            f" Trong phạm vi {building_id}, phát hiện {event_count} sự kiện bất thường/lãng phí."
        )
        content["findings"].append(
            f"Các chỉ số bất thường/lãng phí đã được lọc theo {building_id}."
        )
    if topic == "energy" and isinstance(context.get("energy"), dict):
        energy = context["energy"]
        content["summary"] = (
            f"Tổng điện năng: {_display_metric(energy.get('total_energy_kwh'))} kWh; "
            f"công suất trung bình: {_display_metric(energy.get('average_power_kw'))} kW; "
            f"công suất đỉnh: {_display_metric(energy.get('peak_power_kw'))} kW."
        )
        content["findings"] = [f"Số mẫu đo: {energy.get('total_readings', 0)}."]
        if isinstance(context.get("waste_by_building"), list) and context["waste_by_building"]:
            top_waste = max(
                context["waste_by_building"],
                key=lambda item: float(item.get("estimated_waste_kwh") or 0),
            )
            content["summary"] += (
                f" Highest waste building: {top_waste.get('building_id')} "
                f"({top_waste.get('estimated_waste_kwh', 0)} kWh)."
            )
        if "waste" in context and context.get("waste_building_id"):
            waste_total = context.get("waste", {}).get("TOTAL", {})
            content["summary"] += (
                f" Waste scope {context['waste_building_id']}: "
                f"{waste_total.get('event_count', 0)} event(s)."
            )

    return {
        "status": result.get("status", "ok"),
        "source": result.get("source", "unknown"),
        "topic": topic,
        "topics": topics,
        "intent": intent,
        "question": payload.question,
        "scope": {
            "building_id": scope_building_id,
            "building_ids": mentioned_buildings,
            "room_id": room_id,
            "filters": {key: value for key, value in filters.items() if value is not None},
            "sample_count": context.get("energy", {}).get("total_readings") if isinstance(context.get("energy"), dict) else None,
            "is_simulated_data": True,
        },
        "answer": content,
        "backend_verified": True,
        "llm_metrics": result.get("llm_metrics"),
        "limitations": result.get("limitations", content.get("limitations", [])),
    }


@app.post("/api/automation/weekly-report")
def run_weekly_report_endpoint(
    payload: WeeklyAutomationRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    try:
        return run_weekly_report(payload.week_start, payload.building_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/agent/tool")
def agent_tool_endpoint(
    payload: AgentToolRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    try:
        return run_tool(payload.tool, payload.arguments, confirm=payload.confirm)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/alerts", status_code=201)
def create_alert(
    payload: AlertCreate,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    try:
        return alert_queries.create_alert(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        if "FOREIGN KEY" in str(exc).upper():
            raise HTTPException(status_code=404, detail="Room not found") from exc
        raise


@app.post("/api/alerts/sync-detected")
def sync_detected_alerts(
    payload: AlertSyncRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    """Explicitly materialize detected events as idempotent alerts."""
    filtered = _filters(payload.start_time, payload.end_time)
    detected = waste_queries._get_cached_events(
        start_time=filtered["start_time"],
        end_time=filtered["end_time"],
        building_id=payload.building_id,
    )
    events = [event for rows in detected.values() for event in rows]
    return alert_queries.sync_detected_alerts(events)


@app.patch("/api/alerts/{alert_id}/status")
def change_alert_status(
    alert_id: int,
    payload: AlertStatusUpdate,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    try:
        result = alert_queries.update_alert_status(alert_id, payload.status)
    except ValueError as exc:
        if "does not exist" in str(exc):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


@app.patch("/api/alerts/{alert_id}")
def edit_alert(
    alert_id: int,
    payload: AlertDetailsUpdate,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    try:
        result = alert_queries.update_alert_details(
            alert_id,
            severity=payload.severity,
            description=payload.description,
            end_time=payload.end_time,
        )
    except ValueError as exc:
        if "does not exist" in str(exc):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result
