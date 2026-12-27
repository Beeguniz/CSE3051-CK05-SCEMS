"""Optional local LLM assistance with a deterministic safe fallback.

The LLM only receives backend-computed SCEMS facts. It has no database handle,
no write tool and no device-control capability.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, replace
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:3b"
DEFAULT_TIMEOUT_SECONDS = 120.0
DEFAULT_TEMPERATURE = 0.2
DEFAULT_KEEP_ALIVE = "10m"
DEFAULT_PLANNER_TIMEOUT_SECONDS = 5.0

_last_call_metadata: dict[str, Any] | None = None


class LLMUnavailable(RuntimeError):
    """Raised when the optional local model cannot serve a request."""


@dataclass(frozen=True)
class LLMSettings:
    base_url: str = DEFAULT_BASE_URL
    model: str = DEFAULT_MODEL
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    temperature: float = DEFAULT_TEMPERATURE

    @classmethod
    def from_environment(cls) -> "LLMSettings":
        try:
            timeout = float(os.getenv("SCEMS_LLM_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)))
        except ValueError:
            timeout = DEFAULT_TIMEOUT_SECONDS
        try:
            temperature = float(os.getenv("SCEMS_LLM_TEMPERATURE", str(DEFAULT_TEMPERATURE)))
        except ValueError:
            temperature = DEFAULT_TEMPERATURE
        return cls(
            base_url=os.getenv("OLLAMA_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
            model=os.getenv("SCEMS_LLM_MODEL", DEFAULT_MODEL),
            timeout_seconds=max(0.5, min(timeout, 120.0)),
            temperature=max(0.0, min(temperature, 1.0)),
        )


def build_prompt(task: str, context: dict[str, Any]) -> str:
    """Build a four-part prompt from trusted backend context only."""
    context_json = json.dumps(context, ensure_ascii=False, sort_keys=True, default=str)
    return f"""VAI TRÒ
Bạn là trợ lý phân tích năng lượng SCEMS. Bạn chỉ giải thích dữ liệu đã được backend tính toán.

NGUỒN VÀ NGỮ CẢNH
Tác vụ: {task}
Dữ liệu nguồn dạng JSON dưới đây là dữ liệu mô phỏng hoặc dữ liệu đã được kiểm chứng bởi backend:
{context_json}

ĐỊNH DẠNG ĐẦU RA
Trả về JSON hợp lệ với các khóa: summary, findings, recommendations, limitations.
summary là chuỗi ngắn; findings, recommendations và limitations là mảng chuỗi.

RÀNG BUỘC
- Chỉ sử dụng số liệu xuất hiện trong JSON nguồn; không bịa số hoặc sự kiện.
- Nếu thiếu dữ liệu, ghi rõ trong limitations và không thay bằng số 0.
- Gắn nhãn dữ liệu mô phỏng khi context có is_simulated_data=true.
- Không chẩn đoán cá nhân, không nhận diện danh tính và không điều khiển AC, đèn hay thiết bị.
- Không thực hiện thao tác ghi database; mọi hành động vận hành cần người có thẩm quyền xác nhận.
"""


def _endpoint(settings: LLMSettings) -> str:
    return f"{settings.base_url}/api/generate"


def call_ollama(prompt: str, settings: LLMSettings | None = None) -> str:
    global _last_call_metadata
    settings = settings or LLMSettings.from_environment()
    started = time.perf_counter()
    payload = json.dumps(
        {
            "model": settings.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            # Keep the local model resident so the next web question does not
            # pay the 30–60 second cold-load cost again.
            "keep_alive": os.getenv("SCEMS_LLM_KEEP_ALIVE", DEFAULT_KEEP_ALIVE),
            # Low temperature is intentional: this task summarizes measured
            # fields and should be stable rather than creative.
            "options": {"temperature": settings.temperature, "num_predict": 300},
        }
    ).encode("utf-8")
    request = Request(
        _endpoint(settings),
        data=payload,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=settings.timeout_seconds) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise LLMUnavailable("Ollama is unavailable") from exc
    text = body.get("response")
    if not isinstance(text, str) or not text.strip():
        raise LLMUnavailable("Ollama returned an empty response")
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    _last_call_metadata = {
        "model": settings.model,
        "temperature": settings.temperature,
        "timeout_seconds": settings.timeout_seconds,
        "keep_alive": os.getenv("SCEMS_LLM_KEEP_ALIVE", DEFAULT_KEEP_ALIVE),
        "latency_ms": elapsed_ms,
        "prompt_tokens": body.get("prompt_eval_count"),
        "output_tokens": body.get("eval_count"),
        "total_tokens": (
            (body.get("prompt_eval_count") or 0) + (body.get("eval_count") or 0)
            if isinstance(body.get("prompt_eval_count"), int)
            and isinstance(body.get("eval_count"), int)
            else None
        ),
        "load_duration_ms": _ns_to_ms(body.get("load_duration")),
        "prompt_eval_duration_ms": _ns_to_ms(body.get("prompt_eval_duration")),
        "eval_duration_ms": _ns_to_ms(body.get("eval_duration")),
        "num_predict": 300,
        "cost_usd": 0.0,
        "metric_source": "ollama_response",
    }
    return text.strip()


def _ns_to_ms(value: Any) -> float | None:
    return round(value / 1_000_000, 2) if isinstance(value, (int, float)) else None


def get_last_call_metadata() -> dict[str, Any] | None:
    return dict(_last_call_metadata) if _last_call_metadata else None


def plan_question(question: str) -> dict[str, Any]:
    """Extract intent/entities without allowing the model to answer with facts."""
    if os.getenv("SCEMS_CHAT_PLANNER", "ollama").casefold() in {"0", "false", "off", "deterministic"}:
        return {}
    try:
        timeout = float(os.getenv("SCEMS_CHAT_PLANNER_TIMEOUT_SECONDS", str(DEFAULT_PLANNER_TIMEOUT_SECONDS)))
    except ValueError:
        timeout = DEFAULT_PLANNER_TIMEOUT_SECONDS
    settings = replace(LLMSettings.from_environment(), timeout_seconds=max(0.5, min(timeout, 8.0)))
    prompt = f"""Analyze this SCEMS user question. Return JSON only.
Allowed topics: energy, waste, occupancy, alerts, weekly.
Return {{\"tasks\":[{{\"topic\":\"energy|waste|occupancy|alerts|weekly\",\"building_ids\":[],\"room_id\":null,\"intent\":\"summary|compare|rank|trend\"}}]}}.
Extract only building IDs B001-B003 or room IDs like A101. Do not answer the question and do not invent metrics.
Question: {question}"""
    try:
        parsed = json.loads(call_ollama(prompt, settings))
    except (LLMUnavailable, json.JSONDecodeError):
        return {}
    if not isinstance(parsed, dict) or not isinstance(parsed.get("tasks"), list):
        return {}
    tasks = []
    for task in parsed["tasks"]:
        if not isinstance(task, dict) or task.get("topic") not in {"energy", "waste", "occupancy", "alerts", "weekly"}:
            continue
        buildings = [item for item in task.get("building_ids", []) if item in {"B001", "B002", "B003"}]
        room = task.get("room_id") if isinstance(task.get("room_id"), str) else None
        tasks.append({"topic": task["topic"], "building_ids": buildings, "room_id": room, "intent": task.get("intent", "summary")})
    return {"tasks": tasks} if tasks else {}


def _number(context: dict[str, Any], *path: str) -> Any:
    current: Any = context
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _display_number(value: Any) -> str:
    if value is None:
        return "chưa có dữ liệu"
    if isinstance(value, (int, float)):
        return f"{value:.2f}"
    return str(value)


def deterministic_fallback(context: dict[str, Any], reason: str) -> dict[str, Any]:
    """Return facts from the backend without inventing an LLM narrative."""
    topic = context.get("topic")
    if topic == "waste" and isinstance(context.get("waste_by_building"), list):
        ranked = sorted(
            (item for item in context["waste_by_building"] if isinstance(item, dict)),
            key=lambda item: float(item.get("estimated_waste_kwh") or 0),
            reverse=True,
        )
        if ranked:
            top = ranked[0]
            top_id = top.get("building_id", "không xác định")
            top_waste = _display_number(top.get("estimated_waste_kwh"))
            top_events = int(top.get("event_count") or 0)
            return {
                "status": "fallback",
                "source": "deterministic_template",
                "summary": f"Tòa {top_id} đang có mức lãng phí ước tính cao nhất: {top_waste} kWh, với {top_events} sự kiện.",
                "findings": [
                    "Xếp hạng theo estimated_waste_kwh từ AC_WASTE và LIGHT_WASTE.",
                    *[
                        f"Tòa {item.get('building_id', 'không xác định')}: {_display_number(item.get('estimated_waste_kwh'))} kWh, {int(item.get('event_count') or 0)} sự kiện."
                        for item in ranked[:3]
                    ],
                ],
                "recommendations": [
                    f"Ưu tiên kiểm tra các phòng thuộc tòa {top_id} và đối chiếu sự kiện trên dashboard."
                ],
                "limitations": ["Dữ liệu là mô phỏng; fallback không suy diễn ngoài metrics backend.", reason],
            }
    energy = context.get("energy", {})
    occupancy = context.get("occupancy", {})
    waste = context.get("waste", {})
    simulated = bool(context.get("is_simulated_data"))
    label = "[MÔ PHỎNG] " if simulated else ""
    total = _number(energy, "total_energy_kwh")
    average = _number(energy, "average_power_kw")
    peak = _number(energy, "peak_power_kw")
    utilization = _number(occupancy, "occupancy_utilization_pct")
    total_waste = waste.get("TOTAL") if isinstance(waste, dict) else None
    if isinstance(total_waste, dict) and isinstance(total_waste.get("event_count"), (int, float)):
        # TOTAL already includes AC_WASTE/LIGHT_WASTE/AFTER_HOURS/POWER_SPIKE.
        # Never add it to its constituent rows or the fallback will double-count.
        event_count = int(total_waste["event_count"])
    else:
        event_count = sum(
            int(item.get("event_count", 0))
            for item in waste.values()
            if isinstance(item, dict) and isinstance(item.get("event_count", 0), (int, float))
        )
    return {
        "status": "fallback",
        "source": "deterministic_template",
        "summary": (
            f"{label}Tổng điện năng: {_display_number(total)} kWh; "
            f"công suất trung bình: {_display_number(average)} kW; "
            f"công suất đỉnh: {_display_number(peak)} kW."
        ),
        "findings": [
            f"Tỷ lệ sử dụng theo lịch: {_display_number(utilization)}%.",
            f"Số event detection được tổng hợp: {event_count}.",
        ],
        "recommendations": ["Kiểm tra cảnh báo trên dashboard và xác nhận với người vận hành trước khi xử lý."],
        "limitations": [label + "Kết quả dùng template vì LLM cục bộ không khả dụng.", reason],
    }


def generate_text(task: str, context: dict[str, Any]) -> dict[str, Any]:
    """Generate an explanation, falling back without failing the API."""
    global _last_call_metadata
    _last_call_metadata = None
    started = time.perf_counter()
    settings = LLMSettings.from_environment()

    def fallback_with_metrics(result: dict[str, Any]) -> dict[str, Any]:
        result["llm_metrics"] = {
            "model": settings.model,
            "temperature": settings.temperature,
            "timeout_seconds": settings.timeout_seconds,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "prompt_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
            "cost_usd": 0.0,
            "metric_source": "local_fallback",
        }
        return result

    prompt = build_prompt(task, context)
    try:
        content = call_ollama(prompt)
    except LLMUnavailable as exc:
        return fallback_with_metrics(deterministic_fallback(context, str(exc)))
    try:
        structured = json.loads(content)
    except json.JSONDecodeError as exc:
        return fallback_with_metrics(deterministic_fallback(context, f"Invalid JSON from Ollama: {exc.msg}"))
    if not isinstance(structured, dict):
        return fallback_with_metrics(deterministic_fallback(context, "Ollama response is not a JSON object"))
    for key, expected_type in (
        ("summary", str),
        ("findings", list),
        ("recommendations", list),
        ("limitations", list),
    ):
        if not isinstance(structured.get(key), expected_type):
            return fallback_with_metrics(deterministic_fallback(context, f"Ollama JSON is missing valid '{key}'"))
    return {
        "status": "ok",
        "source": "ollama",
        "model": LLMSettings.from_environment().model,
        "content": structured,
        "limitations": ["LLM output is advisory and must be checked against backend metrics."],
        "llm_metrics": get_last_call_metadata(),
    }
