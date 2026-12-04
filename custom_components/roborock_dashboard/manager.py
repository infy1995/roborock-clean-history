"""Per-vacuum manager attached to a core Roborock V1 coordinator."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field, replace
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from roborock import RoborockInCleaning, RoborockStateCode

from .const import (
    CONF_LIVE_INTERVAL,
    CONF_RETENTION,
    DEFAULT_LIVE_INTERVAL,
    DEFAULT_RETENTION,
    DOMAIN,
    LIVE_TAIL_MAX_SECONDS,
    LIVE_TAIL_QUIET_SECONDS,
    MAX_LIVE_INTERVAL,
    MAX_RETENTION,
    MIN_LIVE_INTERVAL,
    MIN_RETENTION,
    THROTTLE_SLACK_SECONDS,
)
from .history import CleanHistory
from .parsing import (
    CleanRecordDetail,
    CleanTimeline,
    CleanTimelineEvent,
    CleanTimelineEventType,
)
from .source import CleanDataSource, RawCommandSource
from .util import short_id

_LOGGER = logging.getLogger(__name__)

# States in which a robot that finished a clean is still busy with its dock.
_DOCK_ACTIVITY_STATES = frozenset(
    {
        RoborockStateCode.returning_home,
        RoborockStateCode.docking,
        RoborockStateCode.emptying_the_bin,
        RoborockStateCode.washing_the_mop,
        RoborockStateCode.washing_the_mop_2,
        RoborockStateCode.going_to_wash_the_mop,
        RoborockStateCode.attaching_the_mop,
        RoborockStateCode.detaching_the_mop,
        RoborockStateCode.back_to_dock_washing_duster,
    }
)

# Timeline events that mean cleaning went on after the end of a task.
_CLEANING_AGAIN = frozenset(
    {CleanTimelineEventType.clean_start, CleanTimelineEventType.clean_resume}
)

type LiveListener = Callable[[LiveClean, tuple[CleanTimelineEvent, ...]], None]


class RecordNotListed(LookupError):
    """The record is not cached and the robot does not list its id."""


def _read(obj: Any, name: str) -> Any:
    """Read an attribute of a status object; odd objects give ``None``."""
    try:
        return getattr(obj, name, None)
    except Exception:
        return None


def is_clean_active(status: Any) -> bool:
    """Whether a clean is in progress according to core's status trait.

    A clean is in progress while ``in_cleaning`` is anything but ``complete``.
    The dock activities that belong to a clean (emptying the bin, washing the
    mop, docking, returning home) count only while such a clean is open, so the
    open clean decides on its own. Missing or ``None`` attributes mean idle.
    """
    in_cleaning = _read(status, "in_cleaning")
    return in_cleaning is not None and in_cleaning != RoborockInCleaning.complete


def is_dock_busy(status: Any) -> bool:
    """Whether the robot's state is a dock activity (or the way to the dock).

    This only keeps the reading going after a clean; it never starts one.
    """
    state = _read(status, "state")
    return isinstance(state, int) and state in _DOCK_ACTIVITY_STATES


def _room_id(timeline: CleanTimeline) -> int | None:
    """Return the room being cleaned: entered or started and not yet ended."""
    room: int | None = None
    for event in timeline.events:
        if event.event_type in (
            CleanTimelineEventType.segment_enter,
            CleanTimelineEventType.segment_clean_start,
        ):
            room = event.segment_id
        elif (
            event.event_type is CleanTimelineEventType.segment_clean_end
            and event.segment_id == room
        ):
            room = None
    return room


def _no_task_end(timeline: CleanTimeline, before: tuple[int | None, int]) -> str | None:
    """Why a timeline does not show that the clean just ended is finished.

    ``before`` names the timeline and the number of its events known when that
    clean started; the robot may still answer with them, so they say nothing
    about it. ``None`` if a newer task end is there, with no cleaning after it.
    """
    begin, count = before
    known = count if timeline.begin == begin else 0
    resumed = False
    for index in range(len(timeline.events) - 1, -1, -1):
        event_type = timeline.events[index].event_type
        if event_type is CleanTimelineEventType.task_end:
            if index < known:
                return "task end from before this clean"
            return "cleaning resumed after the task end" if resumed else None
        resumed = resumed or event_type in _CLEANING_AGAIN
    return "no task end"


@dataclass
class LiveClean:
    """What is known about the clean in progress (or the last one)."""

    active: bool = False
    supports_live: bool = False
    timeline: CleanTimeline = field(default_factory=lambda: CleanTimeline(None, []))
    last_event: CleanTimelineEvent | None = None
    state: str | None = None
    battery: int | None = None
    area_m2: float | None = None
    duration_s: int | None = None
    room_id: int | None = None


class VacuumManager:
    """Owns the clean history of one vacuum, read from a core coordinator."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, coordinator: Any
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = coordinator
        self.duid: str = coordinator.duid
        self.source: CleanDataSource = RawCommandSource(coordinator.properties_api)
        self.history = CleanHistory(hass, self.duid, self.source, self.retention)
        self.live = LiveClean(**self._status_fields())
        self._listeners: list[LiveListener] = []
        self._unsubscribe_updates: Callable[[], None] | None = None
        self._stopped = False
        # The one refresh in flight, if any (a request per vacuum at a time).
        self._task: asyncio.Task[None] | None = None
        # The history request in flight, if any; never alongside a refresh.
        self._history_task: asyncio.Task[Any] | None = None
        # Set when an attempt starts, so failed attempts are throttled too.
        self._last_refresh: float | None = None
        self._was_active = False
        # One refresh that skips the throttle: right after the activity ends,
        # and once more when the tail ends.
        self._final_pending = False
        # While the dock may still add events after a clean: when the tail ends
        # at the latest, and when it ends unless dock activity is seen again.
        self._tail: tuple[float, float] | None = None
        # Whether a timeline read made in this tail showed that the task ended,
        # and what was last logged about it.
        self._task_ended = False
        self._logged_gate: str | None = None
        # ``_handled`` as it was when the current clean started.
        self._before_clean: tuple[int | None, int] = (None, 0)
        # Whether the timeline request in flight delivered a timeline.
        self._delivered = False
        # Whether the history sent its request since the last core update.
        self._record_sent = False
        # The clean whose events were handled and how many of them. Kept when
        # ``live.timeline`` is cleared, as the robot may answer with it again.
        self._handled: tuple[int | None, int] = (None, 0)
        # Events found when the manager starts mid-clean are not fired.
        self._baseline_pending = False
        _LOGGER.debug("Manager created for vacuum %s", short_id(self.duid))

    @property
    def live_interval(self) -> int:
        """Minimum seconds between live timeline requests, from the options."""
        return self._int_option(
            CONF_LIVE_INTERVAL,
            DEFAULT_LIVE_INTERVAL,
            MIN_LIVE_INTERVAL,
            MAX_LIVE_INTERVAL,
        )

    @property
    def retention(self) -> int:
        """Number of past cleans the history keeps, from the options."""
        return self._int_option(
            CONF_RETENTION, DEFAULT_RETENTION, MIN_RETENTION, MAX_RETENTION
        )

    def _int_option(self, key: str, default: int, minimum: int, maximum: int) -> int:
        """Read a number option.

        The number selector stores floats, so the option is cast to ``int``;
        a missing or unusable value falls back to the default, and the result
        is kept within the range the options form offers.
        """
        try:
            value = int(self.entry.options.get(key, default))
        except (TypeError, ValueError, OverflowError):
            value = default
        return max(minimum, min(maximum, value))

    def add_live_listener(self, listener: LiveListener) -> Callable[[], None]:
        """Call ``listener(live, new_events)`` after each live refresh.

        A status change alone also notifies, with no new events.

        Returns a function that removes the listener again.
        """
        self._listeners.append(listener)

        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    def _status_fields(self) -> dict[str, Any]:
        """Read the live fields that come from core's status trait."""
        status = self.coordinator.properties_api.status
        name = _read(_read(status, "state"), "name")
        battery = _read(status, "battery")
        area = _read(status, "clean_area")
        duration = _read(status, "clean_time")
        return {
            "active": is_clean_active(status),
            "supports_live": self.source.supports_live,
            "state": name if isinstance(name, str) else None,
            "battery": battery if isinstance(battery, int) else None,
            # Core reports the area in mm2.
            "area_m2": (
                round(area / 1_000_000, 1) if isinstance(area, int | float) else None
            ),
            "duration_s": duration if isinstance(duration, int) else None,
        }

    async def async_start(self) -> None:
        """Load the history, then subscribe to core's updates.

        The timeline baseline of a running clean is taken in the background. The
        coordinator calls its listeners after every poll and for every device
        push; the status trait itself only reports pushes.
        """
        if self._stopped:
            return
        await self.history.async_load()
        if self._stopped:
            return
        self._unsubscribe_updates = self.coordinator.async_add_listener(self._on_update)
        self.live = replace(self.live, **self._status_fields())
        self._was_active = self.live.active
        _LOGGER.debug("Manager for %s started", short_id(self.duid))
        if self._was_active:
            self._baseline_pending = True
            self._schedule()

    @callback
    def _on_update(self) -> None:
        """Track the status after a core update (runs on the event loop)."""
        if self._stopped:
            return
        self._record_sent = False
        try:
            fields = self._status_fields()
            was_active, active = self._was_active, fields["active"]
            self._was_active = active
            if active and not was_active:
                # A new clean must not inherit the previous clean's events, so
                # abandon a request that would still deliver them.
                self._cancel_refresh()
                self._cancel_history("new clean")
                self._final_pending = False
                self._tail = None
                self._reset_gate()
                self._before_clean = self._handled
                self.live = replace(
                    self.live,
                    timeline=CleanTimeline(None, []),
                    last_event=None,
                    room_id=None,
                )
                self._baseline_pending = False
            elif was_active and not active:
                self._final_pending = True
                self._reset_gate()
                now = time.monotonic()
                self._tail = (
                    now + LIVE_TAIL_MAX_SECONDS,
                    now + LIVE_TAIL_QUIET_SECONDS,
                )
            elif self._tail is not None:
                self._follow_tail(*self._tail)
            changed = any(
                getattr(self.live, key) != value for key, value in fields.items()
            )
            self.live = replace(self.live, **fields)
            if changed:
                self._notify(())
            self._schedule()
            self.history.async_observe()
            self._schedule_history()
        except Exception as err:  # never raise into core
            _LOGGER.debug(
                "Status update of %s ignored: %s",
                short_id(self.duid),
                type(err).__name__,
            )

    def _follow_tail(self, latest_end: float, quiet_end: float) -> None:
        """Extend the tail while the dock is busy, or end it with one refresh."""
        now = time.monotonic()
        busy = is_dock_busy(self.coordinator.properties_api.status)
        if now >= latest_end or (not busy and now >= quiet_end):
            self._tail = None
            self._final_pending = True
        elif busy:
            self._tail = (latest_end, now + LIVE_TAIL_QUIET_SECONDS)

    def _reset_gate(self) -> None:
        """Forget what the timeline said about the end of the previous clean."""
        self._task_ended = False
        self._logged_gate = None

    def _check_task_end(self, timeline: CleanTimeline) -> None:
        """Open or close the history gate after a timeline read made in the tail."""
        reason = _no_task_end(timeline, self._before_clean)
        self._task_ended = reason is None
        note = "opened by task end" if reason is None else f"still closed: {reason}"
        if note != self._logged_gate:
            self._logged_gate = note
            _LOGGER.debug("History gate of %s %s", short_id(self.duid), note)

    async def async_refresh_live(self, force: bool = False) -> None:
        """Refresh the live timeline now, if the throttle and state allow it.

        The state allows it during a clean and in the tail after it. ``force``
        skips the throttle and the state check, not the one-request limit or the
        support check.
        """
        await self._wait_for(self._schedule(force))

    async def _wait_for(self, task: asyncio.Task[None] | None) -> None:
        if task is None:
            return
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            task.cancel()
            raise

    def _schedule(self, force: bool = False) -> asyncio.Task[None] | None:
        """Decide synchronously whether to refresh and start at most one task."""
        if self._stopped or self._task is not None or not self.source.supports_live:
            return None
        final = self._final_pending
        if not (force or final or self.live.active or self._tail is not None):
            return None
        now = time.monotonic()
        if (
            not (force or final)
            and self._last_refresh is not None
            and now - self._last_refresh < self.live_interval - THROTTLE_SLACK_SECONDS
        ):
            return None
        self._last_refresh = now
        self._final_pending = False
        # One request per vacuum at a time, and the timeline goes first.
        self._cancel_history("timeline read")
        self._delivered = False
        task = self.entry.async_create_background_task(
            self.hass, self._refresh(), f"{DOMAIN} live timeline {short_id(self.duid)}"
        )
        # Home Assistant starts tasks eagerly, so one may already be done here
        # (a source that never suspends); its listeners then ran before this
        # point, and the in-flight slot is simply never taken.
        if not task.done():
            self._task = task
            task.add_done_callback(self._refresh_done)
        return task

    def _cancel_refresh(self) -> None:
        """Abandon the request in flight; its result is never stored."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()

    def _refresh_done(self, task: asyncio.Task[None]) -> None:
        # Not current once abandoned, even if the request had already finished.
        current = self._task is task
        if current:
            self._task = None
        delivered = current and self._delivered
        if self._final_pending and not self._stopped:
            # The clean or its tail ended while this request was running: take
            # the closing events now instead of waiting for another update.
            self._schedule()
        if delivered:
            # The robot just answered: a record that may be read now need not
            # wait for the next update. (A read that finishes at once has no
            # such callback; the update that started it asks afterwards.)
            try:
                self._schedule_history()
            except Exception as err:  # as in a core update: log, never raise
                _LOGGER.debug(
                    "Record fetch of %s after the timeline read skipped: %s",
                    short_id(self.duid),
                    type(err).__name__,
                )

    def _record_blocker(self) -> str | None:  # noqa: PLR0911 - one return per reason
        """Why no record may be requested from the robot now, if anything.

        Not during a clean, nor in the tail after it until the timeline reported
        the end of the task, not while another request is in flight, and not when
        core's last update failed.
        """
        if self._stopped:
            return "stopping"
        # ``_was_active``: a read may see the end before an update handled it.
        if self.live.active or self._was_active:
            return "clean active"
        if self._tail is not None and not self._task_ended:
            return "dock tail"
        if self._task is not None:
            return "timeline request in flight"
        if self._history_task is not None:
            return "record request in flight"
        if _read(self.coordinator, "last_update_success") is False:
            # The robot is likely unreachable; do not spend one of the attempts.
            return "last core update failed"
        return None

    def _schedule_history(self) -> None:
        """Let the history send one request, if one is due and the robot is free.

        Called on core updates and after a timeline read, at most one request per
        update. While the tail lasts, what is fetched is early: the history
        reads it again later.
        """
        early = self._tail is not None
        if (reason := self._record_blocker()) is not None:
            self.history.async_note_wait(reason, early)
        elif self._record_sent:
            self.history.async_note_wait("one record request per core update", early)
        elif self.history.async_next_due(early) is not None:
            self._record_sent = True
            self._start_history(self.history.async_fetch_next(early))

    async def async_get_record(self, record_id: int) -> CleanRecordDetail | None:
        """Return a record asked for by a user: cached, else read from the robot.

        A request is sent under the same conditions as those of the history fill
        and counts as the one request of this vacuum, so a new clean, a timeline
        read or a stop abandons it. None if the record cannot be had now. Raises
        ``RecordNotListed`` for an id that is neither cached nor listed.
        """
        short = short_id(self.duid)
        if (record := self.history.get(record_id)) is not None:
            _LOGGER.debug("Record %s of %s served from the history", record_id, short)
            return record
        if not self.history.is_listed(record_id):
            _LOGGER.debug("Record %s of %s not listed by the robot", record_id, short)
            raise RecordNotListed
        if (reason := self._record_blocker()) is not None:
            _LOGGER.debug("Record %s of %s not requested: %s", record_id, short, reason)
            return None
        _LOGGER.debug("Record %s of %s asked on demand", record_id, short)
        task = self._start_history(
            self.history.async_ensure(record_id, early=self._tail is not None)
        )
        # Waiting this way, a caller that goes away leaves the request running,
        # and an abandoned request does not cancel the caller.
        await asyncio.wait({task})
        return None if task.cancelled() else task.result()

    def _start_history[T](self, request: Coroutine[Any, Any, T]) -> asyncio.Task[T]:
        """Start the one history request of this vacuum."""
        task = self.entry.async_create_background_task(
            self.hass, request, f"{DOMAIN} clean history {short_id(self.duid)}"
        )
        if not task.done():
            self._history_task = task
            task.add_done_callback(self._history_done)
        return task

    def _cancel_history(self, reason: str) -> None:
        """Abandon the history request in flight; the record is asked again."""
        task, self._history_task = self._history_task, None
        if task is not None:
            _LOGGER.debug(
                "Abandoning the record request of %s: %s", short_id(self.duid), reason
            )
            task.cancel()

    def _history_done(self, task: asyncio.Task[Any]) -> None:
        if self._history_task is task:
            self._history_task = None

    async def _refresh(self) -> None:
        """Fetch the live timeline and publish it; failures keep the old state."""
        previous = self.live.timeline
        # Only a read made after the end of a clean can tell that it finished.
        in_tail = self._tail is not None
        # A timeline without a begin is empty: ask from scratch.
        current = previous if previous.begin is not None else None
        try:
            timeline = await self.source.live_timeline(current)
        except Exception as err:
            _LOGGER.debug(
                "Live timeline refresh of %s failed: %s",
                short_id(self.duid),
                type(err).__name__,
            )
            return
        self._delivered = True
        if in_tail:
            self._check_task_end(timeline)
        fired = self._take_new_events(timeline)
        self.live = replace(
            self.live,
            **self._status_fields(),
            timeline=timeline,
            last_event=timeline.events[-1] if timeline.events else None,
            room_id=_room_id(timeline),
        )
        _LOGGER.debug(
            "Live timeline of %s: %d events, %d new",
            short_id(self.duid),
            len(timeline.events),
            len(fired),
        )
        self._notify(fired)

    def _take_new_events(
        self, timeline: CleanTimeline
    ) -> tuple[CleanTimelineEvent, ...]:
        """Return the events not handled yet and remember them as handled."""
        begin, count = self._handled
        if timeline.begin != begin or len(timeline.events) < count:
            # A new clean, or a list that was rebuilt shorter: all of it is new.
            count = 0
        if self._baseline_pending:
            self._baseline_pending = False
            count = len(timeline.events)
        # An empty answer names no clean: keep what is known about the last one.
        if timeline.begin is not None:
            self._handled = (timeline.begin, len(timeline.events))
        return tuple(timeline.events[count:])

    def _notify(self, fired: tuple[CleanTimelineEvent, ...]) -> None:
        for listener in tuple(self._listeners):
            try:
                listener(self.live, fired)
            except Exception:
                _LOGGER.exception("A live clean listener failed")

    async def async_stop(self) -> None:
        """Stop collecting. Safe to call more than once or before the start ends."""
        self._stopped = True
        self._final_pending = False
        self._tail = None
        unsubscribe, self._unsubscribe_updates = self._unsubscribe_updates, None
        if unsubscribe is not None:
            unsubscribe()
        tasks = {task for task in (self._task, self._history_task) if task}
        self._cancel_refresh()
        self._cancel_history("stop")
        if tasks:
            await asyncio.wait(tasks)
        await self.history.async_stop()
        _LOGGER.debug("Manager for %s stopped", short_id(self.duid))


def async_get_managers(hass: HomeAssistant) -> list[VacuumManager]:
    """Return the managers of all loaded entries of this integration."""
    return [
        manager
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        for manager in entry.runtime_data
    ]
