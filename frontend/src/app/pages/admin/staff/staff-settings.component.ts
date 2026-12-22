import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import {
  StaffApiService,
  type StaffHintCase,
  type StaffSettings,
  type StaffSettingsOut,
} from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import { type FieldDef, type FormDef } from '@stupa-makers/ui-kit';
import {
  FormComponent,
  ScreenGroupDirective,
  SettingsScreenComponent,
  type FormValue,
  type SettingsGroup,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { MARK_NAME, hoursText, parseHours } from '../../staff/staff.util';
import { STAFF_SETTINGS_KEY } from './staff-admin.util';


const HOURS = '^\\s*\\d{1,2}(:[0-5]\\d|[.,]\\d{1,2})?\\s*$';
const CASES = Object.keys(MARK_NAME) as readonly StaffHintCase[];
const LIMITS = ['firstWork', 'secondWork', 'dayWork'] as const;
const BREAKS = ['firstBreak', 'secondBreak'] as const;

/** The draft of the settings: the value of the form, a limit as `H:MM`. */
export function draftOf(s: StaffSettings): FormValue {
  return {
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

/** The body of the save, or `null` while a field is not valid. The region stays as it is stored. */
export function settingsBody(draft: FormValue, region: string | null): StaffSettings | null {
  const limits = LIMITS.map((key) => parseHours(String(draft[key] ?? '')));
  const breaks = BREAKS.map((key) => wholeIn(draft[key], 0, 1440));
  const years = wholeIn(draft['retentionYears'], 1, 99);
  if ([...limits, ...breaks, years].some((v) => v === null || v < 0)) return null;
  if (limits.some((v) => (v as number) > 1440)) return null;
  const hints = Object.fromEntries(
    CASES.map((c) => [c, String(draft[`hint_${c}`] ?? '').trim()]).filter(([, text]) => text),
  ) as StaffSettings['hints'];
  return {
    region,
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
 * "Regeln und Hinweistexte" of the administration (`/admin/staff-rules`, permission
 * `org.admin.staff.manage`, spec 003636): only fields, under two headings in this order. The
 * limits of the marks (spec 003609) with the time limit of the retention (spec 003628), and
 * the optional texts of the marks. The page saves with the bar of the screen. No list and no
 * data of an employee is here.
 */
@Component({
  selector: 'app-staff-settings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TranslatePipe,
    SettingsScreenComponent,
    ScreenGroupDirective,
    FormComponent,
  ],
  templateUrl: './staff-settings.component.html',
})
export class StaffSettingsComponent {
  private readonly api = inject(StaffApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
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
    body: () => settingsBody(this.form.draft(), this.form.saved()?.region ?? null),
    unchanged: (body, saved) =>
      JSON.stringify(body) === JSON.stringify(settingsBody(draftOf(saved), saved.region)),
  });

  protected readonly groups = computed<SettingsGroup[]>(() => [
    { key: 'limits', label: this.t('admin.staff.group.limits'), rows: [] },
    { key: 'hints', label: this.t('admin.staff.group.hints'), rows: [] },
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

  /** The forms of the groups that save with the bar. */
  protected readonly forms = computed<Readonly<Record<'limits' | 'hints', FormDef>>>(() => ({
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
            { key: 'retentionYears', kind: 'number', label: this.t('admin.staff.retentionYears'), required: true, min: 1, max: 99, step: 1, width: 'half' },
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
  }));

  protected patch(value: FormValue): void {
    this.form.patch(value);
  }
}
