import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  type ActivatedRouteSnapshot,
  type RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';
import { isObservable, type Observable } from 'rxjs';
import { authGuard } from './auth.guard';
import { routes } from '../../app.routes';
import { USE_MOCK_API } from '../api/api.config';
import { ToastService } from '@stupa-makers/ui-kit';
import type { Principal } from '../api/models';
import {
  createLocationMock,
  provideLocationMock,
  type LocationMock,
} from '../../../testing/location-mock';
import { kindSpies } from '../../../testing/toast';

const MEMBER: Principal = {
  sub: '1',
  display_name: 'Mia',
  email: 'mia@stupa',
  roles: ['member'],
  permissions: ['org.application.view'],
  groups: [],
};

describe('authGuard', () => {
  let http: HttpTestingController;
  let location: LocationMock;
  let assign: jest.Mock<void, [string]>;

  beforeEach(() => {
    sessionStorage.clear();
    location = createLocationMock();
    assign = location.assign;
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: false },
        provideLocationMock(location),
      ],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  /** Runs the guard, flushes the `/me` probe and returns the result. */
  function run(
    data: Record<string, unknown>,
    principal: Principal | null,
  ): boolean | UrlTree {
    let result!: boolean | UrlTree;
    TestBed.runInInjectionContext(() => {
      const out = authGuard(
        { data } as unknown as ActivatedRouteSnapshot,
        {} as RouterStateSnapshot,
      );
      (out as Observable<boolean | UrlTree>).subscribe((r) => (result = r));
    });
    http.expectOne('/api/auth/me').flush(principal, principal ? {} : { status: 401, statusText: 'Unauthorized' });
    return result;
  }

  it('returns an Observable', () => {
    TestBed.runInInjectionContext(() => {
      const out = authGuard(
        { data: {} } as unknown as ActivatedRouteSnapshot,
        {} as RouterStateSnapshot,
      );
      expect(isObservable(out)).toBe(true);
      (out as Observable<unknown>).subscribe();
    });
    http.expectOne('/api/auth/me').flush(null, { status: 401, statusText: 'Unauthorized' });
  });

  it('redirects anonymous users to OIDC login and blocks the route', () => {
    expect(run({}, null)).toBe(false);
    expect(assign).toHaveBeenCalledWith('/api/auth/login');
  });

  it('returns to the blocked target after the login', () => {
    let result!: boolean | UrlTree;
    TestBed.runInInjectionContext(() => {
      const out = authGuard(
        { data: {} } as unknown as ActivatedRouteSnapshot,
        { url: '/applications/a1#comment-c1' } as RouterStateSnapshot,
      );
      (out as Observable<boolean | UrlTree>).subscribe((r) => (result = r));
    });
    http.expectOne('/api/auth/me').flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(result).toBe(false);
    expect(assign).toHaveBeenCalledWith('/api/auth/login?returnTo=%2Fapplications%2Fa1%23comment-c1');
  });

  it('goes home instead of looping when a login just came back without a session', () => {
    sessionStorage.setItem('auth.loginStartedAt', String(Date.now() - 5_000));
    const result = run({}, null);
    expect(result).toBeInstanceOf(UrlTree);
    expect(String(result)).toBe('/');
    expect(assign).not.toHaveBeenCalled();
    expect(sessionStorage.getItem('auth.loginStartedAt')).toBeNull();
  });

  it('logs in again when the last login is older than a minute', () => {
    sessionStorage.setItem('auth.loginStartedAt', String(Date.now() - 120_000));
    expect(run({}, null)).toBe(false);
    expect(assign).toHaveBeenCalledWith('/api/auth/login');
    expect(sessionStorage.getItem('auth.loginStartedAt')).not.toBeNull();
  });

  it('allows an authenticated user when no permission is required', () => {
    expect(run({}, MEMBER)).toBe(true);
  });

  it('allows when the principal holds a required permission', () => {
    expect(run({ permission: 'org.application.view' }, MEMBER)).toBe(true);
  });

  it('allows when the principal holds any of several required permissions', () => {
    expect(run({ permission: ['admin.config', 'org.application.view'] }, MEMBER)).toBe(true);
  });

  it('redirects to the forbidden page and toasts when the permission is missing', () => {
    const toast = TestBed.inject(ToastService);
    const toastSpy = jest.spyOn(kindSpies(toast), 'error');
    const result = run({ permission: 'admin.config' }, MEMBER);
    expect(result).toBeInstanceOf(UrlTree);
    expect((result as UrlTree).toString()).toBe('/forbidden');
    expect(toastSpy).toHaveBeenCalled();
  });

  /** The route data mirrors the real /meetings route. */
  it('allows a team member onto allowTeamMember routes without the permission', () => {
    const inTeam: Principal = {
      ...MEMBER,
      permissions: [],
      teams: [{ id: 'g1', name: 'StuPa' }],
    };
    const data = { teamPermission: ['team.meeting.run'], allowTeamMember: true };
    expect(run(data, inTeam)).toBe(true);
  });

  it('still forbids allowTeamMember routes when the user is in no team', () => {
    const noTeam: Principal = { ...MEMBER, permissions: [], teams: [] };
    const data = { teamPermission: ['team.meeting.run'], allowTeamMember: true };
    expect(run(data, noTeam)).toBeInstanceOf(UrlTree);
  });

  /** Each account reads the root team, so `/teams` opens for each session (spec 003571). */
  describe('the routes of the page Teams', () => {
    const shell = routes.find((r) => r.children?.some((c) => c.path === 'teams'));
    const teams = shell!.children!.find((c) => c.path === 'teams')!;
    const noTeam: Principal = { ...MEMBER, permissions: [], teams: [], team_permissions: {} };

    it.each(['', ':id'])('lets an account without a membership onto teams/%s', (path) => {
      const child = teams.children!.find((c) => c.path === path)!;
      expect(run({ ...teams.data, ...child.data }, noTeam)).toBe(true);
    });
  });

  it('allows teamPermission routes with the permission in any team', () => {
    const chair: Principal = {
      ...MEMBER,
      team_permissions: { g1: ['team.meeting.run'] },
    };
    expect(run({ teamPermission: 'team.meeting.run' }, chair)).toBe(true);
  });

  it('forbids teamPermission routes without the permission in any team', () => {
    const member: Principal = { ...MEMBER, team_permissions: { g1: ['team.vote.cast'] } };
    expect(run({ teamPermission: 'team.meeting.run' }, member)).toBeInstanceOf(UrlTree);
  });

  it('keeps the role admin alone from teamPermission routes (spec 003539)', () => {
    const admin: Principal = { ...MEMBER, roles: ['admin'] };
    expect(run({ teamPermission: 'team.meeting.run' }, admin)).toBeInstanceOf(UrlTree);
  });

  it('lets a team key of a root role onto teamPermission routes (spec 003538)', () => {
    const lead: Principal = { ...MEMBER, permissions: ['team.meeting.run'] };
    expect(run({ teamPermission: 'team.meeting.run' }, lead)).toBe(true);
  });

  it('accepts either a global or a team permission when a route names both', () => {
    const viewer: Principal = { ...MEMBER, permissions: ['team.meeting.view'] };
    const data = { permission: ['team.meeting.view'], teamPermission: ['team.meeting.run'] };
    expect(run(data, viewer)).toBe(true);
  });

  it('allows scoped-budget-view members onto allowScopedBudgetView routes', () => {
    const scoped: Principal = {
      ...MEMBER,
      permissions: [],
      has_scoped_budget_view: true,
    };
    const data = { permission: ['org.finance.budget.view'], allowScopedBudgetView: true };
    expect(run(data, scoped)).toBe(true);
  });

  it('forbids allowScopedBudgetView routes when the principal lacks the scoped view', () => {
    const noScope: Principal = {
      ...MEMBER,
      permissions: [],
      has_scoped_budget_view: false,
    };
    const data = { permission: ['org.finance.budget.view'], allowScopedBudgetView: true };
    expect(run(data, noScope)).toBeInstanceOf(UrlTree);
  });

  it('lets any authenticated user onto allowAuthenticated routes', () => {
    const anyUser: Principal = { ...MEMBER, permissions: [], teams: [] };
    const data = { permission: ['org.finance.budget.view'], allowAuthenticated: true };
    expect(run(data, anyUser)).toBe(true);
  });

  /**
   * A reader with `org.application.view` and no team voting right opens a vote at /voting/:id. Every
   * way back goes to /voting, so the list child must let them in too. The empty-path child inherits
   * the data of its parent (`emptyOnly`).
   */
  describe('the vote routes, for a reader of one vote', () => {
    const shell = routes.find((r) => r.children?.some((c) => c.path === 'voting'));
    const voting = shell!.children!.find((c) => c.path === 'voting')!;
    const child = (path: string) => voting.children!.find((c) => c.path === path)!;
    const reader: Principal = { ...MEMBER, teams: [] };

    it('lets them onto the list (/voting)', () => {
      expect(run({ ...voting.data, ...child('').data }, reader)).toBe(true);
    });

    it('lets them onto the vote (/voting/:id)', () => {
      expect(run({ ...child(':id').data }, reader)).toBe(true);
    });

    it('keeps the gate of the parent data, which the navigation entry reads', () => {
      expect(run({ ...voting.data }, reader)).toBeInstanceOf(UrlTree);
    });
  });

});
