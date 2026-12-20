/**
 * Pure helpers of the page Personal (spec 003632): the texts of times and days, the states,
 * the marks, and what the calendar screen of the kit shows: the summary of a day, the bands
 * of the absences, the blocks of the time entries, the rows of a year and of the employees.
 */
import type {
  StaffAbsence,
  StaffAbsenceState,
  StaffDay,
  StaffEffect,
  StaffEmployment,
  StaffEntry,
  StaffKind,
  StaffMonth,
  StaffMonthRow,
  StaffMonthState,
  StaffValueSet,
} from '@core/api/staff.service';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import { kitView } from '@core/kit/kit-names';
import { clock, dayMonthYear, isoDay, monthYear } from '@shared/date-format';
import type { IconName, StatusChip } from '@stupa-makers/ui-kit';
import {
  type CalendarEntry,
  type CalendarRow,
  type CalendarTone,
  type DaySummary,
  type EntryLook,
  type LegendItem,
  type RowsColumn,
  monthDays,
  weekdayName,
} from '@stupa-makers/ui-kit/views/calendar';
import { eachMonthOfInterval } from 'date-fns/eachMonthOfInterval';
import { endOfMonth } from 'date-fns/endOfMonth';
import { format } from 'date-fns/format';
import { isValid } from 'date-fns/isValid';
import { parseISO } from 'date-fns/parseISO';
import { subMonths } from 'date-fns/subMonths';

/** The levels of the page (spec 003647). */
export type StaffView = 'week' | 'month' | 'year';
const VIEWS: readonly StaffView[] = ['week', 'month', 'year'];

/** The value of `person` for all employees (spec 003647). */
export const ALL = 'all';

/** What the address holds: the level, the chosen day and the person (spec 003647). */
export interface StaffAddress {
  readonly view: StaffView;
  readonly day: string;
  /** `all`, the id of an employment, or empty for the own data. */
  readonly person: string;
}

/** The address from its query parameters; a missing or wrong value gives the default. */
export function readAddress(
  params: { get(name: string): string | null },
  today: string,
): StaffAddress {
  const view = params.get('view') as StaffView | null;
  const day = params.get('day') ?? '';
  return {
    view: view && VIEWS.includes(view) ? view : 'month',
    day: /^\d{4}-\d{2}-\d{2}$/.test(day) && isValid(parseISO(day)) ? day : today,
    person: params.get('person') ?? '',
  };
}

/** The query parameters of an address; the own data has no `person`. */
export function addressParams(address: StaffAddress): Readonly<Record<string, string>> {
  return {
    view: address.view,
    day: address.day,
    ...(address.person ? { person: address.person } : {}),
  };
}

/** A month of a year, the month from 1 to 12 as the API counts it. */
export interface YearMonth {
  readonly year: number;
  readonly month: number;
}

/** The month of a day `YYYY-MM-DD`. */
export function monthOfDay(day: string): YearMonth {
  return { year: Number(day.slice(0, 4)), month: Number(day.slice(5, 7)) };
}

/** The key of a month: `2026-03`. */
export function monthKey(at: YearMonth): string {
  return `${at.year}-${String(at.month).padStart(2, '0')}`;
}

/** The first day of a month: `2026-03-01`. */
export function firstDay(at: YearMonth): string {
  return `${monthKey(at)}-01`;
}

/** The last day of a month: `2026-03-31`. */
export function lastDay(at: YearMonth): string {
  return isoDay(endOfMonth(parseISO(firstDay(at))));
}

/** The months that a span of days touches, the earliest first. */
export function monthsBetween(from: string, to: string): readonly YearMonth[] {
  return eachMonthOfInterval({ start: parseISO(from), end: parseISO(to) }).map((d) =>
    monthOfDay(isoDay(d)),
  );
}

/** The twelve months of a year. */
export function monthsOfYear(year: number): readonly YearMonth[] {
  return Array.from({ length: 12 }, (_, i) => ({ year, month: i + 1 }));
}

/** The month of a day and the two months before it, the earliest first (spec 003644). */
export function threeMonths(day: string): readonly YearMonth[] {
  const at = parseISO(firstDay(monthOfDay(day)));
  return [2, 1, 0].map((back) => monthOfDay(isoDay(subMonths(at, back))));
}

/** "Oktober 2026". */
export function monthTitle(at: YearMonth, locale: string): string {
  return monthYear(firstDay(at), locale);
}

/** "Oktober": the name of a month without its year. */
export function monthName(at: YearMonth, locale: string): string {
  return new Intl.DateTimeFormat(locale, { month: 'long' }).format(parseISO(firstDay(at)));
}

const MINUS = '−';

/** Minutes as hours and minutes: `8:05`. */
export function hoursText(minutes: number): string {
  const abs = Math.abs(minutes);
  const text = `${Math.floor(abs / 60)}:${String(abs % 60).padStart(2, '0')}`;
  return minutes < 0 ? `${MINUS}${text}` : text;
}

/** Minutes with their sign: `+0:30`, `−1:15`, `±0:00`. */
export function signedHours(minutes: number): string {
  if (minutes === 0) return '±0:00';
  return minutes > 0 ? `+${hoursText(minutes)}` : hoursText(minutes);
}

/** The tone of a difference: more is accent, less is warn. */
export function deltaTone(minutes: number): CalendarTone {
  if (minutes === 0) return 'neutral';
  return minutes > 0 ? 'accent' : 'warn';
}

/** A number of days in the number format of the locale: `12,5`. */
export function daysText(days: string | number, locale: string): string {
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

/** The moment of a day and a clock time in the zone of the browser, as ISO text. */
export function momentOf(day: string, time: string): string {
  return new Date(`${day}T${time}:00`).toISOString();
}

/** The span of an entry: `08:00 – 16:30`, or `08:00 –` while it runs. */
export function entrySpan(entry: StaffEntry, locale: string): string {
  const begin = clock(entry.beginsAt, locale);
  return entry.endsAt ? `${begin} – ${clock(entry.endsAt, locale)}` : `${begin} –`;
}

const MONTH_STATE: Readonly<
  Record<StaffMonthState, { readonly key: TranslationKey; readonly tone: CalendarTone }>
> = {
  open: { key: 'staff.month.state.open', tone: 'neutral' },
  closed: { key: 'staff.month.state.closed', tone: 'warn' },
  signed_off: { key: 'staff.month.state.signedOff', tone: 'accent' },
};

/** The state of a month as text with its tone. */
export function monthState(
  state: StaffMonthState,
  t: Translate,
): { readonly text: string; readonly tone: CalendarTone } {
  const look = MONTH_STATE[state];
  return { text: t(look.key), tone: look.tone };
}

const ABSENCE_STATE: Readonly<
  Record<StaffAbsenceState, { readonly key: TranslationKey; readonly kind: StatusChip['kind'] }>
> = {
  requested: { key: 'staff.absence.state.requested', kind: 'warn' },
  approved: { key: 'staff.absence.state.approved', kind: 'accent' },
  rejected: { key: 'staff.absence.state.rejected', kind: 'error' },
  withdrawn: { key: 'staff.absence.state.withdrawn', kind: 'muted' },
  cancelled: { key: 'staff.absence.state.cancelled', kind: 'muted' },
};

/** The state of an absence or a request as a status text. */
export function absenceStatus(state: StaffAbsenceState, t: Translate): StatusChip {
  const look = ABSENCE_STATE[state];
  return { label: t(look.key), kind: look.kind };
}

/** A mark: an icon with its name, and the text of the settings when it has one (spec 003609). */
export interface StaffMark {
  readonly icon: IconName;
  readonly label: string;
  readonly text: string;
}

const MARKS: Readonly<Record<string, { readonly key: TranslationKey; readonly icon: IconName }>> = {
  missing_break: { key: 'staff.mark.missingBreak', icon: 'alert' },
  long_day: { key: 'staff.mark.longDay', icon: 'clock' },
  auto_end: { key: 'staff.mark.autoEnd', icon: 'power' },
  no_approver: { key: 'staff.mark.noApprover', icon: 'alert' },
  over_balance: { key: 'staff.mark.overBalance', icon: 'alert' },
  proposal: { key: 'staff.mark.proposal', icon: 'info' },
};

/** The name of each case, in the order of the settings (spec 003636). */
export const MARK_NAME: Readonly<Record<string, TranslationKey>> = Object.fromEntries(
  Object.entries(MARKS).map(([key, mark]) => [key, mark.key]),
);

/** The marks of a list of cases. A case that the page does not know gets no mark. */
export function marksOf(
  cases: readonly string[],
  hints: Readonly<Record<string, string>>,
  t: Translate,
): readonly StaffMark[] {
  return cases
    .filter((c) => c in MARKS)
    .map((c) => ({ icon: MARKS[c].icon, label: t(MARKS[c].key), text: (hints[c] ?? '').trim() }));
}

/** The cases of a request or a month that waits: beyond the balance, nobody decides. */
export function waitCases(item: {
  readonly overBalance?: boolean;
  readonly noApprover: boolean;
}): readonly string[] {
  return [item.overBalance ? 'over_balance' : '', item.noApprover ? 'no_approver' : ''].filter(
    Boolean,
  );
}

/** The days of an absence: `14.10.2026` or `14.10.2026 – 16.10.2026`. */
export function absenceSpan(
  a: Pick<StaffAbsence, 'firstDay' | 'lastDay'>,
  locale: string,
): string {
  const first = dayMonthYear(a.firstDay, locale);
  return a.firstDay === a.lastDay ? first : `${first} – ${dayMonthYear(a.lastDay, locale)}`;
}

/** The name of the kind of an absence, or the text for absent where the reader must not see it. */
export function kindName(a: { readonly kind: string | null }, t: Translate): string {
  return a.kind ?? t('staff.absent');
}

const EFFECT_TONE: Readonly<Record<StaffEffect, CalendarTone>> = {
  vacation: 'accent',
  time_off: 'warn',
  ist_equals_soll: 'neutral',
  none: 'neutral',
};

/** The tone of an absence from the effect of its kind (spec 003637); neutral without a kind. */
export function toneOf(kindId: string | null, kinds: readonly StaffKind[]): CalendarTone {
  const kind = kinds.find((k) => k.id === kindId);
  return kind ? EFFECT_TONE[kind.effect] : 'neutral';
}

const BAND = 'absence:';
const BLOCK = 'entry:';

/** The id of an absence from the id of its band, or null for a different entry. */
export function absenceIdOf(entryId: string): string | null {
  return entryId.startsWith(BAND) ? entryId.slice(BAND.length) : null;
}

/** The id of a time entry from the id of its block, or null for a different entry. */
export function entryIdOf(entryId: string): string | null {
  return entryId.startsWith(BLOCK) ? entryId.slice(BLOCK.length) : null;
}

const plain = (
  id: string,
  title: string,
  startsOn: string,
  endsOn: string,
  look: EntryLook,
): CalendarEntry =>
  kitView<CalendarEntry>({
    kind: 'plain',
    id,
    title,
    startsOn,
    endsOn,
    startTime: null,
    endTime: null,
    place: null,
    source: null,
    teamIds: [],
    mine: false,
    myAnswer: null,
    look,
  });

/**
 * The bands of the absences (spec 003637): one per requested or approved absence, also of one
 * day. A requested one is dashed and names its state.
 */
export function bandsOf(
  absences: readonly StaffAbsence[],
  kinds: readonly StaffKind[],
  t: Translate,
): readonly CalendarEntry[] {
  return absences
    .filter((a) => a.state === 'requested' || a.state === 'approved')
    .map((a) => {
      const name = kindName(a, t);
      const pending = a.state === 'requested';
      const state = t('staff.absence.state.requested');
      return plain(
        `${BAND}${a.id}`,
        pending ? `${name} · ${state}` : name,
        a.firstDay,
        a.lastDay,
        { tone: toneOf(a.kindId, kinds), band: true, pending, ...(pending ? { kindText: state } : {}) },
      );
    });
}

const clockTime = (at: Date): string => format(at, 'HH:mm:ss');

/**
 * The blocks of the time entries of the week view (spec 003638): from the begin to the end in
 * the column of the day of the begin. An open entry ends now, an entry over midnight at the
 * end of its day.
 */
export function blocksOf(
  days: readonly StaffDay[],
  now: Date,
  t: Translate,
): readonly CalendarEntry[] {
  return days.flatMap((d) =>
    d.entries.map((e): CalendarEntry => {
      const begin = parseISO(e.beginsAt);
      const end = e.endsAt ? parseISO(e.endsAt) : now;
      const sameDay = isoDay(end) === d.day;
      return {
        ...plain(`${BLOCK}${e.id}`, t('staff.entry.title'), d.day, d.day, { tone: 'accent' }),
        startTime: clockTime(begin),
        endTime: sameDay && end > begin ? clockTime(end) : '23:59:59',
      };
    }),
  );
}

/** What a reader sees of a day: with `sums` the summary, without it only the name and the surface. */
export function summaryOf(
  day: StaffDay,
  today: string,
  sums: boolean,
  hints: Readonly<Record<string, string>>,
  locale: string,
  t: Translate,
): DaySummary {
  const open = day.entries.find((e) => e.endsAt === null);
  const shown = sums && day.day <= today && (day.soll > 0 || day.entries.length > 0);
  const value = open ? clock(open.beginsAt, locale) : hoursText(day.ist);
  return {
    day: day.day,
    value: shown ? value : '',
    valueLabel: t(open ? 'staff.field.begin' : 'staff.month.ist'),
    ratio: shown && day.soll > 0 ? Math.min(day.ist / day.soll, 1) : null,
    target: sums && day.soll > 0 ? hoursText(day.soll) : '',
    targetLabel: t('staff.month.soll'),
    delta: shown && !open ? signedHours(day.difference) : '',
    deltaLabel: t('staff.month.difference'),
    deltaTone: deltaTone(day.difference),
    marks: sums ? marksOf(day.marks, hints, t).map((m) => ({ icon: m.icon, label: m.label })) : [],
    note: day.freeName ?? '',
    off: day.soll === 0,
  };
}

/** The legend (spec 003637): each kind that the span uses, the requested look, a day without SOLL. */
export function legendOf(
  absences: readonly StaffAbsence[],
  kinds: readonly StaffKind[],
  from: string,
  to: string,
  t: Translate,
): readonly LegendItem[] {
  const shown = absences.filter(
    (a) =>
      (a.state === 'requested' || a.state === 'approved') && a.firstDay <= to && a.lastDay >= from,
  );
  const names = [...new Map(shown.map((a) => [kindName(a, t), toneOf(a.kindId, kinds)]))];
  return [
    ...names.map(([label, tone]): LegendItem => ({ label, look: { tone, band: true } })),
    { label: t('staff.absence.state.requested'), look: { tone: 'accent', pending: true } },
    { label: t('staff.legend.off'), look: 'off' },
  ];
}

/** The days of a month for a row, with the second surface for a day without SOLL. */
function rowDays(at: YearMonth, month: StaffMonth | undefined, now: Date): CalendarRow['days'] {
  const soll = new Map((month?.days ?? []).map((d) => [d.day, d.soll]));
  return monthDays({ year: at.year, month: at.month - 1 }, now).map((d) => ({
    ...d,
    off: soll.get(d.iso) === 0,
  }));
}

/** A month is over: today is after its last day. */
export function isOver(at: YearMonth, today: string): boolean {
  return lastDay(at) < today;
}

/** The columns of the year: the days 1 to 31. */
export const YEAR_COLUMNS: readonly RowsColumn[] = Array.from({ length: 31 }, (_, i) => ({
  key: String(i + 1),
  label: String(i + 1),
}));

/**
 * The twelve rows of a year (spec 003639, 003642): the days, the bands, the state of the month
 * at the row end, its mark, and the close for an open month that is over.
 */
export function yearRows(options: {
  readonly year: number;
  readonly months: readonly StaffMonth[];
  readonly bands: readonly CalendarEntry[];
  readonly now: Date;
  readonly closes: boolean;
  readonly hints: Readonly<Record<string, string>>;
  readonly locale: string;
  readonly t: Translate;
}): readonly CalendarRow[] {
  const { year, months, bands, now, t } = options;
  const today = isoDay(now);
  return monthsOfYear(year).map((at): CalendarRow => {
    const month = months.find((m) => m.year === at.year && m.month === at.month);
    const first = firstDay(at);
    const last = lastDay(at);
    const closes = options.closes && month?.state === 'open' && isOver(at, today);
    return {
      key: monthKey(at),
      title: monthName(at, options.locale),
      opens: true,
      current: first <= today && today <= last,
      days: rowDays(at, month, now),
      entries: bands.filter((b) => b.startsOn <= last && b.endsOn >= first),
      ...(month ? { state: monthState(month.state, t) } : {}),
      marks: marksOf(month?.noApprover ? ['no_approver'] : [], options.hints, t).map((m) => ({
        icon: m.icon,
        label: m.label,
      })),
      ...(closes ? { action: { key: 'close', label: t('staff.month.close') } } : {}),
    };
  });
}

/** The columns of a span of days: the day with its weekday (spec 003644). */
export function dayColumns(days: readonly string[], locale: string): readonly RowsColumn[] {
  return days.map((iso) => ({
    key: iso,
    label: String(Number(iso.slice(8))),
    sub: weekdayName(iso, locale),
  }));
}

/** The value set of an employment that is valid on a day (spec 003604). */
export function valueSetAt(
  sets: readonly StaffValueSet[],
  day: string,
): StaffValueSet | undefined {
  return [...sets]
    .sort((a, b) => b.validFrom.localeCompare(a.validFrom))
    .find((s) => s.validFrom <= day);
}

/** One employee of the view of all employees, with what the rows and the table read. */
export interface EmployeeData {
  readonly employment: StaffEmployment;
  readonly months: readonly StaffMonth[];
  readonly absences: readonly StaffAbsence[];
  readonly table: readonly StaffMonthRow[];
  /** The SOLL of a week in minutes, for a manager; null for each other reader. */
  readonly weekSoll: number | null;
}

/** The name of an employee; a deleted account has none. */
export function employeeName(e: Pick<StaffEmployment, 'name'>, t: Translate): string {
  return e.name || t('staff.employee.erased');
}

/** The rows of the employees over a span of days (spec 003644): the name, the bands, the days. */
export function personRows(options: {
  readonly employees: readonly EmployeeData[];
  readonly days: readonly string[];
  readonly kinds: readonly StaffKind[];
  readonly now: Date;
  readonly t: Translate;
}): readonly CalendarRow[] {
  const { days, now, t } = options;
  const today = isoDay(now);
  const from = days[0] ?? today;
  const to = days[days.length - 1] ?? today;
  return options.employees.map((e): CalendarRow => {
    const soll = new Map(e.months.flatMap((m) => m.days.map((d) => [d.day, d.soll] as const)));
    const name = employeeName(e.employment, t);
    return {
      key: e.employment.id,
      title: name,
      ...(e.weekSoll === null
        ? {}
        : { sub: t('staff.row.weekSoll', { hours: hoursText(e.weekSoll) }) }),
      avatar: { name, principalId: e.employment.principalId },
      opens: true,
      days: days.map((iso) => ({
        iso,
        day: Number(iso.slice(8)),
        inMonth: true,
        isToday: iso === today,
        off: soll.get(iso) === 0,
      })),
      entries: bandsOf(e.absences, options.kinds, t).filter(
        (b) => b.startsOn <= to && b.endsOn >= from,
      ),
    };
  });
}

/** One cell of the table of the months: the state and the difference, or nothing (spec 003644). */
export interface MonthCell {
  readonly at: YearMonth;
  readonly state: { readonly text: string; readonly tone: CalendarTone } | null;
  readonly difference: string;
}

/** One row of the table of the months: an employee and a cell per month. */
export interface MonthTableRow {
  readonly id: string;
  readonly name: string;
  readonly cells: readonly MonthCell[];
}

/**
 * The rows of the table of the months (spec 003644). The difference of the month of today
 * counts the days before today only, where the page has the days of that month.
 */
export function monthTable(
  employees: readonly EmployeeData[],
  months: readonly YearMonth[],
  today: string,
  t: Translate,
): readonly MonthTableRow[] {
  return employees.map((e) => ({
    id: e.employment.id,
    name: employeeName(e.employment, t),
    cells: months.map((at): MonthCell => {
      const row = e.table.find((m) => m.year === at.year && m.month === at.month);
      const days = e.months.find((m) => m.year === at.year && m.month === at.month);
      const difference = days ? monthSums(days, today).difference : (row?.difference ?? 0);
      return {
        at,
        state: row ? monthState(row.state, t) : null,
        difference: row ? signedHours(difference) : '',
      };
    }),
  }));
}

/**
 * The sums of the block Month (spec 003640): in the month of today the SOLL and the difference
 * count the days before today only.
 */
export function monthSums(
  month: StaffMonth,
  today: string,
): { readonly ist: number; readonly soll: number; readonly difference: number; readonly running: boolean } {
  const running = monthKey(month) === today.slice(0, 7);
  if (!running) return { ist: month.ist, soll: month.soll, difference: month.difference, running };
  const before = month.days.filter((d) => d.day < today);
  return {
    ist: month.ist,
    soll: before.reduce((sum, d) => sum + d.soll, 0),
    difference: before.reduce((sum, d) => sum + d.difference, 0),
    running,
  };
}

/** The work days of the requested absences of a year whose kind lowers the vacation (spec 003641). */
export function requestedDays(
  absences: readonly StaffAbsence[],
  kinds: readonly StaffKind[],
): number {
  return absences
    .filter(
      (a) =>
        a.state === 'requested' && kinds.find((k) => k.id === a.kindId)?.effect === 'vacation',
    )
    .reduce((sum, a) => sum + Number(a.workDays), 0);
}

/** The tone of the calendar as the kind of a status text. */
export function statusOf(state: {
  readonly text: string;
  readonly tone: CalendarTone;
}): StatusChip {
  return { label: state.text, kind: state.tone };
}

/** The first day of a month, or the chosen day while it is in that month. */
export function dayIn(at: YearMonth, chosen: string): string {
  return chosen.startsWith(monthKey(at)) ? chosen : firstDay(at);
}

/** A month from its key `2026-03`. */
export function monthOfKey(key: string): YearMonth {
  return { year: Number(key.slice(0, 4)), month: Number(key.slice(5, 7)) };
}
