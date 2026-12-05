// The texts of the card. They live only in en.json and pl.json.
import en from './en.json';
import pl from './pl.json';

export type MessageKey = keyof typeof en;
export type Locale = 'en' | 'pl';
export type Translate = (key: MessageKey, vars?: Record<string, string | number>) => string;

// The type makes the type check fail when pl.json lacks a key of en.json.
const TABLES: Record<Locale, Record<MessageKey, string>> = { en, pl };

/** The language of the card for Home Assistant's language: Polish, else English. */
export function localeFor(language: string): Locale {
  return language.split('-')[0] === 'pl' ? 'pl' : 'en';
}

export function createTranslator(language: string): Translate {
  const table = TABLES[localeFor(language)];
  return (key, vars = {}) =>
    // One pass, so that braces in a value, such as a room name, stay as they are.
    table[key].replace(/\{(\w+)\}/g, (placeholder, name: string) =>
      Object.hasOwn(vars, name) ? String(vars[name]) : placeholder,
    );
}

/** Whether a key built from data names a text. */
export function hasMessage(key: string): key is MessageKey {
  return Object.hasOwn(en, key);
}
