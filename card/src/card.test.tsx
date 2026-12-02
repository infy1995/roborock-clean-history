import { render } from 'preact';
import manifest from '../../custom_components/roborock_clean_history/manifest.json' with { type: 'json' };
import { CardView } from './card';

describe('card', () => {
  it('renders title and version', () => {
    const root = document.createElement('div');
    render(<CardView version="1.2.3" />, root);

    const card = root.querySelector('ha-card');
    expect(card).not.toBeNull();
    expect(card?.textContent).toContain('Roborock Clean History');
    expect(card?.textContent).toContain('1.2.3');
  });

  it('registers custom element and customCards entry', async () => {
    await import('./main');

    const ctor = customElements.get('roborock-clean-history-card');
    expect(ctor).toBeDefined();
    expect(window.customCards).toContainEqual({
      type: 'roborock-clean-history-card',
      name: 'Roborock Clean History',
      description: expect.any(String),
    });

    const element = document.createElement('roborock-clean-history-card') as HTMLElement & {
      setConfig(config: object): void;
      hass: unknown;
      getCardSize(): number;
    };
    element.setConfig({ type: 'custom:roborock-clean-history-card' });
    element.hass = { states: {} };
    document.body.append(element);
    element.remove();
    expect(element.textContent).toBe('');
    document.body.append(element);

    expect(element.hass).toEqual({ states: {} });
    expect(element.getCardSize()).toBe(3);
    expect(element.textContent).toContain('Roborock Clean History');
    expect(element.textContent).toContain(manifest.version);
  });

  it('keeps existing customCards entries', async () => {
    window.customCards = [{ type: 'other', name: 'Other', description: '' }];
    vi.resetModules();
    await import('./main');

    expect(window.customCards.map((c) => c.type)).toEqual(['other', 'roborock-clean-history-card']);
  });
});
