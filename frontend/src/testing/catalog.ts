import de from '@catalog/de.json';
import en from '@catalog/en.json';
import type { TranslationKey } from '@core/i18n/translations';

/**
 * The built-in texts for the unit tests. The app loads them from the server (spec 003700);
 * a test reads the files of the backend directly. Only specs and `setup-jest.ts` import this.
 */
export const deTable: Record<TranslationKey, string> = de;
export const enTable: Partial<Record<TranslationKey, string>> = en;
