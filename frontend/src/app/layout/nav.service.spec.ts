import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { USE_MOCK_API } from '@core/api/api.config';
import type { Principal } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { createLocationMock, provideLocationMock } from '../../testing/location-mock';
import { ADMIN_PAGES } from '../pages/admin/admin-list/admin-pages';
import { ADMIN_AREA_PERMISSIONS, BOTTOM_BAR_KEYS, NAV_ITEMS, NavService, featuresOf } from './nav.service';
import { routes } from '../app.routes';

const BASE: Principal = { sub: '1', roles: ['member'], permissions: [], groups: [] } as unknown as Principal;

function keysFor(principal: Principal | null): string[] {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      provideLocationMock(createLocationMock()),
    ],
  });
  const auth = TestBed.inject(AuthService);
  auth.ensureLoaded().subscribe();
  const req = TestBed.inject(HttpTestingController).expectOne('/api/auth/me');
  if (principal) req.flush(principal);
  else req.flush(null, { status: 401, statusText: 'Unauthorized' });
  return TestBed.inject(NavService)
    .visible()
    .map((i) => i.key);
}


describe('NavService', () => {
  it('shows nothing to a visitor who is not signed in', () => {
    expect(keysFor(null)).toEqual([]);
  });

  it('shows a plain member only the personal areas', () => {
    expect(keysFor(BASE)).toEqual(['activity', 'applications', 'apply', 'tasks', 'todos', 'calendar', 'teams', 'events', 'documents']);
  });

  it('opens the budget areas with a global budget right', () => {
    expect(keysFor({ ...BASE, permissions: ['org.finance.booking.manage'] })).toEqual([
      'activity',
      'applications',
      'apply',
      'tasks',
      'todos',
      'calendar',
      'teams',
      'budget',
      'expenses',
      'invoices',
      'orders',
      'events',
      'documents',
    ]);
  });

  /** (spec 002883): "Bestellungen" needs `org.finance.order.manage` or a read permission of the Haushalt. */
  it.each([
    [['org.finance.order.manage'], true],
    [['org.finance.budget.view'], true],
    [['org.finance.budget.configure'], true],
    [['org.finance.booking.manage'], true],
    [['org.finance.export'], false],
    [[], false],
  ])('opens the Bestellungen with org.finance.order.manage or a budget read permission: %j', (permissions, open) => {
    expect(keysFor({ ...BASE, permissions }).includes('orders')).toBe(open);
  });

  it('puts the Bestellungen after the invoices, with the routes of the list, the form and the detail', () => {
    const item = NAV_ITEMS.find((i) => i.key === 'orders');
    expect(item).toMatchObject({ path: '/orders', labelKey: 'nav.orders', feature: 'orders', place: 'main' });
    expect(NAV_ITEMS.findIndex((i) => i.key === 'orders')).toBe(NAV_ITEMS.findIndex((i) => i.key === 'invoices') + 1);
    const route = routes.flatMap((r) => [r, ...(r.children ?? [])]).find((r) => r.path === 'orders');
    expect(route?.data).toMatchObject({ title: 'nav.orders', permission: ['org.finance.order.manage', 'org.finance.budget.view', 'org.finance.budget.configure', 'org.finance.booking.manage'] });
    expect(route?.children?.map((c) => c.path)).toEqual(['', 'new', ':id/edit', ':id']);
  });

  /** (spec 003027): the entry "Veranstaltungen" right after "Bestellungen". */
  it('puts the Veranstaltungen after the Bestellungen, with the routes of the list, the form and the detail', () => {
    const item = NAV_ITEMS.find((i) => i.key === 'events');
    expect(item).toMatchObject({ path: '/events', labelKey: 'nav.events', feature: 'events', permissions: [], place: 'main' });
    expect(NAV_ITEMS.findIndex((i) => i.key === 'events')).toBe(NAV_ITEMS.findIndex((i) => i.key === 'orders') + 1);
    const route = routes.flatMap((r) => [r, ...(r.children ?? [])]).find((r) => r.path === 'events');
    expect(route?.data).toMatchObject({ title: 'nav.events' });
    expect(route?.children?.map((c) => c.path)).toEqual(['', 'new', ':id/edit', ':id']);
  });

  /** (spec 001420) and 001421: the entry "Graph" needs `org.graph.view`. */
  it('opens the graph with org.graph.view, after the Veranstaltungen', () => {
    expect(keysFor({ ...BASE, permissions: ['org.graph.view'] })).toEqual(['activity', 'applications', 'apply', 'tasks', 'todos', 'calendar', 'teams', 'events', 'graph', 'documents']);
    const item = NAV_ITEMS.find((i) => i.key === 'graph');
    expect(item).toMatchObject({ path: '/graph', labelKey: 'nav.graph', permissions: ['org.graph.view'], place: 'main' });
    expect(NAV_ITEMS.findIndex((i) => i.key === 'graph')).toBe(NAV_ITEMS.findIndex((i) => i.key === 'events') + 1);
    const route = routes.flatMap((r) => [r, ...(r.children ?? [])]).find((r) => r.path === 'graph');
    expect(route?.data).toMatchObject({ title: 'nav.graph', permission: 'org.graph.view' });
  });

  it('shows the To-Dos to every session, after the tasks', () => {
    const todos = NAV_ITEMS.find((i) => i.key === 'todos');
    expect(todos).toMatchObject({ path: '/todos', labelKey: 'nav.todos', icon: 'circleok', permissions: [] });
    expect(NAV_ITEMS.findIndex((i) => i.key === 'todos')).toBe(NAV_ITEMS.findIndex((i) => i.key === 'tasks') + 1);
  });

  /** (spec 000710): a person without a Team sees the Kalender too. */
  it('shows the Kalender to every session, after the Boards', () => {
    const calendar = NAV_ITEMS.find((i) => i.key === 'calendar');
    expect(calendar).toMatchObject({ path: '/calendar', labelKey: 'nav.calendar', icon: 'cal', permissions: [] });
    expect(NAV_ITEMS.findIndex((i) => i.key === 'calendar')).toBe(NAV_ITEMS.findIndex((i) => i.key === 'todos') + 1);
    expect(keysFor(BASE)).toContain('calendar');
  });

  /** Specs 001270, 001300: every session has the activity page, as the first entry. */
  it('shows the Aktivität to every session, as the first entry', () => {
    const activity = NAV_ITEMS.find((i) => i.key === 'activity');
    expect(activity).toMatchObject({ path: '/activity', labelKey: 'nav.activity', icon: 'history', permissions: [] });
    expect(NAV_ITEMS.findIndex((i) => i.key === 'activity')).toBe(0);
  });

  it('opens the administration with any area-admin right', () => {
    expect(keysFor({ ...BASE, permissions: ['org.backup.manage'] })).toContain('admin');
  });

  /** An entry of the admin navigation must never sit behind a hidden "Verwaltung". */
  it('opens the administration for every page of the admin navigation', () => {
    for (const page of ADMIN_PAGES) {
      for (const p of page.permissions) expect(ADMIN_AREA_PERMISSIONS).toContain(p);
    }
    expect(keysFor({ ...BASE, permissions: ['org.finance.budget.configure'] })).toContain('admin');
  });

  it('opens "Hilfe" with org.admin.site.manage (spec 003280)', () => {
    const admin = routes[0].children?.find((r) => r.path === 'admin');
    const page = admin?.children?.find((r) => r.path === 'help');
    expect(page?.data?.['permission']).toEqual('org.admin.site.manage');
    expect(ADMIN_PAGES.find((p) => p.link === 'help')?.permissions).toEqual(['org.admin.site.manage']);
  });

  it('opens meetings for team.protocol.edit in a team, without the voting area', () => {
    const keys = keysFor({ ...BASE, team_permissions: { g1: ['team.protocol.edit'] } });
    expect(keys).toContain('meetings');
    expect(keys).not.toContain('voting');
  });

  it('opens the teams for a member of a team, after the meetings', () => {
    const keys = keysFor({ ...BASE, teams: [{ id: 'g1', name: 'StuPa' }] } as unknown as Principal);
    expect(keys).toContain('teams');
    expect(keys.indexOf('teams')).toBe(keys.indexOf('meetings') + 1);
  });

  /** Each account reads the root team (spec 003571). */
  it('shows the teams to an account without a membership, without the meetings', () => {
    const keys = keysFor({ ...BASE, teams: [], team_permissions: {} });
    expect(keys).toContain('teams');
    expect(keys).not.toContain('meetings');
  });

  /** The role `admin` holds a team key only when given (spec 003539). */
  it('keeps the meetings and the voting area from the role admin alone', () => {
    const keys = keysFor({ ...BASE, roles: ['admin'] });
    expect(keys).not.toContain('meetings');
    expect(keys).not.toContain('voting');
  });

  /** A team key of a role of the root team acts in each team (spec 003538). */
  it('opens the voting area with team.vote.run of a root role', () => {
    expect(keysFor({ ...BASE, permissions: ['team.vote.run'] })).toContain('voting');
  });

  /** (spec 003495): a signed-in person has no group "Öffentlich" and no public page in the navigation. */
  it('shows no public page to a signed-in person', () => {
    const keys = keysFor({ ...BASE, roles: ['admin'] });
    for (const key of ['protocols', 'decisions', 'publicCalendar']) expect(keys).not.toContain(key);
    expect(NAV_ITEMS.some((i) => 'group' in i)).toBe(false);
  });

  it('shows "Antrag stellen" with fileplus right after Anträge and keeps it out of the phone bar (spec 003453)', () => {
    const keys = keysFor(BASE);
    expect(keys.indexOf('apply')).toBe(keys.indexOf('applications') + 1);
    const apply = NAV_ITEMS.find((i) => i.key === 'apply');
    expect(apply).toEqual(expect.objectContaining({ path: '/apply', icon: 'fileplus', labelKey: 'nav.apply', permissions: [] }));
    expect(BOTTOM_BAR_KEYS).not.toContain('apply');
  });

  it('keeps the teams out of the phone bar', () => {
    expect(BOTTOM_BAR_KEYS).not.toContain('teams');
  });

  it('points every entry at a route the app has, with the same gate', () => {
    const paths = new Set((routes[0].children ?? []).map((r) => `/${r.path}`));
    for (const item of NAV_ITEMS) expect(paths).toContain(item.path);
  });

  /** Spec 000758: a feature that is off has no entry in the navigation. */
  describe('with features off', () => {
    afterEach(() => localStorage.clear());

    const ALL = { ...BASE, roles: ['admin'], permissions: ['org.finance.booking.manage', 'team.vote.run', 'team.meeting.run', 'org.graph.view'] };

    it.each([
      ['activity', ['activity']],
      ['todos', ['todos']],
      ['calendar', ['calendar']],
      ['meetings', ['meetings']],
      ['voting', ['voting']],
      ['budget', ['budget', 'expenses']],
      ['invoices', ['invoices']],
      ['orders', ['orders']],
      ['events', ['events']],
      ['graph', ['graph']],
      ['documents', ['documents']],
    ])('hides the entries of %s', (feature, hidden) => {
      localStorage.setItem('ap.features.off', JSON.stringify([feature]));
      const keys = keysFor(ALL as Principal);
      for (const key of hidden) expect(keys).not.toContain(key);
      expect(keys).toContain('applications');
    });

    /** Spec 000756: `Öffentliche Seiten` off keeps the internal Sitzungen and Kalender. */
    it('keeps the internal pages while the public pages are off', () => {
      localStorage.setItem('ap.features.off', JSON.stringify(['public']));
      const keys = keysFor(ALL as Principal);
      expect(keys).toEqual(expect.arrayContaining(['meetings', 'calendar']));
    });

    it('shows every entry of a feature while all are on', () => {
      const keys = keysFor(ALL as Principal);
      // "Personal" also needs an answer of the server, see the tests below.
      for (const item of NAV_ITEMS.filter((i) => i.feature && i.key !== 'staff')) expect(keys).toContain(item.key);
    });
  });

  /** Spec 003632: the entry "Personal" shows for a person with a view of the page. */
  describe('the entry Personal', () => {
    afterEach(() => localStorage.clear());

    function staffKeys(me: object | null): string[] {
      keysFor(BASE);
      TestBed.tick();
      const req = TestBed.inject(HttpTestingController).expectOne('/api/staff/me');
      if (me) req.flush(me);
      else req.flush(null, { status: 404, statusText: 'Not Found' });
      return TestBed.inject(NavService)
        .visible()
        .map((i) => i.key);
    }

    it.each([
      [{ employment: { id: 'e-1' }, approves: false, manages: false, views: false }],
      [{ employment: null, approves: true, manages: false, views: false }],
      [{ employment: null, approves: false, manages: true, views: false }],
    ])('shows for an employment or a permission to approve or to manage', (me) => {
      expect(staffKeys(me)).toContain('staff');
    });

    it('does not show for a holder of only the permission to view absences', () => {
      expect(staffKeys({ employment: null, approves: false, manages: false, views: true })).not.toContain('staff');
    });

    it('does not show for a person outside the feature', () => {
      expect(staffKeys(null)).not.toContain('staff');
    });

    it('does not show and asks nothing while the feature is off', () => {
      localStorage.setItem('ap.features.off', JSON.stringify(['staff']));
      expect(keysFor(BASE)).not.toContain('staff');
      TestBed.tick();
      TestBed.inject(HttpTestingController).expectNone('/api/staff/me');
    });
  });
});

describe('featuresOf', () => {
  it('gives no feature, one feature or each feature of an entry', () => {
    expect(featuresOf({})).toEqual([]);
    expect(featuresOf({ feature: 'graph' })).toEqual(['graph']);
    expect(featuresOf({ feature: ['graph', 'documents'] })).toEqual(['graph', 'documents']);
  });
});
