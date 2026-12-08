import pytest
from app.queries import waste_queries as waste


@pytest.mark.parametrize('occupied,scheduled,ac,light,expected', [
    (0, 0, 1, 0, 1), (0, 0, 0, 1, 1),
    (5, 0, 1, 1, 0), (0, 1, 1, 1, 0), (0, 0, 0, 0, 0),
])
def test_after_hours_consistent_across_detection_paths(monkeypatch, occupied, scheduled, ac, light, expected):
    rows = [dict(room_id='A101', building_id='B001',
                 timestamp=f'2026-11-09T00:{minute:02}:00+07:00',
                 sensor_status='OK', power_kw=4, occupancy_count=occupied,
                 scheduled=scheduled, ac_on=ac, light_on=light,
                 ac_kw=3, light_kw=.6, base_kw=.1, installed_total_kw=4.1)
            for minute in (0, 5)]
    monkeypatch.setattr(waste, 'get_sensor_data', lambda **kwargs: rows)
    monkeypatch.setattr(waste, 'is_spike', lambda row, multiplier: False)
    single = waste.detect_events('AFTER_HOURS')
    combined = waste.detect_all_events()['AFTER_HOURS']
    assert single == combined
    assert len(single) == expected
    if expected:
        assert single[0]['excess_energy_kwh'] == 0


def test_single_sample_spike_and_explicit_duration(monkeypatch):
    row = dict(room_id='A101', building_id='B001', timestamp='2026-11-09T00:00:00+07:00',
               sensor_status='OK', power_kw=10, occupancy_count=0, scheduled=0,
               ac_on=1, light_on=1, ac_kw=3, light_kw=.6, base_kw=.1, installed_total_kw=4.1)
    monkeypatch.setattr(waste, 'get_sensor_data', lambda **kwargs: [row])
    monkeypatch.setattr(waste, 'is_spike', lambda row, multiplier: multiplier < 8)
    single = waste.detect_events('POWER_SPIKE')
    combined = waste.detect_all_events()
    assert len(single) == 1
    assert single == combined['POWER_SPIKE']
    assert combined['AC_WASTE'] == []
    assert single[0]['duration_minutes'] == 5
    assert waste.detect_events('POWER_SPIKE', min_duration_minutes=10) == []
    assert waste.detect_events('POWER_SPIKE', power_spike_factor=8) == []
    assert waste.detect_all_events(power_spike_factor=8)['POWER_SPIKE'] == []
