import { createTranslator } from '../i18n';
import { mount } from '../testing/fake-hass';
import { ErrorNotice, Notice } from './notice';

const t = createTranslator('en');

describe('notice', () => {
  it('announces a plain notice politely', async () => {
    const root = await mount(<Notice>{t('notice.loading')}</Notice>);
    expect(root.querySelector('[role="status"]')?.textContent).toBe('Loading…');
  });

  it.each([
    ['not_found', t('notice.not_found')],
    ['unavailable', t('notice.unavailable')],
    ['unknown_command', 'The data could not be loaded (unknown_command). Reload the page.'],
  ])('says what a command failed with %s means', async (code, text) => {
    const root = await mount(<ErrorNotice code={code} t={t} />);
    expect(root.querySelector('[role="alert"]')?.textContent).toBe(text);
  });
});
