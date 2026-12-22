import {
  ChangeDetectionStrategy,
  Component,
  type OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { type FailedBooking, SalesApiService } from '@core/api/sales.service';
import { I18nService } from '@core/i18n/i18n.service';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import { causeText } from '@shared/sales-sync';
import {
  SettingsScreenComponent,
  type SettingsEmpty,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';

/** The integration of the page. */
export type SalesSource = 'pretix' | 'mollie';

/** The texts of each integration. */
const TEXTS: Readonly<
  Record<SalesSource, { readonly title: TranslationKey; readonly loadError: TranslationKey }>
> = {
  pretix: { title: 'admin.pretix.failed', loadError: 'admin.pretix.failedLoadError' },
  mollie: { title: 'admin.mollie.failed', loadError: 'admin.mollie.failedLoadError' },
};

/**
 * The page "Fehlgeschlagene Buchungen" of the sections "pretix" and "Mollie"
 * (`/admin/pretix/failed`, `/admin/mollie/failed`, spec 003913): each booking that failed,
 * with its key, its time and its cause. Without a failed booking, the page shows the empty
 * state.
 */
@Component({
  selector: 'app-sales-failed',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [SettingsScreenComponent],
  templateUrl: './sales-failed.component.html',
})
export class SalesFailedComponent implements OnInit {
  private readonly api = inject(SalesApiService);
  private readonly i18n = inject(I18nService);

  /** The integration; the route sets it. */
  readonly source = input<SalesSource>('pretix');

  private readonly items = signal<readonly FailedBooking[] | null>(null);
  private readonly failed = signal(false);

  protected readonly title = computed(() => this.i18n.translate(TEXTS[this.source()].title));

  protected readonly state = computed<SettingsState>(() => {
    if (this.failed()) {
      return {
        state: 'error',
        message: this.i18n.translate(TEXTS[this.source()].loadError),
        retry: () => this.load(),
      };
    }
    return this.items()
      ? { state: 'ready' }
      : { state: 'loading', skeleton: { variant: 'rows', count: 3 } };
  });

  protected readonly groups = computed<readonly SettingsGroup[]>(() => {
    const t: Translate = (key, params) => this.i18n.translate(key, params);
    const rows = (this.items() ?? []).map((f) => ({
      key: `${f.source}:${f.key}`,
      label: f.key,
      meta: [formatMoment(f.at, this.i18n.formatLocale()), causeText(f.error, t)].join(' · '),
      control: 'value' as const,
      value: '',
    }));
    return rows.length ? [{ key: 'failed', rows }] : [];
  });

  protected readonly empty = computed<SettingsEmpty>(() => ({
    icon: 'circleok',
    heading: this.i18n.translate('admin.sales.noFailed'),
  }));

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.failed.set(false);
    const read = this.source() === 'mollie' ? this.api.mollieFailed() : this.api.pretixFailed();
    read.subscribe({
      next: ({ items }) => this.items.set(items),
      error: () => this.failed.set(true),
    });
  }
}
