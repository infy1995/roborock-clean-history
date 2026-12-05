// A message in place of content: loading, nothing to show, or a failure.
import type { ComponentChildren } from 'preact';
import type { Translate } from '../i18n';

export function Notice({ alert, children }: { alert?: boolean; children: ComponentChildren }) {
  return (
    <p class="notice" role={alert ? 'alert' : 'status'}>
      {children}
    </p>
  );
}

/** What a rejected websocket command means, and what to do about it. */
export function ErrorNotice({ code, t }: { code: string; t: Translate }) {
  return (
    <Notice alert>
      {code === 'not_found'
        ? t('notice.not_found')
        : code === 'unavailable'
          ? t('notice.unavailable')
          : t('notice.failed', { code })}
    </Notice>
  );
}
