from app.llm import deterministic_fallback


def test_fallback_does_not_double_count_total_waste():
    result = deterministic_fallback(
        {
            "topic": "energy",
            "is_simulated_data": True,
            "energy": {"total_energy_kwh": 10, "average_power_kw": 1, "peak_power_kw": 2},
            "waste": {
                "AC_WASTE": {"event_count": 2},
                "LIGHT_WASTE": {"event_count": 1},
                "TOTAL": {"event_count": 3},
            },
        },
        "test",
    )

    assert "event detection" in result["findings"][-1]
    assert result["findings"][-1].endswith(": 3.")
