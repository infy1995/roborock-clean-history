// "History": the past cleans, or the one that was opened.
import { useRef } from 'preact/hooks';
import type { PanelProps } from '../../card/panels';
import { Details } from './details';
import { List } from './list';

export function HistoryPanel(props: PanelProps) {
  const { recordId } = props.nav;
  // The clean seen last, so that the list can give its row the focus back.
  const seen = useRef<number | null>(null);
  if (recordId !== null) {
    seen.current = recordId;
    return <Details key={recordId} {...props} recordId={recordId} />;
  }
  return <List {...props} returnTo={seen.current} />;
}
