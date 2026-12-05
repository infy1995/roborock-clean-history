import { fakeHass } from '../testing/fake-hass';
import { configForm, parseConfig, stubConfig } from './config';

describe('config', () => {
  it('reads the vacuum and ignores keys it does not know', () => {
    expect(parseConfig({ type: 'custom:x', entity: 'vacuum.robot', panels: ['map'] })).toEqual({
      type: 'custom:x',
      entity: 'vacuum.robot',
    });
  });

  it.each([{ type: 'x' }, { entity: '' }, { entity: 5 }, null, 'x'])(
    'has no vacuum in %j',
    (config) => {
      expect(parseConfig(config).entity).toBeUndefined();
    },
  );

  it('offers a Roborock vacuum selector in the editor', () => {
    expect(configForm().schema).toEqual([
      {
        name: 'entity',
        required: true,
        selector: { entity: { domain: 'vacuum', integration: 'roborock' } },
      },
    ]);
  });

  it('labels the field in the language of the page', () => {
    const { computeLabel } = configForm();
    expect(computeLabel()).toBe('Vacuum');
    document.documentElement.lang = 'pl';
    expect(computeLabel()).toBe('Robot');
    document.documentElement.lang = '';
  });

  it('starts a new card with the first Roborock vacuum', () => {
    expect(stubConfig(fakeHass())).toEqual({ entity: 'vacuum.robot' });
    expect(stubConfig(fakeHass({ entities: {} }))).toEqual({});
  });
});
