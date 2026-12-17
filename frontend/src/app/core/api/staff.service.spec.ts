import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { USE_MOCK_API } from './api.config';
import { StaffApiService } from './staff.service';

describe('StaffApiService', () => {
  let svc: StaffApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: USE_MOCK_API, useValue: false }],
    });
    svc = TestBed.inject(StaffApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  const sent = (method: string, url: string): unknown => {
    const req = http.expectOne((r) => r.method === method && r.url === url);
    return req.request.body;
  };

  it('reads the own state, the texts of the marks, the kinds and the clock', () => {
    svc.me().subscribe();
    sent('GET', '/api/staff/me');
    svc.hints().subscribe();
    sent('GET', '/api/staff/hints');
    svc.kinds().subscribe();
    sent('GET', '/api/staff/kinds');
    svc.clockIn().subscribe();
    expect(sent('POST', '/api/staff/clock/in')).toEqual({});
    svc.clockOut().subscribe();
    expect(sent('POST', '/api/staff/clock/out')).toEqual({});
  });

  it('reads and writes an employment with its values (spec 003604)', () => {
    const values = { validFrom: '2026-01-01', sollMinutes: [480, 480, 480, 480, 480, 0, 0], vacationDays: '30.0' };
    svc.people('Er').subscribe();
    expect(http.expectOne((r) => r.url === '/api/staff/people').request.params.get('q')).toBe('Er');
    svc.employments().subscribe();
    sent('GET', '/api/staff/employments');
    svc.employment('e-1').subscribe();
    sent('GET', '/api/staff/employments/e-1');
    const created = { principalId: 'p-1', startsOn: '2026-01-01', endsOn: null, values };
    svc.createEmployment(created).subscribe();
    expect(sent('POST', '/api/staff/employments')).toEqual(created);
    svc.updateEmployment('e-1', { startsOn: '2026-01-01', endsOn: '2026-12-31' }).subscribe();
    expect(sent('PATCH', '/api/staff/employments/e-1')).toEqual({ startsOn: '2026-01-01', endsOn: '2026-12-31' });
    svc.removeEmployment('e-1').subscribe();
    sent('DELETE', '/api/staff/employments/e-1');
    svc.putValueSet('e-1', values).subscribe();
    expect(sent('PUT', '/api/staff/employments/e-1/value-sets')).toEqual(values);
    svc.removeValueSet('e-1', 'v-1').subscribe();
    sent('DELETE', '/api/staff/employments/e-1/value-sets/v-1');
    const start = { onDate: '2026-01-01', creditMinutes: 60, vacationDays: '2.0' };
    svc.putStartValue('e-1', start).subscribe();
    expect(sent('PUT', '/api/staff/employments/e-1/start-values')).toEqual(start);
    svc.removeStartValue('e-1', 's-1').subscribe();
    sent('DELETE', '/api/staff/employments/e-1/start-values/s-1');
    svc.addCorrection('e-1', { ...start, reason: 'Nachtrag' }).subscribe();
    expect(sent('POST', '/api/staff/employments/e-1/corrections')).toEqual({ ...start, reason: 'Nachtrag' });
    svc.putEntitlement('e-1', 2026, '15.0').subscribe();
    expect(sent('PUT', '/api/staff/employments/e-1/entitlements/2026')).toEqual({ days: '15.0' });
  });

  it('writes the time entries and the months (spec 003605, 003619, 003620)', () => {
    const body = { beginsAt: 'a', endsAt: 'b', breakMinutes: 30, remark: null };
    svc.addEntry('e-1', body).subscribe();
    expect(sent('POST', '/api/staff/employments/e-1/entries')).toEqual(body);
    svc.updateEntry('en-1', body).subscribe();
    expect(sent('PATCH', '/api/staff/entries/en-1')).toEqual(body);
    svc.removeEntry('en-1', 'falsch').subscribe();
    expect(sent('POST', '/api/staff/entries/en-1/delete')).toEqual({ reason: 'falsch' });
    svc.months('e-1', 2026).subscribe();
    expect(http.expectOne((r) => r.url === '/api/staff/employments/e-1/months').request.params.get('year')).toBe('2026');
    svc.month('e-1', 2026, 3).subscribe();
    sent('GET', '/api/staff/employments/e-1/months/2026/3');
    svc.closeMonth('e-1', 2026, 3).subscribe();
    sent('POST', '/api/staff/employments/e-1/months/2026/3/close');
    svc.returnMonth('e-1', 2026, 3, 'Tag fehlt').subscribe();
    expect(sent('POST', '/api/staff/employments/e-1/months/2026/3/return')).toEqual({ reason: 'Tag fehlt' });
    svc.signOffMonth('e-1', 2026, 3).subscribe();
    sent('POST', '/api/staff/employments/e-1/months/2026/3/sign-off');
    expect(svc.exportUrl('e-1', 2026, 'de')).toBe('/api/staff/employments/e-1/export/2026.xlsx?locale=de');
  });

  it('writes the absences and the decisions (spec 003612, 003613)', () => {
    const body = {
      kindId: 'k',
      firstDay: '2026-03-09',
      lastDay: '2026-03-09',
      firstHalf: false,
      lastHalf: false,
      remark: null,
      certificate: false,
    };
    svc.approvals().subscribe();
    sent('GET', '/api/staff/approvals');
    svc.absences('e-1', 2026).subscribe();
    expect(http.expectOne((r) => r.url === '/api/staff/employments/e-1/absences').request.params.get('year')).toBe('2026');
    svc.previewAbsence('e-1', body).subscribe();
    expect(sent('POST', '/api/staff/employments/e-1/absences/preview')).toEqual(body);
    svc.addAbsence('e-1', body).subscribe();
    expect(sent('POST', '/api/staff/employments/e-1/absences')).toEqual(body);
    svc.updateAbsence('a-1', body).subscribe();
    expect(sent('PATCH', '/api/staff/absences/a-1')).toEqual(body);
    svc.removeAbsence('a-1', null).subscribe();
    expect(sent('POST', '/api/staff/absences/a-1/delete')).toEqual({ reason: null });
    svc.approveAbsence('a-1').subscribe();
    sent('POST', '/api/staff/absences/a-1/approve');
    svc.rejectAbsence('a-1', 'nein').subscribe();
    expect(sent('POST', '/api/staff/absences/a-1/reject')).toEqual({ reason: 'nein' });
    svc.withdrawAbsence('a-1').subscribe();
    sent('POST', '/api/staff/absences/a-1/withdraw');
    svc.cancelAbsence('a-1', 'krank').subscribe();
    expect(sent('POST', '/api/staff/absences/a-1/cancel')).toEqual({ reason: 'krank' });
  });

  it('reads and writes the settings, the kinds and the free days (spec 003636)', () => {
    const settings = {
      region: 'DE-BW',
      firstWork: 360,
      firstBreak: 30,
      secondWork: 540,
      secondBreak: 45,
      dayWork: 600,
      retentionYears: 2,
      hints: {},
    };
    svc.settings().subscribe();
    sent('GET', '/api/admin/staff/settings');
    svc.putSettings(settings).subscribe();
    expect(sent('PUT', '/api/admin/staff/settings')).toEqual(settings);
    const kind = { name: 'Urlaub', effect: 'vacation' as const, needsDecision: true, active: true };
    svc.adminKinds().subscribe();
    sent('GET', '/api/admin/staff/kinds');
    svc.addKind(kind).subscribe();
    expect(sent('POST', '/api/admin/staff/kinds')).toEqual(kind);
    svc.updateKind('k-1', kind).subscribe();
    expect(sent('PUT', '/api/admin/staff/kinds/k-1')).toEqual(kind);
    svc.removeKind('k-1').subscribe();
    sent('DELETE', '/api/admin/staff/kinds/k-1');
    const free = { date: '2026-12-24', name: 'Heiligabend', half: true };
    svc.freeDays(2026).subscribe();
    expect(http.expectOne((r) => r.url === '/api/admin/staff/free-days').request.params.get('year')).toBe('2026');
    svc.addFreeDay(free).subscribe();
    expect(sent('POST', '/api/admin/staff/free-days')).toEqual(free);
    svc.updateFreeDay('f-1', free).subscribe();
    expect(sent('PUT', '/api/admin/staff/free-days/f-1')).toEqual(free);
    svc.removeFreeDay('f-1').subscribe();
    sent('DELETE', '/api/admin/staff/free-days/f-1');
  });
});
