import type {
  StaffAbsence,
  StaffAbsenceState,
  StaffBalances,
  StaffCorrection,
  StaffDay,
  StaffEmployment,
  StaffEntry,
  StaffMonth,
  StaffMonthRow,
  StaffMonthState,
  StaffStartValue,
  StaffValueSet,
} from '@core/api/staff.service';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import { clock, dayMonthYear, isoDay, monthYear, weekdayDate } from '@shared/date-format';
import type { Action, FormDef, ListRow, StatusChip } from '@stupa-makers/ui-kit';

/** A month of a year. */
export interface YearMonth {
  readonly year: number;
  readonly month: number;
}

/** One fact of a list of facts: a label and a value. */
export interface Fact {
  readonly label: string;
  readonly value: string;
}

const MINUS = '−';

/** Minutes as hours and minutes: `8:05`. */
export function hoursText(minutes: number): string {
  const abs = Math.abs(minutes);
  const text = `${Math.floor(abs / 60)}:${String(abs % 60).padStart(2, '0')}`;
  return minutes < 0 ? `${MINUS}${text}` : text;
}

/** Minutes with their sign: `+0:30`, `−1:15`, `0:00`. */
export function signedHours(minutes: number): string {
  return minutes > 0 ? `+${hoursText(minutes)}` : hoursText(minutes);
}

/** A number of days in the number format of the locale: `12,5`. */
export function daysText(days: string, locale: string): string {
  return new Intl.NumberFormat(locale, { maximumFractionDigits: 1 }).format(Number(days));
}

/** `H:MM` or a plain number of hours as minutes; `null` for a text that is no time. */
export function parseHours(text: string): number | null {
  const raw = text.trim().replace(MINUS, '-');
  const clockMatch = /^(-?)(\d{1,4}):([0-5]\d)$/.exec(raw);
  if (clockMatch) {
    const minutes = Number(clockMatch[2]) * 60 + Number(clockMatch[3]);
    return clockMatch[1] ? -minutes : minutes;
  }
  if (!/^-?\d{1,4}([.,]\d{1,2})?$/.test(raw)) return null;
  return Math.round(Number(raw.replace(',', '.')) * 60);
}

/** The month of a day `YYYY-MM-DD` or of a key `YYYY-MM`; `null` for another text. */
export function parseMonth(text: string | null | undefined): YearMonth | null {
  const match = /^(\d{4})-(0[1-9]|1[0-2])(?:-\d{2})?$/.exec(text ?? '');
  return match ? { year: Number(match[1]), month: Number(match[2]) } : null;
}

/** The key of a month: `2026-03`. */
export function monthKey(at: YearMonth): string {
  return `${at.year}-${String(at.month).padStart(2, '0')}`;
}

/** The month `steps` months after `at`. */
export function shiftMonth(at: YearMonth, steps: number): YearMonth {
  const index = at.year * 12 + (at.month - 1) + steps;
  return { year: Math.floor(index / 12), month: (index % 12) + 1 };
}

/** How many months before the current one the month field offers. */
const MONTHS_BACK = 36;
/** How many years before the current one the year field offers. */
const YEARS_BACK = 10;

/** One select field that picks the month or the year of a view. */
function periodForm(
  key: 'month' | 'year',
  label: string,
  options: readonly { readonly value: string; readonly label: string }[],
): FormDef {
  return { sections: [{ key, fields: [{ key, kind: 'select', label, required: true, options: [...options] }] }] };
}

/**
 * The field of the month of a view: the next month, the current one and the months
 * before it, and the shown month where it is none of them.
 */
export function monthForm(now: YearMonth, shown: YearMonth, locale: string, label: string): FormDef {
  const near = Array.from({ length: MONTHS_BACK + 2 }, (_, i) => shiftMonth(now, 1 - i));
  const all = near.some((m) => monthKey(m) === monthKey(shown)) ? near : [shown, ...near];
  return periodForm(
    'month',
    label,
    [...all]
      .sort((a, b) => monthKey(b).localeCompare(monthKey(a)))
      .map((m) => ({ value: monthKey(m), label: monthTitle(m, locale) })),
  );
}

/** The field of the year of a view: the next year, the current one and the years before it. */
export function yearForm(now: number, shown: number, label: string): FormDef {
  const near = Array.from({ length: YEARS_BACK + 2 }, (_, i) => now + 1 - i);
  const all = near.includes(shown) ? near : [shown, ...near];
  return periodForm(
    'year',
    label,
    [...all].sort((a, b) => b - a).map((y) => ({ value: String(y), label: String(y) })),
  );
}

/** The month of a moment in the zone of the browser. */
export function monthOf(now: Date): YearMonth {
  return { year: now.getFullYear(), month: now.getMonth() + 1 };
}

/** "Oktober 2026". */
export function monthTitle(at: YearMonth, locale: string): string {
  return monthYear(`${monthKey(at)}-01`, locale);
}

/** The moment of a day and a clock time in the zone of the browser, as ISO text. */
export function momentOf(day: string, time: string): string {
  return new Date(`${day}T${time}:00`).toISOString();
}

/** The span of an entry: `08:00–16:30`, or `08:00–` while it runs. */
export function entrySpan(entry: StaffEntry, locale: string): string {
  const end = entry.endsAt ? clock(entry.endsAt, locale) : '';
  return `${clock(entry.beginsAt, locale)}–${end}`;
}

const MONTH_STATE: Readonly<Record<StaffMonthState, { readonly key: TranslationKey; readonly kind: StatusChip['kind'] }>> = {
  open: { key: 'staff.month.state.open', kind: 'neutral' },
  closed: { key: 'staff.month.state.closed', kind: 'warn' },
  signed_off: { key: 'staff.month.state.signedOff', kind: 'accent' },
};

const ABSENCE_STATE: Readonly<
  Record<StaffAbsenceState, { readonly key: TranslationKey; readonly kind: StatusChip['kind'] }>
> = {
  requested: { key: 'staff.absence.state.requested', kind: 'warn' },
  approved: { key: 'staff.absence.state.approved', kind: 'accent' },
  rejected: { key: 'staff.absence.state.rejected', kind: 'error' },
  withdrawn: { key: 'staff.absence.state.withdrawn', kind: 'muted' },
  cancelled: { key: 'staff.absence.state.cancelled', kind: 'muted' },
};

/** The names of the cases of a mark (spec 003609); the text of a mark comes from the settings. */
export const MARK_NAME: Readonly<Record<string, TranslationKey>> = {
  missing_break: 'staff.mark.missingBreak',
  long_day: 'staff.mark.longDay',
  auto_end: 'staff.mark.autoEnd',
  no_approver: 'staff.mark.noApprover',
  over_balance: 'staff.mark.overBalance',
  proposal: 'staff.mark.proposal',
};

/** The status chip of a month. */
export function monthStatus(state: StaffMonthState, t: Translate): StatusChip {
  const look = MONTH_STATE[state];
  return { label: t(look.key), kind: look.kind };
}

/** The status chip of an absence or a request. */
export function absenceStatus(state: StaffAbsenceState, t: Translate): StatusChip {
  const look = ABSENCE_STATE[state];
  return { label: t(look.key), kind: look.kind };
}

/** A mark of a row: the name of its case and the optional text of the settings. */
export interface StaffMark {
  readonly name: string;
  readonly text: string;
}

/** The marks of a list of cases. A case that the page does not know gets no mark. */
export function marksOf(
  cases: readonly string[],
  hints: Readonly<Record<string, string>>,
  t: Translate,
): readonly StaffMark[] {
  return cases
    .filter((c) => c in MARK_NAME)
    .map((c) => ({ name: t(MARK_NAME[c]), text: (hints[c] ?? '').trim() }));
}

/** The sums of a day or a month: SOLL, IST and the difference. */
export function sumsText(sums: { readonly soll: number; readonly ist: number; readonly difference: number }, t: Translate): string {
  return t('staff.sums', {
    soll: hoursText(sums.soll),
    ist: hoursText(sums.ist),
    difference: signedHours(sums.difference),
  });
}

/** One day of the month view with what its row shows. */
export interface DayRow {
  readonly row: ListRow;
  readonly sub: string;
  readonly actions: readonly Action[];
  readonly entries: readonly StaffEntry[];
  readonly marks: readonly StaffMark[];
  readonly trailing: string;
}

/** The absence of a day: its kind, or the text for absent where the reader must not see the kind. */
function dayAbsence(day: StaffDay, t: Translate): readonly string[] {
  return day.absences.map((a) => {
    const name = a.kind ?? t('staff.absent');
    return Number(a.part) < 1 ? t('staff.day.half', { name }) : name;
  });
}

function entryText(entry: StaffEntry, locale: string, t: Translate): string {
  const span = entrySpan(entry, locale);
  const pause = entry.breakMinutes ? t('staff.entry.break', { minutes: entry.breakMinutes }) : '';
  return [span, pause, entry.remark ?? ''].filter(Boolean).join(' · ');
}

/** The actions of a day: a new entry, and a change and a delete of each entry. */
function dayActions(day: StaffDay, locale: string, t: Translate): readonly Action[] {
  return [
    { key: `add:${day.day}`, label: t('staff.entry.add'), icon: 'plus' },
    ...day.entries.flatMap((e): Action[] => [
      {
        key: `edit:${e.id}`,
        label: t('staff.entry.edit', { span: entrySpan(e, locale) }),
        icon: 'edit',
      },
      {
        key: `delete:${e.id}`,
        label: t('staff.entry.delete', { span: entrySpan(e, locale) }),
        icon: 'trash',
        kind: 'danger',
      },
    ]),
  ];
}

/**
 * The rows of a month: each day with SOLL, an entry, an absence or a mark. A free day
 * without an entry has no row. `writable` adds the actions of the entries.
 */
export function dayRows(
  month: StaffMonth,
  hints: Readonly<Record<string, string>>,
  locale: string,
  t: Translate,
  writable: boolean,
): readonly DayRow[] {
  return month.days
    .filter((d) => d.soll > 0 || d.entries.length > 0 || d.absences.length > 0)
    .map((d) => {
      const marks = marksOf(d.marks, hints, t);
      const meta = [
        ...d.entries.map((e) => entryText(e, locale, t)),
        ...dayAbsence(d, t),
        ...marks.map((m) => m.text).filter(Boolean),
      ];
      return {
        row: { id: d.day, title: weekdayDate(d.day, locale) },
        sub: meta.join(' · '),
        actions: writable ? dayActions(d, locale, t) : [],
        entries: d.entries,
        marks,
        trailing: sumsText(d, t),
      };
    });
}

/** The balances as facts: the time credit and the vacation of the year. */
export function balanceFacts(b: StaffBalances, locale: string, t: Translate): readonly Fact[] {
  const v = b.vacation;
  return [
    { label: t('staff.balance.credit'), value: signedHours(b.creditMinutes) },
    { label: t('staff.balance.remaining', { year: v.year }), value: daysText(v.remaining, locale) },
    { label: t('staff.balance.entitlement'), value: daysText(v.entitlement, locale) },
    { label: t('staff.balance.carryOver'), value: daysText(v.carryOver, locale) },
    { label: t('staff.balance.used'), value: daysText(v.used, locale) },
  ];
}

/** The days of an absence: `14.10.2026` or `14.10.2026 – 16.10.2026`, with the half days. */
export function absenceSpan(a: StaffAbsence, locale: string, t: Translate): string {
  const first = dayMonthYear(a.firstDay, locale);
  const span = a.firstDay === a.lastDay ? first : `${first} – ${dayMonthYear(a.lastDay, locale)}`;
  const halves = [
    a.firstHalf ? t('staff.absence.firstHalf') : '',
    a.lastHalf && a.firstDay !== a.lastDay ? t('staff.absence.lastHalf') : '',
  ].filter(Boolean);
  return halves.length ? `${span} (${halves.join(', ')})` : span;
}

/** Who may do what with the absences of a list. */
export interface AbsenceRights {
  /** The reader is the employee or sent the request: withdraw and cancel. */
  readonly own: boolean;
  /** The reader holds the staff data: change and delete an entered absence. */
  readonly manages: boolean;
  /** The reader decides on requests of other persons. */
  readonly approves: boolean;
  /** The rows name the employee (the list of an approver). */
  readonly named: boolean;
}

function absenceActions(a: StaffAbsence, rights: AbsenceRights, t: Translate): readonly Action[] {
  const requested = a.state === 'requested';
  const approved = a.state === 'approved';
  const writes = rights.own || rights.manages;
  /** An absence that a holder of the staff data entered has no decision (spec 003615). */
  const entered = approved && a.decidedBy === null && rights.manages;
  const all: readonly (Action | false)[] = [
    requested && rights.approves && { key: 'approve', label: t('staff.absence.approve'), icon: 'check' },
    requested &&
      rights.approves && { key: 'reject', label: t('staff.absence.reject'), icon: 'x', kind: 'danger' },
    requested && writes && { key: 'withdraw', label: t('staff.absence.withdraw'), icon: 'undo' },
    entered && { key: 'edit', label: t('action.edit'), icon: 'edit' },
    entered && { key: 'remove', label: t('action.delete'), icon: 'trash', kind: 'danger' },
    approved &&
      !entered &&
      writes && { key: 'cancel', label: t('staff.absence.cancel'), icon: 'x', kind: 'danger' },
    a.documentId !== null && {
      key: 'document',
      label: t('staff.document.open'),
      icon: 'file',
      route: { commands: ['/documents', a.documentId] },
    },
  ];
  return all.filter((x): x is Action => x !== false);
}

/** The rows of a list of absences and requests. */
export function absenceRows(
  absences: readonly StaffAbsence[],
  rights: AbsenceRights,
  hints: Readonly<Record<string, string>>,
  locale: string,
  t: Translate,
): readonly ListRow[] {
  return absences.map((a) => {
    const kind = a.kind ?? t('staff.absent');
    const marks = marksOf(
      [a.overBalance ? 'over_balance' : '', a.noApprover ? 'no_approver' : ''].filter(Boolean),
      hints,
      t,
    );
    return {
      id: a.id,
      title: rights.named ? `${a.name} · ${kind}` : kind,
      meta: [
        absenceSpan(a, locale, t),
        t('staff.absence.workDays', { days: daysText(a.workDays, locale) }),
        Number(a.returnedDays) > 0
          ? t('staff.absence.returned', { days: daysText(a.returnedDays, locale) })
          : '',
        a.sender ? t('staff.absence.sender', { name: a.sender }) : '',
        a.decidedBy ? t('staff.absence.decidedBy', { name: a.decidedBy }) : '',
        a.remark ?? '',
        a.reason ?? '',
        ...marks.map((m) => (m.text ? `${m.name}: ${m.text}` : m.name)),
      ].filter(Boolean),
      status: absenceStatus(a.state, t),
      actions: absenceActions(a, rights, t),
    };
  });
}

/** Who may do what with the months of a list. */
export interface MonthRights {
  /** The reader is the employee: close an open month. */
  readonly own: boolean;
  /** The reader signs off and returns the months of other persons. */
  readonly approves: boolean;
  /** The rows name the employee. */
  readonly named: boolean;
}

/** The id of a month row: the employment and the month. */
export function monthRowId(row: Pick<StaffMonthRow, 'employmentId' | 'year' | 'month'>): string {
  return `${row.employmentId}:${monthKey(row)}`;
}

/** The employment and the month of a row id of {@link monthRowId}. */
export function parseMonthRowId(id: string): (YearMonth & { readonly employmentId: string }) | null {
  const [employmentId, key] = id.split(':');
  const at = parseMonth(key);
  return at && employmentId ? { employmentId, ...at } : null;
}

/** The rows of a list of months, the newest first. */
export function monthRows(
  months: readonly StaffMonthRow[],
  rights: MonthRights,
  locale: string,
  t: Translate,
): readonly ListRow[] {
  return [...months]
    .sort((a, b) => b.year - a.year || b.month - a.month)
    .map((m) => {
      const title = monthTitle(m, locale);
      const decides = m.state === 'closed' && rights.approves;
      const all: readonly (Action | false)[] = [
        { key: 'open', label: t('staff.month.open'), icon: 'eye' },
        m.state === 'open' && rights.own && { key: 'close', label: t('staff.month.close'), icon: 'lock' },
        decides && { key: 'signOff', label: t('staff.month.signOff'), icon: 'check' },
        decides && { key: 'return', label: t('staff.month.return'), icon: 'undo' },
      ];
      const actions = all.filter((x): x is Action => x !== false);
      return {
        id: monthRowId(m),
        title: rights.named ? `${m.name} · ${title}` : title,
        meta: [sumsText(m, t)],
        status: monthStatus(m.state, t),
        actions,
      };
    });
}

/** The facts of the head of a month: its sums, who closed and who signed it. */
export function monthFacts(month: StaffMonth, locale: string, t: Translate): readonly Fact[] {
  const at = (who: string | null, when: string | null): string =>
    who ? `${who}, ${dayMonthYear(when, locale)} ${clock(when, locale)}` : '';
  return [
    { label: t('staff.month.soll'), value: hoursText(month.soll) },
    { label: t('staff.month.ist'), value: hoursText(month.ist) },
    { label: t('staff.month.difference'), value: signedHours(month.difference) },
    { label: t('staff.balance.credit'), value: signedHours(month.balances.creditMinutes) },
    {
      label: t('staff.balance.remaining', { year: month.balances.vacation.year }),
      value: daysText(month.balances.vacation.remaining, locale),
    },
    { label: t('staff.month.closedBy'), value: at(month.closedBy, month.closedAt) },
    { label: t('staff.month.signedBy'), value: at(month.signedBy, month.signedAt) },
    { label: t('staff.month.returnReason'), value: month.state === 'open' ? (month.reason ?? '') : '' },
  ].filter((f) => f.value !== '');
}

/** The rows of the employments of the view Employees. */
export function employmentRows(
  employments: readonly StaffEmployment[],
  locale: string,
  t: Translate,
): readonly ListRow[] {
  return employments.map((e) => ({
    id: e.id,
    title: e.name || t('staff.employee.erased'),
    meta: [employmentSpan(e, locale, t)],
    status: e.active
      ? undefined
      : { label: t('staff.employee.inactive'), kind: 'muted' as const },
  }));
}

/** "seit 01.01.2026" or "01.01.2026 – 31.12.2026". */
export function employmentSpan(e: StaffEmployment, locale: string, t: Translate): string {
  const start = dayMonthYear(e.startsOn, locale);
  return e.endsOn
    ? `${start} – ${dayMonthYear(e.endsOn, locale)}`
    : t('staff.employee.since', { date: start });
}

const WEEKDAYS: readonly TranslationKey[] = [
  'staff.weekday.mon',
  'staff.weekday.tue',
  'staff.weekday.wed',
  'staff.weekday.thu',
  'staff.weekday.fri',
  'staff.weekday.sat',
  'staff.weekday.sun',
];

/** The keys of the seven SOLL fields of a value set form, Monday first. */
export const SOLL_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'] as const;

/** The label of a weekday of the value set form. */
export function weekdayLabel(index: number, t: Translate): string {
  return t(WEEKDAYS[index]);
}

/** The rows of the value sets of an employment, the newest first. */
export function valueSetRows(
  sets: readonly StaffValueSet[],
  locale: string,
  t: Translate,
): readonly ListRow[] {
  return [...sets]
    .sort((a, b) => b.validFrom.localeCompare(a.validFrom))
    .map((s) => ({
      id: s.id,
      title: t('staff.valueSet.from', { date: dayMonthYear(s.validFrom, locale) }),
      meta: [
        s.sollMinutes
          .map((m, i) => (m > 0 ? `${weekdayLabel(i, t)} ${hoursText(m)}` : ''))
          .filter(Boolean)
          .join(' · '),
        t('staff.valueSet.vacation', { days: daysText(s.vacationDays, locale) }),
      ].filter(Boolean),
      actions: [
        { key: 'edit', label: t('action.edit'), icon: 'edit' as const },
        ...(sets.length > 1
          ? [{ key: 'remove', label: t('action.delete'), icon: 'trash' as const, kind: 'danger' as const }]
          : []),
      ],
    }));
}

function valuesMeta(
  v: Pick<StaffStartValue, 'creditMinutes' | 'vacationDays'>,
  locale: string,
  t: Translate,
): string {
  return t('staff.values.meta', {
    credit: signedHours(v.creditMinutes),
    days: daysText(v.vacationDays, locale),
  });
}

/** The rows of the start values of an employment. */
export function startValueRows(
  values: readonly StaffStartValue[],
  locale: string,
  t: Translate,
): readonly ListRow[] {
  return values.map((v) => ({
    id: v.id,
    title: dayMonthYear(v.onDate, locale),
    meta: [valuesMeta(v, locale, t)],
    actions: [
      { key: 'edit', label: t('action.edit'), icon: 'edit' as const },
      { key: 'remove', label: t('action.delete'), icon: 'trash' as const, kind: 'danger' as const },
    ],
  }));
}

/** The rows of the corrections of an employment; a correction never changes. */
export function correctionRows(
  corrections: readonly StaffCorrection[],
  locale: string,
  t: Translate,
): readonly ListRow[] {
  return corrections.map((c) => ({
    id: c.id,
    title: dayMonthYear(c.onDate, locale),
    meta: [valuesMeta(c, locale, t), c.reason],
  }));
}

/** Today as `YYYY-MM-DD` in the zone of the browser. */
export function today(now: Date): string {
  return isoDay(now);
}
