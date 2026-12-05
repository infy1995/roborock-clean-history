import { fakeHass, VACUUM } from '../testing/fake-hass';
import { findVacuum, partsUp, vacuumView, watchedEntities, type Hass } from './hass';

const up = (hass: Hass) => partsUp(hass, watchedEntities(hass.entities, VACUUM));

describe('hass', () => {
  it('finds the first vacuum of the Roborock integration', () => {
    const hass = fakeHass({
      entities: {
        'sensor.battery': { entity_id: 'sensor.battery', platform: 'roborock' },
        'vacuum.other': { entity_id: 'vacuum.other', platform: 'demo' },
        'vacuum.first': { entity_id: 'vacuum.first', platform: 'roborock' },
        'vacuum.second': { entity_id: 'vacuum.second', platform: 'roborock' },
      },
    });
    expect(findVacuum(hass)).toBe('vacuum.first');
  });

  it('finds nothing without such a vacuum', () => {
    expect(findVacuum(fakeHass({ entities: {} }))).toBeUndefined();
  });

  it('reads the name and the translated state of a vacuum', () => {
    expect(vacuumView(fakeHass(), VACUUM)).toEqual({ name: 'Robot', stateText: 'Cleaning' });
  });

  it('names a vacuum without a friendly name by its entity id', () => {
    const hass = fakeHass({
      states: { [VACUUM]: { entity_id: VACUUM, state: 'docked', attributes: {} } },
    });
    expect(vacuumView(hass, VACUUM)?.name).toBe(VACUUM);
  });

  it('knows nothing about a missing entity', () => {
    expect(vacuumView(fakeHass(), 'vacuum.gone')).toBeNull();
  });

  it('lists what of the integration is up for a vacuum', () => {
    const entry = (entity_id: string, platform: string, device_id?: string) => ({
      [entity_id]: { entity_id, platform, device_id },
    });
    const state = (entity_id: string, value: string) => ({
      [entity_id]: { entity_id, state: value, attributes: {} },
    });
    const hass = fakeHass({
      entities: {
        ...entry(VACUUM, 'roborock', 'one'),
        ...entry('sensor.last', 'roborock_dashboard', 'one'),
        ...entry('sensor.gone', 'roborock_dashboard', 'one'),
        ...entry('event.restored', 'roborock_dashboard', 'one'),
        ...entry('sensor.other', 'roborock_dashboard', 'two'),
        ...entry('sensor.core', 'roborock', 'one'),
      },
      states: {
        ...state(VACUUM, 'docked'),
        ...state('sensor.last', 'unknown'),
        ...state('event.restored', 'unavailable'),
        ...state('sensor.other', '1'),
        ...state('sensor.core', '1'),
      },
    });
    expect(watchedEntities(hass.entities, VACUUM)).toEqual([
      VACUUM,
      'sensor.last',
      'sensor.gone',
      'event.restored',
    ]);
    expect(up(hass)).toEqual(['roborock_dashboard', VACUUM, 'sensor.last']);
  });

  it('counts no entities for a vacuum without a device', () => {
    const hass = fakeHass({
      config: { components: [] },
      entities: {
        'sensor.loose': { entity_id: 'sensor.loose', platform: 'roborock_dashboard' },
      },
      states: { 'sensor.loose': { entity_id: 'sensor.loose', state: '1', attributes: {} } },
    });
    expect(up(hass)).toEqual([]);
  });
});
