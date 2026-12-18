import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { AuthService, loginReturnTo } from './auth.service';
import { USE_MOCK_API } from '../api/api.config';
import { IS_INSTALLED_APP } from '@stupa-makers/ui-kit/pwa';
import type { Principal } from '../api/models';
import {
  createLocationMock,
  provideLocationMock,
  type LocationMock,
} from '../../../testing/location-mock';

const PRINCIPAL: Principal = {
  sub: '1',
  display_name: 'Mia',
  email: 'mia@stupa',
  roles: ['member'],
  permissions: ['team.vote.cast'],
  groups: [],
};

describe('AuthService', () => {
  let auth: AuthService;
  let http: HttpTestingController;
  let location: LocationMock;
  let assign: jest.Mock<void, [string]>;

  beforeEach(() => {
    sessionStorage.clear();
    location = createLocationMock();
    assign = location.assign;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: false },
        provideLocationMock(location),
      ],
    });
    auth = TestBed.inject(AuthService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  /** The load is memoized, so there is only one HTTP call. */
  it('loads the principal once and exposes permission checks', () => {
    auth.ensureLoaded().subscribe();
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);

    expect(auth.isAuthenticated()).toBe(true);
    expect(auth.can('team.vote.cast')).toBe(true);
    expect(auth.can('admin.config')).toBe(false);
    expect(auth.canAny('admin.config', 'team.vote.cast')).toBe(true);
    expect(auth.canAny('admin.config')).toBe(false);
    expect(auth.displayName()).toBe('Mia');
    expect(auth.roles()).toEqual(['member']);
  });

  /** F/applications/applications/000588: the header shows "Abmelden" for an e-mail session. */
  it('marks an applicant session until the logout', () => {
    expect(auth.applicantSession()).toBe(false);
    auth.markApplicantSession();
    expect(auth.applicantSession()).toBe(true);
    auth.logout();
    http.expectOne('/api/auth/logout').flush({ logout_url: null });
    expect(auth.applicantSession()).toBe(false);
    expect(assign).toHaveBeenCalledWith('/');
  });

  it('falls back to email then placeholder for the display name', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({ ...PRINCIPAL, display_name: null });
    expect(auth.displayName()).toBe('mia@stupa');
  });

  it('stays anonymous when /me returns 401', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(auth.isAuthenticated()).toBe(false);
    expect(auth.can('team.vote.cast')).toBe(false);
    expect(auth.displayName()).toBe('—');
  });

  it('redirects to the OIDC login endpoint', () => {
    auth.login();
    expect(assign).toHaveBeenCalledWith('/api/auth/login');
  });

  it('returns to the current page after the login', () => {
    location.pathname = '/applications/a1';
    location.search = '?tab=x';
    location.hash = '#comment-c1';
    auth.login();
    expect(assign).toHaveBeenCalledWith(
      '/api/auth/login?returnTo=%2Fapplications%2Fa1%3Ftab%3Dx%23comment-c1',
    );
  });

  it('marks a started login and clears the mark once a principal loads', () => {
    auth.login();
    expect(sessionStorage.getItem('auth.loginStartedAt')).not.toBeNull();
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);
    expect(sessionStorage.getItem('auth.loginStartedAt')).toBeNull();
  });

  it('returns to the target it is given', () => {
    auth.login('/todos/b1?view=list');
    expect(assign).toHaveBeenCalledWith('/api/auth/login?returnTo=%2Ftodos%2Fb1%3Fview%3Dlist');
  });

  it('keeps only safe parts of the return target', () => {
    expect(loginReturnTo('/')).toBeNull();
    expect(loginReturnTo('/api/auth/me')).toBeNull();
    expect(loginReturnTo('https://evil.example/x')).toBeNull();
    expect(loginReturnTo('//evil.example/x')).toBeNull();
    expect(loginReturnTo('/my-applications/a1#t=secret')).toBe('/my-applications/a1');
    expect(loginReturnTo('/status?t=secret&app=a1')).toBe('/status?app=a1');
    expect(loginReturnTo('/applications/a1#comments')).toBe('/applications/a1#comments');
    expect(loginReturnTo('/applications/a1#comment-0d4c-11')).toBe('/applications/a1#comment-0d4c-11');
  });

  it('starts the login of the installed app with client=pwa', () => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: false },
        provideLocationMock(location),
        { provide: IS_INSTALLED_APP, useValue: () => true },
      ],
    });
    TestBed.inject(AuthService).login();
    expect(assign).toHaveBeenCalledWith('/api/auth/login?client=pwa');
    http = TestBed.inject(HttpTestingController);
  });

  it('logs out, clears the principal and follows the RP logout url', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);

    auth.logout();
    http.expectOne('/api/auth/logout').flush({ logout_url: 'https://idp/logout' });

    expect(auth.isAuthenticated()).toBe(false);
    expect(assign).toHaveBeenCalledWith('https://idp/logout');
  });

  it('logs out to home when no RP logout url is returned', () => {
    auth.logout();
    http.expectOne('/api/auth/logout').flush({ logout_url: null });
    expect(assign).toHaveBeenCalledWith('/');
  });

  it('logs out gracefully even if the request errors', () => {
    auth.logout();
    http
      .expectOne('/api/auth/logout')
      .flush(null, { status: 500, statusText: 'Server Error' });
    expect(assign).toHaveBeenCalledWith('/');
  });

  it('exposes derived principal signals (id, teams, scoped/manage/substitute flags)', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({
      ...PRINCIPAL,
      teams: [{ id: 'g1', name: 'StuPa', slug: 'stupa' }],
      session_manage_teams: ['g1'],
      has_scoped_budget_view: true,
      in_substitute_pool: true,
    });
    expect(auth.userId()).toBe('1');
    expect(auth.teams()).toEqual([{ id: 'g1', name: 'StuPa', slug: 'stupa' }]);
    expect(auth.sessionManageTeams()).toEqual(['g1']);
    expect(auth.hasScopedBudgetView()).toBe(true);
    expect(auth.inSubstitutePool()).toBe(true);
  });

  it('checks team permissions per team and in any team', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({
      ...PRINCIPAL,
      permissions: [],
      team_permissions: { g1: ['team.meeting.run', 'team.protocol.edit'], g2: ['team.vote.cast'] },
    });
    expect(auth.canInTeam('g1', 'team.meeting.run')).toBe(true);
    expect(auth.canInTeam('g2', 'team.meeting.run')).toBe(false);
    expect(auth.canInTeam('g9', 'team.vote.cast')).toBe(false);
    expect(auth.canInAnyTeam('team.protocol.edit')).toBe(true);
    expect(auth.canInAnyTeam('team.protocol.finalize')).toBe(false);
  });

  /** The role `admin` holds a key of the scope `team` only when given (spec 003539). */
  it('gives the role admin alone no team permission', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({ ...PRINCIPAL, roles: ['admin'], permissions: [] });
    expect(auth.can('team.meeting.run')).toBe(false);
    expect(auth.canInTeam('g1', 'team.meeting.run')).toBe(false);
    expect(auth.canInAnyTeam('team.protocol.finalize')).toBe(false);
  });

  /** A team key of a role of the root team acts in each team (spec 003538). */
  it('lets a team key of a root role pass in each team, without the role admin', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({
      ...PRINCIPAL,
      permissions: ['team.meeting.run'],
      team_permissions: { g2: ['team.vote.cast'] },
    });
    expect(auth.can('team.meeting.run')).toBe(true);
    expect(auth.canInTeam('g1', 'team.meeting.run')).toBe(true);
    expect(auth.canInTeam('g2', 'team.meeting.run')).toBe(true);
    expect(auth.canInAnyTeam('team.meeting.run')).toBe(true);
    expect(auth.canInTeam('g1', 'team.vote.run')).toBe(false);
  });

  /**
   * Without a principal every derived signal uses its empty or false fallback, and a report marks
   * nothing. With a principal that lacks the optional fields the fallbacks still apply. A report of
   * this session opens the tab at once; a second report changes nothing.
   */
  it('defaults the derived signals when the principal omits them / is anonymous', () => {
    expect(auth.userId()).toBeNull();
    expect(auth.teams()).toEqual([]);
    expect(auth.roles()).toEqual([]);
    expect(auth.sessionManageTeams()).toEqual([]);
    expect(auth.teamPermissions()).toEqual({});
    expect(auth.hasScopedBudgetView()).toBe(false);
    expect(auth.inSubstitutePool()).toBe(false);

    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);
    expect(auth.teams()).toEqual([]);
    expect(auth.sessionManageTeams()).toEqual([]);
    expect(auth.hasScopedBudgetView()).toBe(false);
    expect(auth.inSubstitutePool()).toBe(false);
  });

  it('falls back to the placeholder display name when name and email are blank', () => {
    auth.ensureLoaded().subscribe();
    http
      .expectOne('/api/auth/me')
      .flush({ ...PRINCIPAL, display_name: null, email: '' });
    expect(auth.displayName()).toBe('—');
  });

  /** An empty permission list makes canAny true, so any session passes. */
  it('grants the role admin each organisation permission but the three org.staff keys', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({ ...PRINCIPAL, roles: ['admin'], permissions: [] });
    expect(auth.can('org.admin.role.manage')).toBe(true);
    expect(auth.canAny('team.view', 'org.audit.view')).toBe(true);
    expect(auth.can('org.staff.manage')).toBe(false);
    expect(auth.can('org.staff.approve')).toBe(false);
    expect(auth.can('org.staff.absence.view')).toBe(false);
    expect(auth.canAny()).toBe(true);
  });

  it('grants the role admin an org.staff key that its role holds', () => {
    auth.ensureLoaded().subscribe();
    http
      .expectOne('/api/auth/me')
      .flush({ ...PRINCIPAL, roles: ['admin'], permissions: ['org.staff.manage'] });
    expect(auth.can('org.staff.manage')).toBe(true);
  });

  /** Logout resets the cached principal$, so a new ensureLoaded calls /me again. */
  it('re-loads the principal after logout clears the memoised observable', () => {
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);

    auth.logout();
    http.expectOne('/api/auth/logout').flush({ logout_url: null });

    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);
    expect(auth.isAuthenticated()).toBe(true);
  });

  it('handleUnauthorized re-authenticates only when a principal was present', () => {
    auth.handleUnauthorized();
    expect(assign).not.toHaveBeenCalled();

    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush(PRINCIPAL);
    auth.handleUnauthorized();

    expect(auth.isAuthenticated()).toBe(false);
    expect(assign).toHaveBeenCalledWith('/api/auth/login');
  });
});
