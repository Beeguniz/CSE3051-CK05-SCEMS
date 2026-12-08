"""Report assembly layer for SCEMS.

This module only composes existing query results. It does not write alerts,
database rows, or files, so it is safe to call repeatedly.
"""

from datetime import datetime, timedelta
from typing import Any

from app.queries.alert_queries import get_alert_summary
from app.queries.energy_queries import get_energy_summary
from app.queries.occupancy_queries import get_occupancy_summary
from app.queries.waste_queries import get_waste_summary


def weekly_report(
    week_start: str,
    building_id: str | None = None,
) -> dict[str, Any]:
    """Build a half-open seven-day report starting at an ISO date/time."""
    try:
        start = datetime.fromisoformat(week_start)
    except ValueError as exc:
        raise ValueError("week_start must be ISO 8601") from exc

    end = start + timedelta(days=7)
    start_value = start.isoformat()
    end_value = end.isoformat()

    energy = get_energy_summary(start_value, end_value)
    occupancy = get_occupancy_summary(start_value, end_value, building_id)
    waste = get_waste_summary(start_value, end_value, building_id)

    return {
        "period": {
            "start_time": start_value,
            "end_time": end_value,
            "building_id": building_id,
        },
        "energy": energy,
        "occupancy": occupancy,
        "waste": waste,
        "alerts": get_alert_summary(),
        "is_simulated_data": True,
    }
