// The panels of the card. A new panel is a folder under panels/ and an entry
// here; panels get their data ready and never see `hass`.
import type { FunctionComponent } from 'preact';
import type { Loadable } from '../data/hooks';
import type { HistoryPayload, LivePayload, RecordPayload } from '../data/types';
import type { MessageKey, Translate } from '../i18n';
import { NowPanel } from '../panels/now';

export type PanelId = 'now' | 'history';

export interface DashboardData {
  live: Loadable<LivePayload>;
  history: Loadable<HistoryPayload>;
  /** The state of the vacuum in Home Assistant's words. */
  stateText: string | null;
  /** Adds older cleans to `history`. */
  loadMore(): void;
  /** A hook: call it as one. */
  useRecord(recordId: number): Loadable<RecordPayload>;
}

export interface Nav {
  panel: PanelId;
  recordId: number | null;
  /** Whether the card has the panel. */
  available(panel: PanelId): boolean;
  /** Shows a panel, optionally at a record; nothing happens without the panel. */
  open(panel: PanelId, recordId?: number): void;
}

export interface PanelProps {
  data: DashboardData;
  nav: Nav;
  t: Translate;
  language: string;
}

export interface PanelDef {
  id: PanelId;
  titleKey: MessageKey;
  component: FunctionComponent<PanelProps>;
}

export const PANELS: readonly PanelDef[] = [
  { id: 'now', titleKey: 'panel.now', component: NowPanel },
];
