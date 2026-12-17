import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import {
  StaffApiService,
  type StaffEmploymentDetail,
  type StaffStartValue,
  type StaffValueSet,
  type StaffValueSetIn,
} from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ListItemComponent,
  RowMenuComponent,
  StatusTextComponent,
  toLoadState,
  type Action,
  type FieldDef,
  type FormDef,
  type ListRow,
  type LookupOption,
  type RowMenuSection,
} from '@stupa-makers/ui-kit';
import { RecordSectionComponent, ScreenRecordDirective, type FormValue } from '@stupa-makers/ui-kit/screens';
import { map, of } from 'rxjs';
import { StaffAbsencesComponent } from './staff-absences.component';
import { StaffMonthComponent } from './staff-month.component';
import { StaffMonthsComponent } from './staff-months.component';
import { kept } from './staff-resource';
import { StaffUiService } from './staff-ui.service';
import {
  SOLL_KEYS,
  correctionRows,
  employmentRows,
  hoursText,
  parseHours,
  startValueRows,
  valueSetRows,
  weekdayLabel,
  type YearMonth,
} from './staff.util';

const HOURS = '^\\s*\\d{1,2}(:[0-5]\\d|[.,]\\d{1,2})?\\s*$';
const SIGNED_HOURS = '^\\s*[-−]?\\d{1,4}(:[0-5]\\d|[.,]\\d{1,2})?\\s*$';

/** The value set of a form value. */
export function valueSetBody(value: FormValue): StaffValueSetIn {
  return {
    validFrom: String(value['validFrom']),
    sollMinutes: SOLL_KEYS.map((key) => parseHours(String(value[key] ?? '')) ?? 0),
    vacationDays: Number(value['vacationDays'] ?? 0).toFixed(1),
  };
}

/** A date, a time credit and vacation days of a form value (start values, a correction). */
export function balanceBody(value: FormValue): {
  readonly onDate: string;
  readonly creditMinutes: number;
  readonly vacationDays: string;
} {
  return {
    onDate: String(value['onDate']),
    creditMinutes: parseHours(String(value['credit'] ?? '')) ?? 0,
    vacationDays: Number(value['vacationDays'] ?? 0).toFixed(1),
  };
}

/**
 * The view Employees (spec 003632, 003604): the employments, and for the one that is open
 * its value sets, start values, corrections, absences and months.
 */
@Component({
  selector: 'app-staff-employees',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    RecordSectionComponent,
    ScreenRecordDirective,
    ListItemComponent,
    RowMenuComponent,
    StatusTextComponent,
    StaffAbsencesComponent,
    StaffMonthsComponent,
    StaffMonthComponent,
  ],
  templateUrl: './staff-employees.component.html',
})
export class StaffEmployeesComponent {
  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  private readonly employmentsSource = rxResource({
    params: () => ({ version: this.ui.version() }),
    stream: () => this.api.employments(),
  });
  private readonly employments = kept(this.employmentsSource);

  /** The employment that is open. */
  protected readonly openId = signal<string | null>(null);
  /** The month of the open employment that shows. */
  protected readonly month = signal<YearMonth | null>(null);

  private readonly detailSource = rxResource({
    params: () => ({ id: this.openId(), version: this.ui.version() }),
    stream: ({ params }) => (params.id ? this.api.employment(params.id) : of(null)),
  });
  private readonly detail = kept(this.detailSource);
  protected readonly open = computed<StaffEmploymentDetail | null>(() => {
    const detail = this.detail() ?? null;
    return detail && detail.id === this.openId() ? detail : null;
  });

  protected readonly rows = toLoadState<readonly ListRow[]>(
    {
      value: computed(() => {
        const list = this.employments();
        return list ? employmentRows(list, this.i18n.formatLocale(), this.t) : undefined;
      }),
      isLoading: this.employmentsSource.isLoading,
      error: this.employmentsSource.error,
      reload: () => this.employmentsSource.reload(),
    },
    {
      empty: { heading: this.t('staff.employees.empty'), icon: 'users' },
      error: this.t('staff.error.load'),
    },
  );

  protected readonly listActions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);

  protected readonly name = computed(() => this.open()?.name || this.t('staff.employee.erased'));

  /** The menu of a row of the list: change and delete the employment. */
  protected readonly rowMenu = computed<readonly RowMenuSection[]>(() => [
    {
      items: [
        { id: 'edit', label: this.t('staff.employee.edit'), icon: 'edit' },
        { id: 'remove', label: this.t('staff.employee.delete'), icon: 'trash', danger: true },
      ],
    },
  ]);

  protected readonly valueSetActions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);

  private rowsOf(build: (d: StaffEmploymentDetail) => readonly ListRow[], empty: string) {
    return computed(() => {
      const open = this.open();
      const rows = open ? build(open) : [];
      return rows.length
        ? ({ state: 'ready', data: rows } as const)
        : ({ state: 'empty', heading: empty, icon: 'list' } as const);
    });
  }

  protected readonly valueSets = this.rowsOf(
    (d) => valueSetRows(d.valueSets, this.i18n.formatLocale(), this.t),
    this.t('staff.valueSet.empty'),
  );
  protected readonly startValues = this.rowsOf(
    (d) => startValueRows(d.startValues, this.i18n.formatLocale(), this.t),
    this.t('staff.startValue.empty'),
  );
  protected readonly corrections = this.rowsOf(
    (d) => correctionRows(d.corrections, this.i18n.formatLocale(), this.t),
    this.t('staff.correction.empty'),
  );

  protected readonly startActions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);
  protected readonly correctionActions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);

  protected listAct(): void {
    this.ui.open({
      heading: this.t('staff.employee.add'),
      form: {
        sections: [
          {
            key: 'employment',
            fields: [
              {
                key: 'person',
                kind: 'lookup',
                label: this.t('staff.field.person'),
                required: true,
                search: (q) =>
                  this.api
                    .people(q)
                    .pipe(map((list): LookupOption[] => list.map((p) => ({ value: p.id, label: p.name })))),
                emptyLabel: this.t('staff.field.personNone'),
                clearLabel: this.t('staff.field.personClear'),
                icon: 'user',
              },
              ...this.spanFields(),
              ...this.valueSetFields('validFrom'),
            ],
          },
        ],
      },
      value: { person: null, startsOn: '', endsOn: '', validFrom: '', vacationDays: 0 },
      save: (value) => {
        const person = value['person'] as LookupOption | null;
        const startsOn = String(value['startsOn']);
        this.ui.run(
          this.api.createEmployment({
            principalId: person?.value ?? '',
            startsOn,
            endsOn: String(value['endsOn'] ?? '') || null,
            values: valueSetBody({ ...value, validFrom: startsOn }),
          }),
          (made) => this.select(made.id),
        );
      },
    });
  }

  protected rowAct(id: string): void {
    this.select(id);
  }

  private select(id: string): void {
    this.month.set(null);
    this.openId.set(id);
  }

  private spanFields(): readonly FieldDef[] {
    return [
      { key: 'startsOn', kind: 'date', label: this.t('staff.field.startsOn'), required: true, width: 'half' },
      { key: 'endsOn', kind: 'date', label: this.t('staff.field.endsOn'), width: 'half' },
    ];
  }

  /** The fields of a value set; a new employment takes its start as the date. */
  private valueSetFields(hidden?: 'validFrom'): readonly FieldDef[] {
    return [
      {
        key: 'validFrom',
        kind: 'date',
        label: this.t('staff.field.validFrom'),
        required: true,
        visible: hidden !== 'validFrom',
      },
      ...SOLL_KEYS.map(
        (key, i): FieldDef => ({
          key,
          kind: 'text',
          label: this.t('staff.field.soll', { day: weekdayLabel(i, this.t) }),
          pattern: HOURS,
          patternError: this.t('staff.error.hours'),
          width: 'half',
        }),
      ),
      {
        key: 'vacationDays',
        kind: 'number',
        label: this.t('staff.field.vacationDays'),
        required: true,
        min: 0,
        max: 366,
        step: 0.5,
      },
    ];
  }

  /** A step of the menu of a row: change the span of the employment or delete it. */
  protected rowMenuAct(id: string, key: string): void {
    const row = this.employments()?.find((e) => e.id === id);
    if (!row) return;
    const name = row.name || this.t('staff.employee.erased');
    if (key === 'edit') {
      this.ui.open({
        heading: this.t('staff.employee.edit'),
        subtitle: name,
        form: { sections: [{ key: 'span', fields: this.spanFields() }] },
        value: { startsOn: row.startsOn, endsOn: row.endsOn ?? '' },
        save: (value) =>
          this.ui.run(
            this.api.updateEmployment(row.id, {
              startsOn: String(value['startsOn']),
              endsOn: String(value['endsOn'] ?? '') || null,
            }),
          ),
      });
      return;
    }
    this.ui.confirm(
      this.t('staff.employee.delete'),
      name,
      this.t('action.delete'),
      () =>
        this.ui.run(this.api.removeEmployment(row.id), () => {
          if (this.openId() === row.id) this.openId.set(null);
        }),
      true,
    );
  }

  protected valueSetAdd(): void {
    const open = this.open();
    if (open) this.valueSet(open, null);
  }

  private valueSet(open: StaffEmploymentDetail, set: StaffValueSet | null): void {
    const days = Object.fromEntries(
      SOLL_KEYS.map((key, i) => [key, set ? hoursText(set.sollMinutes[i] ?? 0) : '']),
    );
    this.ui.open({
      heading: this.t(set ? 'staff.valueSet.edit' : 'staff.valueSet.add'),
      subtitle: this.name(),
      form: { sections: [{ key: 'values', fields: this.valueSetFields() }] },
      value: { validFrom: set?.validFrom ?? '', ...days, vacationDays: Number(set?.vacationDays ?? 0) },
      save: (value) => this.ui.run(this.api.putValueSet(open.id, valueSetBody(value))),
    });
  }

  protected valueSetAct(id: string, key: string): void {
    const open = this.open();
    const set = open?.valueSets.find((s) => s.id === id);
    if (!open || !set) return;
    if (key === 'edit') {
      this.valueSet(open, set);
      return;
    }
    this.ui.confirm(
      this.t('staff.valueSet.delete'),
      this.name(),
      this.t('action.delete'),
      () => this.ui.run(this.api.removeValueSet(open.id, set.id)),
      true,
    );
  }

  private balanceForm(reason: boolean): FormDef {
    return {
      sections: [
        {
          key: 'balance',
          fields: [
            { key: 'onDate', kind: 'date', label: this.t('staff.field.onDate'), required: true },
            {
              key: 'credit',
              kind: 'text',
              label: this.t('staff.field.credit'),
              pattern: SIGNED_HOURS,
              patternError: this.t('staff.error.hours'),
              width: 'half',
            },
            {
              key: 'vacationDays',
              kind: 'number',
              label: this.t('staff.field.vacationDelta'),
              min: -366,
              max: 366,
              step: 0.5,
              width: 'half',
            },
            {
              key: 'reason',
              kind: 'textarea',
              label: this.t('staff.field.reason'),
              required: true,
              visible: reason,
              maxLength: 500,
            },
          ],
        },
      ],
    };
  }

  protected startAct(current: StaffStartValue | null): void {
    const open = this.open();
    if (!open) return;
    this.ui.open({
      heading: this.t(current ? 'staff.startValue.edit' : 'staff.startValue.add'),
      subtitle: this.name(),
      form: this.balanceForm(false),
      value: {
        onDate: current?.onDate ?? '',
        credit: current ? hoursText(current.creditMinutes) : '',
        vacationDays: Number(current?.vacationDays ?? 0),
      },
      save: (value) => this.ui.run(this.api.putStartValue(open.id, balanceBody(value))),
    });
  }

  protected startRowAct(id: string, key: string): void {
    const open = this.open();
    const current = open?.startValues.find((s) => s.id === id);
    if (!open || !current) return;
    if (key === 'edit') {
      this.startAct(current);
      return;
    }
    this.ui.confirm(
      this.t('staff.startValue.delete'),
      this.name(),
      this.t('action.delete'),
      () => this.ui.run(this.api.removeStartValue(open.id, current.id)),
      true,
    );
  }

  protected correctionAct(): void {
    const open = this.open();
    if (!open) return;
    this.ui.open({
      heading: this.t('staff.correction.add'),
      subtitle: this.name(),
      form: this.balanceForm(true),
      value: { onDate: '', credit: '', vacationDays: 0, reason: '' },
      save: (value) =>
        this.ui.run(
          this.api.addCorrection(open.id, {
            ...balanceBody(value),
            reason: String(value['reason'] ?? '').trim(),
          }),
        ),
    });
  }
}
