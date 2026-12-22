import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import {
  StaffApiService,
  type StaffEmploymentDetail,
  type StaffEntitlement,
  type StaffStartValue,
  type StaffValueSet,
} from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { StaffAccessService } from '@core/staff/staff-access.service';
import { dayMonthYear } from '@shared/date-format';
import { type Action, type ListRow, type LoadState } from '@stupa-makers/ui-kit';
import {
  RecordSectionComponent,
  ScreenGroupDirective,
  ScreenListFootDirective,
  SettingsScreenComponent,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { map } from 'rxjs';
import { BreadcrumbsComponent } from '../../../layout/breadcrumbs.component';
import { NotFoundComponent } from '../../not-found.component';
import { StaffFormDialogComponent } from '../../staff/staff-form-dialog.component';
import {
  SOLL_KEYS,
  balanceBody,
  balanceForm,
  spanFields,
  valueSetBody,
  valueSetForm,
  weekdayLabel,
} from '../../staff/staff-forms';
import { StaffMarksComponent } from '../../staff/staff-marks.component';
import { reads } from '../../staff/staff-resource';
import { StaffUiService } from '../../staff/staff-ui.service';
import { daysText, hoursText, marksOf, signedHours } from '../../staff/staff.util';

const EDIT = 'edit';
const REMOVE = 'remove';

/** The list of the employments, the parent of this sub page. */
const LIST = ['/admin/employments'];

/**
 * The sub page of one employment (`/admin/employments/<id>`, spec 003646), for a holder of
 * `org.staff.manage`, with the layout of the sub page of a team: the sections Beschäftigung,
 * Startwerte, Korrekturen and Anspruch. Each add and each change opens as a dialog. The back
 * action leads to the list of the employments.
 */
@Component({
  selector: 'app-staff-employment',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffUiService],
  imports: [
    TranslatePipe,
    BreadcrumbsComponent,
    NotFoundComponent,
    RecordSectionComponent,
    ScreenGroupDirective,
    ScreenListFootDirective,
    SettingsScreenComponent,
    StaffFormDialogComponent,
    StaffMarksComponent,
  ],
  templateUrl: './staff-employment.component.html',
})
export class StaffEmploymentComponent {
  private readonly api = inject(StaffApiService);
  private readonly access = inject(StaffAccessService);
  private readonly i18n = inject(I18nService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  private readonly id = toSignal(this.route.paramMap.pipe(map((p) => p.get('id') ?? '')), {
    initialValue: this.route.snapshot.paramMap.get('id') ?? '',
  });
  private readonly manages = computed(() => !!this.access.me()?.manages);

  private readonly source = reads({
    params: () => ({ id: this.id(), version: this.ui.version(), manages: this.manages() }),
    stream: ({ params }) => this.api.employment(params.id),
  });
  private readonly hintSource = reads({
    params: () => ({ manages: this.manages() }),
    stream: () => this.api.hints(),
  });
  protected readonly detail = this.source.value;

  /** Not a holder of the staff data, or no such employment: the page for a missing element. */
  protected readonly missing = computed(
    () =>
      (this.access.loaded() && !this.manages()) ||
      (!this.source.isLoading() && this.source.error() !== undefined),
  );

  private readonly name = computed(() => this.detail()?.name || this.t('staff.employee.erased'));

  protected readonly heading = computed(() => (this.detail() ? this.name() : this.t('admin.nav.staffEmployments')));

  protected readonly state = computed<SettingsState>(() =>
    this.detail() ? { state: 'ready' } : { state: 'loading', skeleton: { variant: 'rows', count: 6 } },
  );

  /**
   * The sections of the page. Beschäftigung holds the start and the end with the action that
   * changes them, then the value sets. The last group holds the action that deletes.
   */
  protected readonly groups = computed<readonly SettingsGroup[]>(() => {
    const detail = this.detail();
    const locale = this.i18n.formatLocale();
    return [
      {
        key: 'span',
        label: this.t('staff.employee.heading'),
        rows: [
          {
            key: 'startsOn',
            label: this.t('staff.field.startsOn'),
            control: 'value',
            value: detail ? dayMonthYear(detail.startsOn, locale) : '',
          },
          {
            key: 'endsOn',
            label: this.t('staff.field.endsOn'),
            control: 'value',
            value: detail?.endsOn ? dayMonthYear(detail.endsOn, locale) : '–',
          },
          {
            key: EDIT,
            label: this.t('staff.employee.edit'),
            control: 'action',
            action: { key: EDIT, label: this.t('action.edit') },
          },
        ],
      },
      { key: 'valueSets', rows: [] },
      { key: 'startValues', rows: [] },
      { key: 'corrections', rows: [] },
      { key: 'entitlements', rows: [] },
      {
        key: REMOVE,
        rows: [
          {
            key: REMOVE,
            label: this.t('staff.employee.delete'),
            control: 'action',
            action: { key: REMOVE, label: this.t('action.delete'), kind: 'danger' },
          },
        ],
      },
    ];
  });

  private readonly rowActions = (remove: boolean): readonly Action[] => [
    { key: EDIT, label: this.t('action.edit'), icon: 'edit' },
    ...(remove
      ? [{ key: REMOVE, label: this.t('action.delete'), icon: 'trash' as const, kind: 'danger' as const }]
      : []),
  ];

  private list(
    build: (d: StaffEmploymentDetail) => readonly ListRow[],
    empty: string,
  ): LoadState<readonly ListRow[]> {
    const detail = this.detail();
    const rows = detail ? build(detail) : [];
    return rows.length
      ? { state: 'ready', data: rows }
      : { state: 'empty', heading: empty, icon: 'list' };
  }

  protected readonly valueSets = computed(() =>
    this.list((d) => {
      const locale = this.i18n.formatLocale();
      return [...d.valueSets]
        .sort((a, b) => b.validFrom.localeCompare(a.validFrom))
        .map((s) => ({
          id: s.id,
          title: this.t('staff.valueSet.from', { date: dayMonthYear(s.validFrom, locale) }),
          meta: [
            s.sollMinutes
              .map((m, i) => (m > 0 ? `${weekdayLabel(i, this.t)} ${hoursText(m)}` : ''))
              .filter(Boolean)
              .join(' · '),
            this.t('staff.valueSet.vacation', { days: daysText(s.vacationDays, locale) }),
          ].filter(Boolean),
          actions: this.rowActions(d.valueSets.length > 1),
        }));
    }, this.t('staff.valueSet.empty')),
  );

  protected readonly startValues = computed(() =>
    this.list((d) => {
      const locale = this.i18n.formatLocale();
      return d.startValues.map((s) => ({
        id: s.id,
        title: dayMonthYear(s.onDate, locale),
        meta: [
          this.t('staff.values.meta', {
            credit: signedHours(s.creditMinutes),
            days: daysText(s.vacationDays, locale),
          }),
        ],
        actions: this.rowActions(true),
      }));
    }, this.t('staff.startValue.empty')),
  );

  protected readonly corrections = computed(() =>
    this.list((d) => {
      const locale = this.i18n.formatLocale();
      return [...d.corrections]
        .sort((a, b) => b.onDate.localeCompare(a.onDate))
        .map((c) => ({
          id: c.id,
          title: dayMonthYear(c.onDate, locale),
          meta: [
            this.t('staff.values.meta', {
              credit: signedHours(c.creditMinutes),
              days: daysText(c.vacationDays, locale),
            }),
            c.reason,
          ],
        }));
    }, this.t('staff.correction.empty')),
  );

  protected readonly entitlements = computed(() =>
    this.list((d) => {
      const locale = this.i18n.formatLocale();
      return [...d.entitlements]
        .sort((a, b) => b.year - a.year)
        .map((e) => ({
          id: String(e.year),
          title: String(e.year),
          meta: [this.t('staff.entitlement.days', { days: daysText(e.days, locale) })],
          ...(e.proposal
            ? { status: { label: this.t('staff.entitlement.proposal'), kind: 'warn' as const } }
            : {}),
          actions: [
            {
              key: EDIT,
              label: this.t(e.proposal ? 'staff.entitlement.confirm' : 'staff.entitlement.edit'),
              icon: e.proposal ? ('check' as const) : ('edit' as const),
            },
          ],
        }));
    }, this.t('staff.entitlement.empty')),
  );

  /** The mark of an entitlement that is a proposal (spec 003617). */
  protected readonly proposalMarks = computed(() =>
    marksOf(
      this.detail()?.entitlements.some((e) => e.proposal) ? ['proposal'] : [],
      this.hintSource.value()?.hints ?? {},
      this.t,
    ),
  );

  protected readonly add = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);

  /** An action of the head: change the span of the employment, or delete it. */
  protected act(key: string): void {
    const detail = this.detail();
    if (!detail) return;
    if (key === EDIT) {
      this.ui.open({
        heading: this.t('staff.employee.edit'),
        subtitle: this.name(),
        errorField: 'startsOn',
        form: { sections: [{ key: 'span', fields: spanFields(this.t) }] },
        value: { startsOn: detail.startsOn, endsOn: detail.endsOn ?? '' },
        save: (value) =>
          this.ui.run(
            this.api.updateEmployment(detail.id, {
              startsOn: String(value['startsOn']),
              endsOn: String(value['endsOn'] ?? '') || null,
            }),
          ),
      });
      return;
    }
    this.ui.confirm(
      this.t('staff.employee.delete'),
      this.name(),
      () =>
        this.ui.run(
          this.api.removeEmployment(detail.id),
          () => void this.router.navigate(LIST),
        ),
      true,
    );
  }

  /** Add or change a value set (spec 003604). */
  protected valueSet(id: string | null, key = EDIT): void {
    const detail = this.detail();
    if (!detail) return;
    const set: StaffValueSet | null = detail.valueSets.find((s) => s.id === id) ?? null;
    if (set && key === REMOVE) {
      this.ui.confirm(
        this.t('staff.valueSet.delete'),
        this.name(),
        () => this.ui.run(this.api.removeValueSet(detail.id, set.id)),
        true,
      );
      return;
    }
    const days = Object.fromEntries(
      SOLL_KEYS.map((day, i) => [day, set ? hoursText(set.sollMinutes[i] ?? 0) : '']),
    );
    this.ui.open({
      heading: this.t(set ? 'staff.valueSet.edit' : 'staff.valueSet.add'),
      subtitle: this.name(),
      errorField: 'validFrom',
      form: valueSetForm(this.t),
      value: { validFrom: set?.validFrom ?? '', ...days, vacationDays: Number(set?.vacationDays ?? 0) },
      save: (value) => this.ui.run(this.api.putValueSet(detail.id, valueSetBody(value))),
    });
  }

  /** Add or change start values (spec 003618). */
  protected startValue(id: string | null, key = EDIT): void {
    const detail = this.detail();
    if (!detail) return;
    const current: StaffStartValue | null = detail.startValues.find((s) => s.id === id) ?? null;
    if (current && key === REMOVE) {
      this.ui.confirm(
        this.t('staff.startValue.delete'),
        this.name(),
        () => this.ui.run(this.api.removeStartValue(detail.id, current.id)),
        true,
      );
      return;
    }
    this.ui.open({
      heading: this.t(current ? 'staff.startValue.edit' : 'staff.startValue.add'),
      subtitle: this.name(),
      errorField: 'onDate',
      form: balanceForm(this.t, false),
      value: {
        onDate: current?.onDate ?? '',
        credit: current ? hoursText(current.creditMinutes) : '',
        vacationDays: Number(current?.vacationDays ?? 0),
      },
      save: (value) => {
        const { onDate, creditMinutes, vacationDays } = balanceBody(value);
        this.ui.run(this.api.putStartValue(detail.id, { onDate, creditMinutes, vacationDays }));
      },
    });
  }

  /** Add a correction (spec 003616). */
  protected correction(): void {
    const detail = this.detail();
    if (!detail) return;
    this.ui.open({
      heading: this.t('staff.correction.add'),
      subtitle: this.name(),
      errorField: 'onDate',
      form: balanceForm(this.t, true),
      value: { onDate: '', credit: '', vacationDays: 0, reason: '' },
      save: (value) => this.ui.run(this.api.addCorrection(detail.id, balanceBody(value))),
    });
  }

  /** Confirm or change the entitlement of a year (spec 003617). */
  protected entitlement(id: string): void {
    const detail = this.detail();
    const current: StaffEntitlement | undefined = detail?.entitlements.find(
      (e) => String(e.year) === id,
    );
    if (!detail || !current) return;
    this.ui.open({
      heading: this.t(current.proposal ? 'staff.entitlement.confirm' : 'staff.entitlement.edit'),
      subtitle: `${this.name()} · ${current.year}`,
      errorField: 'days',
      form: {
        sections: [
          {
            key: 'entitlement',
            fields: [
              {
                key: 'days',
                kind: 'number',
                label: this.t('staff.balance.entitlement'),
                required: true,
                min: 0,
                max: 366,
                step: 0.5,
              },
            ],
          },
        ],
      },
      value: { days: Number(current.days) },
      save: (value) =>
        this.ui.run(
          this.api.putEntitlement(detail.id, current.year, Number(value['days']).toFixed(1)),
        ),
    });
  }
}
