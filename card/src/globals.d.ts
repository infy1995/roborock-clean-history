import 'preact';

declare global {
  const __CARD_VERSION__: string;

  interface CustomCardEntry {
    type: string;
    name: string;
    description: string;
  }

  interface Window {
    customCards?: CustomCardEntry[];
  }
}

declare module 'preact' {
  namespace JSX {
    interface IntrinsicElements {
      'ha-card': HTMLAttributes<HTMLElement>;
    }
  }
}
