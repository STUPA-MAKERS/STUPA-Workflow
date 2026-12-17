import type { Locale, TranslationKey } from './translations';

/**
 * The texts for the mock API, which has no backend. A production build has no mock, so this
 * file answers nothing. The development configuration of `angular.json` replaces it with
 * `mock-catalog.dev.ts`, so the production output stays without text (spec 003700).
 */
export function mockCatalog(_locale: Locale): Promise<Partial<Record<TranslationKey, string>>> | null {
  return null;
}
