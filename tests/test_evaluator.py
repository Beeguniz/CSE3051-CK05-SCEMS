import pytest
from app.detection.evaluator import (
    _coalesce_operational_events,
    _match,
    _operational_match,
    _overlap_ratio,
    summarize_counts,
)


def event(start=0, end=10, room='A101', kind='AC_WASTE'):
    return dict(room_id=room, event_type=kind,
                start_time=f'2026-11-09T00:{start:02}:00+07:00',
                end_time=f'2026-11-09T00:{end:02}:00+07:00')


def test_touching_intervals_do_not_match():
    assert _overlap_ratio(event(), event(10, 20)) == 0


def test_duplicate_prediction_is_false_positive():
    assert _match([event(), event()], [event()], .5) == dict(tp=1, fp=1, fn=0)


@pytest.mark.parametrize('other', [event(room='B101'), event(kind='LIGHT_WASTE')])
def test_wrong_room_or_type_does_not_match(other):
    assert _match([other], [event()], .5) == dict(tp=0, fp=1, fn=1)


def test_overlap_boundary():
    assert _match([event(5, 15)], [event()], .5)['tp'] == 1


def test_invalid_threshold():
    with pytest.raises(ValueError):
        _match([], [], 0)


def test_two_week_denominator_and_separate_groups():
    result = summarize_counts({'AC_WASTE': dict(tp=8, fp=6, fn=2)}, ['AC_WASTE'], 60)
    assert result['recall'] == .8
    assert result['false_alarms_per_room_week'] == .1


def test_overlapping_waste_labels_form_one_operational_incident():
    events = [event(kind='AC_WASTE'), event(kind='LIGHT_WASTE')]
    clusters = _coalesce_operational_events(events)
    assert len(clusters) == 1
    assert clusters[0]['event_types'] == {'AC_WASTE', 'LIGHT_WASTE'}


def test_operational_match_does_not_penalize_label_overlap():
    detected = [event(kind='AC_WASTE'), event(kind='LIGHT_WASTE')]
    truth = [event(kind='AFTER_HOURS')]
    assert _operational_match(detected, truth, .5) == {'tp': 1, 'fp': 0, 'fn': 0}
