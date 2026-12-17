import { ChangeDetectionStrategy, Component, computed, inject, input, linkedSignal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { StaffApiService, type StaffEntry, type StaffEntryIn } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { clock, isoDay } from '@shared/date-format';
import {
  FactsComponent,
  IconComponent,
  ListItemComponent,
  RowMenuComponent,
  toLoadState,
  type Action,
  type FormDef,
  type ListRow,
  type RowMenuSection,
} from '@stupa-makers/ui-kit';
import { RecordSectionComponent, ScreenRecordDirective, type FormValue } from '@stupa-makers/ui-kit/screens';
import { kept } from './staff-resource';
import { StaffUiService } from './staff-ui.service';
import {
  dayRows,
  momentOf,
  monthFacts,
  monthOf,
  monthStatus,
  monthTitle,
  shiftMonth,
  type DayRow,
  type YearMonth,
} from './staff.util';

/** The clock of the page; a test gives a fixed moment. */
export const staffNow = { now: (): Date => new Date() };

/**
 * One month of an employment (spec 003605, 003607, 003619): the days with their entries,
 * absences, marks and sums, and the sums of the month. `writes` gives the actions of the
 * entries: the employee in the own month, a holder of the staff data in any month.
 */
@Component({
  selector: 'app-staff-month',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RecordSectionComponent,
    ScreenRecordDirective,
    ListItemComponent,
    RowMenuComponent,
    IconComponent,
    FactsComponent,
  ],
  templateUrl: './staff-month.component.html',
})
export class StaffMonthComponent {
  readonly employmentId = input.required<string>();
  /** The month to start with; without it the current month. */
  readonly start = input<YearMonth | null>(null);
  readonly writes = input(false);
  /** The reader is the employee: the month can be closed here. */
  readonly own = input(false);
  /** The name of the employee, for the line of a dialog. */
  readonly name = input('');

  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  protected readonly at = linkedSignal<YearMonth>(() => this.start() ?? monthOf(staffNow.now()));

  private readonly monthSource = rxResource({
    params: () => ({ id: this.employmentId(), at: this.at(), version: this.ui.version() }),
    stream: ({ params }) => this.api.month(params.id, params.at.year, params.at.month),
  });
  private readonly month = kept(this.monthSource);

  protected readonly heading = computed(() => {
    const title = monthTitle(this.at(), this.i18n.formatLocale());
    const month = this.month();
    return month ? `${title} · ${monthStatus(month.state, this.t).label}` : title;
  });

  private readonly days = computed<readonly DayRow[]>(() => {
    const month = this.month();
    return month
      ? dayRows(month, this.ui.hints(), this.i18n.formatLocale(), this.t, this.writes())
      : [];
  });
  private readonly byId = computed(() => new Map(this.days().map((d) => [d.row.id, d])));

  protected readonly rows = toLoadState<readonly ListRow[]>(
    {
      value: computed(() => (this.month() ? this.days().map((d) => d.row) : undefined)),
      isLoading: this.monthSource.isLoading,
      error: this.monthSource.error,
      reload: () => this.monthSource.reload(),
    },
    {
      empty: { heading: this.t('staff.month.empty'), icon: 'clock' },
      error: this.t('staff.error.load'),
    },
  );

  protected readonly facts = computed(() => {
    const month = this.month();
    return month ? monthFacts(month, this.i18n.formatLocale(), this.t) : [];
  });

  protected readonly actions = computed<readonly Action[]>(() => {
    const month = this.month();
    const add: readonly Action[] = this.writes()
      ? [{ key: 'add', label: this.t('staff.entry.add'), icon: 'plus' }]
      : [];
    const close: readonly Action[] =
      this.own() && month?.state === 'open'
        ? [{ key: 'close', label: this.t('staff.month.close'), icon: 'lock' }]
        : [];
    const document: readonly Action[] = month?.documentId
      ? [
          {
            key: 'document',
            label: this.t('staff.document.open'),
            icon: 'file',
            route: { commands: ['/documents', month.documentId] },
          },
        ]
      : [];
    return [
      { key: 'previous', label: this.t('staff.month.previous'), icon: 'left' },
      { key: 'next', label: this.t('staff.month.next'), icon: 'right' },
      ...add,
      ...close,
      ...document,
    ];
  });

  protected day(id: string): DayRow {
    return this.byId().get(id) as DayRow;
  }

  protected menu(day: DayRow): readonly RowMenuSection[] {
    return [
      {
        items: day.actions.map((a) => ({
          id: a.key,
          label: a.label,
          icon: a.icon,
          danger: a.kind === 'danger',
        })),
      },
    ];
  }

  protected act(key: string): void {
    switch (key) {
      case 'previous':
        this.at.set(shiftMonth(this.at(), -1));
        break;
      case 'next':
        this.at.set(shiftMonth(this.at(), 1));
        break;
      case 'add':
        this.edit(null, this.defaultDay());
        break;
      case 'close':
        this.close();
        break;
    }
  }

  protected rowAct(key: string): void {
    const [verb, target] = [key.slice(0, key.indexOf(':')), key.slice(key.indexOf(':') + 1)];
    if (verb === 'add') {
      this.edit(null, target);
      return;
    }
    const entry = this.entry(target);
    if (!entry) return;
    if (verb === 'edit') this.edit(entry, entry.day);
    else this.remove(entry);
  }

  private entry(id: string): StaffEntry | null {
    return (
      this.days()
        .flatMap((d) => d.entries)
        .find((e) => e.id === id) ?? null
    );
  }

  /** Today in the shown month, else its first day. */
  private defaultDay(): string {
    const now = staffNow.now();
    const at = this.at();
    const current = monthOf(now);
    return current.year === at.year && current.month === at.month
      ? isoDay(now)
      : `${at.year}-${String(at.month).padStart(2, '0')}-01`;
  }

  /** A change in a month that is not open is a correction and needs a reason (spec 003621). */
  private readonly locked = computed(() => (this.month()?.state ?? 'open') !== 'open');

  private edit(entry: StaffEntry | null, day: string): void {
    const locale = this.i18n.formatLocale();
    const form: FormDef = {
      sections: [
        {
          key: 'entry',
          fields: [
            { key: 'day', kind: 'date', label: this.t('staff.field.day'), required: true },
            { key: 'begin', kind: 'time', label: this.t('staff.field.begin'), required: true, width: 'half' },
            {
              key: 'end',
              kind: 'time',
              label: this.t('staff.field.end'),
              // An entry that the clock started can stay open (spec 003606).
              required: !entry || entry.endsAt !== null,
              width: 'half',
            },
            { key: 'break', kind: 'number', label: this.t('staff.field.break'), min: 0, max: 1440, step: 1 },
            { key: 'remark', kind: 'text', label: this.t('staff.field.remark'), maxLength: 500 },
            {
              key: 'reason',
              kind: 'textarea',
              label: this.t('staff.field.reason'),
              required: true,
              visible: this.locked(),
              maxLength: 500,
            },
          ],
        },
      ],
    };
    this.ui.open({
      heading: this.t(entry ? 'staff.entry.editTitle' : 'staff.entry.add'),
      form,
      value: {
        day,
        begin: entry ? clock(entry.beginsAt, locale) : '',
        end: entry?.endsAt ? clock(entry.endsAt, locale) : '',
        break: entry?.breakMinutes ?? 0,
        remark: entry?.remark ?? '',
        reason: '',
      },
      save: (value) => {
        const body = entryBody(value);
        this.ui.run(
          entry ? this.api.updateEntry(entry.id, body) : this.api.addEntry(this.employmentId(), body),
        );
      },
    });
  }

  private remove(entry: StaffEntry): void {
    const subtitle = `${this.day(entry.day).row.title}, ${clock(entry.beginsAt, this.i18n.formatLocale())}`;
    const heading = this.t('staff.entry.deleteTitle');
    if (this.locked()) {
      this.ui.reason(heading, subtitle, true, (reason) => this.ui.run(this.api.removeEntry(entry.id, reason)));
      return;
    }
    this.ui.confirm(
      heading,
      subtitle,
      this.t('action.delete'),
      () => this.ui.run(this.api.removeEntry(entry.id, null)),
      true,
    );
  }

  private close(): void {
    this.ui.monthAction('close', this.employmentId(), this.name(), this.at());
  }
}

/** The body of an entry from the value of its form. */
export function entryBody(value: FormValue): StaffEntryIn {
  const day = String(value['day']);
  const text = (key: string): string | null => String(value[key] ?? '').trim() || null;
  return {
    beginsAt: momentOf(day, String(value['begin'])),
    endsAt: text('end') ? momentOf(day, String(value['end'])) : null,
    breakMinutes: Number(value['break'] ?? 0) || 0,
    remark: text('remark'),
    reason: text('reason'),
  };
}
