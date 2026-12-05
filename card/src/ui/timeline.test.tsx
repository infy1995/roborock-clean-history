import type { TimelineEvent } from '../data/types';
import { formatTime } from '../format/dates';
import type { StepGroup } from '../format/steps';
import { createTranslator } from '../i18n';
import { button, mount, settle, texts } from '../testing/fake-hass';
import { Timeline } from './timeline';

const t = createTranslator('en');
const rooms = { '16': 'Kitchen', '17': 'Living room' };

let clock = 1700000000;
function event(type: string, values: Record<string, number> = {}, rawType = 0): TimelineEvent {
  clock += 60;
  return { time: clock, type, raw_type: rawType, values };
}

const first: StepGroup = { head: null, steps: [event('mop_attach', { '7': 1 })] };
const living: StepGroup = {
  head: event('segment_clean_start', { '2': 17 }),
  steps: [event('dust_collection_start', { '541': 4 })],
};
const kitchen: StepGroup = {
  head: event('segment_clean_start', { '2': 16, '3': 3, '6': 2 }),
  steps: [
    event('parameter_set'),
    event('mop_wash_start', { '521': 10 }),
    event('error', { '311': 38 }),
    event('segment_skipped', { '2': 17 }),
    event('unknown', {}, 99),
  ],
};
const groups = [first, living, kitchen];

const labels = (root: ParentNode) => texts(root, '.step-label');

describe('timeline', () => {
  it('lists the newest group first and the newest step first, in two levels', async () => {
    const root = await mount(<Timeline groups={groups} rooms={rooms} t={t} />);
    expect(root.querySelector('ol.timeline')).not.toBeNull();
    expect(labels(root)).toEqual([
      'Start: Kitchen',
      'Unknown step (99)',
      'Room skipped: Living room',
      'Check the clean water tank',
      'Mop wash',
      'Settings changed',
      'Start: Living room',
      'Emptying the dust bin',
      'Mop attached',
    ]);
    const items = root.querySelectorAll('ol.timeline > li');
    expect(items).toHaveLength(3);
    expect(texts(items[1], ':scope > .step .step-label')).toEqual(['Start: Living room']);
    expect(texts(items[1], ':scope > ol .step-label')).toEqual(['Emptying the dust bin']);
    // The steps before the first big one stand alone.
    expect(items[2].querySelector(':scope > .step')).toBeNull();
    expect(button(root, 'Show earlier')).toBeUndefined();
  });

  it('gives every step its time and the line under it', async () => {
    const root = await mount(<Timeline groups={[living]} rooms={rooms} t={t} />);
    expect(texts(root, 'time')).toEqual([
      formatTime(living.head!.time),
      formatTime(living.steps[0].time),
    ]);
    expect(root.querySelector('time')?.getAttribute('datetime')).toBe(
      new Date(living.head!.time * 1000).toISOString(),
    );
    expect(texts(root, '.step-detail')).toEqual(['Max']);
  });

  it('marks problems, which keep their text', async () => {
    const root = await mount(<Timeline groups={[kitchen]} rooms={rooms} t={t} />);
    expect(texts(root, '.step.warning .step-label')).toEqual([
      'Room skipped: Living room',
      'Check the clean water tank',
    ]);
  });

  it('marks the latest start of the room being cleaned', async () => {
    const again: StepGroup = { head: event('segment_clean_start', { '2': 16 }), steps: [] };
    const root = await mount(
      <Timeline groups={[kitchen, living, again]} rooms={rooms} t={t} currentRoom={16} />,
    );
    expect(texts(root, '[aria-current="step"] .step-label')).toEqual(['Kitchen, in progress']);
    expect(labels(root)[0]).toBe('Kitchen, in progress');
    expect(labels(root)).toContain('Start: Kitchen');
  });

  it('marks nothing without a room, or for a head that is not a room start', async () => {
    const start: StepGroup = { head: event('clean_start', { '252': 1, '2': 16 }), steps: [] };
    const none = await mount(<Timeline groups={[start, living]} rooms={rooms} t={t} />);
    expect(none.querySelector('[aria-current]')).toBeNull();
    const other = await mount(
      <Timeline groups={[start, living]} rooms={rooms} t={t} currentRoom={16} />,
    );
    expect(other.querySelector('[aria-current]')).toBeNull();
  });

  it('does not take a start without a room number for the current room', async () => {
    const nameless: StepGroup = { head: event('segment_clean_start'), steps: [] };
    const root = await mount(<Timeline groups={[nameless]} rooms={rooms} t={t} />);
    expect(root.querySelector('[aria-current]')).toBeNull();
    expect(labels(root)).toEqual(['Room clean start']);
  });

  it('shows the newest steps of the current group until asked for the earlier ones', async () => {
    const root = await mount(<Timeline groups={groups} rooms={rooms} t={t} recent={4} />);
    expect(labels(root)).toEqual([
      'Start: Kitchen',
      'Unknown step (99)',
      'Room skipped: Living room',
      'Check the clean water tank',
      'Mop wash',
    ]);
    await settle(() => button(root, 'Show earlier')!.click());
    expect(labels(root)).toHaveLength(9);
    expect(button(root, 'Show earlier')).toBeUndefined();
  });

  it('moves the focus to the first newly shown group', async () => {
    const root = await mount(<Timeline groups={groups} rooms={rooms} t={t} recent={4} />);
    button(root, 'Show earlier')!.focus();
    await settle(() => button(root, 'Show earlier')!.click());
    const items = root.querySelectorAll<HTMLElement>('ol.timeline > li');
    expect(document.activeElement).toBe(items[1]);
    expect(items[1].tabIndex).toBe(-1);
    expect(texts(items[1], ':scope > .step .step-label')).toEqual(['Start: Living room']);
  });

  it('moves the focus to the first newly shown step when there is no other group', async () => {
    const root = await mount(<Timeline groups={[kitchen]} rooms={rooms} t={t} recent={4} />);
    await settle(() => button(root, 'Show earlier')!.click());
    const focused = document.activeElement!;
    expect(texts(focused, '.step-label')).toEqual(['Settings changed']);
    expect(focused.getAttribute('tabindex')).toBe('-1');
  });

  it('leaves the focus alone when steps arrive later', async () => {
    const root = await mount(<Timeline groups={[first, living]} rooms={rooms} t={t} recent={4} />);
    await settle(() => button(root, 'Show earlier')!.click());
    (document.activeElement as HTMLElement).blur();
    await mount(<Timeline groups={groups} rooms={rooms} t={t} recent={4} />, root);
    await settle();
    expect(document.activeElement).toBe(document.body);
  });

  it('offers earlier steps only when some are hidden', async () => {
    const one = await mount(<Timeline groups={[living]} rooms={rooms} t={t} recent={4} />);
    expect(button(one, 'Show earlier')).toBeUndefined();
    const two = await mount(<Timeline groups={[first, living]} rooms={rooms} t={t} recent={4} />);
    expect(button(two, 'Show earlier')).toBeDefined();
    const long = await mount(<Timeline groups={[kitchen]} rooms={rooms} t={t} recent={4} />);
    expect(button(long, 'Show earlier')).toBeDefined();
  });

  it('shows an empty list without groups', async () => {
    const root = await mount(<Timeline groups={[]} rooms={rooms} t={t} recent={4} />);
    expect(root.querySelectorAll('li')).toHaveLength(0);
    expect(button(root, 'Show earlier')).toBeUndefined();
  });
});
