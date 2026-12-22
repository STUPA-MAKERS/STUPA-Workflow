import type {
  StaffAbsence,
  StaffBalances,
  StaffDay,
  StaffEmployment,
  StaffEmploymentDetail,
  StaffEntry,
  StaffKind,
  StaffMe,
  StaffMonth,
  StaffMonthRow,
} from '@core/api/staff.service';
import { deTable } from './catalog';

/** The German texts with their placeholders filled, as `I18nService.translate` gives them. */
export const tDe = (key: string, params: Record<string, string | number> = {}): string =>
  Object.entries(params).reduce(
    (text, [name, value]) => text.replace(`{${name}}`, String(value)),
    (deTable as Record<string, string>)[key] ?? key,
  );

export const EMPLOYMENT: StaffEmployment = {
  id: 'e-1',
  principalId: 'p-1',
  name: 'Erika Beispiel',
  active: true,
  startsOn: '2026-01-01',
  endsOn: null,
};

export const BALANCES: StaffBalances = {
  onDate: '2026-03-31',
  creditMinutes: 90,
  vacation: {
    year: 2026,
    carryOver: '2.0',
    carryOverLeft: '0.0',
    entitlement: '30.0',
    used: '4.5',
    corrections: '0.0',
    remaining: '27.5',
    proposal: false,
  },
};

export const DETAIL: StaffEmploymentDetail = {
  ...EMPLOYMENT,
  valueSets: [
    { id: 'v-1', validFrom: '2026-01-01', sollMinutes: [480, 480, 480, 480, 240, 0, 0], vacationDays: '30.0' },
  ],
  startValues: [{ id: 's-1', onDate: '2026-01-01', creditMinutes: 120, vacationDays: '2.0' }],
  corrections: [{ id: 'c-1', onDate: '2026-02-01', creditMinutes: -30, vacationDays: '0.0', reason: 'Nachtrag' }],
  entitlements: [{ year: 2026, days: '30.0', proposal: false }],
  balances: BALANCES,
};

export const ME: StaffMe = {
  employment: EMPLOYMENT,
  approves: false,
  manages: false,
  views: true,
  clockedInSince: null,
};

export function entry(patch: Partial<StaffEntry> = {}): StaffEntry {
  return {
    id: 'en-1',
    day: '2026-03-02',
    beginsAt: '2026-03-02T08:00:00',
    endsAt: '2026-03-02T16:30:00',
    breakMinutes: 30,
    remark: null,
    autoEnd: false,
    ...patch,
  };
}

export function day(patch: Partial<StaffDay> = {}): StaffDay {
  return {
    day: '2026-03-02',
    soll: 480,
    ist: 480,
    difference: 0,
    free: false,
    freeName: null,
    marks: [],
    entries: [entry()],
    absences: [],
    ...patch,
  };
}

export function month(patch: Partial<StaffMonth> = {}): StaffMonth {
  return {
    employmentId: 'e-1',
    year: 2026,
    month: 3,
    state: 'open',
    closedBy: null,
    closedAt: null,
    signedBy: null,
    signedAt: null,
    reason: null,
    noApprover: false,
    soll: 480,
    ist: 480,
    difference: 0,
    balances: BALANCES,
    days: [day()],
    documentId: null,
    ...patch,
  };
}

export function monthRow(patch: Partial<StaffMonthRow> = {}): StaffMonthRow {
  return {
    employmentId: 'e-1',
    name: 'Erika Beispiel',
    year: 2026,
    month: 2,
    state: 'open',
    soll: 9600,
    ist: 9630,
    difference: 30,
    ...patch,
  };
}

export function absence(patch: Partial<StaffAbsence> = {}): StaffAbsence {
  return {
    id: 'a-1',
    employmentId: 'e-1',
    name: 'Erika Beispiel',
    kindId: 'k-vac',
    kind: 'Urlaub',
    firstDay: '2026-03-09',
    lastDay: '2026-03-11',
    firstHalf: false,
    lastHalf: false,
    remark: null,
    certificate: null,
    state: 'requested',
    workDays: '3.0',
    returnedDays: '0.0',
    overBalance: false,
    noApprover: false,
    decidedBy: null,
    decidedAt: null,
    reason: null,
    sender: null,
    documentId: null,
    vacationAfter: null,
    creditAfter: null,
    ...patch,
  };
}

export const KINDS: readonly StaffKind[] = [
  { id: 'k-vac', name: 'Urlaub', effect: 'vacation', needsDecision: true, active: true },
  { id: 'k-sick', name: 'Krankheit', effect: 'ist_equals_soll', needsDecision: false, active: true },
  { id: 'k-old', name: 'Alt', effect: 'none', needsDecision: false, active: false },
];

/** A jest mock of every call of `StaffApiService`; each answers `of(undefined)` until a test sets it. */
export function staffApiMock(): Record<string, jest.Mock> {
  const names = [
    'me', 'hints', 'clockIn', 'clockOut', 'people', 'employments', 'employment', 'createEmployment',
    'updateEmployment', 'removeEmployment', 'putValueSet', 'removeValueSet', 'putStartValue',
    'removeStartValue', 'addCorrection', 'putEntitlement', 'addEntry', 'updateEntry', 'removeEntry',
    'months', 'month', 'closeMonth', 'returnMonth', 'signOffMonth', 'kinds', 'approvals', 'absences',
    'previewAbsence', 'addAbsence', 'updateAbsence', 'removeAbsence', 'approveAbsence', 'rejectAbsence',
    'withdrawAbsence', 'cancelAbsence', 'settings', 'putSettings', 'adminKinds', 'addKind', 'updateKind',
    'removeKind', 'freeDays', 'addFreeDay', 'updateFreeDay', 'removeFreeDay',
  ];
  const { of } = jest.requireActual<typeof import('rxjs')>('rxjs');
  return {
    ...Object.fromEntries(names.map((n) => [n, jest.fn(() => of(undefined))])),
    exportUrl: jest.fn((id: string, year: number, locale: string) => `/x/${id}/${year}/${locale}`),
  };
}
