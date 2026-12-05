// Test helpers: a stand-in for the parts of Home Assistant the card uses.
import { render, type ComponentChild } from 'preact';
import { act } from 'preact/test-utils';
import { vi } from 'vitest';
import type { Hass, HassConnection } from '../data/hass';

export interface FakeSubscription {
  message: Record<string, unknown>;
  options: { resubscribe?: boolean } | undefined;
  unsubscribe: ReturnType<typeof vi.fn<() => Promise<void>>>;
  /** Home Assistant confirms the subscription. */
  accept(): void;
  reject(error: unknown): void;
  /** Confirms the subscription and delivers a message. */
  send(data: unknown): void;
}

export function fakeConnection() {
  const subscriptions: FakeSubscription[] = [];
  const readyListeners = new Set<() => void>();
  const connection: HassConnection = {
    addEventListener: (_type, listener) => {
      readyListeners.add(listener);
    },
    removeEventListener: (_type, listener) => {
      readyListeners.delete(listener);
    },
    subscribeMessage<T>(
      callback: (message: T) => void,
      message: object,
      options?: { resubscribe?: boolean },
    ) {
      const unsubscribe = vi.fn<() => Promise<void>>(() => Promise.resolve());
      return new Promise<() => Promise<void>>((resolve, reject) => {
        subscriptions.push({
          message: message as Record<string, unknown>,
          options,
          unsubscribe,
          accept: () => resolve(unsubscribe),
          reject,
          send: (data) => {
            resolve(unsubscribe);
            callback(data as T);
          },
        });
      });
    },
  };
  /** The newest subscription of a command. */
  const latest = (command: 'live' | 'history'): FakeSubscription => {
    const type = `roborock_dashboard/subscribe_${command}`;
    return subscriptions.filter((s) => s.message.type === type).at(-1)!;
  };
  /** The connection came back after it was lost. */
  const reconnect = () => readyListeners.forEach((listener) => listener());
  return { connection, subscriptions, latest, reconnect, readyListeners };
}

export const VACUUM = 'vacuum.robot';

export function fakeHass(overrides: Partial<Hass> = {}): Hass {
  return {
    states: {
      [VACUUM]: { entity_id: VACUUM, state: 'cleaning', attributes: { friendly_name: 'Robot' } },
    },
    entities: { [VACUUM]: { entity_id: VACUUM, platform: 'roborock' } },
    config: { components: ['roborock_dashboard'] },
    language: 'en',
    formatEntityState: ({ state }) => state.charAt(0).toUpperCase() + state.slice(1),
    callWS: vi.fn() as Hass['callWS'],
    connection: fakeConnection().connection,
    ...overrides,
  };
}

/** Renders into an element of the document and flushes the effects. */
export async function mount(node: ComponentChild, container?: HTMLElement): Promise<HTMLElement> {
  const target = container ?? document.body.appendChild(document.createElement('div'));
  await act(() => render(node, target));
  return target;
}

/** Runs a change, then lets promises and effects finish. */
export async function settle(change: () => void = () => {}): Promise<void> {
  await act(async () => {
    change();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

export function texts(root: ParentNode, selector: string): string[] {
  return [...root.querySelectorAll(selector)].map((node) => node.textContent!);
}

export function button(root: ParentNode, text: string): HTMLButtonElement | undefined {
  return [...root.querySelectorAll('button')].find((node) => node.textContent === text);
}
