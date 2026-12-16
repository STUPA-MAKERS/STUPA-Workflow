/** UI string catalog. DE is the reference. A missing EN key falls back to DE. */

import type deCatalog from '@catalog/de.json';
import { mockCatalog } from './mock-catalog';

export type Locale = 'de' | 'en';

export const SUPPORTED_LOCALES: readonly Locale[] = ['de', 'en'] as const;
export const DEFAULT_LOCALE: Locale = 'de';

export type TranslationKey = keyof typeof deCatalog;

/** The shape of `I18nService.translate`, for pure helpers that take the translator as an argument. */
export type Translate = (key: TranslationKey, params?: Record<string, string | number>) => string;

/**
 * The DE catalog, the reference for every key. It starts empty: `loadCatalog('de')` fills
 * this same object from the server, so a module that holds it reads the texts once the app
 * initializer is done.
 *
 * The texts live in the backend (`backend/app/modules/translations/catalog/de.json` and
 * `en.json`), the only copy of them (spec 003700). The bundle holds no text: the key type
 * comes from a type-only import, and the texts come from `GET /api/i18n/catalog/{locale}`.
 *
 * Notes on some keys:
 * - The `ui.*` keys name controls only; a page passes its own visible text.
 * - The `formly.*` texts apply when the form definition sets no explicit label,
 *   placeholder or error text.
 * - The `actor.system.*` keys hold one key for each system actor that the backend writes
 *   (`system:<key>`).
 * - `apply.confirm.heading` uses U+2011 (non-breaking hyphen): a narrow screen must not
 *   break "E-Mail".
 * - `apply.submitted.heading` is for a signed-in submitter: the backend confirms the
 *   address at creation time.
 * - The prefill of `meetings.vote.questionPrefillDecision` follows the decision proposal.
 * - `election.candidate.erased` names a candidate whose name the DSGVO erasure removed.
 * - The `budget.tree.fyBlocked.*` keys are 409 reasons: the server names exactly one of
 *   these causes.
 * - `admin.webhook.delivery.*` is the delivery diagnosis: the server keeps only the newest
 *   attempt per webhook.
 * - `admin.form.groupStep` names a question group. One group container is one wizard step.
 */
export const de = {} as Record<TranslationKey, string>;

/**
 * The catalog of every locale. DE is the reference and the fallback of every other locale;
 * the app loads it before the first paint. Both start empty and `loadCatalog` fills them.
 */
export const CATALOG: Record<Locale, Partial<Record<TranslationKey, string>>> = { de, en: {} };

const LOADS = new Map<Locale, Promise<void>>();

/** True when the strings of `locale` are in {@link CATALOG}. */
export function isCatalogLoaded(locale: Locale): boolean {
  return Object.keys(CATALOG[locale]).length > 0;
}

/**
 * Put the strings of `locale` into {@link CATALOG}. They go into the object of the locale
 * itself, because other modules hold it ({@link de}).
 */
export function registerCatalog(locale: Locale, table: Partial<Record<TranslationKey, string>>): void {
  Object.assign(CATALOG[locale], table);
}

/** The path of the built-in texts of a locale. The service worker keeps the last answer. */
export function catalogUrl(locale: Locale): string {
  return `/api/i18n/catalog/${locale}`;
}

/**
 * Load the strings of `locale` from the server (spec 003700). A loaded locale resolves at
 * once, and a load that runs already is shared (`main.ts` starts it before the app boots,
 * the app initializer waits for the same load). The browser sends the ETag of its copy and
 * gets 304 when the texts are the same. A failed load rejects and leaves the catalog as it
 * was; the app then shows DE until the next start.
 */
export function loadCatalog(locale: Locale): Promise<void> {
  if (isCatalogLoaded(locale)) return Promise.resolve();
  const running = LOADS.get(locale);
  if (running) return running;
  const load = fetchCatalog(locale);
  LOADS.set(locale, load);
  return load;
}

async function fetchCatalog(locale: Locale): Promise<void> {
  const mock = mockCatalog(locale);
  if (mock) {
    registerCatalog(locale, await mock);
    return;
  }
  const response = await fetch(catalogUrl(locale), { credentials: 'same-origin' });
  if (!response.ok) throw new Error(`catalog ${locale}: HTTP ${response.status}`);
  registerCatalog(locale, (await response.json()) as Partial<Record<TranslationKey, string>>);
}
