import { CARD_TITLE, CARD_TYPE, RoborockCleanHistoryCard } from './card';

// Home Assistant may load the resource twice (for example after a resource edit).
if (!customElements.get(CARD_TYPE)) {
  customElements.define(CARD_TYPE, RoborockCleanHistoryCard);
}

window.customCards = window.customCards ?? [];
window.customCards.push({
  type: CARD_TYPE,
  name: CARD_TITLE,
  description: 'Per-clean history for Roborock vacuums.',
});
