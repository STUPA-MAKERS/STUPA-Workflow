import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { StaffApiService } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { openHref, toLoadState, type Action, type ListRow } from '@stupa-makers/ui-kit';
import { FormComponent, RecordSectionComponent, type FormValue } from '@stupa-makers/ui-kit/screens';
import { staffNow } from './staff-month.component';
import { kept } from './staff-resource';
import { StaffUiService } from './staff-ui.service';
import { monthRows, parseMonthRowId, yearForm, type YearMonth } from './staff.util';

/**
 * The months of an employment in a year with their state and sums (spec 003619).
 * `opened` names the month that the person wants to see; the page shows it.
 */
@Component({
  selector: 'app-staff-months',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormComponent, RecordSectionComponent],
  template: `<app-form [form]="period()" [value]="periodValue()" (valueChange)="pick($event)" />
    <app-record-section
    [heading]="heading()"
    [level]="3"
    [rows]="rows()"
    [actions]="actions()"
    (action)="act()"
    (rowAction)="rowAct($event.id, $event.key)"
  />`,
})
export class StaffMonthsComponent {
  readonly employmentId = input.required<string>();
  readonly own = input(false);
  /** The reader holds the staff data: the export of the year (spec 003630). */
  readonly manages = input(false);
  readonly name = input('');

  readonly opened = output<YearMonth>();

  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly year = signal(staffNow.now().getFullYear());

  private readonly monthsSource = rxResource({
    params: () => ({ id: this.employmentId(), year: this.year(), version: this.ui.version() }),
    stream: ({ params }) => this.api.months(params.id, params.year),
  });
  private readonly months = kept(this.monthsSource);

  protected readonly heading = computed(() => this.t('staff.months.heading', { year: this.year() }));

  protected readonly rows = toLoadState<readonly ListRow[]>(
    {
      value: computed(() => {
        const list = this.months();
        return list
          ? monthRows(
              list,
              { own: this.own(), approves: false, named: false },
              this.i18n.formatLocale(),
              this.t,
            )
          : undefined;
      }),
      isLoading: this.monthsSource.isLoading,
      error: this.monthsSource.error,
      reload: () => this.monthsSource.reload(),
    },
    {
      empty: { heading: this.t('staff.months.empty'), icon: 'cal' },
      error: this.t('staff.error.load'),
    },
  );

  protected readonly actions = computed<readonly Action[]>(() => [
    ...(this.own() || this.manages()
      ? [{ key: 'export', label: this.t('staff.export.year'), icon: 'download' as const }]
      : []),
  ]);

  /** The field that picks the year. */
  protected readonly period = computed(() =>
    yearForm(staffNow.now().getFullYear(), this.year(), this.t('staff.field.year')),
  );
  protected readonly periodValue = computed<FormValue>(() => ({ year: String(this.year()) }));

  protected pick(value: FormValue): void {
    this.year.set(Number(value['year']));
  }

  protected act(): void {
    openHref(this.api.exportUrl(this.employmentId(), this.year(), this.i18n.locale()));
  }

  protected rowAct(id: string, key: string): void {
    const at = parseMonthRowId(id);
    if (!at) return;
    if (key === 'open') this.opened.emit({ year: at.year, month: at.month });
    else this.ui.monthAction(key, at.employmentId, this.name(), at);
  }
}
