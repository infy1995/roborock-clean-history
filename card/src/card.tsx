import { render } from 'preact';

export const CARD_TYPE = 'roborock-dashboard-card';
export const CARD_TITLE = 'Roborock Dashboard';

export function CardView({ version }: { version: string }) {
  return (
    <ha-card>
      <div class="card-content">
        <div>{CARD_TITLE}</div>
        <div>v{version}</div>
      </div>
    </ha-card>
  );
}

/** Custom element wrapper that Home Assistant's dashboard instantiates. */
export class RoborockDashboardCard extends HTMLElement {
  private config: unknown;
  private _hass: unknown;

  setConfig(config: unknown): void {
    this.config = config;
  }

  set hass(hass: unknown) {
    this._hass = hass;
  }

  get hass(): unknown {
    return this._hass;
  }

  getCardSize(): number {
    return 3;
  }

  connectedCallback(): void {
    render(<CardView version={__CARD_VERSION__} />, this);
  }

  disconnectedCallback(): void {
    render(null, this);
  }
}
