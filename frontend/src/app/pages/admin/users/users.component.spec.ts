import { of, throwError } from 'rxjs';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AuthService } from '@core/auth/auth.service';
import { loadErrorToast, retryLoadError, toastWith } from '../../../../testing/load-error';
import { ToastService } from '@stupa-makers/ui-kit';
import type { AdminPrincipal, GroupMapping, Role, RoleAssignment } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { principalFilters, UsersComponent } from './users.component';
import { toastMock } from '../../../../testing/toast';

const ROLES: Role[] = [
  {
    id: 'r-admin',
    key: 'admin',
    label: { de: 'administrator', en: 'administrator' },
    permissions: ['org.admin.role.manage'],
  },
  {
    id: 'r-member',
    key: 'member',
    label: { de: 'mitglied', en: 'member' },
    permissions: ['org.application.view'],
  },
  { id: 'r-ref', key: 'referent', label: { en: 'officer' }, permissions: [] },
];

const ADMIN_ASSIGN: RoleAssignment = {
  id: 'a-1',
  principalId: 'p-1',
  roleId: 'r-admin',
  grantedBy: 'bootstrap',
};

const PRINCIPALS: AdminPrincipal[] = [
  {
    id: 'p-1',
    sub: 'kc|alex',
    email: 'alex@x.de',
    displayName: 'Alex Admin',
    lastLogin: '2026-06-06T18:20:00+00:00',
    assignments: [ADMIN_ASSIGN],
    oidcGroups: ['stupa-referat', 'vote:g-1', 'unmapped'],
  },
  {
    id: 'p-3',
    sub: 'kc|sam',
    email: null,
    displayName: 'Sam Neu',
    lastLogin: null,
    assignments: [],
    oidcGroups: [],
  },
];

/**
 * The first mapping gives the same role as the bootstrap assignment, and the column shows it once.
 * A reserved group never gives a role, not even through a mapping.
 */
const MAPPINGS: GroupMapping[] = [
  { id: 'gm-1', oidcGroup: 'stupa-referat', roleId: 'r-ref' },
  { id: 'gm-2', oidcGroup: 'stupa-referat', roleId: 'r-admin' },
  { id: 'gm-3', oidcGroup: 'vote:g-1', roleId: 'r-member' },
];

function makeAuth(sub: string | null, canMappings = true, canMerge = false, canErase = false) {
  return {
    principal: () => (sub === null ? null : { sub }),
    can: (p: string) =>
      p === 'org.admin.user.manage' ||
      (canMappings && p === 'org.admin.role.manage') ||
      (canMerge && p === 'org.admin.user.merge') ||
      (canErase && p === 'org.privacy.erase'),
  } as unknown as AuthService;
}

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listRoles: jest.fn(() => of(ROLES.map((r) => ({ ...r })))),
    listPrincipals: jest.fn(() =>
      of(PRINCIPALS.map((p) => ({ ...p, assignments: [...p.assignments] }))),
    ),
    listGroupMappings: jest.fn(() => of(MAPPINGS.map((m) => ({ ...m })))),
    setPrincipalActive: jest.fn(() => of({ id: 'p-1', active: true })),
    previewPrincipalMerge: jest.fn(() => of(null)),
    mergePrincipal: jest.fn(() => of(null)),
    ...over,
  };
}

function makeToast() {
  return toastMock();
}

async function setup(
  api = makeApi(),
  auth = makeAuth(null),
  toast = makeToast(),
  queryParams: Record<string, string> = {},
) {
  const view = await render(UsersComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: auth },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: { queryParamMap: convertToParamMap(queryParams) },
          queryParamMap: of(convertToParamMap(queryParams)),
        },
      },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const inst = view.fixture.componentInstance as any;
  return { ...view, api, toast, inst };
}

/** Open every user row, so the roles, the groups and the last login show. */
async function openAll(): Promise<void> {
  for (const row of screen.getAllByRole('button', { expanded: false })) await userEvent.click(row);
}

describe('UsersComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * A global-search hit on a person lands here. A bare `/admin/users` opens the unfiltered list and
   * leaves the reader to search the same name a second time.
   */
  it('searches for the person the URL names', async () => {
    const api = makeApi();
    const { inst } = await setup(api, makeAuth(null), makeToast(), { q: 'kc|alex' });
    expect(api.listPrincipals).toHaveBeenCalledWith('kc|alex');
    expect(inst.search.text()).toBe('kc|alex');
    expect(api.listPrincipals).toHaveBeenCalledTimes(1);
  });

  /**
   * The e-mail address shows in full; a principal without one shows none. There is no assign, edit
   * or revoke control for roles.
   */
  it('lists principals with the capitalized, read-only roles on one line', async () => {
    await setup();
    await openAll();
    expect(screen.getByText('Alex Admin')).toBeInTheDocument();
    expect(screen.getByText('alex@x.de · Administrator, Referent')).toBeInTheDocument();
    expect(screen.getByText('Administrator, Referent')).toBeInTheDocument();
    expect(screen.queryByText(/administrator/)).not.toBeInTheDocument();
    expect(screen.getByText('Keine Rollen zugewiesen.')).toBeInTheDocument();
    expect(screen.getAllByRole('listitem').filter((li) => li.parentElement?.classList.contains('rcs__list'))).toHaveLength(2);
    expect(screen.queryByRole('button', { name: /Entziehen|Zuweisung|Rolle \+/ })).toBeNull();
  });

  it('shows the OIDC groups of each user, or a placeholder', async () => {
    await setup();
    await openAll();
    expect(screen.getAllByText('SSO-Gruppen (letzte Anmeldung)')).toHaveLength(2);
    expect(screen.getByText('stupa-referat')).toBeInTheDocument();
    expect(screen.getByText('unmapped')).toBeInTheDocument();
    expect(screen.getByText('Keine Gruppen.')).toBeInTheDocument();
  });

  /** The admin role appears once, and the vote: group gives nothing. */
  it('roleIds merges the global bootstrap roles with the mapped roles', async () => {
    const { inst } = await setup();
    expect(inst.roleIds(PRINCIPALS[0])).toEqual(['r-admin', 'r-ref']);
    expect(inst.roleIds(PRINCIPALS[1])).toEqual([]);
  });

  it('leaves out a role of a team: the row shows the roles of the organisation', async () => {
    const team = { ...MAPPINGS[0], id: 'm-team', roleId: 'r-of-a-team', oidcGroup: PRINCIPALS[0].oidcGroups[0] };
    const { inst } = await setup(makeApi({ listGroupMappings: jest.fn(() => of([team])) }));
    expect(inst.roleIds(PRINCIPALS[0])).toEqual(['r-admin']);
  });

  it('has no link to the group mappings (spec 002620)', async () => {
    await setup();
    expect(screen.queryByRole('link', { name: 'Gruppen-Zuordnung' })).toBeNull();
  });

  it('without org.admin.role.manage: no mapping request', async () => {
    const api = makeApi();
    const { inst } = await setup(api, makeAuth(null, false));
    expect(api.listGroupMappings).not.toHaveBeenCalled();
    expect(inst.roleIds(PRINCIPALS[0])).toEqual(['r-admin']);
  });

  it('a failed mapping load falls back to the bootstrap roles', async () => {
    const api = makeApi({ listGroupMappings: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst } = await setup(api);
    expect(inst.roleIds(PRINCIPALS[0])).toEqual(['r-admin']);
  });

  it('mySub is null without a logged-in principal', async () => {
    const { inst } = await setup();
    expect(inst.mySub()).toBeNull();
  });

  it('mySub is set when a principal is logged in', async () => {
    const { inst } = await setup(makeApi(), makeAuth('kc|alex'));
    expect(inst.mySub()).toBe('kc|alex');
  });

  /** r-ref has no German label, so the key is the fallback. */
  it('roleLabel resolves locale→de→key', async () => {
    const { inst } = await setup();
    expect(inst.roleLabel('r-admin')).toBe('administrator');
    expect(inst.roleLabel('r-ref')).toBe('referent');
  });

  it('roleLabel uses en when locale en', async () => {
    localStorage.setItem('ap.locale', 'en');
    const { inst } = await setup();
    expect(inst.roleLabel('r-ref')).toBe('officer');
  });

  it('userLabel prefers displayName, then email, then "Ohne Namen"', async () => {
    const { inst } = await setup();
    expect(inst.userLabel({ displayName: 'Name', email: 'e', sub: 's' })).toBe('Name');
    expect(inst.userLabel({ displayName: '', email: 'e@x', sub: 's' })).toBe('e@x');
    expect(inst.userLabel({ displayName: null, email: null, sub: 'sub-only' })).toBe('Ohne Namen');
  });

  it('a nameless account shows "Ohne Namen" with the sub only in the tooltip', async () => {
    const nameless = { ...PRINCIPALS[1], id: 'p-5', sub: 'kc|ghost', displayName: null, email: null };
    const api = makeApi({ listPrincipals: jest.fn(() => of([nameless])) });
    const { inst } = await setup(api);
    const name = screen.getByText('Ohne Namen');
    expect(name.closest('app-expand-row')).toHaveAttribute('title', 'kc|ghost');
    expect(screen.queryByText('kc|ghost')).toBeNull();
    expect(inst.userTitle(PRINCIPALS[0])).toBe('Alex Admin');
  });

  it('isSelf is true only when sub matches the logged-in sub', async () => {
    const { inst } = await setup(makeApi(), makeAuth('kc|alex'));
    expect(inst.isSelf(PRINCIPALS[0])).toBe(true);
    expect(inst.isSelf(PRINCIPALS[1])).toBe(false);
  });

  it('isSelf is false when there is no logged-in principal', async () => {
    const { inst } = await setup();
    expect(inst.isSelf(PRINCIPALS[0])).toBe(false);
  });

  describe('live search', () => {
    beforeEach(() => jest.useFakeTimers());
    afterEach(() => jest.useRealTimers());

    /** The debounce folds the four key presses into one request. */
    it('searches while the user types, without a "Suchen" button', async () => {
      const { api } = await setup();
      const user = userEvent.setup({ advanceTimers: jest.advanceTimersByTime });
      expect(screen.queryByRole('button', { name: 'Suchen' })).toBeNull();
      api.listPrincipals.mockClear();
      await user.type(screen.getByRole('searchbox', { name: 'Benutzer suchen' }), 'alex');
      expect(api.listPrincipals).not.toHaveBeenCalled();
      jest.advanceTimersByTime(260);
      expect(api.listPrincipals).toHaveBeenCalledTimes(1);
      expect(api.listPrincipals).toHaveBeenLastCalledWith('alex');
    });

    it('sends no request for one character and runs at once on Enter', async () => {
      const { api } = await setup();
      const user = userEvent.setup({ advanceTimers: jest.advanceTimersByTime });
      api.listPrincipals.mockClear();
      const box = screen.getByRole('searchbox', { name: 'Benutzer suchen' });
      await user.type(box, 'a');
      jest.advanceTimersByTime(260);
      expect(api.listPrincipals).not.toHaveBeenCalled();
      await user.type(box, 'l{Enter}');
      expect(api.listPrincipals).toHaveBeenCalledWith('al');
    });

    it('lists every user again when the × clears the field', async () => {
      const { api } = await setup();
      const user = userEvent.setup({ advanceTimers: jest.advanceTimersByTime });
      await user.type(screen.getByRole('searchbox', { name: 'Benutzer suchen' }), 'alex');
      jest.advanceTimersByTime(260);
      api.listPrincipals.mockClear();
      await user.click(screen.getByRole('button', { name: 'Suche leeren' }));
      expect(api.listPrincipals).toHaveBeenCalledWith('');
      expect(screen.getByRole('searchbox', { name: 'Benutzer suchen' })).toHaveValue('');
    });
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000576) and (spec 003279): a failed read is a toast with a retry. */
  it('search error path shows a toast with a retry', async () => {
    const api = makeApi({ listPrincipals: jest.fn(() => throwError(() => new Error('x'))) });
    await setup(api);
    expect(loadErrorToast()).toBe('Benutzer konnten nicht geladen werden.');
    const calls = api.listPrincipals.mock.calls.length;
    retryLoadError();
    expect(api.listPrincipals.mock.calls.length).toBe(calls + 1);
  });

  it('setActive activates and deactivates with the matching toast', async () => {
    const { api, inst, toast } = await setup();
    inst.setActive(PRINCIPALS[0], true);
    expect(api.setPrincipalActive).toHaveBeenCalledWith('p-1', true);
    inst.setActive(PRINCIPALS[0], false);
    expect(api.setPrincipalActive).toHaveBeenCalledWith('p-1', false);
    expect(toast.success).toHaveBeenCalledTimes(2);
  });

  it('setActive error path shows an error toast', async () => {
    const api = makeApi({ setPrincipalActive: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst, toast } = await setup(api);
    inst.setActive(PRINCIPALS[0], true);
    expect(toast.error).toHaveBeenCalled();
    api.setPrincipalActive.mockReturnValue(throwError(() => ({ status: 409, error: { code: 'last_role_admin' } })));
    inst.setActive(PRINCIPALS[0], false);
    expect(toast.error).toHaveBeenLastCalledWith('Das ist die letzte Person, die Rollen verwaltet.');
  });

  /**
   * Every row has a ⋮ menu that names its person, with no button beside it. Alex can be
   * deactivated; Sam is the signed-in user.
   */
  it('deactivates from the row menu, and the own account only with a reason', async () => {
    const { api, inst } = await setup(makeApi(), makeAuth('kc|sam'));
    const menus = screen.getAllByRole('button', { name: /^Weitere Aktionen: / });
    expect(menus[0]).toHaveAccessibleName('Weitere Aktionen: Alex Admin');
    expect(screen.queryByRole('button', { name: /^Deaktivieren/ })).toBeNull();
    const alex = inst.menuFor(PRINCIPALS[0])[0].items[0];
    expect(alex).toMatchObject({ id: 'deactivate', label: 'Deaktivieren', disabledReason: null });
    const sam = inst.menuFor(PRINCIPALS[1])[0].items[0];
    expect(sam.disabledReason).toBe('Du kannst dein eigenes Konto nicht deaktivieren.');
    await userEvent.click(menus[0]);
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Deaktivieren' }));
    expect(api.setPrincipalActive).toHaveBeenCalledWith('p-1', false);
  });

  it('greys out an inactive principal and offers "Aktivieren"', async () => {
    const api = makeApi({
      listPrincipals: jest.fn(() => of([{ ...PRINCIPALS[1], active: false }])),
    });
    const { container, inst } = await setup(api);
    expect(container.querySelector('.au__off')).not.toBeNull();
    expect(container.querySelector('app-status-text.st--muted')?.textContent?.trim()).toBe('Inaktiv');
    const item = inst.menuFor({ ...PRINCIPALS[1], active: false })[0].items[0];
    expect(item).toMatchObject({ id: 'activate', label: 'Aktivieren' });
    inst.onMenu(item, { ...PRINCIPALS[1], active: false });
    expect(api.setPrincipalActive).toHaveBeenCalledWith('p-3', true);
  });

  it('shows the last login as a date, else "nie"', async () => {
    await setup();
    await openAll();
    expect(screen.getByText('nie')).toBeInTheDocument();
    expect(screen.getByText(/06\.06\.2026/)).toBeInTheDocument();
  });

  it('shows the empty state when the search finds nobody', async () => {
    await setup(makeApi({ listPrincipals: jest.fn(() => of([])) }));
    expect(screen.getByText('Keine Benutzer gefunden.')).toBeInTheDocument();
  });

  describe('account merge', () => {
    const MERGED: AdminPrincipal = {
      id: 'p-9',
      sub: 'e03ad7d7',
      email: 'alt@x.de',
      displayName: 'Alex Alt',
      lastLogin: null,
      assignments: [],
      oidcGroups: [],
      active: false,
      mergedIntoId: 'p-1',
      mergedIntoName: 'Alex Admin',
      mergedAt: '2026-10-05T09:00:00+00:00',
    };

    it('a merged account shows "zusammengeführt in" and no action', async () => {
      const api = makeApi({ listPrincipals: jest.fn(() => of([MERGED, { ...MERGED, id: 'p-8', mergedIntoName: null }])) });
      const { container } = await setup(api, makeAuth(null, true, true));
      expect(screen.getByText('zusammengeführt in Alex Admin')).toBeInTheDocument();
      expect(screen.getByText('zusammengeführt in Konto ohne Namen')).toBeInTheDocument();
      expect(screen.queryByText('Inaktiv')).toBeNull();
      expect(container.querySelectorAll('.au__off')).toHaveLength(2);
      expect(screen.queryByRole('button', { name: /Aktivieren|Deaktivieren|Weitere Aktionen/ })).toBeNull();
    });

    it('without org.admin.user.merge the menu holds only the activation', async () => {
      const { inst } = await setup(makeApi(), makeAuth(null));
      expect(screen.getAllByRole('button', { name: /^Weitere Aktionen/ })).toHaveLength(2);
      expect(inst.menuFor(PRINCIPALS[1])[1].items).toEqual([]);
    });

    it('the row menu opens the merge dialog; the own account cannot be merged', async () => {
      const { inst } = await setup(makeApi(), makeAuth('kc|alex', true, true));
      const menus = screen.getAllByRole('button', { name: /^Weitere Aktionen: / });
      expect(menus).toHaveLength(2);
      const own = inst.menuFor(PRINCIPALS[0])[1].items[0];
      expect(own.disabledReason).toBe(
        'Dein eigenes Konto kannst du nicht in ein anderes Konto zusammenführen.',
      );
      const other = inst.menuFor(PRINCIPALS[1])[1].items[0];
      expect(other).toMatchObject({ id: 'merge', danger: true, disabledReason: null });
      inst.onMenu({ id: 'other', label: 'x' }, PRINCIPALS[1]);
      expect(inst.mergeSource()).toBeNull();
      inst.onMenu(other, PRINCIPALS[1]);
      expect(inst.mergeSource()).toEqual(PRINCIPALS[1]);
    });

    it('"Konto löschen (DSGVO)" needs org.privacy.erase and opens the privacy page', async () => {
      const { inst, fixture } = await setup(makeApi(), makeAuth(null, true, false, true));
      expect(screen.getAllByRole('button', { name: /^Weitere Aktionen: / })).toHaveLength(2);
      const items = inst.menuFor(PRINCIPALS[1])[1].items;
      expect(items.map((i: { id: string }) => i.id)).toEqual(['erase']);
      expect(items[0]).toMatchObject({ label: 'Konto löschen (DSGVO)', danger: true, disabledReason: null });
      const router = fixture.debugElement.injector.get(Router);
      const nav = jest.spyOn(router, 'navigate').mockResolvedValue(true);
      inst.onMenu(items[0], PRINCIPALS[1]);
      expect(nav).toHaveBeenCalledWith(['/admin/privacy'], { queryParams: { person: 'kc|sam' } });
    });

    it('the own account cannot be erased: the action has a reason', async () => {
      const { inst } = await setup(makeApi(), makeAuth('kc|alex', true, false, true));
      const own = inst.menuFor(PRINCIPALS[0])[1].items[0];
      expect(own.id).toBe('erase');
      expect(own.disabledReason).toBe(
        'Dein eigenes Konto kannst du nicht löschen. Bitte eine andere Administratorin oder einen anderen Administrator darum.',
      );
    });

    it('with both permissions the menu holds merge and erase', async () => {
      const { inst } = await setup(makeApi(), makeAuth(null, true, true, true));
      expect(inst.menuFor(PRINCIPALS[1])[1].items.map((i: { id: string }) => i.id)).toEqual(['merge', 'erase']);
    });

    it('a merge reloads the list', async () => {
      const { api, inst } = await setup(makeApi(), makeAuth(null, true, true));
      api.listPrincipals.mockClear();
      inst.onMerged();
      expect(api.listPrincipals).toHaveBeenCalled();
    });
  });

  describe('revoke rights', () => {
    function revokeAuth(sub: string | null = null) {
      return {
        principal: () => (sub === null ? null : { sub }),
        can: (p: string) => p === 'org.admin.user.manage' || p === 'org.admin.user.revoke_groups',
      } as unknown as AuthService;
    }
    const WITH_ACCESS = PRINCIPALS.map((p) => ({ ...p, hasAccess: p.id === 'p-1' }));

    it('principalFilters maps the chips to the query parameters', () => {
      const now = Date.parse('2026-10-09T12:00:00Z');
      expect(principalFilters('', '', now)).toBeUndefined();
      expect(principalFilters('90', '', now)).toEqual({ lastLoginBefore: '2026-07-11', includeNever: true });
      expect(principalFilters('never', 'yes', now)).toEqual({ includeNever: true, hasGroups: true });
      expect(principalFilters('', 'no', now)).toEqual({ hasGroups: false });
    });

    it('the chips filter the list on the server', async () => {
      const { api, inst } = await setup(makeApi(), revokeAuth());
      expect(screen.getByRole('group', { name: 'Personen filtern' })).toBeInTheDocument();
      expect(inst.lastLoginText()).toBe('Letzte Anmeldung');
      api.listPrincipals.mockClear();
      inst.setLastLoginFilter('never');
      expect(api.listPrincipals).toHaveBeenLastCalledWith('', { includeNever: true });
      expect(inst.lastLoginText()).toBe('Letzte Anmeldung: nie');
      inst.setGroupFilter('yes');
      expect(api.listPrincipals).toHaveBeenLastCalledWith('', { includeNever: true, hasGroups: true });
      expect(inst.groupText()).toBe('Hat SSO-Gruppen: Ja');
      expect(inst.lastLoginOptions().map((o: { label: string }) => o.label)).toEqual([
        'Alle',
        'über 90 Tage',
        'über 180 Tage',
        'über 365 Tage',
        'nie',
      ]);
    });

    it('an old last login shows in the warning colour', async () => {
      const { inst } = await setup();
      const now = Date.parse('2026-10-09T12:00:00Z');
      expect(inst.isStale(PRINCIPALS[0], now)).toBe(true);
      expect(inst.isStale({ ...PRINCIPALS[0], lastLogin: '2026-09-01T00:00:00Z' }, now)).toBe(false);
      expect(inst.isStale(PRINCIPALS[1], now)).toBe(false);
    });

    /** Every row has a menu, because the activation is always in it. */
    it('the row menu offers "Rechte entziehen …" only for a person with access', async () => {
      const api = makeApi({ listPrincipals: jest.fn(() => of(WITH_ACCESS)) });
      const { inst } = await setup(api, revokeAuth());
      expect(screen.getAllByRole('button', { name: /^Weitere Aktionen: / })).toHaveLength(2);
      const item = inst.menuFor(WITH_ACCESS[0])[1].items[0];
      expect(item).toMatchObject({ id: 'revoke', label: 'Rechte entziehen …', danger: true, disabledReason: null });
      expect(inst.menuFor(WITH_ACCESS[1])[1].items).toEqual([]);
      inst.onMenu(item, WITH_ACCESS[0]);
      expect(inst.revokeSource()).toEqual(WITH_ACCESS[0]);
      api.listPrincipals.mockClear();
      inst.onRevoked();
      expect(api.listPrincipals).toHaveBeenCalled();
    });

    it('the own account cannot lose its rights: the action has a reason', async () => {
      const { inst } = await setup(makeApi(), revokeAuth('kc|alex'));
      const own = inst.menuFor(WITH_ACCESS[0])[1].items[0];
      expect(own.disabledReason).toBe(
        'Deine eigenen Rechte kannst du nicht entziehen. Bitte eine andere Administratorin oder einen anderen Administrator darum.',
      );
    });
  });

  it('gives the records screen loading rows while the first read is out', async () => {
    const { inst } = await setup();
    inst.loading.set(true);
    expect(inst.rows()).toEqual({ state: 'loading' });
  });
});
