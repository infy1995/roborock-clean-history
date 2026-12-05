// The part of Home Assistant's `hass` object the card uses.

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: { friendly_name?: string };
}

export interface HassConnection {
  subscribeMessage<T>(
    callback: (message: T) => void,
    message: object,
  ): Promise<() => Promise<void>>;
}

export interface Hass {
  states: Record<string, HassEntity | undefined>;
  /** The entity registry, as far as the frontend gets it. */
  entities: Record<string, { entity_id: string; platform?: string }>;
  language: string;
  formatEntityState(state: HassEntity): string;
  callWS<T>(message: object): Promise<T>;
  connection: HassConnection;
}

/** The first vacuum of the core Roborock integration. */
export function findVacuum(hass: Hass): string | undefined {
  return Object.values(hass.entities).find(
    ({ entity_id, platform }) => platform === 'roborock' && entity_id.startsWith('vacuum.'),
  )?.entity_id;
}

/** What the card shows of the vacuum entity; null if there is no such entity. */
export function vacuumView(
  hass: Hass,
  entityId: string,
): { name: string; stateText: string } | null {
  const entity = hass.states[entityId];
  if (!entity) {
    return null;
  }
  return {
    name: entity.attributes.friendly_name || entityId,
    stateText: hass.formatEntityState(entity),
  };
}
