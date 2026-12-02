from custom_components.roborock_clean_history.source import (
    CleanDataSource,
    LiveTimelineUnsupported,
)


def test_unsupported_error_is_a_plain_exception() -> None:
    assert LiveTimelineUnsupported.__bases__ == (Exception,)


def test_protocol_declares_the_stage_two_members() -> None:
    assert {"supports_history", "supports_live"} <= set(
        CleanDataSource.__annotations__
    )
    assert callable(CleanDataSource.live_timeline)
