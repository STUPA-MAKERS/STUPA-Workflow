/**
 * The texts of the pretix and Mollie bookings on the admin pages (spec 003243): one field
 * per text, with the placeholders `{event}`, `{code}`, `{id}` and `{reference}`. An empty
 * field gives the reference of the booking alone. The page refuses a different placeholder
 * before the save, as the server does (422 `template_placeholder_unknown`).
 */

/** The placeholders that a text can hold. */
export const BOOKING_PLACEHOLDERS = ['event', 'code', 'id', 'reference'] as const;

/** The placeholders as the hint of a field shows them. */
export const PLACEHOLDER_LIST = BOOKING_PLACEHOLDERS.map((name) => `{${name}}`).join(', ');

/** The names in `{…}` of a text that are no placeholder, sorted and without repeats. */
export function unknownPlaceholders(text: string): readonly string[] {
  const known: readonly string[] = BOOKING_PLACEHOLDERS;
  const names = [...text.matchAll(/\{([^{}]*)\}/g)].map((m) => m[1]);
  return [...new Set(names.filter((name) => !known.includes(name)))].sort();
}

/** The text as the server takes it: without spaces at the ends, null when empty. */
export function textBody(text: string): string | null {
  return text.trim() || null;
}
