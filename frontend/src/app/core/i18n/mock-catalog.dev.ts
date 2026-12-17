import { detectMockFlag } from '@core/api/api.config';
import type { Locale, TranslationKey } from './translations';

/**
 * The texts for the mock API of a dev build, which has no backend: the catalog files of the
 * backend, read directly. Only the development configuration of `angular.json` puts this file
 * in place of `mock-catalog.ts` (spec 003700). Without the mock, the texts come from the server.
 */
export function mockCatalog(locale: Locale): Promise<Partial<Record<TranslationKey, string>>> | null {
  if (!detectMockFlag(window.location)) return null;
  return locale === 'de'
    ? import('@catalog/de.json').then((m) => m.default)
    : import('@catalog/en.json').then((m) => m.default);
}
