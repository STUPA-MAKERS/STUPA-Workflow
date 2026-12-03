import { monthOptions } from '@shared/month-options';
import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { type SettingsForm, settingsForm } from '@shared/forms/settings-form';
import { LoadStateComponent } from '@shared/ui/load-state/load-state.component';
import { MEETING_KINDS, type MajorityRule, type MeetingKind } from '@core/api/models';
import {
  CheckboxComponent,
  ErrorTextComponent,
  InputComponent,
  SectionComponent,
  SelectFieldComponent,
  SwitchComponent,
} from '@stupa-makers/ui-kit';
import { AdminApiService } from '../../admin-api.service';
import { MEETING_PERIOD_BOUNDS, type MeetingPeriodKey, type MeetingPeriods } from '../../admin.models';

/** The rules of the statute in the section (spec 003285). */
interface Rules {
  readonly planVoteRule: MajorityRule;
  readonly circularVoteRule: MajorityRule;
  readonly guestsWatchWithQuorum: boolean;
  readonly attendanceKinds: readonly MeetingKind[];
}

/** The edit state: the text of each number input, so a bad entry stays visible, and the rules. */
type Draft = Readonly<Record<MeetingPeriodKey, string>> & Rules;

const MAJORITY_RULES: readonly MajorityRule[] = [
  'simple',
  'absolute',
  'two_thirds',
  'members_majority',
  'members_two_thirds',
];

/** The two rule fields, each a select of the majorities of a vote. */
const RULE_FIELDS: readonly { readonly key: 'planVoteRule' | 'circularVoteRule'; readonly label: TranslationKey }[] = [
  { key: 'planVoteRule', label: 'admin.meetingPeriods.planVoteRule' },
  { key: 'circularVoteRule', label: 'admin.meetingPeriods.circularVoteRule' },
];

/** One input of the section. */
interface Field {
  readonly key: MeetingPeriodKey;
  readonly label: TranslationKey;
  /** The i18n key of the unit behind the number, or `null` for none. */
  readonly unit: TranslationKey | null;
}

const DAYS: TranslationKey = 'admin.meetingPeriods.days';

const FIELDS: readonly Field[] = [
  { key: 'inviteDaysOrdinary', label: 'admin.meetingPeriods.inviteDaysOrdinary', unit: DAYS },
  { key: 'inviteDaysExtraordinary', label: 'admin.meetingPeriods.inviteDaysExtraordinary', unit: DAYS },
  { key: 'lateExcuseDays', label: 'admin.meetingPeriods.lateExcuseDays', unit: DAYS },
  { key: 'circularMinDays', label: 'admin.meetingPeriods.circularMinDays', unit: DAYS },
  { key: 'absenceLimit', label: 'admin.meetingPeriods.absenceLimit', unit: null },
  { key: 'termStartMonth', label: 'admin.meetingPeriods.termStartMonth', unit: null },
];

const KEYS: readonly MeetingPeriodKey[] = FIELDS.map((f) => f.key);

/** A whole number inside the bounds of the field, else `null`. */
function numberOf(key: MeetingPeriodKey, text: string): number | null {
  const t = text.trim();
  if (!/^\d+$/.test(t)) return null;
  const n = Number(t);
  const [min, max] = MEETING_PERIOD_BOUNDS[key];
  return n >= min && n <= max ? n : null;
}

function rulesOf(s: MeetingPeriods): Rules {
  return {
    planVoteRule: s.planVoteRule,
    circularVoteRule: s.circularVoteRule,
    guestsWatchWithQuorum: s.guestsWatchWithQuorum,
    attendanceKinds: s.attendanceKinds,
  };
}

function draftOf(s: MeetingPeriods): Draft {
  return { ...(Object.fromEntries(KEYS.map((k) => [k, String(s[k])])) as Record<MeetingPeriodKey, string>), ...rulesOf(s) };
}

const EMPTY: Draft = {
  ...(Object.fromEntries(KEYS.map((k) => [k, ''])) as Record<MeetingPeriodKey, string>),
  planVoteRule: 'members_majority',
  circularVoteRule: 'members_majority',
  guestsWatchWithQuorum: true,
  attendanceKinds: ['ordinary'],
};

/** The same meeting kinds, in the same order. */
function sameKinds(a: readonly MeetingKind[], b: readonly MeetingKind[]): boolean {
  return a.length === b.length && a.every((k) => b.includes(k));
}

/**
 * "Sitzungsfristen" on the deadlines page: the periods of the Geschäftsordnung (spec 000917)
 * and the rules of the statute (spec 003285).
 *
 * The settings of `GET/PUT /admin/meeting-periods` (permission `admin.deadlines`): the
 * invitation periods of an ordinary and of every other meeting, the period of a late
 * excuse, the shortest window of an Umlaufbeschluss (all in days), the number of
 * unexcused absences that ends a Mandat, the month in which a term starts, the rule of a
 * plan vote and of an Umlaufverfahren, the guest mode of a Gremium with a quorum and the
 * meeting kinds that the attendance counts.
 *
 * The section shows nothing without `admin.deadlines` and nothing after a 403. It shares
 * the section layout (the stylesheet) of the guest settings on this page.
 */
@Component({
  selector: 'app-meeting-periods-settings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SectionComponent,
    FormsModule,
    TranslatePipe,
    InputComponent,
    SelectFieldComponent,
    SwitchComponent,
    CheckboxComponent,
    ErrorTextComponent,
    LoadStateComponent,
  ],
  templateUrl: './meeting-periods.component.html',
  styleUrls: ['../guest-settings/guest-settings.component.scss', './meeting-periods.component.scss'],
})
export class MeetingPeriodsSettingsComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);

  protected readonly fields = FIELDS;
  protected readonly ruleFields = RULE_FIELDS;
  /** The meeting kinds with their names, for the checkboxes of the attendance. */
  protected readonly kindOptions = computed(() =>
    MEETING_KINDS.map((value) => ({ value, label: this.i18n.translate(`meetings.kind.${value}`) })),
  );
  /** The majorities of a vote, as the vote dialog names them. */
  protected readonly ruleOptions = computed(() =>
    MAJORITY_RULES.map((value) => ({ value, label: this.i18n.translate(`meetings.vote.rule.${value}`) })),
  );
  /** The twelve months by name, for the start of the term. */
  protected readonly months = computed(() => monthOptions(this.i18n.formatLocale()));

  protected readonly form: SettingsForm<MeetingPeriods, Draft> = settingsForm<MeetingPeriods, Draft, MeetingPeriods>({
    allowed: () => this.auth.can('admin.deadlines'),
    load: () => this.api.getMeetingPeriods(),
    put: (body) => this.api.putMeetingPeriods(body),
    draftOf,
    initial: EMPTY,
    body: () => this.body(),
    unchanged: (b, s) =>
      KEYS.every((k) => b[k] === s[k]) &&
      b.planVoteRule === s.planVoteRule &&
      b.circularVoteRule === s.circularVoteRule &&
      b.guestsWatchWithQuorum === s.guestsWatchWithQuorum &&
      sameKinds(b.attendanceKinds, s.attendanceKinds),
  });
  readonly saving = this.form.saving;
  protected readonly draft = this.form.draft;

  /** The error text of each field, '' for a valid one. */
  protected readonly errors = computed<Readonly<Record<MeetingPeriodKey, string>>>(() => {
    const draft = this.draft();
    return Object.fromEntries(
      KEYS.map((k) => {
        const [min, max] = MEETING_PERIOD_BOUNDS[k];
        const bad = numberOf(k, draft[k]) === null;
        return [k, bad ? this.i18n.translate('admin.meetingPeriods.range', { min, max }) : ''];
      }),
    ) as Record<MeetingPeriodKey, string>;
  });

  /** No meeting kind is counted: the server refuses an empty list. */
  protected readonly noKind = computed(() => this.draft().attendanceKinds.length === 0);

  /** The body of the PUT, or `null` while a field is invalid. */
  private readonly body = computed<MeetingPeriods | null>(() => {
    const draft = this.draft();
    const pairs = KEYS.map((k) => [k, numberOf(k, draft[k])] as const);
    if (pairs.some(([, n]) => n === null) || this.noKind()) return null;
    const numbers = Object.fromEntries(pairs) as Record<MeetingPeriodKey, number>;
    return {
      ...numbers,
      ...rulesOf(draft as unknown as MeetingPeriods),
      attendanceKinds: MEETING_KINDS.filter((k) => draft.attendanceKinds.includes(k)),
    };
  });

  /** The section has changes that are not saved. The deadlines page then shows "Speichern". */
  readonly dirty = this.form.dirty;

  /** Every field is valid, so a save can send the section. */
  readonly valid = this.form.valid;

  protected patch(key: MeetingPeriodKey, text: string): void {
    this.form.patch({ [key]: text });
  }

  protected setRule(key: 'planVoteRule' | 'circularVoteRule', value: string): void {
    const rule = MAJORITY_RULES.find((r) => r === value);
    if (rule) this.form.patch({ [key]: rule });
  }

  protected setWatch(on: boolean): void {
    this.form.patch({ guestsWatchWithQuorum: on });
  }

  /** Count a meeting kind in the attendance, or not. */
  protected setKind(kind: MeetingKind, on: boolean): void {
    const rest = this.draft().attendanceKinds.filter((k) => k !== kind);
    this.form.patch({ attendanceKinds: on ? [...rest, kind] : rest });
  }

  /** Back to the stored values, for "Verwerfen" of the page. */
  discard(): void {
    this.form.reset();
  }

  /** Send the section. The "Speichern" button of the deadlines page and the form submit call it. */
  save(): void {
    this.form.save();
  }
}
