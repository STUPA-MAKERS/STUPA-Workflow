import { Component, input } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ToastService } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import { AdminApiService } from '../admin-api.service';
import type { RoleTerms, TeamRole } from '../admin.models';
import { RoleHoldersComponent } from './role-holders.component';
import { RolesListComponent } from './roles-list.component';

@Component({
  selector: 'app-role-holders',
  standalone: true,
  template: '@if (roleId()) { holders {{ roleName() }} {{ terms().source }} {{ canAssign() }} }',
})
class HoldersStub {
  readonly roleId = input<string | null>(null);
  readonly roleName = input('');
  readonly terms = input<RoleTerms>({ source: 'oidc', holderLimit: null, termEndDay: null, termEndMonth: null });
  readonly canAssign = input(false);
}

const MANUAL: RoleTerms = { source: 'manual', holderLimit: null, termEndDay: null, termEndMonth: null };
const role = (teamId: string, key: string, more: Partial<TeamRole> = {}): TeamRole => ({
  id: `${teamId}-${key}`,
  teamId,
  key,
  name: { de: key },
  permissions: ['org.application.view'],
  ...more,
});
const ROOT = [
  role('root', 'admin', { forced: true }),
  role('root', 'member'),
  role('root', 'kasse', { terms: MANUAL }),
  role('root', 'chef', { terms: MANUAL, permissions: ['org.admin.user.manage'] }),
];
const TEAM = [role('t1', 'member', { forced: true }), role('t1', 'schrift', { terms: MANUAL })];

async function setup(inputs: { teamId?: string; office?: boolean } = {}, over: Partial<Record<string, jest.Mock>> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const navigate = jest.spyOn(Router.prototype, 'navigate').mockResolvedValue(true);
  const api = {
    rootTeamId: jest.fn(() => of('root')),
    listTeamRoles: jest.fn((id: string) => of(id === 'root' ? ROOT : TEAM)),
    deleteTeamRole: jest.fn(() => of(void 0)),
    ...over,
  };
  const view = await render(RolesListComponent, {
    inputs: { teams: [{ id: 'root', name: 'Musterschaft', isRoot: true }, { id: 't1', name: 'AStA', isRoot: false }], ...inputs },
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: { can: () => !inputs.office } },
    ],
    configureTestBed: (bed) =>
      bed.overrideComponent(RolesListComponent, {
        remove: { imports: [RoleHoldersComponent] },
        add: { imports: [HoldersStub] },
      }),
  });
  const toast = jest.spyOn(view.fixture.debugElement.injector.get(ToastService), 'show');
  return { ...view, api, navigate, toast };
}

const menu = (name: string) => userEvent.click(screen.getByRole('button', { name: `Weitere Aktionen: ${name}` }));

describe('RolesListComponent (spec 003902)', () => {
  it('lists the roles of the root team with the name, the button to the page and no permission', async () => {
    const { container, api } = await setup();
    expect(api.listTeamRoles).toHaveBeenCalledWith('root', { quiet: true });
    expect(screen.getByText('Kasse')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Rolle bearbeiten: Kasse' })).toBeInTheDocument();
    expect(container.textContent).not.toContain('org.application.view');
    expect(container.querySelector('input[type=checkbox]')).toBeNull();
  });

  it('lists the roles of a different team with the same row parts', async () => {
    const { api } = await setup({ teamId: 't1' });
    expect(api.listTeamRoles).toHaveBeenCalledWith('t1', { quiet: true });
    expect(screen.getByRole('button', { name: 'Rolle bearbeiten: Schrift' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Weitere Aktionen: Schrift' })).toBeInTheDocument();
  });

  it('opens the page of a role with its button', async () => {
    const { navigate } = await setup({ teamId: 't1' });
    await userEvent.click(screen.getByRole('button', { name: 'Rolle bearbeiten: Schrift' }));
    expect(navigate).toHaveBeenCalledWith(['/admin/roles', 't1-schrift']);
  });

  it.each([
    ['', {}],
    ['t1', { team: 't1' }],
  ])('starts a new role of the chosen team (%s)', async (teamId, queryParams) => {
    const { navigate } = await setup({ teamId });
    await userEvent.click(screen.getByRole('button', { name: 'Rolle anlegen' }));
    expect(navigate).toHaveBeenCalledWith(['/admin/roles/new'], { queryParams });
  });

  it('opens the dialog of the holders from the row menu (spec 003549)', async () => {
    const { container } = await setup();
    await menu('Kasse');
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Inhaber' }));
    expect(container.textContent).toContain('holders Kasse manual true');
  });

  it('gives the role member of the root team no menu and a protected role no delete', async () => {
    await setup();
    expect(screen.queryByRole('button', { name: 'Weitere Aktionen: Member' })).toBeNull();
    await menu('Admin');
    expect(await screen.findByRole('menuitem', { name: 'Inhaber' })).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'Rolle löschen' })).toBeNull();
  });

  it('gives the role member of a different team its holders', async () => {
    await setup({ teamId: 't1' });
    await menu('Member');
    expect(await screen.findByRole('menuitem', { name: 'Inhaber' })).toBeInTheDocument();
  });

  it('deletes a role after the question', async () => {
    const { api, toast } = await setup();
    await menu('Kasse');
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Rolle löschen' }));
    await userEvent.click(await screen.findByRole('button', { name: 'Löschen' }));
    expect(api.deleteTeamRole).toHaveBeenCalledWith('root-kasse');
    expect(toast).toHaveBeenCalledWith('Rolle gelöscht.', 'success');
    expect(screen.queryByText('Kasse')).toBeNull();
  });

  it.each([
    [409, 'Eine Mitgliedschaft oder eine Gruppen-Zuordnung verwendet die Rolle noch.'],
    [500, 'Die Rolle konnte nicht gelöscht werden.'],
  ])('names a refused delete (%s)', async (status, text) => {
    const { toast, fixture } = await setup({}, { deleteTeamRole: jest.fn(() => throwError(() => ({ status }))) });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const inst = fixture.componentInstance as any;
    inst.confirmDelete();
    inst.confirmRole.set(ROOT[2]);
    inst.confirmDelete();
    expect(toast).toHaveBeenCalledWith(text, 'error');
    expect(screen.getByText('Kasse')).toBeInTheDocument();
  });

  it('shows a person who gives offices only the manual roles, without the page button and the delete', async () => {
    const { container } = await setup({ office: true });
    expect(screen.getByText('Kasse')).toBeInTheDocument();
    expect(screen.queryByText('Admin')).toBeNull();
    expect(screen.queryByRole('button', { name: /Rolle bearbeiten/ })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Rolle anlegen' })).toBeNull();
    await menu('Kasse');
    expect(await screen.findByRole('menuitem', { name: 'Inhaber' })).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'Rolle löschen' })).toBeNull();
    await userEvent.click(screen.getByRole('menuitem', { name: 'Inhaber' }));
    expect(container.textContent).toContain('holders Kasse manual true');
  });

  it('lets a person who gives offices not assign a role with a permission of the admin area (spec 003547)', async () => {
    const { container } = await setup({ office: true });
    await menu('Chef');
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Inhaber' }));
    expect(container.textContent).toContain('holders Chef manual false');
  });

  it('says that a team has no role to give by hand', async () => {
    await setup({ office: true }, { listTeamRoles: jest.fn(() => of([role('root', 'sync')])) });
    expect(screen.getByText('Keine Rollen, die von Hand vergeben werden.')).toBeInTheDocument();
  });

  it('says that a team has no roles, and searches the list', async () => {
    await setup({}, { listTeamRoles: jest.fn(() => of([])) });
    expect(screen.getByText('Noch keine Rollen.')).toBeInTheDocument();
  });

  it('searches the roles by name and key', async () => {
    await setup();
    await userEvent.type(screen.getByRole('searchbox'), 'kas');
    expect(screen.getByText('Kasse')).toBeInTheDocument();
    expect(screen.queryByText('Chef')).toBeNull();
  });

  it('shows a failed read and reads again', async () => {
    const list = jest.fn().mockReturnValueOnce(throwError(() => ({ status: 500 }))).mockReturnValue(of(ROOT));
    const { fixture } = await setup({}, { listTeamRoles: list });
    expect(screen.getByText('Rollen konnten nicht geladen werden.')).toBeInTheDocument();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (fixture.componentInstance as any).rows().retry();
    fixture.detectChanges();
    expect(await screen.findByText('Kasse')).toBeInTheDocument();
  });
});
