from app.detection.power_baseline import fit, candidates


def row(power, room='A'):
    return dict(room_id=room, ac_on=1, light_on=1, sensor_status='OK', power_kw=power)


def test_robust_center_and_detection():
    baseline = fit([row(v) for v in (1, 1, 1, 1, 100)])
    assert baseline[('A', 1, 1)][0] == 1
    assert list(candidates([row(1)], baseline, 4)) == []
    assert len(list(candidates([row(2)], baseline, 4))) == 1


def test_unknown_room_is_not_invented():
    assert list(candidates([row(100, 'B')], fit([row(1)]), 4)) == []


def test_operational_and_offline_thresholds_agree(monkeypatch):
    from app.detection import power_baseline as power
    baseline = fit([row(1)])
    monkeypatch.setattr(power, 'operational_baseline', lambda: baseline)
    for multiplier in (3, 6, 10):
        for sample in (row(1), row(1.3), row(2)):
            assert power.is_spike(sample, multiplier) == bool(list(candidates([sample], baseline, multiplier)))


def test_missing_training_dataset_disables_only_power_baseline(monkeypatch, tmp_path):
    from app.detection import power_baseline as power

    power.operational_baseline.cache_clear()
    monkeypatch.setattr(power, 'training_path', lambda: tmp_path / 'missing.csv')
    try:
        assert power.operational_baseline() == {}
    finally:
        power.operational_baseline.cache_clear()
