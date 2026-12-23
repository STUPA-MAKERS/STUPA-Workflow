import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { USE_MOCK_API } from '@core/api/api.config';
import { AdminApiService } from './admin-api.service';
import type { AdminPrincipal } from './admin.models';
import { mockApplyRevoke, mockMatchesFilters, mockRevokePreview } from './admin-revoke.mock';

function svc(mock: boolean): AdminApiService {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting(), { provide: USE_MOCK_API, useValue: mock }],
  });
  return TestBed.inject(AdminApiService);
}

describe('Rechte entziehen — real mode (contract)', () => {
  it('wires the list filters, the preview and the revoke', () => {
    const s = svc(false);
    const http = TestBed.inject(HttpTestingController);
    s.listPrincipals('', { lastLoginBefore: '2026-07-11', includeNever: true, hasGroups: false }).subscribe();
    http
      .expectOne('/api/admin/principals?lastLoginBefore=2026-07-11&includeNever=true&hasGroups=false')
      .flush([]);
    s.listPrincipals(undefined, { hasGroups: true }).subscribe();
    http.expectOne('/api/admin/principals?hasGroups=true').flush([]);

    s.previewPrincipalRevoke('p-12').subscribe();
    const pv = http.expectOne('/api/admin/principals/p-12/revoke-preview');
    expect(pv.request.method).toBe('GET');
    pv.flush({});

    const body = { deactivate: true };
    s.revokePrincipal('p-12', body).subscribe();
    const rv = http.expectOne('/api/admin/principals/p-12/revoke');
    expect(rv.request.method).toBe('POST');
    expect(rv.request.body).toEqual(body);
    rv.flush({});
    http.verify();
  });
});

describe('Rechte entziehen — mock mode', () => {
  it('lists the demo person with access and filters by last login and groups', async () => {
    const s = svc(true);
    const all = await firstValueFrom(s.listPrincipals());
    const tobias = all.find((p) => p.id === 'p-12')!;
    expect(tobias.hasAccess).toBe(true);
    const stale = await firstValueFrom(
      s.listPrincipals('', { lastLoginBefore: '2026-07-11', includeNever: true }),
    );
    expect(stale.map((p) => p.id)).toContain('p-12');
    const never = await firstValueFrom(s.listPrincipals('', { includeNever: true }));
    expect(never.every((p) => !p.lastLogin)).toBe(true);
    const noGroups = await firstValueFrom(s.listPrincipals('', { hasGroups: false }));
    expect(noGroups.map((p) => p.id)).not.toContain('p-12');
  });

  /** (spec 000158): the revoke clears the groups and ends the memberships that they give. */
  it('previews and ends the memberships of the groups', async () => {
    const s = svc(true);
    const p = await firstValueFrom(s.previewPrincipalRevoke('p-12'));
    expect(p.principal.displayName).toBe('Tobias Kern');
    expect(p.groups).toContain('stupa-mitglieder');
    expect(p.memberships.map((m) => m.teamId)).toContain('g-asta');
    const res = await firstValueFrom(s.revokePrincipal('p-12', { deactivate: true }));
    expect(res).toEqual({ removedGroups: p.groups, endedMemberships: p.memberships.length, deactivated: true });
    const after = await firstValueFrom(s.previewPrincipalRevoke('p-12'));
    expect([after.groups, after.memberships, after.principal.active]).toEqual([[], [], false]);
    const err = await firstValueFrom(s.previewPrincipalRevoke('nope')).catch((e: unknown) => e);
    expect(err).toEqual({ status: 404 });
  });

  it('a row without groups, name or login gives an empty preview', () => {
    const p = { id: 'x', sub: 'x', assignments: [], active: false } as unknown as AdminPrincipal;
    const out = mockRevokePreview(p, []);
    expect(out).toMatchObject({ groups: [], memberships: [], principal: { displayName: null, active: false } });
    expect(mockApplyRevoke({ ...p }, [], { deactivate: true }).deactivated).toBe(false);
  });

  it('mockMatchesFilters reads the filters like the server', () => {
    const p = { lastLogin: null, oidcGroups: [] } as unknown as AdminPrincipal;
    const old = { lastLogin: '2026-01-01T00:00:00Z', oidcGroups: ['x'] } as unknown as AdminPrincipal;
    expect(mockMatchesFilters(p, undefined)).toBe(true);
    expect(mockMatchesFilters(p, {})).toBe(true);
    expect(mockMatchesFilters(p, { lastLoginBefore: '2026-07-01' })).toBe(false);
    expect(mockMatchesFilters(p, { lastLoginBefore: '2026-07-01', includeNever: true })).toBe(true);
    expect(mockMatchesFilters(old, { lastLoginBefore: '2026-07-01' })).toBe(true);
    expect(mockMatchesFilters(old, { includeNever: true })).toBe(false);
    expect(mockMatchesFilters(old, { hasGroups: false })).toBe(false);
    expect(mockMatchesFilters(old, { hasGroups: true })).toBe(true);
  });
});
