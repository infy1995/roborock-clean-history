// Keeping the keyboard's place when what had the focus leaves the page.

/**
 * Focuses the element if nothing on the page has the focus, as after the focused
 * element was removed. A focus that the user has elsewhere stays there.
 */
export function focusIfLost(target: HTMLElement): void {
  const { activeElement, body } = target.ownerDocument;
  if (activeElement === body) {
    target.focus();
  }
}
