import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { USE_MOCK_API } from '@core/api/api.config';
import { SKIP_LOADING } from '@stupa-makers/ui-kit';
import { AdminApiService } from './admin-api.service';
import type { TeamDefaults } from './admin.models';

const DEFAULTS = {
  guestsMayVote: true,
  allowVoteDelegation: false,
  delegationLeadMinutes: 60,
  delegationMaxPerDelegate: 2,
  quorumPercent: 50,
  repeatQuorumPercent: null,
} as unknown as TeamDefaults;

function svc(mock: boolean): AdminApiService {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: mock },
    ],
  });
  return TestBed.inject(AdminApiService);
}

describe('AdminApiService — meeting defaults, statuses and revoke (mock)', () => {
  it('reads and answers the meeting defaults', async () => {
    const s = svc(true);
    expect(await firstValueFrom(s.getTeamDefaults())).toBeTruthy();
    expect(await firstValueFrom(s.putTeamDefaults(DEFAULTS))).toEqual(DEFAULTS);
  });

  it('keeps a status list and moves the counts of a removed status', async () => {
    const s = svc(true);
    const list = await firstValueFrom(s.getStatusList('order'));
    expect(list.kind).toBe('order');
    const [first, ...rest] = list.statuses;
    expect(first).toBeDefined();
    const kept = rest.map(({ used: _used, ...st }) => st);
    const out = await firstValueFrom(
      s.putStatusList('order', { statuses: kept, replacements: { [first!.key]: kept[0]!.key } }),
    );
    expect(out.statuses.length).toBe(rest.length);
    expect(out.statuses[0]!.used).toBe((rest[0]!.used ?? 0) + (first!.used ?? 0));
    expect((await firstValueFrom(s.getStatusList('order'))).statuses.length).toBe(rest.length);
    const fresh = await firstValueFrom(
      s.putStatusList('event', { statuses: [{ ...kept[0]!, key: 'neu' }], replacements: {} }),
    );
    expect(fresh.statuses[0]!.used).toBe(0);
  });

  it('answers 404 for the revoke of an unknown person', async () => {
    const s = svc(true);
    await expect(firstValueFrom(s.previewPrincipalRevoke('nobody'))).rejects.toEqual({
      status: 404,
    });
    await expect(
      firstValueFrom(
        s.revokePrincipal('nobody', { teamIds: [], globalRoleIds: [], deactivate: false } as never),
      ),
    ).rejects.toEqual(expect.objectContaining({ status: 404 }));
  });
});

describe('AdminApiService — meeting defaults, statuses and revoke (real)', () => {
  let s: AdminApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    s = svc(false);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('sends the calls of the meeting defaults', () => {
    s.getTeamDefaults().subscribe();
    const read = http.expectOne({ method: 'GET', url: '/api/admin/meeting-defaults' });
    expect(read.request.context.get(SKIP_LOADING)).toBe(true);
    read.flush(DEFAULTS);
    s.putTeamDefaults(DEFAULTS).subscribe();
    expect(
      http.expectOne({ method: 'PUT', url: '/api/admin/meeting-defaults' }).request.body,
    ).toEqual(DEFAULTS);
  });

  it('sends the calls of a status list', () => {
    s.getStatusList('event').subscribe();
    http
      .expectOne({ method: 'GET', url: '/api/admin/statuses/event' })
      .flush({ kind: 'event', statuses: [] });
    const body = { statuses: [], replacements: {} };
    s.putStatusList('event', body).subscribe();
    expect(
      http.expectOne({ method: 'PUT', url: '/api/admin/statuses/event' }).request.body,
    ).toEqual(body);
  });

  it('sends the calls of the revoke', () => {
    s.previewPrincipalRevoke('p-1').subscribe();
    http.expectOne({ method: 'GET', url: '/api/admin/principals/p-1/revoke-preview' }).flush({});
    const body = { teamIds: ['t-1'], globalRoleIds: [], deactivate: false } as never;
    s.revokePrincipal('p-1', body).subscribe();
    expect(
      http.expectOne({ method: 'POST', url: '/api/admin/principals/p-1/revoke' }).request.body,
    ).toEqual(body);
  });
});
