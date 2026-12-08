"""SCEMS read-only HTTP API.

The API is intentionally thin: business rules remain in ``app.queries`` and
the production SQLite database is never initialized or modified by GET routes.
"""

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

from app.queries import alert_queries, building_queries, energy_queries
from app import db as db_module
from app.queries.occupancy_queries import get_occupancy_summary
from app.queries.waste_queries import (
    detect_events,
    get_waste_by_building,
    get_waste_by_room,
    get_waste_summary,
)
from app.reports import weekly_report
from app import llm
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


class WeeklyAutomationRequest(BaseModel):
    week_start: str = Field(min_length=1)
    building_id: str | None = None


class AgentToolRequest(BaseModel):
    tool: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)
    confirm: bool = False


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
def _cached_waste_summary(
    database_version: int,
    start_time: str | None,
    end_time: str | None,
    building_id: str | None,
) -> dict[str, Any]:
    return get_waste_summary(start_time, end_time, building_id)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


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
    return energy_queries.get_daily_energy(
        **_filters(start_time, end_time), room_id=room_id, building_id=building_id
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
        return detect_events(
            event_type.upper(), **_filters(start_time, end_time),
            room_id=room_id, building_id=building_id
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
def assistant_weekly_summary(payload: WeeklyAssistantRequest) -> dict[str, Any]:
    try:
        report = weekly_report(payload.week_start, payload.building_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return llm.generate_text("Tóm tắt báo cáo năng lượng tuần", report)


@app.post("/api/assistant/alert-explanation")
def assistant_alert_explanation(payload: AlertAssistantRequest) -> dict[str, Any]:
    alert = alert_queries.get_alert_by_id(payload.alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return llm.generate_text(
        "Giải thích cảnh báo cho người vận hành",
        {"alert": alert, "is_simulated_data": True},
    )


@app.post("/api/automation/weekly-report")
def run_weekly_report_endpoint(payload: WeeklyAutomationRequest) -> dict[str, Any]:
    try:
        return run_weekly_report(payload.week_start, payload.building_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/agent/tool")
def agent_tool_endpoint(payload: AgentToolRequest) -> dict[str, Any]:
    try:
        return run_tool(payload.tool, payload.arguments, confirm=payload.confirm)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/alerts", status_code=201)
def create_alert(payload: AlertCreate) -> dict[str, Any]:
    try:
        return alert_queries.create_alert(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        if "FOREIGN KEY" in str(exc).upper():
            raise HTTPException(status_code=404, detail="Room not found") from exc
        raise


@app.patch("/api/alerts/{alert_id}/status")
def change_alert_status(alert_id: int, payload: AlertStatusUpdate) -> dict[str, Any]:
    try:
        result = alert_queries.update_alert_status(alert_id, payload.status)
    except ValueError as exc:
        if "does not exist" in str(exc):
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


@app.patch("/api/alerts/{alert_id}")
def edit_alert(alert_id: int, payload: AlertDetailsUpdate) -> dict[str, Any]:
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
