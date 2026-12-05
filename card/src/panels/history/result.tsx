// The mark of a clean that did not finish.
import type { Translate } from '../../i18n';

export function Interrupted({ t }: { t: Translate }) {
  return <span class="interrupted">{t('clean.interrupted')}</span>;
}
