// The styles of the shadow root. Colours and fonts come from the theme of Home
// Assistant only. Three text sizes: 22, 15 and 13 px. Nothing moves.

export const STYLES = `
:host {
  display: block;
}
ha-card {
  display: block;
  padding: 16px;
  color: var(--primary-text-color);
  font-size: 15px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}
h2, h3, p, ol {
  margin: 0;
  padding: 0;
}
h2 {
  font-size: 22px;
  font-weight: 500;
  line-height: 1.25;
}
h3 {
  font-size: 15px;
  font-weight: 500;
}
button {
  margin: 0;
  padding: 8px 0;
  min-height: 40px;
  border: 0;
  background: none;
  color: var(--primary-color);
  font: inherit;
  cursor: pointer;
}
button:focus-visible, li:focus-visible {
  outline: 2px solid var(--primary-color);
  outline-offset: 2px;
}
header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: 0 12px;
}
.name {
  font-weight: 500;
}
.battery, .secondary {
  color: var(--secondary-text-color);
  font-size: 13px;
}
nav {
  display: flex;
  flex-wrap: wrap;
  gap: 0 20px;
  margin-top: 4px;
  border-bottom: 1px solid var(--divider-color);
}
nav button {
  border-bottom: 2px solid transparent;
  color: var(--secondary-text-color);
}
nav button[aria-current] {
  border-bottom-color: var(--primary-color);
  color: var(--primary-text-color);
}
.panel {
  padding-top: 16px;
}
.summary, .panel > .secondary {
  margin-top: 4px;
}
.notice {
  color: var(--secondary-text-color);
}
section {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--divider-color);
}
section p {
  margin-top: 4px;
}
h2 + .notice {
  margin-top: 8px;
}
ol {
  list-style: none;
}
.timeline {
  margin-top: 16px;
}
.step {
  display: grid;
  grid-template-columns: 3em 12px minmax(0, 1fr);
  column-gap: 8px;
}
.step time {
  padding-top: 8px;
  color: var(--secondary-text-color);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
  line-height: 21px;
}
.text {
  display: block;
  padding: 8px 0;
  line-height: 21px;
}
.step-label, .step-detail {
  display: block;
}
.big .step-label {
  font-weight: 500;
}
.small .step-label {
  font-size: 13px;
}
.step-detail {
  color: var(--secondary-text-color);
  font-size: 13px;
}
/* The line through the markers, from the first one to the last. */
.marker {
  position: relative;
}
.marker::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 50%;
  border-left: 1px solid var(--divider-color);
}
.timeline > li:first-child > .step:first-child .marker::before,
.timeline > li:first-child > ol:first-child > li:first-child .marker::before {
  top: 18px;
}
.timeline > li:last-child > .step:last-child .marker::before,
.timeline > li:last-child > ol:last-child > li:last-child .marker::before {
  bottom: calc(100% - 18px);
}
.marker::after {
  content: '';
  position: absolute;
  top: 18px;
  left: 50%;
  box-sizing: border-box;
  width: 7px;
  height: 7px;
  border: 1px solid var(--secondary-text-color);
  border-radius: 50%;
  background: var(--card-background-color);
  transform: translate(-50%, -50%);
}
.big .marker::after {
  width: 10px;
  height: 10px;
  background: var(--secondary-text-color);
}
/* A problem: a diamond in the warning colour; the text says what it is. */
.warning .marker::after {
  width: 9px;
  height: 9px;
  border: 0;
  border-radius: 0;
  background: var(--warning-color);
  transform: translate(-50%, -50%) rotate(45deg);
}
.warning .step-label {
  text-decoration: underline 2px var(--warning-color);
  text-underline-offset: 4px;
}
/* The room being cleaned, the one thing that stands out. */
.current .step-label {
  color: var(--primary-color);
  font-weight: 700;
}
.current .marker::after {
  width: 12px;
  height: 12px;
  border: 0;
  background: var(--primary-color);
  box-shadow: 0 0 0 3px var(--card-background-color), 0 0 0 4px var(--primary-color);
}
`;
