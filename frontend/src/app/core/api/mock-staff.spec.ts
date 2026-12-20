import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom, type Observable } from 'rxjs';
import { USE_MOCK_API } from './api.config';
import { mockApiInterceptor } from './mock-api.interceptor';
import { mockStaffRole, resetMockStaff } from './mock-staff';
import { StaffApiService, type StaffAbsenceIn, type StaffEntryIn } from './staff.service';

const OWN = 'e0000000-0000-0000-0000-000000000006';
const OTHER = 'e0000000-0000-0000-0000-000000000001';
const VACATION = 'k0000000-0000-0000-0000-000000000001';
const TIME_OFF = 'k0000000-0000-0000-0000-000000000002';
const SICK = 'k0000000-0000-0000-0000-000000000003';

const get = <T>(source: Observable<T>): Promise<T> => firstValueFrom(source);

const absence = (kindId: string, firstDay: string, lastDay: string): StaffAbsenceIn =>
  ({ kindId, firstDay, lastDay, firstHalf: false, lastHalf: false, remark: null, certificate: false }) as StaffAbsenceIn;

const entry = (beginsAt: string, endsAt: string | null): StaffEntryIn =>
  ({ beginsAt, endsAt, breakMinutes: 30, remark: null }) as StaffEntryIn;

/** The mock data of the feature Personal behind the API service (spec 003632, 003636). */
describe('the mock routes of the feature Personal', () => {
  let api: StaffApiService;
  let http: HttpClient;

  function as(role: string | null): void {
    if (role) localStorage.setItem('mockStaffRole', role);
    else localStorage.removeItem('mockStaffRole');
  }

  beforeEach(() => {
    jest.useFakeTimers({ doNotFake: ['setTimeout', 'setInterval', 'queueMicrotask', 'nextTick', 'setImmediate'] });
    jest.setSystemTime(new Date('2026-12-18T10:20:00+01:00'));
    resetMockStaff();
    as(null);
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([mockApiInterceptor])),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: true },
      ],
    });
    api = TestBed.inject(StaffApiService);
    http = TestBed.inject(HttpClient);
  });

  afterEach(() => {
    jest.useRealTimers();
    as(null);
  });

  it('reads the role from the storage and gives the employee without one', () => {
    expect(mockStaffRole()).toBe('employee');
    as('approver');
    expect(mockStaffRole()).toBe('approver');
    as('manager');
    expect(mockStaffRole()).toBe('manager');
    as('other');
    expect(mockStaffRole()).toBe('employee');
    const read = jest.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    expect(mockStaffRole()).toBe('employee');
    read.mockRestore();
  });

  it('gives an employee the own data and refuses the data of the others', async () => {
    expect((await get(api.hints())).hints).toBeDefined();
    expect(await get(http.get('/api/staff/me'))).toMatchObject({ employment: { id: OWN }, approves: false });
    expect((await get(api.kinds())).every((k) => k.active)).toBe(true);
    expect((await get(api.employment(OWN))).id).toBe(OWN);
    expect(await get(api.months(OWN, 2026))).toHaveLength(12);
    expect((await get(api.month(OWN, 2026, 12))).days.length).toBeGreaterThan(27);
    expect((await get(api.absences(OWN, 2026))).length).toBeGreaterThan(0);
    await expect(get(api.approvals())).rejects.toMatchObject({ status: 404 });
    await expect(get(api.employments())).rejects.toMatchObject({ status: 404 });
    await expect(get(api.employment(OTHER))).rejects.toMatchObject({ status: 404 });
    await expect(get(api.employment('unknown'))).rejects.toMatchObject({ status: 404 });
    await expect(get(http.get('/api/staff/unknown'))).rejects.toMatchObject({ status: 404 });
    await expect(get(api.updateEmployment(OWN, { startsOn: '2026-01-01', endsOn: null }))).rejects.toMatchObject({
      status: 404,
    });
  });

  it('clocks out and in again and refuses the second step', async () => {
    const out = await get(api.clockOut());
    expect(out.endsAt).not.toBeNull();
    await expect(get(api.clockOut())).rejects.toMatchObject({ status: 409, error: { code: 'staff_not_clocked_in' } });
    const begun = await get(api.clockIn());
    expect(begun.endsAt).toBeNull();
    await expect(get(api.clockIn())).rejects.toMatchObject({ status: 409, error: { code: 'staff_clocked_in' } });
  });

  it('adds, changes and deletes a time entry', async () => {
    const made = await get(api.addEntry(OWN, entry('2026-12-21T08:00:00+01:00', '2026-12-21T16:00:00+01:00')));
    expect(made.day).toBe('2026-12-21');
    const changed = await get(api.updateEntry(made.id, entry('2026-12-21T09:00:00+01:00', '2026-12-21T16:00:00+01:00')));
    expect(changed.beginsAt).toContain('09:00');
    await get(api.removeEntry(made.id, 'wrong day'));
    await expect(get(api.updateEntry(made.id, entry('2026-12-21T09:00:00+01:00', null)))).rejects.toMatchObject({
      status: 404,
    });
  });

  it('previews, requests, changes and ends an absence', async () => {
    const vacation = await get(api.previewAbsence(OWN, absence(VACATION, '2027-02-01', '2027-02-05')));
    expect(vacation.effect).toBe('vacation');
    expect(vacation.vacationAfter).not.toBeNull();
    expect((await get(api.previewAbsence(OWN, absence(TIME_OFF, '2027-02-01', '2027-02-01')))).creditAfter).not.toBeNull();
    const asked = await get(api.addAbsence(OWN, absence(VACATION, '2027-02-01', '2027-02-05')));
    expect(asked.state).toBe('requested');
    const sick = await get(api.addAbsence(OWN, { ...absence(SICK, '2027-03-01', '2027-03-02'), certificate: true }));
    expect(sick.state).toBe('approved');
    await expect(get(api.addAbsence(OWN, absence('unknown', '2027-02-01', '2027-02-05')))).rejects.toMatchObject({
      status: 422,
    });
    expect((await get(api.updateAbsence(sick.id, absence(SICK, '2027-03-01', '2027-03-03')))).lastDay).toBe('2027-03-03');
    expect((await get(api.updateAbsence(sick.id, absence('unknown', '2027-03-01', '2027-03-03')))).kind).toBe(sick.kind);
    await expect(get(api.approveAbsence(asked.id))).rejects.toMatchObject({ status: 403 });
    await expect(get(api.rejectAbsence(asked.id, 'no'))).rejects.toMatchObject({ status: 403 });
    expect((await get(api.withdrawAbsence(asked.id))).state).toBe('withdrawn');
    expect((await get(api.cancelAbsence(sick.id, null))).state).toBe('cancelled');
    await get(api.removeAbsence(sick.id, null));
    await expect(get(api.withdrawAbsence(sick.id))).rejects.toMatchObject({ status: 404 });
    await expect(get(http.post(`/api/staff/absences/${asked.id}/unknown`, {}))).rejects.toMatchObject({ status: 404 });
  });

  it('closes, returns and signs off a month', async () => {
    expect((await get(api.closeMonth(OWN, 2026, 11))).state).toBe('closed');
    expect((await get(api.returnMonth(OWN, 2026, 11, 'A pause is missing'))).state).toBe('open');
    expect((await get(api.signOffMonth(OWN, 2026, 11))).state).toBe('signed_off');
    expect(api.exportUrl(OWN, 2026, 'de')).toBe(`/api/staff/employments/${OWN}/export/2026.xlsx?locale=de`);
  });

  it('gives an approver the queue and the absences of the others, and no staff data', async () => {
    as('approver');
    expect(await get(http.get('/api/staff/me'))).toMatchObject({ employment: { id: OWN }, approves: true });
    const queue = await get(api.approvals());
    expect(queue.requests.length).toBeGreaterThan(0);
    expect(queue.requests.every((r) => r.employmentId !== OWN)).toBe(true);
    expect((await get(api.employments())).every((e) => e.active)).toBe(true);
    expect((await get(api.absences(OTHER, 2026))).every((a) => a.state === 'approved' || a.state === 'requested')).toBe(
      true,
    );
    expect(await get(api.months(OTHER, 2026))).toHaveLength(12);
    await expect(get(api.employment(OTHER))).rejects.toMatchObject({ status: 404 });
    await expect(get(api.addEntry(OTHER, entry('2026-12-21T08:00:00+01:00', null)))).rejects.toMatchObject({
      status: 404,
    });
    const request = queue.requests[0];
    expect((await get(api.approveAbsence(request.id))).state).toBe('approved');
    expect((await get(api.rejectAbsence(request.id, 'Too many are away'))).reason).toBe('Too many are away');
  });

  it('lets a manager keep the employments', async () => {
    as('manager');
    expect(await get(http.get('/api/staff/me'))).toMatchObject({ employment: null, approves: false });
    expect((await get(api.employments())).some((e) => !e.active)).toBe(true);
    expect(await get(api.people('a'))).toEqual([]);
    expect((await get(api.people('kaya'))).map((p) => p.name)).toEqual(['Aylin Kaya']);
    expect(await get(http.get('/api/staff/people'))).toEqual([]);
    const values = { validFrom: '2027-01-01', sollMinutes: [480, 480, 480, 480, 480, 0, 0], vacationDays: '30.0' };
    const made = await get(
      api.createEmployment({ principalId: 'p-new', startsOn: '2027-01-01', endsOn: null, values } as never),
    );
    expect(made.valueSets).toHaveLength(1);
    await expect(get(api.removeValueSet(made.id, made.valueSets[0].id))).rejects.toMatchObject({
      status: 409,
      error: { code: 'staff_last_value_set' },
    });
    const two = await get(api.putValueSet(made.id, { ...values, validFrom: '2027-06-01' } as never));
    expect(two.valueSets).toHaveLength(2);
    expect((await get(api.removeValueSet(made.id, two.valueSets[1].id))).valueSets).toHaveLength(1);
    const started = await get(
      api.putStartValue(made.id, { onDate: '2027-01-01', creditMinutes: 60, vacationDays: '2.0' } as never),
    );
    expect(started.startValues).toHaveLength(1);
    expect((await get(api.removeStartValue(made.id, started.startValues[0].id))).startValues).toEqual([]);
    const corrected = await get(
      api.addCorrection(made.id, { onDate: '2027-02-01', creditMinutes: 30, vacationDays: '0.0', reason: 'x' } as never),
    );
    expect(corrected.corrections).toHaveLength(1);
    const ended = await get(api.updateEmployment(made.id, { startsOn: '2026-01-01', endsOn: '2026-06-30' }));
    expect(ended.active).toBe(false);
    expect((await get(api.updateEmployment(made.id, { startsOn: '2026-01-01', endsOn: null }))).active).toBe(true);
    const confirmed = await get(api.putEntitlement(made.id, 2026, '25.0'));
    expect(confirmed.entitlements.find((e) => e.year === 2026)).toMatchObject({ days: '25.0', proposal: false });
    await get(api.removeEmployment(made.id));
    await expect(get(api.employment(made.id))).rejects.toMatchObject({ status: 404 });
    await expect(get(api.removeEmployment(OWN))).rejects.toMatchObject({
      status: 409,
      error: { code: 'staff_employment_in_use' },
    });
    await expect(get(http.post(`/api/staff/employments/${OWN}/unknown`, {}))).rejects.toMatchObject({ status: 404 });
  });

  it('keeps the settings, the kinds and the free days', async () => {
    as('manager');
    const settings = await get(api.settings());
    expect(settings.regions.length).toBeGreaterThan(0);
    const { regions: _regions, ...plain } = settings;
    expect((await get(api.putSettings({ ...plain, retentionYears: 3 } as never))).retentionYears).toBe(3);
    expect((await get(api.adminKinds())).some((k) => !k.active)).toBe(true);
    const kind = await get(api.addKind({ name: 'Fortbildung', effect: 'ist_equals_soll', needsDecision: true, active: true } as never));
    expect((await get(api.updateKind(kind.id, { ...kind, name: 'Schulung' } as never))).name).toBe('Schulung');
    await get(api.removeKind(kind.id));
    await expect(get(api.removeKind(VACATION))).rejects.toMatchObject({ status: 409, error: { code: 'staff_kind_in_use' } });
    const days = await get(api.freeDays(2026));
    expect(days.length).toBeGreaterThan(0);
    const day = await get(api.addFreeDay({ date: '2026-12-24', name: 'Heiligabend', half: true } as never));
    await expect(get(api.addFreeDay({ date: '2026-12-24', name: 'Again', half: false } as never))).rejects.toMatchObject({
      status: 409,
      error: { code: 'staff_free_day_exists' },
    });
    expect((await get(api.updateFreeDay(day.id, { date: '2026-12-24', name: 'Heiligabend', half: false } as never))).half).toBe(false);
    await get(api.removeFreeDay(day.id));
    expect(await get(api.freeDays(2026))).toHaveLength(days.length);
    expect((await get(http.get<unknown[]>('/api/admin/staff/free-days'))).length).toBeGreaterThanOrEqual(days.length);
    await expect(get(http.get('/api/admin/staff/unknown'))).rejects.toMatchObject({ status: 404 });
  });
});
