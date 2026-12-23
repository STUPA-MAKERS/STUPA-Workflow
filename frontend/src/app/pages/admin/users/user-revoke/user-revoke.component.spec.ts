import { loadErrorToast, toastWith } from '../../../../../testing/load-error';
import { of, throwError } from 'rxjs';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ToastService } from '@stupa-makers/ui-kit';
import { AdminApiService } from '../../admin-api.service';
import type { AdminPrincipal, RevokePreview, RevokeResult } from '../../admin.models';
import { UserRevokeComponent } from './user-revoke.component';

const PERSON: AdminPrincipal = {
  id: 'p-12',
  sub: 'kc|tobias',
  email: 'tobias@x.de',
  displayName: 'Tobias Kern',
  lastLogin: '2026-02-12T09:00:00+00:00',
  assignments: [],
  oidcGroups: ['stupa-mitglieder', 'teams-alle'],
  hasAccess: true,
};

function preview(over: Partial<RevokePreview> = {}): RevokePreview {
  return {
    principal: { id: 'p-12', displayName: 'Tobias Kern', email: 'tobias@x.de', lastLogin: PERSON.lastLogin ?? null, active: true },
    groups: ['stupa-mitglieder', 'teams-alle'],
    memberships: [
      { id: 'm-1', teamId: 'g-asta', teamName: 'AStA', roleId: 'r-1', roleLabel: { de: 'Mitglied' } },
      { id: 'm-2', teamId: 'g-stupa', teamName: 'StuPa', roleId: 'r-2', roleLabel: { de: 'Vorsitz' } },
    ],
    isSelf: false,
    ...over,
  };
}

const RESULT: RevokeResult = {
  removedGroups: ['stupa-mitglieder', 'teams-alle'],
  endedMemberships: 2,
  deactivated: false,
};

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    previewPrincipalRevoke: jest.fn(() => of(preview())),
    revokePrincipal: jest.fn(() => of(RESULT)),
    ...over,
  };
}

/** `ngModel` writes its value and its disabled state one microtask later. */
async function setup(api = makeApi(), source: AdminPrincipal | null = PERSON) {
  const toast = { success: jest.fn(), error: jest.fn() };
  const closed = jest.fn();
  const revoked = jest.fn();
  const view = await render(UserRevokeComponent, {
    inputs: { source },
    on: { closed, revoked },
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const inst = view.fixture.componentInstance as any;
  const settle = async () => {
    await view.fixture.whenStable();
    view.fixture.detectChanges();
  };
  await settle();
  return { ...view, api, toast, closed, revoked, inst, settle };
}

describe('UserRevokeComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('renders nothing while no person is chosen', async () => {
    const { api } = await setup(makeApi(), null);
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(api.previewPrincipalRevoke).not.toHaveBeenCalled();
  });

  /** (spec 000158): the dialog lists the memberships that end with the groups. */
  it('shows the person and the memberships from the SSO', async () => {
    const { api } = await setup();
    expect(api.previewPrincipalRevoke).toHaveBeenCalledWith('p-12');
    expect(screen.getAllByText('Tobias Kern').length).toBeGreaterThan(0);
    expect(screen.getByText(/^Letzte Anmeldung .+ \(vor \d+ Monaten\)$/)).toBeInTheDocument();
    expect(screen.getAllByRole('listitem').map((li) => li.textContent?.trim())).toEqual([
      'AStAMitglied',
      'StuPaVorsitz',
    ]);
  });

  it('revokes with the deactivation, reports and closes', async () => {
    const { api, toast, closed, revoked } = await setup();
    await userEvent.click(screen.getByRole('switch', { name: /Konto zusätzlich deaktivieren/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Rechte entziehen' }));
    expect(api.revokePrincipal).toHaveBeenCalledWith('p-12', { deactivate: true });
    expect(toast.success).toHaveBeenCalledWith('Rechte entzogen.');
    expect(revoked).toHaveBeenCalledWith(RESULT);
    expect(closed).toHaveBeenCalled();
  });

  it.each([
    ['last_role_admin', 'Das ist die letzte Person, die Rollen verwaltet.'],
    ['principal_merged', 'Dieses Konto wurde mit einem anderen zusammengeführt.'],
    ['other', 'Die Rechte konnten nicht entzogen werden.'],
  ])('a refusal %s has its own message', async (code, text) => {
    const { toast, closed } = await setup(
      makeApi({ revokePrincipal: jest.fn(() => throwError(() => ({ error: { code } }))) }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Rechte entziehen' }));
    expect(toast.error).toHaveBeenCalledWith(text);
    expect(closed).not.toHaveBeenCalled();
  });

  it('the own account cannot be revoked', async () => {
    await setup(makeApi({ previewPrincipalRevoke: jest.fn(() => of(preview({ isSelf: true }))) }));
    expect(screen.getByText(/Das ist dein eigenes Konto/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Rechte entziehen' })).toBeDisabled();
    expect(screen.queryByRole('switch')).toBeNull();
  });

  it('without rights only the deactivation is left', async () => {
    const none = preview({
      groups: [],
      memberships: [],
      principal: { id: 'p-12', displayName: null, email: null, lastLogin: null, active: true },
    });
    await setup(makeApi({ previewPrincipalRevoke: jest.fn(() => of(none)) }));
    expect(screen.getByText('Diese Person hat keine Rollen aus dem SSO.')).toBeInTheDocument();
    expect(screen.getByText('Noch nie angemeldet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Rechte entziehen' })).toBeDisabled();
    await userEvent.click(screen.getByRole('switch', { name: /Konto zusätzlich deaktivieren/ }));
    expect(screen.getByRole('button', { name: 'Rechte entziehen' })).toBeEnabled();
  });

  it('a failed preview offers a retry', async () => {
    const api = makeApi({ previewPrincipalRevoke: jest.fn(() => throwError(() => new Error('x'))) });
    await setup(api);
    expect(loadErrorToast()).toBe('Die Rechte der Person konnten nicht geladen werden.');
    api.previewPrincipalRevoke.mockReturnValue(of(preview()));
    await userEvent.click(screen.getByRole('button', { name: 'Erneut versuchen' }));
    expect(screen.getByText('StuPa')).toBeInTheDocument();
  });

  it('the retry reads nothing without a person', async () => {
    const api = makeApi();
    const { inst } = await setup(api, null);
    inst.retry();
    expect(api.previewPrincipalRevoke).not.toHaveBeenCalled();
  });

  it('age() counts days and months', async () => {
    const { inst } = await setup();
    const now = Date.parse('2026-10-09T12:00:00Z');
    expect(inst.age('2026-10-09T08:00:00Z', now)).toBe('heute');
    expect(inst.age('2026-10-08T08:00:00Z', now)).toBe('vor 1 Tag');
    expect(inst.age('2026-09-29T08:00:00Z', now)).toBe('vor 10 Tagen');
    expect(inst.age('2026-02-12T08:00:00Z', now)).toBe('vor 7 Monaten');
  });

  it('submits nothing while no preview is loaded', async () => {
    const api = makeApi({ previewPrincipalRevoke: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst } = await setup(api);
    inst.submit();
    expect(api.revokePrincipal).not.toHaveBeenCalled();
  });

  it('"Abbrechen" closes the dialog', async () => {
    const { closed } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(closed).toHaveBeenCalled();
  });
});
