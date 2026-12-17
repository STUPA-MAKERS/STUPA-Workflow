import { of, throwError } from 'rxjs';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import type { AdminPrincipal, OAuthGrantAdmin, OAuthGrantQuery } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { AdminOAuthGrantsComponent } from './oauth-grants.component';
import { loadErrorToast, toastWith } from '../../../../testing/load-error';

/**
 * The last principal has neither a name nor an email, so the option falls back to the placeholder.
 */
const PRINCIPALS: AdminPrincipal[] = [
  { id: 'p-1', sub: 'kc|alex', email: 'alex@x.de', displayName: 'Alex Admin', assignments: [], oidcGroups: [] },
  { id: 'p-2', sub: 'kc|sam', email: 'sam@x.de', displayName: null, assignments: [], oidcGroups: [] },
  { id: 'p-3', sub: 'kc|ghost', email: null, displayName: null, assignments: [], oidcGroups: [] },
];

/** A named owner with both expiry dates set. */
const NAMED: OAuthGrantAdmin = {
  id: 'grant-1',
  principalId: 'p-1',
  principalName: 'Alex Admin',
  principalEmail: 'alex@x.de',
  clientId: 'antragsplattform-mcp',
  scope: 'read meetings:write votes:write applications:write',
  createdAt: '2026-06-01T10:00:00+00:00',
  accessExpiresAt: '2026-09-01T10:00:00+00:00',
  refreshExpiresAt: '2026-12-01T10:00:00+00:00',
};

/** No owner name and no expiry: the placeholder and dashes. */
const ANONYMOUS: OAuthGrantAdmin = {
  id: 'grant-2',
  principalId: 'p-3',
  principalName: null,
  principalEmail: null,
  clientId: 'cli-agent',
  scope: 'read',
  createdAt: '2026-05-02T08:30:00+00:00',
  accessExpiresAt: null,
  refreshExpiresAt: null,
};

const GRANTS = [NAMED, ANONYMOUS];

function page(items: OAuthGrantAdmin[], total = items.length, offset = 0) {
  return { items, total, limit: 25, offset };
}

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listOAuthGrants: jest.fn((_q: OAuthGrantQuery = {}) => of(page(GRANTS))),
    revokeOAuthGrant: jest.fn(() => of(void 0)),
    listPrincipals: jest.fn(() => of(PRINCIPALS.map((p) => ({ ...p })))),
    ...over,
  };
}

function makeAuth(canManage = true) {
  return { can: (p: string) => canManage && p === 'org.admin.user.manage' } as unknown as AuthService;
}

async function setup(api = makeApi(), auth = makeAuth()) {
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(AdminOAuthGrantsComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: auth },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const inst = view.fixture.componentInstance as any;
  return { ...view, api, toast, inst };
}

describe('AdminOAuthGrantsComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * Three scopes show and the fourth is counted; the title names them all. The owner email is the
   * tooltip of the name, because it adds to the name.
   */
  it('lists the grants with owner, client and scope', async () => {
    const { api, container } = await setup();
    expect(api.listOAuthGrants).toHaveBeenCalledWith({
      limit: 25,
      offset: 0,
      principalId: null,
      q: null,
    });
    expect(screen.getByText('Alex Admin')).toBeInTheDocument();
    expect(screen.getByText('antragsplattform-mcp')).toBeInTheDocument();
    expect(screen.getByText('cli-agent')).toBeInTheDocument();
    expect(screen.getByText('meetings:write')).toBeInTheDocument();
    const tags = [...container.querySelectorAll('code.code-tag')].map((c) => c.textContent);
    expect(tags).not.toContain('applications:write');
    expect(screen.getByText('+1 weitere')).toBeInTheDocument();
    expect(screen.getByText('Alex Admin')).toHaveAttribute('title', 'alex@x.de');
    expect(screen.getByText('Person ohne Namen')).toHaveAttribute('title', 'Person ohne Namen');
  });

  /**
   * No principal id reaches the screen. A name that equals the email adds nothing as a second line.
   */
  it('shows a placeholder instead of an id when the owner has no name', async () => {
    const { inst } = await setup();
    expect(screen.getByText('Person ohne Namen')).toBeInTheDocument();
    expect(screen.queryByText('p-3')).not.toBeInTheDocument();
    expect(inst.ownerName(ANONYMOUS)).toBe('Person ohne Namen');
    expect(inst.ownerEmail(ANONYMOUS)).toBeNull();
    expect(inst.ownerEmail(NAMED)).toBe('alex@x.de');
    expect(inst.ownerEmail({ ...NAMED, principalName: 'alex@x.de' })).toBeNull();
  });

  /** A set expiry shows as a date. */
  it('renders a missing expiry as "Unbegrenzt"', async () => {
    const { container } = await setup();
    const rows = container.querySelectorAll('.og__row');
    expect(rows[1].querySelector('.og__field--access')?.textContent).toContain('Unbegrenzt');
    expect(rows[1].querySelector('.og__field--refresh')?.textContent).toContain('Unbegrenzt');
    expect(rows[0].querySelector('.og__field--access')?.textContent).toContain('01.09.2026');
  });

  it('renders the load error instead of the table', async () => {
    const api = makeApi({ listOAuthGrants: jest.fn(() => throwError(() => new Error('boom'))) });
    const { inst } = await setup(api);
    expect(inst.loadError()).toBe(true);
    expect(inst.loading()).toBe(false);
    expect(loadErrorToast()).toContain('Die Zugänge konnten nicht geladen werden.');
  });

  it('survives a failing principal list — the grants still show', async () => {
    const api = makeApi({ listPrincipals: jest.fn(() => throwError(() => new Error('boom'))) });
    const { inst } = await setup(api);
    expect(inst.principals()).toEqual([]);
    expect(screen.getByText('Alex Admin')).toBeInTheDocument();
  });

  /** The search runs on the server as `q` and restarts at page one (spec 002691). */
  it('searches on the server and shows the total as hits', async () => {
    const { api, inst } = await setup();
    inst.offset.set(25);
    inst.setSearch('  claude ');
    inst.runSearch();
    expect(inst.offset()).toBe(0);
    expect(api.listOAuthGrants).toHaveBeenLastCalledWith({
      limit: 25,
      offset: 0,
      principalId: null,
      q: 'claude',
    });
    expect(inst.hits()).toBe(2);
    const calls = api.listOAuthGrants.mock.calls.length;
    inst.runSearch();
    expect(api.listOAuthGrants.mock.calls.length).toBe(calls);
  });

  it('shows "Keine Treffer" for a search without grants', async () => {
    const api = makeApi();
    const { inst, fixture } = await setup(api);
    api.listOAuthGrants.mockReturnValue(of(page([])));
    inst.setSearch('nobody');
    inst.runSearch();
    fixture.detectChanges();
    expect(screen.getByText('Keine Treffer.')).toBeInTheDocument();
  });

  /** "Alle Personen" clears the filter and reloads without it. */
  it('filters by principal and restarts at page one', async () => {
    const { api, inst } = await setup();
    inst.offset.set(25);
    inst.setPrincipal('p-1');
    expect(inst.offset()).toBe(0);
    expect(api.listOAuthGrants).toHaveBeenLastCalledWith({
      limit: 25,
      offset: 0,
      principalId: 'p-1',
      q: null,
    });
    expect(inst.principalChipText()).toBe('Person: Alex Admin');
    inst.setPrincipal('');
    expect(inst.principalChipText()).toBe('Person');
    expect(api.listOAuthGrants).toHaveBeenLastCalledWith({
      limit: 25,
      offset: 0,
      principalId: null,
      q: null,
    });
  });

  it('offers every principal by name, email or placeholder — never an id', async () => {
    const { inst } = await setup();
    expect(inst.principalOptions()).toEqual([
      { value: '', label: 'Alle Personen', person: { name: 'Alle Personen', icon: 'users' } },
      { value: 'p-1', label: 'Alex Admin', person: { name: 'Alex Admin', principalId: 'p-1' } },
      { value: 'p-2', label: 'sam@x.de', person: { name: 'sam@x.de', principalId: 'p-2' } },
      {
        value: 'p-3',
        label: 'Person ohne Namen',
        person: { name: 'Person ohne Namen', principalId: 'p-3' },
      },
    ]);
  });

  it('filters through the person chip, an app menu', async () => {
    const { api } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Person' }));
    await userEvent.click(screen.getByRole('option', { name: 'Alex Admin' }));
    expect(api.listOAuthGrants).toHaveBeenLastCalledWith(
      expect.objectContaining({ principalId: 'p-1' }),
    );
    expect(screen.getByRole('button', { name: 'Person: Alex Admin' })).toBeInTheDocument();
  });

  it('pages forward and back and reports the range', async () => {
    const first = GRANTS;
    const second = [{ ...NAMED, id: 'grant-3' }];
    const api = makeApi({
      listOAuthGrants: jest.fn((q: OAuthGrantQuery = {}) =>
        of(q.offset === 25 ? page(second, 26, 25) : page(first, 26, 0)),
      ),
    });
    const { inst } = await setup(api);
    expect(inst.rangeLabel()).toBe('1–2 von 26');
    expect(inst.hasPrev()).toBe(false);
    expect(inst.hasNext()).toBe(true);

    await userEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(inst.offset()).toBe(25);
    expect(inst.rangeLabel()).toBe('26–26 von 26');
    expect(inst.hasNext()).toBe(false);
    expect(inst.hasPrev()).toBe(true);

    await userEvent.click(screen.getByRole('button', { name: 'Zurück' }));
    expect(inst.offset()).toBe(0);
    expect(api.listOAuthGrants).toHaveBeenLastCalledWith(
      expect.objectContaining({ offset: 0 }),
    );
  });

  it('ignores a page step past either end', async () => {
    const { api, inst } = await setup();
    const calls = api.listOAuthGrants.mock.calls.length;
    inst.prevPage();
    inst.nextPage();
    expect(api.listOAuthGrants.mock.calls.length).toBe(calls);
    expect(inst.offset()).toBe(0);
  });

  /** The empty page is not kept: the list goes back to the page before. */
  it('steps back one page when a revoke empties the last page', async () => {
    let lastPageGone = false;
    const second = [{ ...NAMED, id: 'grant-3' }];
    const api = makeApi({
      listOAuthGrants: jest.fn((q: OAuthGrantQuery = {}) => {
        if (q.offset === 25) return of(lastPageGone ? page([], 25, 25) : page(second, 26, 25));
        return of(page(GRANTS, lastPageGone ? 25 : 26, 0));
      }),
    });
    const { inst, toast } = await setup(api);
    inst.nextPage();
    expect(inst.offset()).toBe(25);
    inst.askRevoke(second[0]);
    lastPageGone = true;
    inst.doRevoke();
    expect(toast.success).toHaveBeenCalledWith('Zugang widerrufen.');
    expect(inst.offset()).toBe(0);
    expect(api.listOAuthGrants).toHaveBeenLastCalledWith(expect.objectContaining({ offset: 0 }));
    expect(inst.rangeLabel()).toBe('1–2 von 25');
    expect(inst.hasPrev()).toBe(false);
  });

  it('lets screen readers read the counted scopes and the owner email', async () => {
    const { container } = await setup();
    const row = container.querySelector('.og__row');
    const srText = [...(row?.querySelectorAll('.sr-only') ?? [])].map((e) => e.textContent?.trim());
    expect(srText).toContain('applications:write');
    expect(srText).toContain(', alex@x.de');
    expect(screen.getByText('+1 weitere')).toHaveAttribute('aria-hidden', 'true');
  });

  it('reports an empty page as 0 of 0', async () => {
    const api = makeApi({ listOAuthGrants: jest.fn(() => of(page([], 0))) });
    const { inst } = await setup(api);
    expect(inst.rangeLabel()).toBe('0–0 von 0');
    expect(screen.getByText('Keine aktiven Agent-Zugänge.')).toBeInTheDocument();
  });

  /** The list refreshes, so a change by a second admin also shows up. */
  it('revokes a grant after the confirmation names owner and client', async () => {
    const { api, inst, toast } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Widerrufen: Alex Admin' }));
    expect(inst.confirmRevoke()).toEqual(NAMED);
    expect(
      screen.getByText(/Zugang von Alex Admin für die Anwendung .antragsplattform-mcp. vom 01\.06\.2026/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Der Agent verliert den Zugriff sofort\./)).toBeInTheDocument();

    const before = api.listOAuthGrants.mock.calls.length;
    inst.doRevoke();
    expect(api.revokeOAuthGrant).toHaveBeenCalledWith('grant-1');
    expect(inst.confirmRevoke()).toBeNull();
    expect(inst.revoking()).toBe(false);
    expect(toast.success).toHaveBeenCalledWith('Zugang widerrufen.');
    expect(api.listOAuthGrants.mock.calls.length).toBe(before + 1);
  });

  it('treats a 404 as "already gone" and refreshes the list', async () => {
    const api = makeApi({
      revokeOAuthGrant: jest.fn(() => throwError(() => ({ status: 404 }))),
    });
    const { inst, toast } = await setup(api);
    const before = api.listOAuthGrants.mock.calls.length;
    inst.askRevoke(NAMED);
    inst.doRevoke();
    expect(inst.confirmRevoke()).toBeNull();
    expect(toast.success).toHaveBeenCalledWith('Dieser Zugang bestand nicht mehr.');
    expect(toast.error).not.toHaveBeenCalled();
    expect(api.listOAuthGrants.mock.calls.length).toBe(before + 1);
  });

  it('toasts and keeps the dialog open on any other revoke failure', async () => {
    const api = makeApi({
      revokeOAuthGrant: jest.fn(() => throwError(() => ({ status: 500 }))),
    });
    const { inst, toast } = await setup(api);
    inst.askRevoke(NAMED);
    inst.doRevoke();
    expect(toast.error).toHaveBeenCalledWith('Der Zugang konnte nicht widerrufen werden.');
    expect(inst.confirmRevoke()).toEqual(NAMED);
    expect(inst.revoking()).toBe(false);
  });

  it('treats an error without a status as a plain failure', async () => {
    const api = makeApi({
      revokeOAuthGrant: jest.fn(() => throwError(() => new Error('offline'))),
    });
    const { inst, toast } = await setup(api);
    inst.askRevoke(NAMED);
    inst.doRevoke();
    expect(toast.error).toHaveBeenCalledWith('Der Zugang konnte nicht widerrufen werden.');
  });

  it('treats a non-numeric status as a plain failure', async () => {
    const api = makeApi({
      revokeOAuthGrant: jest.fn(() => throwError(() => ({ status: 'nope' }))),
    });
    const { inst, toast } = await setup(api);
    inst.askRevoke(NAMED);
    inst.doRevoke();
    expect(toast.error).toHaveBeenCalledWith('Der Zugang konnte nicht widerrufen werden.');
  });

  it('does nothing without a pending confirmation or while a revoke runs', async () => {
    const { api, inst } = await setup();
    inst.doRevoke();
    expect(api.revokeOAuthGrant).not.toHaveBeenCalled();
    inst.askRevoke(NAMED);
    inst.revoking.set(true);
    inst.doRevoke();
    expect(api.revokeOAuthGrant).not.toHaveBeenCalled();
  });

  /** The list itself stays readable. */
  it('hides the revoke column and control without org.admin.user.manage', async () => {
    const { inst } = await setup(makeApi(), makeAuth(false));
    expect(inst.canRevoke()).toBe(false);
    expect(screen.queryByRole('button', { name: /^Widerrufen/ })).not.toBeInTheDocument();
    expect(screen.getByText('Alex Admin')).toBeInTheDocument();
  });

  it('shows the revoke column with org.admin.user.manage', async () => {
    const { inst } = await setup();
    expect(inst.canRevoke()).toBe(true);
    expect(screen.getAllByRole('button', { name: /^Widerrufen:/ })).toHaveLength(2);
  });
});
