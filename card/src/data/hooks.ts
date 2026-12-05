// The data of one vacuum as Preact hooks. Home Assistant replaces `hass` on
// every state change, so nothing here depends on the object itself: only on its
// connection, on what is asked for and on the signs that asking again is due.
import { useEffect, useMemo, useRef, useState } from 'preact/hooks';
import {
  RECORD,
  requestRecord,
  SUBSCRIBE_HISTORY,
  SUBSCRIBE_LIVE,
  subscribeHistory,
  subscribeLive,
  type Handlers,
} from './client';
import { partsUp, watchedEntities, type Hass } from './hass';
import type { HistoryPayload, LivePayload, RecordPayload } from './types';

export type Loadable<T> =
  | { status: 'loading' }
  | {
      status: 'ready';
      data: T;
      /**
       * Set if a request for more than `data` holds, such as a larger history
       * limit, was rejected with this code. `data` is the smaller answer.
       */
      moreError?: string;
    }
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
  const watched = useMemo(
    () => watchedEntities(hass.entities, entityId),
    [hass.entities, entityId],
  );
  const parts = partsUp(hass, watched);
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

type Answer<T> = Exclude<Loadable<T>, { status: 'loading' }>;

/** An answer, what it answers and the signals as they were when it was asked. */
interface Held<T> extends Signals {
  connection: object;
  subject: string;
  detail: number;
  attempt: number;
  value: Answer<T>;
  /** The detail that the data of a ready value was asked with. */
  dataDetail: number;
}

/** The code of the rejection an answer reports, if it reports one. */
function rejection<T>(value: Answer<T>): string | undefined {
  return value.status === 'error' ? value.code : value.moreError;
}

/**
 * Runs a request while the component lives and starts it anew when the
 * connection, the subject or the detail changes. It also asks again:
 *
 * - a subscription, each time the connection returned, answered or not: a lost
 *   connection ends it without a word, also while it is on its way;
 * - a rejected request, once per answer, if the connection returned or a part of
 *   the integration came up since it was sent.
 *
 * Data and errors of the same subject stay until the new answer, except an error
 * while another detail loads. A rejected request for a larger detail keeps the
 * data of the smaller one and reports the code as `moreError`.
 */
function useLoadable<T>(hass: Hass, entityId: string, request: Request<T>): Loadable<T> {
  const { connection } = hass;
  const { command, subject, detail, standing } = request;
  const signals = useSignals(hass, entityId);
  const [attempt, setAttempt] = useState(0);
  const [held, setHeld] = useState<Held<T> | null>(null);
  // The signals as they were when the latest request was sent.
  const sent = useRef(signals);
  useEffect(() => {
    sent.current = signals;
    const asked = { ...signals, connection, subject, detail, attempt };
    return request.start({
      data: (data) => setHeld({ ...asked, value: { status: 'ready', data }, dataDetail: detail }),
      error: (code) =>
        setHeld((old) => {
          if (
            old?.connection === connection &&
            old.subject === subject &&
            old.value.status === 'ready' &&
            old.dataDetail < detail
          ) {
            console.debug(
              'roborock-dashboard-card: keeping the shorter list, a longer one failed: %s',
              code,
            );
            const value = { status: 'ready' as const, data: old.value.data, moreError: code };
            return { ...asked, value, dataDetail: old.dataDetail };
          }
          return { ...asked, value: { status: 'error', code }, dataDetail: detail };
        }),
    });
  }, [connection, subject, detail, attempt]);

  const same = held !== null && held.connection === connection && held.subject === subject;
  const answered = same && held.detail === detail;
  // The rejected answer to the latest request; null while one is on its way.
  const failure =
    answered && held.attempt === attempt && rejection(held.value) !== undefined ? held : null;
  useEffect(() => {
    const returned =
      (standing && signals.reconnects > sent.current.reconnects) ||
      (failure !== null && signals.reconnects > failure.reconnects);
    const cause = returned
      ? 'the connection returned'
      : failure !== null && signals.arrivals > failure.arrivals
        ? 'the integration came up'
        : null;
    if (cause) {
      console.debug('roborock-dashboard-card: asking again for %s: %s', command, cause);
      setAttempt((count) => count + 1);
    }
  }, [signals.reconnects, signals.arrivals, failure]);

  if (!same) {
    return LOADING;
  }
  if (answered) {
    return held.value;
  }
  if (held.value.status !== 'ready') {
    return LOADING;
  }
  // What failed for another detail says nothing about the one on its way.
  return held.value.moreError === undefined
    ? held.value
    : { status: 'ready', data: held.value.data };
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

/**
 * The newest `limit` cleans. The old list stays while a new limit loads, and,
 * with `moreError`, if a larger one is rejected.
 */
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
