// The newest clean of the history, shown while the vacuum does not clean.
import type { PanelProps } from '../../card/panels';
import type { RecordSummary } from '../../data/types';
import { dayLabel, formatTime } from '../../format/dates';
import { formatArea, formatDuration } from '../../format/values';
import { ErrorNotice, Notice } from '../../ui/notice';

/** When a clean began, for sorting; one without a begin counts as the oldest. */
const began = ({ begin }: RecordSummary) => (begin === null ? 0 : Date.parse(begin));

export function LastClean({ data, nav, t, language }: PanelProps) {
  const { history } = data;
  if (history.status === 'loading') {
    return <Notice>{t('notice.loading')}</Notice>;
  }
  if (history.status === 'error') {
    return <ErrorNotice code={history.code} t={t} />;
  }
  const { records, complete } = history.data;
  if (records.length === 0) {
    return <Notice>{t(complete ? 'history.empty' : 'history.loading_older')}</Notice>;
  }
  const last = records.reduce((newest, record) =>
    began(record) > began(newest) ? record : newest,
  );
  return (
    <section>
      <h3>{t('now.last_clean')}</h3>
      <p>
        {t('clean.area_in_duration', {
          area: formatArea(last.cleaned_area_m2, language),
          duration: formatDuration(last.duration_s, t),
        })}
      </p>
      <p class="secondary">
        {t('now.last_clean_ended', {
          day: dayLabel(last.end ?? last.begin, new Date(), t, language),
          time: formatTime(last.end),
        })}
      </p>
      {nav.available('history') && (
        <button type="button" class="action" onClick={() => nav.open('history', last.record_id)}>
          {t('now.details')}
        </button>
      )}
    </section>
  );
}
