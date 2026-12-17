import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import {
  StaffApiService,
  type StaffEffect,
  type StaffFreeDay,
  type StaffHintCase,
  type StaffKind,
  type StaffSettings,
  type StaffSettingsOut,
} from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { dayMonthYear } from '@shared/date-format';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import { toLoadState, type Action, type FieldDef, type FormDef, type ListRow } from '@stupa-makers/ui-kit';
import {
  FormComponent,
  RecordSectionComponent,
  ScreenGroupDirective,
  SettingsScreenComponent,
  type FormValue,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { StaffFormDialogComponent } from '../../staff/staff-form-dialog.component';
import { staffNow } from '../../staff/staff-month.component';
import { kept } from '../../staff/staff-resource';
import { StaffUiService } from '../../staff/staff-ui.service';
import { MARK_NAME, hoursText, parseHours, yearForm } from '../../staff/staff.util';

/** The key of the permission of the page (spec 003601). */
export const STAFF_SETTINGS_KEY = 'org.admin.staff.manage';

const HOURS = '^\\s*\\d{1,2}(:[0-5]\\d|[.,]\\d{1,2})?\\s*$';
const CASES = Object.keys(MARK_NAME) as readonly StaffHintCase[];
const EFFECTS: readonly StaffEffect[] = ['vacation', 'time_off', 'ist_equals_soll', 'none'];
const LIMITS = ['firstWork', 'secondWork', 'dayWork'] as const;
const BREAKS = ['firstBreak', 'secondBreak'] as const;

const EFFECT_KEY: Readonly<Record<StaffEffect, TranslationKey>> = {
  vacation: 'admin.staff.effect.vacation',
  time_off: 'admin.staff.effect.time_off',
  ist_equals_soll: 'admin.staff.effect.ist_equals_soll',
  none: 'admin.staff.effect.none',
};

/** The draft of the settings: the value of the form, a limit as `H:MM`. */
export function draftOf(s: StaffSettings): FormValue {
  return {
    region: s.region ?? '',
    firstWork: hoursText(s.firstWork),
    firstBreak: s.firstBreak,
    secondWork: hoursText(s.secondWork),
    secondBreak: s.secondBreak,
    dayWork: hoursText(s.dayWork),
    retentionYears: s.retentionYears,
    ...Object.fromEntries(CASES.map((c) => [`hint_${c}`, s.hints[c] ?? ''])),
  };
}

const wholeIn = (value: unknown, min: number, max: number): number | null => {
  const n = Number(value);
  return String(value ?? '').trim() !== '' && Number.isInteger(n) && n >= min && n <= max ? n : null;
};

/** The body of the save, or `null` while a field is not valid. */
export function settingsBody(draft: FormValue): StaffSettings | null {
  const limits = LIMITS.map((key) => parseHours(String(draft[key] ?? '')));
  const breaks = BREAKS.map((key) => wholeIn(draft[key], 0, 1440));
  const years = wholeIn(draft['retentionYears'], 1, 99);
  if ([...limits, ...breaks, years].some((v) => v === null || v < 0)) return null;
  if (limits.some((v) => (v as number) > 1440)) return null;
  const hints = Object.fromEntries(
    CASES.map((c) => [c, String(draft[`hint_${c}`] ?? '').trim()]).filter(([, text]) => text),
  ) as StaffSettings['hints'];
  return {
    region: String(draft['region'] ?? '') || null,
    firstWork: limits[0] as number,
    firstBreak: breaks[0] as number,
    secondWork: limits[1] as number,
    secondBreak: breaks[1] as number,
    dayWork: limits[2] as number,
    retentionYears: years as number,
    hints,
  };
}

/**
 * "Personal" of the administration (`/admin/staff`, permission `org.admin.staff.manage`,
 * spec 003636): the limits and the optional texts of the marks (spec 003609), the region
 * of the preset and the list of free days (spec 003608), the absence kinds (spec 003610)
 * and the time limit of the retention (spec 003628). No data of an employee is here.
 *
 * The limits, the texts, the region and the retention save with the bar of the screen. A
 * free day and a kind save at once, each with its own call.
 */
@Component({
  selector: 'app-staff-settings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffUiService],
  imports: [
    TranslatePipe,
    SettingsScreenComponent,
    ScreenGroupDirective,
    FormComponent,
    RecordSectionComponent,
    StaffFormDialogComponent,
  ],
  templateUrl: './staff-settings.component.html',
})
export class StaffSettingsComponent {
  private readonly api = inject(StaffApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  protected readonly ui = inject(StaffUiService);
  private readonly t = this.i18n.translate.bind(this.i18n);

  private readonly allowed = (): boolean => this.auth.can(STAFF_SETTINGS_KEY);

  protected readonly form: SettingsForm<StaffSettingsOut, FormValue> = settingsForm<
    StaffSettingsOut,
    FormValue,
    StaffSettings
  >({
    allowed: this.allowed,
    load: () => this.api.settings(),
    put: (body) => this.api.putSettings(body),
    draftOf,
    initial: {},
    body: () => settingsBody(this.form.draft()),
    unchanged: (body, saved) => JSON.stringify(body) === JSON.stringify(settingsBody(draftOf(saved))),
    // A new region fills the list of free days (spec 003608), so the list reads again.
    onApply: () => this.ui.version.update((v) => v + 1),
  });

  protected readonly year = signal(staffNow.now().getFullYear());

  private readonly freeDaysSource = rxResource({
    params: () => ({ year: this.year(), version: this.ui.version(), allowed: this.allowed() }),
    stream: ({ params }) => this.api.freeDays(params.year),
  });
  private readonly freeDays = kept(this.freeDaysSource);
  private readonly kindsSource = rxResource({
    params: () => ({ version: this.ui.version(), allowed: this.allowed() }),
    stream: () => this.api.adminKinds(),
  });
  private readonly kinds = kept(this.kindsSource);

  protected readonly groups = computed<SettingsGroup[]>(() => [
    { key: 'limits', label: this.t('admin.staff.group.limits'), rows: [] },
    { key: 'hints', label: this.t('admin.staff.group.hints'), rows: [] },
    { key: 'retention', label: this.t('admin.staff.group.retention'), rows: [] },
    { key: 'freeDays', label: this.t('admin.staff.group.freeDays'), rows: [] },
    { key: 'kinds', label: this.t('admin.staff.group.kinds'), rows: [] },
  ]);

  protected readonly screenState = computed<SettingsState>(() => {
    switch (this.form.state()) {
      case 'loading':
        return { state: 'loading', skeleton: { variant: 'lines', count: 6 } };
      case 'forbidden':
        return { state: 'forbidden', message: this.t('admin.staff.forbidden') };
      case 'error':
        return { state: 'error', message: this.t('admin.staff.loadError'), retry: () => this.form.reload() };
      default:
        return { state: 'ready' };
    }
  });

  private hours(key: (typeof LIMITS)[number]): FieldDef {
    return {
      key,
      kind: 'text',
      label: this.t(`admin.staff.${key}`),
      required: true,
      pattern: HOURS,
      patternError: this.t('staff.error.hours'),
      width: 'half',
    };
  }

  private minutes(key: (typeof BREAKS)[number]): FieldDef {
    return { key, kind: 'number', label: this.t(`admin.staff.${key}`), required: true, min: 0, max: 1440, step: 1, width: 'half' };
  }

  /** The three forms of the screen: one per group that saves with the bar. */
  protected readonly forms = computed<Readonly<Record<'limits' | 'hints' | 'retention', FormDef>>>(() => ({
    limits: {
      sections: [
        {
          key: 'limits',
          fields: [
            this.hours('firstWork'),
            this.minutes('firstBreak'),
            this.hours('secondWork'),
            this.minutes('secondBreak'),
            this.hours('dayWork'),
          ],
        },
      ],
    },
    hints: {
      sections: [
        {
          key: 'hints',
          fields: CASES.map(
            (c): FieldDef => ({
              key: `hint_${c}`,
              kind: 'textarea',
              label: this.t('admin.staff.hint', { name: this.t(MARK_NAME[c]) }),
              maxLength: 500,
            }),
          ),
        },
      ],
    },
    retention: {
      sections: [
        {
          key: 'retention',
          fields: [
            { key: 'retentionYears', kind: 'number', label: this.t('admin.staff.retentionYears'), required: true, min: 1, max: 99, step: 1 },
          ],
        },
      ],
    },
  }));

  /** The region of the preset, above the list of free days. */
  protected readonly regionForm = computed<FormDef>(() => ({
    sections: [
      {
        key: 'region',
        fields: [
          {
            key: 'region',
            kind: 'select',
            label: this.t('admin.staff.region'),
            options: [
              { value: '', label: this.t('admin.staff.regionNone') },
              ...(this.form.saved()?.regions ?? []).map((r) => ({ value: r, label: r })),
            ],
          },
        ],
      },
    ],
  }));

  protected patch(value: FormValue): void {
    this.form.patch(value);
  }

  protected readonly dayRows = toLoadState<readonly ListRow[]>(
    {
      value: computed(() =>
        this.freeDays()?.map((d) => ({
          id: d.id,
          title: dayMonthYear(d.date, this.i18n.formatLocale()),
          meta: [d.name, d.half ? this.t('admin.staff.freeDay.half') : ''].filter(Boolean),
          actions: [
            { key: 'edit', label: this.t('action.edit'), icon: 'edit' as const },
            { key: 'remove', label: this.t('action.delete'), icon: 'trash' as const, kind: 'danger' as const },
          ],
        })),
      ),
      isLoading: this.freeDaysSource.isLoading,
      error: this.freeDaysSource.error,
      reload: () => this.freeDaysSource.reload(),
    },
    { empty: { heading: this.t('admin.staff.freeDay.none'), icon: 'cal' }, error: this.t('staff.error.load') },
  );

  protected readonly dayActions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);

  protected readonly kindRows = toLoadState<readonly ListRow[]>(
    {
      value: computed(() =>
        this.kinds()?.map((k) => ({
          id: k.id,
          title: k.name,
          meta: [
            this.t(EFFECT_KEY[k.effect]),
            k.needsDecision ? this.t('admin.staff.kind.needsDecision') : '',
          ].filter(Boolean),
          status: k.active ? undefined : { label: this.t('admin.staff.kind.inactive'), kind: 'muted' as const },
          actions: [
            { key: 'edit', label: this.t('action.edit'), icon: 'edit' as const },
            { key: 'remove', label: this.t('action.delete'), icon: 'trash' as const, kind: 'danger' as const },
          ],
        })),
      ),
      isLoading: this.kindsSource.isLoading,
      error: this.kindsSource.error,
      reload: () => this.kindsSource.reload(),
    },
    { empty: { heading: this.t('admin.staff.kind.none'), icon: 'list' }, error: this.t('staff.error.load') },
  );

  protected readonly kindActions = computed<readonly Action[]>(() => [
    { key: 'add', label: this.t('staff.action.create'), icon: 'plus' },
  ]);

  /** The field that picks the year of the list of free days. */
  protected readonly period = computed(() =>
    yearForm(staffNow.now().getFullYear(), this.year(), this.t('staff.field.year')),
  );
  protected readonly periodValue = computed<FormValue>(() => ({ year: String(this.year()) }));

  protected pick(value: FormValue): void {
    this.year.set(Number(value['year']));
  }

  protected dayAct(): void {
    this.editDay(null);
  }

  protected dayRowAct(id: string, key: string): void {
    const day = this.freeDays()?.find((d) => d.id === id);
    if (!day) return;
    if (key === 'edit') {
      this.editDay(day);
      return;
    }
    this.ui.confirm(
      this.t('admin.staff.freeDay.delete'),
      dayMonthYear(day.date, this.i18n.formatLocale()),
      this.t('action.delete'),
      () => this.ui.run(this.api.removeFreeDay(day.id)),
      true,
    );
  }

  private editDay(day: StaffFreeDay | null): void {
    this.ui.open({
      heading: this.t(day ? 'admin.staff.freeDay.edit' : 'admin.staff.freeDay.add'),
      form: {
        sections: [
          {
            key: 'day',
            fields: [
              { key: 'date', kind: 'date', label: this.t('admin.staff.freeDay.date'), required: true },
              { key: 'name', kind: 'text', label: this.t('admin.staff.freeDay.name'), maxLength: 100 },
              { key: 'half', kind: 'switch', label: this.t('admin.staff.freeDay.half') },
            ],
          },
        ],
      },
      value: { date: day?.date ?? '', name: day?.name ?? '', half: day?.half ?? false },
      save: (value) => {
        const body = {
          date: String(value['date']),
          name: String(value['name'] ?? '').trim(),
          half: value['half'] === true,
        };
        this.ui.run(day ? this.api.updateFreeDay(day.id, body) : this.api.addFreeDay(body));
      },
    });
  }

  protected kindRowAct(id: string, key: string): void {
    const kind = this.kinds()?.find((k) => k.id === id);
    if (!kind) return;
    if (key === 'edit') {
      this.editKind(kind);
      return;
    }
    this.ui.confirm(
      this.t('admin.staff.kind.delete'),
      kind.name,
      this.t('action.delete'),
      () => this.ui.run(this.api.removeKind(kind.id)),
      true,
    );
  }

  protected editKind(kind: StaffKind | null): void {
    this.ui.open({
      heading: this.t(kind ? 'admin.staff.kind.edit' : 'admin.staff.kind.add'),
      form: {
        sections: [
          {
            key: 'kind',
            fields: [
              { key: 'name', kind: 'text', label: this.t('admin.staff.kind.name'), required: true, maxLength: 100 },
              {
                key: 'effect',
                kind: 'select',
                label: this.t('admin.staff.kind.effect'),
                required: true,
                options: EFFECTS.map((e) => ({ value: e, label: this.t(EFFECT_KEY[e]) })),
              },
              { key: 'needsDecision', kind: 'switch', label: this.t('admin.staff.kind.needsDecision') },
              { key: 'active', kind: 'switch', label: this.t('admin.staff.kind.active') },
            ],
          },
        ],
      },
      value: {
        name: kind?.name ?? '',
        effect: kind?.effect ?? 'none',
        needsDecision: kind?.needsDecision ?? false,
        active: kind?.active ?? true,
      },
      save: (value) => {
        const body = {
          name: String(value['name']).trim(),
          effect: value['effect'] as StaffEffect,
          needsDecision: value['needsDecision'] === true,
          active: value['active'] === true,
        };
        this.ui.run(kind ? this.api.updateKind(kind.id, body) : this.api.addKind(body));
      },
    });
  }
}
