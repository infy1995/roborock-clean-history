import { fakeHass, VACUUM } from '../testing/fake-hass';
import { findVacuum, vacuumView } from './hass';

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
});
