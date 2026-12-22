/**
 * Demo data of the feature Personal for the mock API (dev builds only): six employees with
 * time entries, absences and months around today, the queue of an approver, the values of an
 * employment and the settings. The interceptor loads this module on first use, so it stays
 * out of the initial bundle.
 *
 * `localStorage['mockStaffRole']` picks who the person is: `employee` (default) has only the
 * own employment, `approver` has it and decides on the requests of the others, `manager` has
 * no employment and holds the staff data.
 */
import { signal } from '@angular/core';
import { isoDay } from '@shared/date-format';
import { addDays } from 'date-fns/addDays';
import { eachDayOfInterval } from 'date-fns/eachDayOfInterval';
import { endOfMonth } from 'date-fns/endOfMonth';
import { getISODay } from 'date-fns/getISODay';
import { parseISO } from 'date-fns/parseISO';
import { subMonths } from 'date-fns/subMonths';
import type {
  StaffAbsence,
  StaffAbsenceIn,
  StaffAbsenceState,
  StaffBalances,
  StaffCorrection,
  StaffDay,
  StaffEffect,
  StaffEmployment,
  StaffEmploymentDetail,
  StaffEntry,
  StaffEntryIn,
  StaffFreeDay,
  StaffKind,
  StaffMe,
  StaffMonth,
  StaffMonthRow,
  StaffMonthState,
  StaffPreview,
  StaffSettings,
  StaffStartValue,
  StaffValueSet,
} from './staff.service';

/** The answer of a mock route: the status and the body. */
export interface MockStaffReply {
  readonly status: number;
  readonly body: unknown;
}

/** Who the mock person is. */
export type MockStaffRole = 'employee' | 'approver' | 'manager';

/** The role of `localStorage['mockStaffRole']`; a blocked storage gives the employee. */
export function mockStaffRole(): MockStaffRole {
  try {
    const stored = localStorage.getItem('mockStaffRole');
    return stored === 'approver' || stored === 'manager' ? stored : 'employee';
  } catch {
    return 'employee';
  }
}

interface Person extends StaffEmployment {
  readonly valueSets: readonly StaffValueSet[];
  readonly startValues: readonly StaffStartValue[];
  readonly corrections: readonly StaffCorrection[];
  /** The confirmed entitlement of a year; a year without one takes the value set. */
  readonly entitlements: Readonly<Record<number, string>>;
  /** The years whose entitlement is a proposal (spec 003617). */
  readonly proposals: readonly number[];
  readonly carryOver: number;
}

interface Entry extends StaffEntry {
  readonly employmentId: string;
}

interface MonthMark {
  readonly state: StaffMonthState;
  readonly reason: string | null;
}

interface State {
  readonly people: readonly Person[];
  readonly entries: readonly Entry[];
  readonly absences: readonly StaffAbsence[];
  readonly months: Readonly<Record<string, MonthMark>>;
  readonly kinds: readonly StaffKind[];
  readonly freeDays: readonly StaffFreeDay[];
  readonly settings: StaffSettings;
  readonly serial: number;
}

const OWN = 'e0000000-0000-0000-0000-000000000006';
const ME_NAME = 'Dana Meier';
const KIND_VACATION = 'k0000000-0000-0000-0000-000000000001';
const KIND_TIME_OFF = 'k0000000-0000-0000-0000-000000000002';
const KIND_SICK = 'k0000000-0000-0000-0000-000000000003';

const KINDS: readonly StaffKind[] = [
  { id: KIND_VACATION, name: 'Urlaub', effect: 'vacation', needsDecision: true, active: true },
  { id: KIND_TIME_OFF, name: 'Zeitausgleich', effect: 'time_off', needsDecision: true, active: true },
  { id: KIND_SICK, name: 'Krankheit', effect: 'ist_equals_soll', needsDecision: false, active: true },
  { id: 'k0000000-0000-0000-0000-000000000004', name: 'Dienstreise', effect: 'ist_equals_soll', needsDecision: true, active: false },
];

const SETTINGS: StaffSettings = {
  region: 'DE-BW',
  firstWork: 360,
  firstBreak: 30,
  secondWork: 540,
  secondBreak: 45,
  dayWork: 600,
  retentionYears: 2,
  hints: {
    missing_break: 'Bitte trage die Pause nach.',
    over_balance: 'Der Antrag geht über den Resturlaub hinaus.',
  },
};

const REGIONS: readonly string[] = ['DE-BW', 'DE-BY', 'DE-NW'];

const FREE: readonly (readonly [string, string])[] = [
  ['01-01', 'Neujahr'],
  ['01-06', 'Heilige Drei Könige'],
  ['05-01', 'Tag der Arbeit'],
  ['10-03', 'Tag der Deutschen Einheit'],
  ['11-01', 'Allerheiligen'],
  ['12-25', '1. Weihnachtstag'],
  ['12-26', '2. Weihnachtstag'],
];

const WEEK = (hours: number): readonly number[] => [
  ...Array.from({ length: 5 }, () => (hours * 60) / 5),
  0,
  0,
];

function person(
  n: number,
  name: string,
  hours: number,
  startsOn: string,
  more: Partial<Person> = {},
): Person {
  const id = `e0000000-0000-0000-0000-00000000000${n}`;
  return {
    id,
    principalId: `p0000000-0000-0000-0000-00000000000${n === 6 ? 1 : n + 1}`,
    name,
    active: true,
    startsOn,
    endsOn: null,
    valueSets: [{ id: `v-${n}`, validFrom: startsOn, sollMinutes: WEEK(hours), vacationDays: '30.0' }],
    startValues: [{ id: `s-${n}`, onDate: startsOn, creditMinutes: 60 * n, vacationDays: '0.0' }],
    corrections: [],
    entitlements: {},
    proposals: [],
    carryOver: n % 3,
    ...more,
  };
}

const iso = (at: Date, days = 0): string => isoDay(addDays(at, days));
const moment = (day: string, time: string): string => new Date(`${day}T${time}:00`).toISOString();
const ym = (day: string): string => day.slice(0, 7);
const pad = (n: number): string => String(n).padStart(2, '0');
const clockOf = (minutes: number): string => `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`;

/** A small number from a text, the same on each run. */
const hash = (text: string): number =>
  [...text].reduce((sum, ch) => (sum * 31 + ch.charCodeAt(0)) % 9973, 7);

function seedAbsence(
  n: number,
  p: Person,
  kindId: string,
  first: string,
  last: string,
  state: StaffAbsenceState,
  more: Partial<StaffAbsence> = {},
): StaffAbsence {
  const kind = KINDS.find((k) => k.id === kindId) as StaffKind;
  const decided = state === 'approved' && kind.needsDecision;
  return {
    id: `a0000000-0000-0000-0000-0000000000${pad(n)}`,
    employmentId: p.id,
    name: p.name,
    kindId,
    kind: kind.name,
    firstDay: first,
    lastDay: last,
    firstHalf: false,
    lastHalf: false,
    remark: null,
    certificate: kind.needsDecision ? null : false,
    state,
    workDays: '0.0',
    returnedDays: '0.0',
    overBalance: false,
    noApprover: false,
    decidedBy: decided || state === 'rejected' ? 'Paul Richter' : null,
    decidedAt: decided || state === 'rejected' ? moment(first, '09:00') : null,
    reason: null,
    sender: kind.needsDecision ? p.name : null,
    documentId: null,
    vacationAfter: null,
    creditAfter: null,
    ...more,
  };
}

function seed(now: Date): State {
  const year = now.getFullYear() - 1;
  const start = `${year}-01-01`;
  const people: readonly Person[] = [
    person(1, 'Jonas Muster', 40, start),
    person(2, 'Mira Vogel', 20, start),
    person(3, 'Tarek Demir', 20, start),
    person(4, 'Lena Hoffmann', 30, `${year + 1}-04-01`, { proposals: [year + 1], entitlements: { [year + 1]: '22.5' } }),
    person(5, 'Paul Richter', 40, start),
    person(6, ME_NAME, 36, start, {
      corrections: [
        { id: 'c-1', onDate: `${year + 1}-02-01`, creditMinutes: 120, vacationDays: '0.0', reason: 'Nachtrag aus dem Vorjahr' },
      ],
    }),
    person(7, 'Selin Aksoy', 20, start, { endsOn: `${year}-12-31`, active: false }),
  ];
  const [jonas, mira, tarek, lena, paul, own] = people;
  const absences: readonly StaffAbsence[] = [
    seedAbsence(1, own, KIND_VACATION, iso(now, -40), iso(now, -36), 'approved'),
    seedAbsence(2, own, KIND_VACATION, iso(now, 10), iso(now, 21), 'requested'),
    seedAbsence(3, own, KIND_SICK, iso(now, -12), iso(now, -11), 'approved'),
    seedAbsence(4, own, KIND_TIME_OFF, iso(now, -20), iso(now, -20), 'rejected', {
      reason: 'An diesem Tag fehlen schon zwei Personen.',
    }),
    seedAbsence(5, jonas, KIND_VACATION, iso(now, 4), iso(now, 6), 'approved'),
    seedAbsence(6, jonas, KIND_VACATION, iso(now, 10), iso(now, 21), 'requested'),
    seedAbsence(7, mira, KIND_TIME_OFF, iso(now, 5), iso(now, 5), 'requested'),
    seedAbsence(8, mira, KIND_VACATION, iso(now, -16), iso(now, -15), 'approved'),
    seedAbsence(9, tarek, KIND_VACATION, iso(now, -4), iso(now, 1), 'approved'),
    seedAbsence(10, lena, KIND_SICK, iso(now, -3), iso(now, 0), 'approved'),
    seedAbsence(11, paul, KIND_VACATION, iso(now, 10), iso(now, 14), 'approved'),
  ];
  const last = ym(isoDay(subMonths(now, 1)));
  const base: State = {
    people,
    entries: [],
    absences,
    months: {
      [`${jonas.id}:${last}`]: { state: 'closed', reason: null },
      [`${tarek.id}:${last}`]: { state: 'closed', reason: null },
      [`${mira.id}:${last}`]: { state: 'signed_off', reason: null },
      [`${paul.id}:${last}`]: { state: 'signed_off', reason: null },
      [`${own.id}:${last}`]: { state: 'open', reason: 'Bitte den letzten Freitag prüfen.' },
    },
    kinds: KINDS,
    freeDays: [year, year + 1, year + 2].flatMap((y) =>
      FREE.map(([day, name]) => ({ id: `f-${y}-${day}`, date: `${y}-${day}`, name, half: false })),
    ),
    settings: SETTINGS,
    serial: 100,
  };
  return { ...base, entries: seedEntries(base, now) };
}

/** A worked day for each day with a SOLL before today, and the running entry of the own day. */
function seedEntries(state: State, now: Date): readonly Entry[] {
  const today = isoDay(now);
  return state.people.flatMap((p) =>
    eachDayOfInterval({ start: parseISO(p.startsOn), end: addDays(now, -1) })
      .map((d) => isoDay(d))
      .filter((day) => sollOf(state, p, day) > 0 && !creditedPart(state, p.id, day))
      .flatMap((day): readonly Entry[] => {
        const soll = sollOf(state, p, day);
        const h = hash(`${p.id}${day}`);
        const ago = Math.round((parseISO(today).getTime() - parseISO(day).getTime()) / 86_400_000);
        const special = p.id === OWN ? ago : 0;
        const pause = soll > 360 && special !== 3 ? 30 : 0;
        const begin = 480 + (h % 5) * 5;
        const end = begin + soll + pause + ((h % 5) - 2) * 15 + (special === 5 ? 180 : 0);
        const one = (n: number, from: number, to: number, breakMinutes: number): Entry => ({
          id: `t-${p.id.slice(-1)}-${day}-${n}`,
          employmentId: p.id,
          day,
          beginsAt: moment(day, clockOf(from)),
          endsAt: moment(day, clockOf(to)),
          breakMinutes,
          remark: null,
          autoEnd: special === 5,
        });
        return special === 8
          ? [one(1, 480, 720, 0), one(2, 780, 780 + soll - 240 + 15, 0)]
          : [one(1, begin, end, pause)];
      }),
  ).concat(
    sollOf(state, state.people[5], today) > 0
      ? [
          {
            id: 't-open',
            employmentId: OWN,
            day: today,
            beginsAt: moment(today, '08:05'),
            endsAt: null,
            breakMinutes: 0,
            remark: null,
            autoEnd: false,
          },
        ]
      : [],
  );
}

const store = signal<State | null>(null);

function data(): State {
  const current = store() ?? seed(new Date());
  if (!store()) store.set(current);
  return current;
}

function change(next: (state: State) => Partial<State>): void {
  const current = data();
  store.set({ ...current, ...next(current), serial: current.serial + 1 });
}

/** Start again from the demo data, for a test. */
export function resetMockStaff(): void {
  store.set(null);
}

const employmentOf = (p: Person): StaffEmployment => ({
  id: p.id,
  principalId: p.principalId,
  name: p.name,
  active: p.active,
  startsOn: p.startsOn,
  endsOn: p.endsOn,
});

function me(state: State): StaffMe {
  const role = mockStaffRole();
  const own = state.people.find((p) => p.id === OWN);
  const running = state.entries.find((e) => e.employmentId === OWN && e.endsAt === null);
  return {
    employment: role === 'manager' || !own ? null : employmentOf(own),
    approves: role === 'approver',
    manages: role === 'manager',
    views: false,
    clockedInSince: role === 'manager' ? null : (running?.beginsAt ?? null),
  };
}

/** What the mock person reads of an employment (spec 003602). */
function reads(id: string): 'all' | 'sums' | 'none' {
  const role = mockStaffRole();
  if (role === 'manager' || id === OWN) return 'all';
  return role === 'approver' ? 'sums' : 'none';
}

function valuesAt(p: Person, day: string): StaffValueSet | undefined {
  return [...p.valueSets]
    .sort((a, b) => b.validFrom.localeCompare(a.validFrom))
    .find((s) => s.validFrom <= day);
}

function sollOf(state: State, p: Person, day: string): number {
  if (day < p.startsOn || (p.endsOn !== null && day > p.endsOn)) return 0;
  const free = state.freeDays.find((f) => f.date === day);
  const soll = valuesAt(p, day)?.sollMinutes[getISODay(parseISO(day)) - 1] ?? 0;
  if (!free) return soll;
  return free.half ? soll / 2 : 0;
}

const effectOf = (state: State, kindId: string | null): StaffEffect =>
  state.kinds.find((k) => k.id === kindId)?.effect ?? 'none';

const covers = (a: StaffAbsence, day: string): boolean => a.firstDay <= day && a.lastDay >= day;

/** The part of a day that an absence takes: 1, or 0.5 for a half day. */
const partOf = (a: StaffAbsence, day: string): number =>
  (a.firstHalf && day === a.firstDay) || (a.lastHalf && day === a.lastDay) ? 0.5 : 1;

/** The part of the SOLL of a day that an approved absence counts as worked. */
function creditedPart(state: State, id: string, day: string): number {
  const absence = state.absences.find(
    (a) =>
      a.employmentId === id &&
      a.state === 'approved' &&
      covers(a, day) &&
      effectOf(state, a.kindId) !== 'none' &&
      effectOf(state, a.kindId) !== 'time_off',
  );
  return absence ? partOf(absence, day) : 0;
}

const worked = (e: StaffEntry): number =>
  e.endsAt === null
    ? 0
    : Math.round((parseISO(e.endsAt).getTime() - parseISO(e.beginsAt).getTime()) / 60_000) -
      e.breakMinutes;

function dayOf(state: State, p: Person, day: string, entries: boolean): StaffDay {
  const soll = sollOf(state, p, day);
  const list = state.entries.filter((e) => e.employmentId === p.id && e.day === day);
  const ist = list.reduce((sum, e) => sum + worked(e), 0) + soll * creditedPart(state, p.id, day);
  const free = state.freeDays.find((f) => f.date === day);
  const pause = list.reduce((sum, e) => sum + e.breakMinutes, 0);
  const time = list.reduce((sum, e) => sum + worked(e), 0);
  const marks = [
    time > state.settings.firstWork && pause < state.settings.firstBreak ? 'missing_break' : '',
    time > state.settings.dayWork ? 'long_day' : '',
    list.some((e) => e.autoEnd) ? 'auto_end' : '',
  ].filter(Boolean);
  return {
    day,
    soll,
    ist,
    difference: ist - soll,
    free: !!free,
    freeName: free?.name ?? null,
    marks: entries ? marks : [],
    entries: entries ? list.map(({ employmentId: _owner, ...entry }) => entry) : [],
    absences: state.absences
      .filter(
        (a) =>
          a.employmentId === p.id && covers(a, day) && (a.state === 'approved' || a.state === 'requested'),
      )
      .map((a) => ({ id: a.id, kind: a.kind, part: partOf(a, day) === 1 ? 'full' : 'half' })),
  };
}

function daysOfMonth(year: number, month: number): readonly string[] {
  const first = parseISO(`${year}-${pad(month)}-01`);
  return eachDayOfInterval({ start: first, end: endOfMonth(first) }).map((d) => isoDay(d));
}

function monthMark(state: State, id: string, year: number, month: number, today: string): MonthMark {
  const set = state.months[`${id}:${year}-${pad(month)}`];
  if (set) return set;
  const before = ym(isoDay(subMonths(parseISO(today), 1)));
  return { state: `${year}-${pad(month)}` < before ? 'signed_off' : 'open', reason: null };
}

const workDaysOf = (state: State, p: Person, a: Pick<StaffAbsenceIn, 'firstDay' | 'lastDay' | 'firstHalf' | 'lastHalf'>): number =>
  eachDayOfInterval({ start: parseISO(a.firstDay), end: parseISO(a.lastDay) })
    .map((d) => isoDay(d))
    .filter((day) => sollOf(state, p, day) > 0)
    .reduce(
      (sum, day) =>
        sum + ((a.firstHalf && day === a.firstDay) || (a.lastHalf && day === a.lastDay) ? 0.5 : 1),
      0,
    );

function balances(state: State, p: Person, onDate: string, today: string): StaffBalances {
  const year = Number(onDate.slice(0, 4));
  const until = onDate < today ? onDate : iso(parseISO(today), -1);
  const from = `${year}-01-01` > p.startsOn ? `${year}-01-01` : p.startsOn;
  const difference =
    from <= until
      ? eachDayOfInterval({ start: parseISO(from), end: parseISO(until) })
          .map((d) => dayOf(state, p, isoDay(d), false).difference)
          .reduce((sum, d) => sum + d, 0)
      : 0;
  const used = state.absences
    .filter(
      (a) =>
        a.employmentId === p.id &&
        a.state === 'approved' &&
        effectOf(state, a.kindId) === 'vacation' &&
        a.firstDay.startsWith(String(year)),
    )
    .reduce((sum, a) => sum + workDaysOf(state, p, a), 0);
  const entitlement = Number(p.entitlements[year] ?? valuesAt(p, onDate)?.vacationDays ?? 0);
  const corrections = p.corrections.filter((c) => c.onDate.startsWith(String(year)));
  return {
    onDate,
    creditMinutes:
      (p.startValues[0]?.creditMinutes ?? 0) +
      difference +
      corrections.reduce((sum, c) => sum + c.creditMinutes, 0),
    vacation: {
      year,
      carryOver: p.carryOver.toFixed(1),
      carryOverLeft: '0.0',
      entitlement: entitlement.toFixed(1),
      used: used.toFixed(1),
      corrections: corrections.reduce((sum, c) => sum + Number(c.vacationDays), 0).toFixed(1),
      remaining: (p.carryOver + entitlement - used).toFixed(1),
      proposal: p.proposals.includes(year),
    },
  };
}

function monthOf(state: State, p: Person, year: number, month: number, today: string): StaffMonth {
  const entries = reads(p.id) === 'all';
  const days = daysOfMonth(year, month).map((day) => dayOf(state, p, day, entries));
  const mark = monthMark(state, p.id, year, month, today);
  const soll = days.reduce((sum, d) => sum + d.soll, 0);
  const ist = days.reduce((sum, d) => sum + d.ist, 0);
  const closed = mark.state !== 'open';
  const lastDay = days[days.length - 1].day;
  return {
    employmentId: p.id,
    year,
    month,
    state: mark.state,
    closedBy: closed ? p.name : null,
    closedAt: closed ? moment(lastDay, '17:00') : null,
    signedBy: mark.state === 'signed_off' ? 'Paul Richter' : null,
    signedAt: mark.state === 'signed_off' ? moment(lastDay, '18:00') : null,
    reason: mark.reason,
    noApprover: false,
    soll,
    ist,
    difference: ist - soll,
    balances: balances(state, p, lastDay, today),
    days,
    documentId: null,
  };
}

function monthRow(state: State, p: Person, year: number, month: number, today: string): StaffMonthRow {
  const m = monthOf(state, p, year, month, today);
  return {
    employmentId: p.id,
    name: p.name,
    year,
    month,
    state: m.state,
    soll: m.soll,
    ist: m.ist,
    difference: m.difference,
  };
}

/** An absence as the reader gets it: the kind of an entered absence only with the staff data. */
function absenceOut(state: State, a: StaffAbsence, today: string): StaffAbsence {
  const p = state.people.find((x) => x.id === a.employmentId) as Person;
  const hidden = reads(a.employmentId) !== 'all' && a.sender === null;
  const effect = effectOf(state, a.kindId);
  const days = workDaysOf(state, p, a);
  const open = a.state === 'requested';
  const now = balances(state, p, today, today);
  return {
    ...a,
    kindId: hidden ? null : a.kindId,
    kind: hidden ? null : a.kind,
    workDays: days.toFixed(1),
    vacationAfter:
      open && effect === 'vacation' ? (Number(now.vacation.remaining) - days).toFixed(1) : null,
    creditAfter:
      open && effect === 'time_off'
        ? now.creditMinutes -
          eachDayOfInterval({ start: parseISO(a.firstDay), end: parseISO(a.lastDay) }).reduce(
            (sum, d) => sum + sollOf(state, p, isoDay(d)),
            0,
          )
        : null,
  };
}

function detail(state: State, p: Person, today: string): StaffEmploymentDetail {
  const last = p.endsOn && p.endsOn < today ? Number(p.endsOn.slice(0, 4)) : Number(today.slice(0, 4));
  const first = Number(p.startsOn.slice(0, 4));
  return {
    ...employmentOf(p),
    valueSets: p.valueSets,
    startValues: p.startValues,
    corrections: p.corrections,
    entitlements: Array.from({ length: last - first + 1 }, (_, i) => first + i).map((year) => ({
      year,
      days: Number(p.entitlements[year] ?? valuesAt(p, `${year}-12-31`)?.vacationDays ?? 0).toFixed(1),
      proposal: p.proposals.includes(year),
    })),
    balances: balances(state, p, today, today),
  };
}

const OK = (body: unknown, status = 200): MockStaffReply => ({ status, body });
const refused = (code: string, status = 409): MockStaffReply => ({ status, body: { code } });

const patchPerson = (id: string, next: (p: Person) => Partial<Person>): void =>
  change((s) => ({ people: s.people.map((p) => (p.id === id ? { ...p, ...next(p) } : p)) }));

const patchAbsence = (id: string, next: Partial<StaffAbsence>): void =>
  change((s) => ({ absences: s.absences.map((a) => (a.id === id ? { ...a, ...next } : a)) }));

function entryOf(id: string, body: StaffEntryIn, employmentId: string): Entry {
  return {
    id,
    employmentId,
    day: isoDay(parseISO(body.beginsAt)),
    beginsAt: body.beginsAt,
    endsAt: body.endsAt,
    breakMinutes: body.breakMinutes,
    remark: body.remark,
    autoEnd: false,
  };
}

function preview(state: State, p: Person, body: StaffAbsenceIn, today: string): StaffPreview {
  const effect = effectOf(state, body.kindId);
  const days = workDaysOf(state, p, body);
  const now = balances(state, p, today, today);
  const left = Number(now.vacation.remaining) - days;
  return {
    workDays: days.toFixed(1),
    effect,
    vacationAfter: effect === 'vacation' ? left.toFixed(1) : null,
    creditAfter: effect === 'time_off' ? now.creditMinutes - days * 480 : null,
    overBalance: effect === 'vacation' && left < 0,
  };
}

/** The routes of one employment: `tail` is the path after its id. */
function employmentRoute(
  method: string,
  p: Person,
  tail: string,
  params: { get(name: string): string | null },
  body: unknown,
  today: string,
): MockStaffReply | null {
  const state = data();
  const access = reads(p.id);
  const manages = mockStaffRole() === 'manager';
  const fresh = (): MockStaffReply =>
    OK(detail(data(), data().people.find((x) => x.id === p.id) as Person, today));
  const month = /^\/months\/(\d{4})\/(\d{1,2})(\/(close|return|sign-off))?$/.exec(tail);
  if (month) {
    const [year, number] = [Number(month[1]), Number(month[2])];
    const key = `${p.id}:${year}-${pad(number)}`;
    if (method === 'POST') {
      const next: Readonly<Record<string, MonthMark>> = {
        close: { state: 'closed', reason: null },
        return: { state: 'open', reason: String((body as { reason?: string }).reason ?? '') },
        'sign-off': { state: 'signed_off', reason: null },
      };
      change((s) => ({ months: { ...s.months, [key]: next[month[4]] } }));
    }
    return OK(monthOf(data(), p, year, number, today));
  }
  const year = Number(params.get('year') ?? today.slice(0, 4));
  if (method === 'GET' && tail === '/months') {
    return OK(Array.from({ length: 12 }, (_, i) => monthRow(state, p, year, i + 1, today)));
  }
  if (method === 'GET' && tail === '/absences') {
    return OK(
      state.absences
        .filter(
          (a) =>
            a.employmentId === p.id &&
            a.firstDay.slice(0, 4) <= String(year) &&
            a.lastDay.slice(0, 4) >= String(year) &&
            (access === 'all' || a.state === 'approved' || a.state === 'requested'),
        )
        .map((a) => absenceOut(state, a, today)),
    );
  }
  if (access !== 'all') return null;
  if (method === 'POST' && tail === '/absences/preview') {
    return OK(preview(state, p, body as StaffAbsenceIn, today));
  }
  if (method === 'POST' && tail === '/absences') {
    const input = body as StaffAbsenceIn;
    const kind = state.kinds.find((k) => k.id === input.kindId);
    if (!kind) return refused('validation_error', 422);
    const made = seedAbsence(state.serial, p, kind.id, input.firstDay, input.lastDay, kind.needsDecision ? 'requested' : 'approved', {
      id: `a-${state.serial}`,
      kind: kind.name,
      firstHalf: input.firstHalf,
      lastHalf: input.lastHalf,
      remark: input.remark,
      certificate: kind.needsDecision ? null : input.certificate,
      sender: kind.needsDecision ? ME_NAME : null,
      overBalance: preview(state, p, input, today).overBalance,
    });
    change((s) => ({ absences: [...s.absences, made] }));
    return OK(absenceOut(data(), made, today), 201);
  }
  if (method === 'POST' && tail === '/entries') {
    const made = entryOf(`t-${state.serial}`, body as StaffEntryIn, p.id);
    change((s) => ({ entries: [...s.entries, made] }));
    return OK(made, 201);
  }
  if (method === 'GET' && tail === '') return manages || p.id === OWN ? fresh() : null;
  if (!manages) return null;
  if (method === 'PATCH' && tail === '') {
    const span = body as { readonly startsOn: string; readonly endsOn: string | null };
    patchPerson(p.id, () => ({ startsOn: span.startsOn, endsOn: span.endsOn, active: !span.endsOn || span.endsOn >= today }));
    return fresh();
  }
  if (method === 'DELETE' && tail === '') {
    if (state.entries.some((e) => e.employmentId === p.id)) return refused('staff_employment_in_use');
    change((s) => ({ people: s.people.filter((x) => x.id !== p.id) }));
    return OK(null, 204);
  }
  if (method === 'PUT' && tail === '/value-sets') {
    const set = body as Omit<StaffValueSet, 'id'>;
    patchPerson(p.id, (x) => ({
      valueSets: [...x.valueSets.filter((v) => v.validFrom !== set.validFrom), { ...set, id: `v-${state.serial}` }],
    }));
    return fresh();
  }
  const valueSet = /^\/value-sets\/([^/]+)$/.exec(tail);
  if (method === 'DELETE' && valueSet) {
    if (p.valueSets.length < 2) return refused('staff_last_value_set');
    patchPerson(p.id, (x) => ({ valueSets: x.valueSets.filter((v) => v.id !== valueSet[1]) }));
    return fresh();
  }
  if (method === 'PUT' && tail === '/start-values') {
    const value = body as Omit<StaffStartValue, 'id'>;
    patchPerson(p.id, (x) => ({
      startValues: [...x.startValues.filter((v) => v.onDate !== value.onDate), { ...value, id: `s-${state.serial}` }],
    }));
    return fresh();
  }
  const startValue = /^\/start-values\/([^/]+)$/.exec(tail);
  if (method === 'DELETE' && startValue) {
    patchPerson(p.id, (x) => ({ startValues: x.startValues.filter((v) => v.id !== startValue[1]) }));
    return fresh();
  }
  if (method === 'POST' && tail === '/corrections') {
    patchPerson(p.id, (x) => ({
      corrections: [...x.corrections, { ...(body as Omit<StaffCorrection, 'id'>), id: `c-${state.serial}` }],
    }));
    return fresh();
  }
  const entitlement = /^\/entitlements\/(\d{4})$/.exec(tail);
  if (method === 'PUT' && entitlement) {
    const at = Number(entitlement[1]);
    patchPerson(p.id, (x) => ({
      entitlements: { ...x.entitlements, [at]: (body as { readonly days: string }).days },
      proposals: x.proposals.filter((y) => y !== at),
    }));
    return fresh();
  }
  return null;
}

/** The routes of the settings (`/admin/staff`, spec 003636). */
function adminRoute(method: string, tail: string, params: { get(name: string): string | null }, body: unknown): MockStaffReply | null {
  const state = data();
  if (tail === '/settings') {
    if (method === 'PUT') change(() => ({ settings: body as StaffSettings }));
    return OK({ ...data().settings, regions: REGIONS });
  }
  const kind = /^\/kinds(\/([^/]+))?$/.exec(tail);
  if (kind) {
    const id = kind[2] ?? `k-${state.serial}`;
    if (method === 'GET') return OK(state.kinds);
    if (method === 'DELETE') {
      if (state.absences.some((a) => a.kindId === id)) return refused('staff_kind_in_use');
      change((s) => ({ kinds: s.kinds.filter((k) => k.id !== id) }));
      return OK(null, 204);
    }
    const made = { ...(body as Omit<StaffKind, 'id'>), id };
    change((s) => ({ kinds: [...s.kinds.filter((k) => k.id !== id), made] }));
    return OK(made);
  }
  const free = /^\/free-days(\/([^/]+))?$/.exec(tail);
  if (free) {
    const id = free[2] ?? `f-${state.serial}`;
    if (method === 'GET') {
      const year = params.get('year') ?? '';
      return OK(
        state.freeDays.filter((f) => f.date.startsWith(year)).sort((a, b) => a.date.localeCompare(b.date)),
      );
    }
    if (method === 'DELETE') {
      change((s) => ({ freeDays: s.freeDays.filter((f) => f.id !== id) }));
      return OK(null, 204);
    }
    const made = { ...(body as Omit<StaffFreeDay, 'id'>), id };
    if (state.freeDays.some((f) => f.date === made.date && f.id !== id)) return refused('staff_free_day_exists');
    change((s) => ({ freeDays: [...s.freeDays.filter((f) => f.id !== id), made] }));
    return OK(made);
  }
  return null;
}

/** A step on an absence: change, delete, approve, reject, withdraw or cancel. */
function absenceRoute(method: string, id: string, step: string, body: unknown, today: string): MockStaffReply | null {
  const state = data();
  const current = state.absences.find((a) => a.id === id);
  if (!current) return null;
  const reason = String((body as { reason?: string | null } | null)?.reason ?? '') || null;
  if (method === 'PATCH') {
    const input = body as StaffAbsenceIn;
    patchAbsence(id, {
      kindId: input.kindId,
      kind: state.kinds.find((k) => k.id === input.kindId)?.name ?? current.kind,
      firstDay: input.firstDay,
      lastDay: input.lastDay,
      firstHalf: input.firstHalf,
      lastHalf: input.lastHalf,
      remark: input.remark,
      certificate: input.certificate,
    });
  } else if (step === 'delete') {
    change((s) => ({ absences: s.absences.filter((a) => a.id !== id) }));
    return OK(null, 204);
  } else {
    if ((step === 'approve' || step === 'reject') && current.employmentId === OWN) {
      return refused('own_staff_decision', 403);
    }
    const next: Readonly<Record<string, StaffAbsenceState>> = {
      approve: 'approved',
      reject: 'rejected',
      withdraw: 'withdrawn',
      cancel: 'cancelled',
    };
    if (!next[step]) return null;
    patchAbsence(id, {
      state: next[step],
      reason,
      decidedBy: step === 'approve' || step === 'reject' ? ME_NAME : current.decidedBy,
      decidedAt: step === 'approve' || step === 'reject' ? new Date().toISOString() : current.decidedAt,
    });
  }
  return OK(absenceOut(data(), data().absences.find((a) => a.id === id) as StaffAbsence, today));
}

/** A step on a time entry: change or delete. */
function entryRoute(method: string, id: string, body: unknown): MockStaffReply | null {
  const current = data().entries.find((e) => e.id === id);
  if (!current) return null;
  if (method === 'POST') {
    change((s) => ({ entries: s.entries.filter((e) => e.id !== id) }));
    return OK(null, 204);
  }
  const made = { ...entryOf(id, body as StaffEntryIn, current.employmentId), autoEnd: current.autoEnd };
  change((s) => ({ entries: s.entries.map((e) => (e.id === id ? made : e)) }));
  return OK(made);
}

function clockRoute(step: string): MockStaffReply {
  const state = data();
  const now = new Date();
  const running = state.entries.find((e) => e.employmentId === OWN && e.endsAt === null);
  if (step === 'in') {
    if (running) return refused('staff_clocked_in');
    const made: Entry = {
      id: `t-${state.serial}`,
      employmentId: OWN,
      day: isoDay(now),
      beginsAt: now.toISOString(),
      endsAt: null,
      breakMinutes: 0,
      remark: null,
      autoEnd: false,
    };
    change((s) => ({ entries: [...s.entries, made] }));
    return OK(made);
  }
  if (!running) return refused('staff_not_clocked_in');
  const made = { ...running, endsAt: now.toISOString() };
  change((s) => ({ entries: s.entries.map((e) => (e.id === running.id ? made : e)) }));
  return OK(made);
}

/** The queue (spec 003644): the open requests and the closed months of the other persons. */
function approvals(state: State, today: string): MockStaffReply {
  const last = subMonths(parseISO(today), 1);
  return OK({
    requests: state.absences
      .filter((a) => a.state === 'requested' && a.employmentId !== OWN)
      .map((a) => absenceOut(state, a, today)),
    months: state.people
      .filter((p) => p.id !== OWN)
      .flatMap((p) =>
        [last, parseISO(today)].map((at) => monthRow(state, p, at.getFullYear(), at.getMonth() + 1, today)),
      )
      .filter((m) => m.state === 'closed'),
  });
}

/** Answer a route of the feature Personal, or null for a route that the person must not see. */
export function mockStaff(
  method: string,
  path: string,
  params: { get(name: string): string | null },
  body: unknown,
): MockStaffReply | null {
  const today = isoDay(new Date());
  const admin = path.split('/admin/staff')[1];
  if (admin !== undefined) return adminRoute(method, admin, params, body);
  const tail = path.split('/api/staff')[1] ?? '';
  const state = data();
  const role = mockStaffRole();
  if (tail === '/me') return OK(me(state));
  if (tail === '/hints') return OK({ hints: state.settings.hints });
  if (tail === '/kinds') return OK(state.kinds.filter((k) => k.active));
  if (tail.startsWith('/clock/')) return clockRoute(tail.slice('/clock/'.length));
  if (tail === '/approvals') return role === 'employee' ? null : approvals(state, today);
  if (tail === '/people') {
    const q = (params.get('q') ?? '').trim().toLowerCase();
    const free = ['Aylin Kaya', 'Ben Schubert', 'Carla Nowak'];
    return OK(
      free
        .filter((name) => q.length > 1 && name.toLowerCase().includes(q))
        .map((name, i) => ({ id: `p0000000-0000-0000-0000-0000000000${20 + i}`, name })),
    );
  }
  if (tail === '/employments') {
    if (role === 'employee') return null;
    if (method === 'GET') {
      return OK(state.people.filter((p) => role === 'manager' || p.active).map(employmentOf));
    }
    const input = body as { readonly principalId: string; readonly startsOn: string; readonly values: Omit<StaffValueSet, 'id'> };
    const made: Person = {
      ...person(9, 'Aylin Kaya', 0, input.startsOn),
      id: `e-${state.serial}`,
      principalId: input.principalId,
      valueSets: [{ ...input.values, id: `v-${state.serial}` }],
      startValues: [],
    };
    change((s) => ({ people: [...s.people, made] }));
    return OK(detail(data(), made, today), 201);
  }
  const entry = /^\/entries\/([^/]+)(\/delete)?$/.exec(tail);
  if (entry) return entryRoute(method, entry[1], body);
  const absence = /^\/absences\/([^/]+)(\/([a-z]+))?$/.exec(tail);
  if (absence) return absenceRoute(method, absence[1], absence[3] ?? '', body, today);
  const employment = /^\/employments\/([^/]+)(\/.*)?$/.exec(tail);
  const found = employment ? state.people.find((p) => p.id === employment[1]) : undefined;
  if (!employment || !found || reads(found.id) === 'none') return null;
  return employmentRoute(method, found, employment[2] ?? '', params, body, today);
}
