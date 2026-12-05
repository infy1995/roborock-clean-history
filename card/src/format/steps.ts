// Which steps of a timeline the card shows, and how they group. The robot
// reports far more steps than are worth reading: the rules follow the Roborock
// app, and add the problems it leaves out. Field numbers are those of
// docs/entities.md; a field of event type n has a number starting with n.
import type { TimelineEvent } from '../data/types';
import { hasMessage } from '../i18n';

export interface StepGroup {
  /** The big step; null for the small steps before the first one. */
  head: TimelineEvent | null;
  /** The small steps under it, oldest first. */
  steps: TimelineEvent[];
}

/** A mop wash that ended for a reason other than success. */
export function isFailedWash({ type, values }: TimelineEvent): boolean {
  return type === 'mop_wash_end' && values['531'] !== undefined && values['531'] !== 0;
}

/** A step that reports a problem. */
export function isWarning(event: TimelineEvent): boolean {
  return event.type === 'error' || event.type === 'segment_skipped' || isFailedWash(event);
}

function isBig({ type, values }: TimelineEvent): boolean {
  switch (type) {
    case 'clean_start':
      // Whole home, zone or rooms; the robot also sends starts without a kind.
      return [1, 2, 3].includes(values['252']);
    case 'segment_clean_start':
    case 'task_end':
      return true;
    case 'carpet_first':
      return values['7'] === 1;
    case 'supplement_clean_start':
      return values['611'] === 5;
    default:
      return false;
  }
}

function isSmall(event: TimelineEvent): boolean {
  const { type, values } = event;
  switch (type) {
    case 'mop_wash_start':
    case 'dust_collection_start':
    case 'mop_attach':
    case 'mop_detach':
    case 'mop_change_end':
    case 'parameter_set':
    case 'carpet_mop_lift':
    case 'carpet_chassis_lift':
    case 'segment_skipped':
    case 'error':
      return true;
    case 'mop_wash_end':
      return isFailedWash(event);
    case 'tidy_up':
      return values['641'] === 2;
    case 'object_move':
      return values['651'] === 2;
    case 'clean_resume':
      return [1, 2, 7, 16].includes(values['131']);
    case 'state_change':
      return values['112'] === 10; // paused
    case 'parameter_change':
      return values['221'] === 3 || values['221'] === 4;
    default:
      // A type without a text is one this card does not know: worth showing.
      return type === 'unknown' || !hasMessage(`event.${type}`);
  }
}

/** The steps worth showing, under their big steps, oldest first. */
export function groupSteps(events: TimelineEvent[]): StepGroup[] {
  const groups: StepGroup[] = [];
  let loweredSuction = false;
  for (const event of events) {
    if (isBig(event)) {
      groups.push({ head: event, steps: [] });
    } else if (isSmall(event)) {
      // The robot repeats that it lowered the suction; once is enough.
      if (event.type === 'parameter_change' && event.values['221'] === 4) {
        if (loweredSuction) {
          continue;
        }
        loweredSuction = true;
      }
      if (groups.length === 0) {
        groups.push({ head: null, steps: [] });
      }
      groups[groups.length - 1].steps.push(event);
    }
  }
  return groups;
}
