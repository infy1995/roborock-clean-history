// The data of one vacuum as Preact hooks. Home Assistant replaces `hass` on
// every state change, so nothing here depends on the object itself: only on its
// connection, on what is asked for and on the signs that asking again is due.
import { useEffect, useRef, useState } from 'preact/hooks';
import {
  RECORD,
  requestRecord,
  SUBSCRIBE_HISTORY,
  SUBSCRIBE_LIVE,
  subscribeHistory,
  subscribeLive,
  type Handlers,
} from './client';
import { partsUp, type Hass } from './hass';
import type { HistoryPayload, LivePayload, RecordPayload } from './types';

export type Loadable<T> =
  | { status: 'loading' }
  | { status: 'ready'; data: T }
  | { status: 'error'; code: string };

const LOADING = { status: 'loading' } as const;

interface Signals {
  /** Times the connection came back. */
  reconnects: number;
  /** Times a part of the integration came up, as far as `hass` tells. */
  arrivals: number;
}

/** Counts what may call for asking again. No timers: only events and `hass`. */
function useSignals(hass: Hass, entityId: string): Signals {
  const { connection } = hass;
  const [reconnects, setReconnects] = useState(0);
  useEffect(() => {
    const ready = () => setReconnects((count) => count + 1);
    connection.addEventListener('ready', ready);
    return () => connection.removeEventListener('ready', ready);
  }, [connection]);
  const parts = partsUp(hass, entityId);
  const seen = useRef({ parts, arrivals: 0 });
  if (parts.some((part) => !seen.current.parts.includes(part))) {
    seen.current.arrivals += 1;
  }
  seen.current.parts = parts;
  return { reconnects, arrivals: seen.current.arrivals };
}

interface Request<T> {
  /** The websocket command, for the log. */
  command: string;
  /** What the data is about. */
  subject: string;
  /** How much of it. */
  detail: number;
  /** A subscription, which a lost connection ends without a word. */
  standing: boolean;
  start(handlers: Handlers<T>): () => void;
}

/**
 * Runs a request while the component lives and starts it anew when the
 * connection, the subject or the detail changes. It also asks again, once per
 * sign: after the connection returned, for a subscription or a failed request;
 * after a part of the integration came up, for a failed request. Data and errors
 * of the same subject stay until the new answer, except an error while another
 * detail loads.
 */
function useLoadable<T>(hass: Hass, entityId: string, request: Request<T>): Loadable<T> {
  const { connection } = hass;
  const { command, subject, detail, standing } = request;
  const signals = useSignals(hass, entityId);
  const [attempt, setAttempt] = useState(0);
  // The last answer, with the signals as they were when it was asked for.
  const [held, setHeld] = useState<
    (Signals & { connection: object; subject: string; detail: number; value: Loadable<T> }) | null
  >(null);
  useEffect(() => {
    const hold = (value: Loadable<T>) =>
      setHeld({ ...signals, connection, subject, detail, value });
    return request.start({
      data: (data) => hold({ status: 'ready', data }),
      error: (code) => hold({ status: 'error', code }),
    });
  }, [connection, subject, detail, attempt]);

  const same = held !== null && held.connection === connection && held.subject === subject;
  const answered = same && held.detail === detail;
  const failed = answered && held.value.status === 'error';
  const cause = !answered
    ? null
    : (standing || failed) && signals.reconnects > held.reconnects
      ? 'the connection returned'
      : failed && signals.arrivals > held.arrivals
        ? 'the integration came up'
        : null;
  // The answer that is out of date; each one is replaced once.
  const outdated = cause ? held : null;
  useEffect(() => {
    if (outdated) {
      console.debug('roborock-dashboard-card: asking again for %s: %s', command, cause);
      setAttempt((count) => count + 1);
    }
  }, [outdated]);

  if (!same) {
    return LOADING;
  }
  return answered || held.value.status === 'ready' ? held.value : LOADING;
}

export function useLive(hass: Hass, entityId: string): Loadable<LivePayload> {
  const { connection } = hass;
  return useLoadable(hass, entityId, {
    command: SUBSCRIBE_LIVE,
    subject: entityId,
    detail: 0,
    standing: true,
    start: (handlers) => subscribeLive(connection, entityId, handlers),
  });
}

/** The newest `limit` cleans; the old list stays while a new limit loads. */
export function useHistory(hass: Hass, entityId: string, limit: number): Loadable<HistoryPayload> {
  const { connection } = hass;
  return useLoadable(hass, entityId, {
    command: SUBSCRIBE_HISTORY,
    subject: entityId,
    detail: limit,
    standing: true,
    start: (handlers) => subscribeHistory(connection, entityId, limit, handlers),
  });
}

/** One record. It does not change, so only a failed read is repeated. */
export function useRecord(hass: Hass, entityId: string, recordId: number): Loadable<RecordPayload> {
  const latest = useRef(hass);
  latest.current = hass;
  return useLoadable(hass, entityId, {
    command: RECORD,
    // A record is its own subject: another one must not show in its place.
    subject: `${entityId} ${recordId}`,
    detail: 0,
    standing: false,
    start: (handlers) => requestRecord(latest.current, entityId, recordId, handlers),
  });
}
