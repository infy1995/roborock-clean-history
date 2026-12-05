import manifest from '../../custom_components/roborock_dashboard/manifest.json' with { type: 'json' };

describe('main', () => {
  const info = vi.spyOn(console, 'info').mockImplementation(() => {});
  beforeEach(() => vi.resetModules());

  it('registers the custom element and its entry in the card picker', async () => {
    await import('./main');

    expect(customElements.get('roborock-dashboard-card')).toBeDefined();
    expect(window.customCards).toContainEqual({
      type: 'roborock-dashboard-card',
      name: 'Roborock Dashboard',
      description: expect.any(String),
    });
    expect(info).toHaveBeenCalledWith('Roborock Dashboard card %s', manifest.version);
  });

  it('can be loaded twice and keeps the entries of other cards', async () => {
    window.customCards = [{ type: 'other', name: 'Other', description: '' }];
    await import('./main');

    expect(window.customCards.map((c) => c.type)).toEqual(['other', 'roborock-dashboard-card']);
  });
});
