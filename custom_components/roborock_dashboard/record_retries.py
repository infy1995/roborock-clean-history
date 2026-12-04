"""Which failed record requests may be tried again, and when."""

from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN, RECORD_MAX_RETRIES, RECORD_RETRY_SECONDS
from .util import short_id

# These lines belong to the history in the log, whichever module writes them.
_LOGGER = logging.getLogger(f"{__package__}.history")

# Failed record requests per history store: id -> (attempts, time of the last one).
# Kept for the Home Assistant run, so a reload does not reset the retry limit.
FAILURES: HassKey[dict[str, dict[int, tuple[int, float]]]] = HassKey(
    f"{DOMAIN}_record_failures"
)


def forget_failures(hass: HomeAssistant, key: str) -> None:
    """Forget the failed records of the history with this store key."""
    hass.data.get(FAILURES, {}).pop(key, None)


class RecordRetries:
    """The failed record requests of one history.

    The times passed in are monotonic seconds.
    """

    def __init__(self, hass: HomeAssistant, key: str, duid: str) -> None:
        self.duid = duid
        self._failures = hass.data.setdefault(FAILURES, {}).setdefault(key, {})
        # Records whose early request failed: not asked early again.
        self._early_failed: set[int] = set()

    def given_up(self, record_id: int) -> bool:
        """Whether a failed id is not requested again in this run."""
        return self._failures.get(record_id, (0, 0.0))[0] > RECORD_MAX_RETRIES

    def blocked(self, record_id: int, now: float) -> bool:
        """Whether a failed id may not be requested now."""
        if record_id not in self._failures:
            return False
        return (
            self.given_up(record_id)
            or now - self._failures[record_id][1] < RECORD_RETRY_SECONDS
        )

    def failed_early(self, record_id: int) -> bool:
        """Whether the id waits for the end of the dock work after a failure."""
        return record_id in self._early_failed

    def end_early_wait(self, record_id: int) -> None:
        """The id is requested after the dock work."""
        self._early_failed.discard(record_id)

    def succeeded(self, record_id: int) -> None:
        self._failures.pop(record_id, None)

    def note_early_failure(self, record_id: int, error: BaseException) -> None:
        """Leave a record that failed while the dock works until it is done.

        The robot may just not have it ready, so no attempt is counted.
        """
        self._early_failed.add(record_id)
        _LOGGER.debug(
            "History of %s: record %s failed while the dock works (%s); it is asked "
            "again after the dock work and no attempt is counted",
            short_id(self.duid),
            record_id,
            type(error).__name__,
        )

    def note_failure(self, record_id: int, error: BaseException, now: float) -> None:
        """Count a failed attempt."""
        attempts = self._failures.get(record_id, (0, 0.0))[0] + 1
        self._failures[record_id] = (attempts, now)
        _LOGGER.debug(
            "History of %s: record %s failed (attempt %d of %d): %s",
            short_id(self.duid),
            record_id,
            attempts,
            RECORD_MAX_RETRIES + 1,
            type(error).__name__,
        )
        if self.given_up(record_id):
            _LOGGER.debug(
                "History of %s: giving up on record %s after %d attempts until "
                "Home Assistant restarts",
                short_id(self.duid),
                record_id,
                attempts,
            )
        else:
            _LOGGER.debug(
                "History of %s: record %s will be asked again in %d minutes at "
                "the earliest",
                short_id(self.duid),
                record_id,
                RECORD_RETRY_SECONDS // 60,
            )
