import { render } from 'preact';
import { fakeConnection, fakeHass, mount, settle, VACUUM } from '../testing/fake-hass';
import type { Hass } from './hass';
import { useHistory, useLive, useRecord, type Loadable } from './hooks';

const live = { active: true };

function probe<T>(use: (hass: Hass, entityId: string, extra: number) => Loadable<T>) {
  const seen: Loadable<T>[] = [];
  function Probe(props: { hass: Hass; entityId: string; extra: number }) {
    seen.push(use(props.hass, props.entityId, props.extra));
    return null;
  }
  let container: HTMLElement | undefined;
  return {
    seen,
    last: () => seen.at(-1),
    async show(hass: Hass, entityId = VACUUM, extra = 0) {
      container = await mount(<Probe hass={hass} entityId={entityId} extra={extra} />, container);
    },
    async remove() {
      await settle(() => render(null, container!));
    },
  };
}

const silenceDebug = () => vi.spyOn(console, 'debug').mockImplementation(() => {});

afterEach(() => {
  vi.restoreAllMocks();
});

describe('useLive', () => {
  it('keeps one subscription while hass is replaced', async () => {
    const fake = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: fake.connection }));
    expect(hook.last()).toEqual({ status: 'loading' });
    await settle(() => fake.latest('live').send(live));
    for (let i = 0; i < 5; i += 1) {
      await hook.show(fakeHass({ connection: fake.connection }));
    }
    expect(fake.subscriptions).toHaveLength(1);
    expect(fake.subscriptions[0].message).toEqual({
      type: 'roborock_dashboard/subscribe_live',
      entity_id: VACUUM,
    });
    expect(hook.last()).toEqual({ status: 'ready', data: live });
    expect(fake.subscriptions[0].unsubscribe).not.toHaveBeenCalled();
  });

  it('unsubscribes when removed and ignores later messages', async () => {
    const fake = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: fake.connection }));
    await settle(() => fake.latest('live').send(live));
    await hook.remove();
    const renders = hook.seen.length;
    await settle(() => fake.latest('live').send({ active: false }));
    expect(fake.subscriptions[0].unsubscribe).toHaveBeenCalledTimes(1);
    expect(hook.seen).toHaveLength(renders);
  });

  it('moves the subscription with the entity and drops the old data', async () => {
    const fake = fakeConnection();
    const hass = fakeHass({ connection: fake.connection });
    const hook = probe(useLive);
    await hook.show(hass);
    await settle(() => fake.latest('live').send(live));
    await hook.show(hass, 'vacuum.other');
    await settle();
    expect(fake.subscriptions[0].unsubscribe).toHaveBeenCalledTimes(1);
    expect(fake.subscriptions[1].message.entity_id).toBe('vacuum.other');
    expect(hook.last()).toEqual({ status: 'loading' });
  });

  it('subscribes again on a new connection', async () => {
    const first = fakeConnection();
    const second = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: first.connection }));
    await settle(() => first.latest('live').send(live));
    await hook.show(fakeHass({ connection: second.connection }));
    await settle();
    expect(first.subscriptions[0].unsubscribe).toHaveBeenCalledTimes(1);
    expect(second.subscriptions).toHaveLength(1);
    expect(hook.last()).toEqual({ status: 'loading' });
  });

  it('cancels a subscription that is confirmed after the removal', async () => {
    const fake = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: fake.connection }));
    await hook.remove();
    expect(fake.subscriptions[0].unsubscribe).not.toHaveBeenCalled();
    await settle(() => fake.latest('live').accept());
    expect(fake.subscriptions[0].unsubscribe).toHaveBeenCalledTimes(1);
  });

  it.each([
    [{ code: 'not_found', message: 'Vacuum not found' }, 'not_found'],
    [{ code: 3 }, '3'],
    [3, 'unknown'],
    [null, 'unknown'],
    [{ message: 'no code' }, 'unknown'],
  ])('reports a command rejected with %j by its code', async (error, code) => {
    const debug = silenceDebug();
    const fake = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: fake.connection }));
    await settle(() => fake.latest('live').reject(error));
    expect(hook.last()).toEqual({ status: 'error', code });
    expect(debug).toHaveBeenCalledWith(
      'roborock-dashboard-card: %s failed: %s',
      'roborock_dashboard/subscribe_live',
      code,
    );
  });

  it('stays quiet about a rejection that comes after the removal', async () => {
    const debug = silenceDebug();
    const fake = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: fake.connection }));
    await hook.remove();
    await settle(() => fake.latest('live').reject({ code: 'not_found' }));
    expect(debug).not.toHaveBeenCalled();
  });

  it('logs an unsubscribe that fails and goes on', async () => {
    const debug = silenceDebug();
    const fake = fakeConnection();
    const hook = probe(useLive);
    await hook.show(fakeHass({ connection: fake.connection }));
    await settle(() => fake.latest('live').accept());
    fake.subscriptions[0].unsubscribe.mockRejectedValue({ code: 'not_found' });
    await hook.remove();
    expect(debug).toHaveBeenCalledWith(
      'roborock-dashboard-card: unsubscribing %s failed: %s',
      'roborock_dashboard/subscribe_live',
      'not_found',
    );
  });
});

describe('useHistory', () => {
  const page = (total: number) => ({ records: [], total, complete: true });

  it('keeps the old list while a new limit loads', async () => {
    const fake = fakeConnection();
    const hass = fakeHass({ connection: fake.connection });
    const hook = probe(useHistory);
    await hook.show(hass, VACUUM, 20);
    await settle(() => fake.latest('history').send(page(1)));
    await hook.show(hass, VACUUM, 40);
    await settle();
    expect(fake.subscriptions.map((s) => s.message)).toEqual([
      { type: 'roborock_dashboard/subscribe_history', entity_id: VACUUM, limit: 20 },
      { type: 'roborock_dashboard/subscribe_history', entity_id: VACUUM, limit: 40 },
    ]);
    expect(fake.subscriptions[0].unsubscribe).toHaveBeenCalledTimes(1);
    expect(hook.last()).toEqual({ status: 'ready', data: page(1) });
    await settle(() => fake.latest('history').send(page(2)));
    expect(hook.last()).toEqual({ status: 'ready', data: page(2) });
  });

  it('does not keep an error while a new limit loads', async () => {
    silenceDebug();
    const fake = fakeConnection();
    const hass = fakeHass({ connection: fake.connection });
    const hook = probe(useHistory);
    await hook.show(hass, VACUUM, 20);
    await settle(() => fake.latest('history').reject({ code: 'unavailable' }));
    expect(hook.last()).toEqual({ status: 'error', code: 'unavailable' });
    await hook.show(hass, VACUUM, 40);
    expect(hook.last()).toEqual({ status: 'loading' });
  });

  it('drops the list of another vacuum', async () => {
    const fake = fakeConnection();
    const hass = fakeHass({ connection: fake.connection });
    const hook = probe(useHistory);
    await hook.show(hass, VACUUM, 20);
    await settle(() => fake.latest('history').send(page(1)));
    await hook.show(hass, 'vacuum.other', 20);
    expect(hook.last()).toEqual({ status: 'loading' });
  });
});

describe('useRecord', () => {
  function answers() {
    const calls: { message: object; resolve(data: unknown): void; reject(e: unknown): void }[] = [];
    const connection = fakeConnection().connection;
    const hass = () =>
      fakeHass({
        connection,
        callWS: <T,>(message: object) =>
          new Promise<T>((resolve, reject) => {
            calls.push({ message, resolve: (data) => resolve(data as T), reject });
          }),
      });
    return { calls, hass };
  }

  it('asks for a record once while hass is replaced', async () => {
    const { calls, hass } = answers();
    const hook = probe(useRecord);
    await hook.show(hass(), VACUUM, 5);
    await settle(() => calls[0].resolve({ record_id: 5 }));
    await hook.show(hass(), VACUUM, 5);
    expect(calls.map((c) => c.message)).toEqual([
      { type: 'roborock_dashboard/record', entity_id: VACUUM, record_id: 5 },
    ]);
    expect(hook.last()).toEqual({ status: 'ready', data: { record_id: 5 } });
  });

  it('ignores the answer for a record no longer shown', async () => {
    const debug = silenceDebug();
    const { calls, hass } = answers();
    const hook = probe(useRecord);
    await hook.show(hass(), VACUUM, 5);
    await hook.show(hass(), VACUUM, 6);
    await settle(() => calls[0].resolve({ record_id: 5 }));
    expect(hook.last()).toEqual({ status: 'loading' });
    await hook.remove();
    const renders = hook.seen.length;
    await settle(() => calls[1].reject({ code: 'unavailable' }));
    expect(hook.seen).toHaveLength(renders);
    expect(debug).not.toHaveBeenCalled();
  });

  it('reports a record that cannot be read', async () => {
    const debug = silenceDebug();
    const { calls, hass } = answers();
    const hook = probe(useRecord);
    await hook.show(hass(), VACUUM, 5);
    await settle(() => calls[0].reject({ code: 'unavailable' }));
    expect(hook.last()).toEqual({ status: 'error', code: 'unavailable' });
    expect(debug).toHaveBeenCalledWith(
      'roborock-dashboard-card: %s failed: %s',
      'roborock_dashboard/record',
      'unavailable',
    );
  });
});
