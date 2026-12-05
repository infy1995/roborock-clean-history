import { createTranslator } from '../i18n';
import {
  button,
  fakeConnection,
  fakeHass,
  mount,
  settle,
  texts,
  VACUUM,
} from '../testing/fake-hass';
import { PANELS, type PanelDef, type PanelProps } from './panels';
import { Shell } from './shell';

function History({ data, nav }: PanelProps) {
  const record = data.useRecord(7);
  return (
    <div>
      <p>
        history {String(nav.recordId)} {record.status}
      </p>
      <button onClick={data.loadMore}>more</button>
      <button onClick={() => nav.open('now')}>back</button>
      <button onClick={() => nav.open('history', null)}>close</button>
    </div>
  );
}

function Now({ nav }: PanelProps) {
  return (
    <div>
      <p>
        now {String(nav.available('history'))} {String(nav.recordId)}
      </p>
      <button onClick={() => nav.open('history', 7)}>details</button>
    </div>
  );
}

const both: PanelDef[] = [
  { id: 'now', titleKey: 'panel.now', component: Now },
  { id: 'history', titleKey: 'panel.history', component: History },
];

async function show(panels: readonly PanelDef[]) {
  const fake = fakeConnection();
  const calls: object[] = [];
  const hass = fakeHass({
    connection: fake.connection,
    callWS: <T,>(message: object) => {
      calls.push(message);
      return Promise.resolve({} as T);
    },
  });
  const root = await mount(
    <Shell
      hass={hass}
      entityId={VACUUM}
      name="Robot"
      stateText="Cleaning"
      panels={panels}
      t={createTranslator('en')}
    />,
  );
  return { root, fake, calls };
}

describe('shell', () => {
  it('has the Now and History panels', () => {
    expect(PANELS.map((p) => p.id)).toEqual(['now', 'history']);
  });

  it('shows a tab per panel and switches between them', async () => {
    const { root, calls } = await show(both);
    expect(texts(root, 'nav button')).toEqual(['Now', 'History']);
    expect(root.querySelector('[aria-current="page"]')?.textContent).toBe('Now');
    await settle(() => button(root, 'History')!.click());
    expect(root.querySelector('[aria-current="page"]')?.textContent).toBe('History');
    expect(root.textContent).toContain('history null ready');
    expect(calls).toEqual([{ type: 'roborock_dashboard/record', entity_id: VACUUM, record_id: 7 }]);
    await settle(() => button(root, 'back')!.click());
    expect(root.textContent).toContain('now true null');
  });

  it('opens a record in another panel', async () => {
    const { root } = await show(both);
    await settle(() => button(root, 'details')!.click());
    expect(root.textContent).toContain('history 7');
  });

  it('keeps the opened record across tabs until it is closed', async () => {
    const { root } = await show(both);
    await settle(() => button(root, 'details')!.click());
    await settle(() => button(root, 'Now')!.click());
    expect(root.textContent).toContain('now true 7');
    await settle(() => button(root, 'History')!.click());
    expect(root.textContent).toContain('history 7');
    await settle(() => button(root, 'close')!.click());
    expect(root.textContent).toContain('history null');
  });

  it('stays when asked for a panel it does not have', async () => {
    const { root } = await show(both.slice(0, 1));
    await settle(() => button(root, 'details')!.click());
    expect(root.textContent).toContain('now false null');
  });

  it('asks for 20 more cleans at a time, up to 1000', async () => {
    // Nothing confirms the subscriptions, which the card says as it ends them.
    const debug = vi.spyOn(console, 'debug').mockImplementation(() => {});
    const { root, fake } = await show(both);
    expect(fake.latest('history').message.limit).toBe(20);
    await settle(() => button(root, 'History')!.click());
    await settle(() => button(root, 'more')!.click());
    expect(fake.latest('history').message.limit).toBe(40);
    for (let i = 0; i < 50; i += 1) {
      await settle(() => button(root, 'more')!.click());
    }
    expect(fake.latest('history').message.limit).toBe(1000);
    debug.mockRestore();
  });

  it('shows the battery the live data reports, and a dash without one', async () => {
    const { root, fake } = await show(both);
    expect(root.querySelector('.name')?.textContent).toBe('Robot');
    expect(root.querySelector('.battery')).toBeNull();
    await settle(() => fake.latest('live').send({ battery: 82 }));
    expect(root.querySelector('.battery')?.textContent).toBe('Battery 82%');
    await settle(() => fake.latest('live').send({ battery: null }));
    expect(root.querySelector('.battery')?.textContent).toBe('Battery –');
  });
});
