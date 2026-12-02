from custom_components.roborock_clean_history.parsing.enums import (
    CleanTimelineChangeSource,
    CleanTimelineEventType,
    CleanTimelineField,
)


def test_event_type_known_values() -> None:
    assert CleanTimelineEventType(11) is CleanTimelineEventType.state_change
    assert CleanTimelineEventType(41) is CleanTimelineEventType.segment_enter


def test_event_type_unknown_value_maps_to_unknown() -> None:
    assert CleanTimelineEventType(999) is CleanTimelineEventType.unknown


def test_field_known_and_unknown_values() -> None:
    assert CleanTimelineField(112) is CleanTimelineField.new_state
    assert CleanTimelineField(999) is CleanTimelineField.unknown


def test_change_source_known_and_unknown_values() -> None:
    assert CleanTimelineChangeSource(1) is CleanTimelineChangeSource.app
    assert CleanTimelineChangeSource(999) is CleanTimelineChangeSource.unknown
