// The data of one vacuum as Preact hooks. Home Assistant replaces `hass` on
// every state change, so nothing here depends on the object itself: only on its
// connection and on what is asked for.
import { useEffect, useRef, useState } from 'preact/hooks';
import { requestRecord, subscribeHistory, subscribeLive, type Handlers } from './client';
import type { Hass } from './hass';
import type { HistoryPayload, LivePayload, RecordPayload } from './types';

export type Loadable<T> =
  | { status: 'loading' }
  | { status: 'ready'; data: T }
  | { status: 'error'; code: string };

const LOADING = { status: 'loading' } as const;

/**
 * Runs a request while the component lives and starts it anew when the
 * connection, the subject (what the data is about) or the detail (how much of
 * it) changes. Data of the same subject stays while another detail loads.
 */
function useLoadable<T>(
  connection: object,
  subject: string,
  detail: number,
  start: (handlers: Handlers<T>) => () => void,
): Loadable<T> {
  const [held, setHeld] = useState<{
    connection: object;
    subject: string;
    detail: number;
    value: Loadable<T>;
  } | null>(null);
  useEffect(() => {
    const hold = (value: Loadable<T>) => setHeld({ connection, subject, detail, value });
    return start({
      data: (data) => hold({ status: 'ready', data }),
      error: (code) => hold({ status: 'error', code }),
    });
  }, [connection, subject, detail]);
  if (held === null || held.connection !== connection || held.subject !== subject) {
    return LOADING;
  }
  return held.detail === detail || held.value.status === 'ready' ? held.value : LOADING;
}

export function useLive(hass: Hass, entityId: string): Loadable<LivePayload> {
  const { connection } = hass;
  return useLoadable(connection, entityId, 0, (handlers) =>
    subscribeLive(connection, entityId, handlers),
  );
}

/** The newest `limit` cleans; the old list stays while a new limit loads. */
export function useHistory(hass: Hass, entityId: string, limit: number): Loadable<HistoryPayload> {
  const { connection } = hass;
  return useLoadable(connection, entityId, limit, (handlers) =>
    subscribeHistory(connection, entityId, limit, handlers),
  );
}

export function useRecord(hass: Hass, entityId: string, recordId: number): Loadable<RecordPayload> {
  const latest = useRef(hass);
  latest.current = hass;
  // A record is its own subject: another one must not show in its place.
  return useLoadable(hass.connection, `${entityId} ${recordId}`, 0, (handlers) =>
    requestRecord(latest.current, entityId, recordId, handlers),
  );
}
