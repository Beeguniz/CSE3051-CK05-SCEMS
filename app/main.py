"""SCEMS read-only HTTP API.

The API is intentionally thin: business rules remain in ``app.queries`` and
the production SQLite database is never initialized or modified by GET routes.
"""

import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, HTTPException, Query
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
    week_start: str | None = None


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
    return {"access_token": auth.create_access_token(user), "token_type": "bearer", "user": user}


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
    return llm.generate_text("Tóm tắt báo cáo năng lượng tuần", report)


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


def _chat_topic(question: str) -> str:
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


def _authoritative_chat_content(topic: str, context: dict[str, Any]) -> dict[str, Any]:
    """Build facts from backend data; never copy numeric claims from the LLM."""
    if topic == "energy":
        energy = context.get("energy", {})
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
    # Waste ranking and totals are already generated from backend facts.
    return llm.deterministic_fallback(context, "Backend verified metrics")


@app.post("/api/assistant/chat")
def assistant_chat(
    payload: ChatRequest,
    _user: dict[str, str] = Depends(auth.require_roles("operator", "admin")),
) -> dict[str, Any]:
    """Answer a bounded, read-only SCEMS question using backend facts."""
    topic = _chat_topic(payload.question)
    filters = _filters(payload.start_time, payload.end_time)
    context: dict[str, Any] = {
        "question": payload.question,
        "topic": topic,
        "is_simulated_data": True,
        "filters": {**filters, "building_id": payload.building_id},
    }

    if topic == "energy":
        context["energy"] = (
            energy_queries.get_total_energy(**filters, building_id=payload.building_id)
            if payload.building_id
            else energy_queries.get_energy_summary(**filters)
        )
    elif topic == "occupancy":
        context["occupancy"] = _cached_occupancy_summary(
            _database_version(), filters["start_time"], filters["end_time"], payload.building_id
        )
    elif topic == "waste":
        context["waste"] = _cached_waste_summary(
            _database_version(), filters["start_time"], filters["end_time"], payload.building_id
        )
        if not payload.building_id:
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
            context["weekly_report"] = weekly_report(payload.week_start, payload.building_id)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    result = llm.generate_text(
        f"Trả lời câu hỏi SCEMS sau trong phạm vi dữ liệu backend: {payload.question}",
        context,
    )
    content = result.get("content") if isinstance(result.get("content"), dict) else {
        key: result.get(key, []) for key in ("summary", "findings", "recommendations", "limitations")
    }
    content = _authoritative_chat_content(topic, context)
    return {
        "status": result.get("status", "ok"),
        "source": result.get("source", "unknown"),
        "topic": topic,
        "question": payload.question,
        "answer": content,
        "backend_verified": True,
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
