import { inject, signal } from '@angular/core';
import type { Observable } from 'rxjs';
import type { ConnectionTest } from '@core/api/sales.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import type { LoadState } from '@shared/forms/settings-form';
import { causeKey } from '@shared/sales-sync';
import { ToastService } from '@stupa-makers/ui-kit';
import type { SettingsRow, SettingsState } from '@stupa-makers/ui-kit/screens';

/** The texts of one admin page of a sales integration. */
export interface SalesAdminTexts {
  readonly forbidden: TranslationKey;
  readonly loadError: TranslationKey;
  readonly test: TranslationKey;
  readonly testOk: TranslationKey;
}

/**
 * What the admin pages `Pretix` and `Mollie` share (spec 003080, 003092): the screen state,
 * and the action "Verbindung testen". The bookings that failed have a page of their own
 * (`SalesFailedComponent`, spec 003913).
 * Call it in an injection context.
 */
export function salesAdmin(texts: SalesAdminTexts) {
  const i18n = inject(I18nService);
  const toast = inject(ToastService);
  const testing = signal(false);

  const t = (key: TranslationKey, params?: Record<string, string | number>): string => i18n.translate(key, params);

  return {
    testing,

    screenState(state: LoadState, retry: () => void): SettingsState {
      switch (state) {
        case 'loading':
          return { state: 'loading' };
        case 'forbidden':
          return { state: 'forbidden', message: t(texts.forbidden) };
        case 'error':
          return { state: 'error', message: t(texts.loadError), retry };
        default:
          return { state: 'ready' };
      }
    },

    testRow(disabled: boolean): SettingsRow {
      return {
        key: 'test',
        label: t(texts.test),
        control: 'action',
        disabled: disabled || testing(),
        action: { key: 'test', label: t(texts.test) },
      };
    },

    /** The result as a toast; `ok` names the organization when the test read it. */
    test(run: Observable<ConnectionTest>): void {
      if (testing()) return;
      testing.set(true);
      run.subscribe({
        next: (result) => {
          testing.set(false);
          if (result.ok) toast.show(t(texts.testOk, { name: result.name ?? '–' }), 'success');
          else toast.show(t(causeKey(result.error)), 'error');
        },
        error: () => {
          testing.set(false);
          toast.show(t('sales.cause.unknown'), 'error');
        },
      });
    },
  };
}
