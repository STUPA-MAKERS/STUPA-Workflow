import { loadErrorToast, retryLoadError, toastWith } from '../../../../testing/load-error';
import { provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { NEVER, of, throwError } from 'rxjs';
import { ToastService } from '@stupa-makers/ui-kit';
import { AuthService } from '@core/auth/auth.service';
import type {
  TeamMembershipMapping,
  TeamRole,
  TeamRoleMapping,
  GroupMapping,
  Role,
} from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { GroupMappingsComponent, type MappingKind } from './group-mappings.component';
import { toastMock } from '../../../../testing/toast';

const GLOBAL: GroupMapping[] = [
  { id: 'm1', oidcGroup: 'stupa-vorstand', roleId: 'r1' },
  { id: 'm2', oidcGroup: 'ghost-role', roleId: 'unknown-role' },
];
const MEMBERSHIP: TeamMembershipMapping[] = [
  { id: 'mm1', teamId: 'g1', oidcGroup: 'stupa-mitglieder' },
  { id: 'mm2', teamId: 'unknown-team', oidcGroup: 'ghost-team' },
];
const ROLE_MAPPINGS: TeamRoleMapping[] = [
  { id: 'rm1', teamId: 'g1', teamRoleId: 'gr1', oidcGroup: 'stupa-praesidium' },
  { id: 'rm2', teamId: 'g1', teamRoleId: 'gr-x', oidcGroup: 'stupa-alt' },
  { id: 'rm3', teamId: 'g2', teamRoleId: 'gr3', oidcGroup: 'asta-vorstand' },
];

const ROLES: Role[] = [
  { id: 'r1', key: 'board', label: { de: 'Vorstand', en: 'Board' }, permissions: [] },
  { id: 'r2', key: 'officer', label: { en: 'Officer' }, permissions: [] },
];
const TEAM_ROLES: Record<string, TeamRole[]> = {
  g1: [
    { id: 'gr1', teamId: 'g1', key: 'board', name: { de: 'Präsidium', en: 'Presidium' } },
    { id: 'gr2', teamId: 'g1', key: 'member', name: { en: 'Member' } },
  ],
  g2: [{ id: 'gr3', teamId: 'g2', key: 'board', name: { de: 'Vorstand' } }],
  g3: [],
};

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listRoles: jest.fn(() => of(ROLES.map((r) => ({ ...r })))),
    listTeamsOptions: jest.fn(() =>
      of([
        { id: 'g1', name: 'StuPa' },
        { id: 'g2', name: 'AStA' },
        { id: 'g3', name: 'FSR' },
      ]),
    ),
    listTeamRoles: jest.fn((gid: string) => of([...(TEAM_ROLES[gid] ?? [])])),
    listGroupMappings: jest.fn(() => of(GLOBAL.map((m) => ({ ...m })))),
    createGroupMapping: jest.fn(() => of({ id: 'm-new' })),
    updateGroupMapping: jest.fn(() => of({ id: 'm1' })),
    deleteGroupMapping: jest.fn(() => of(void 0)),
    listMembershipMappings: jest.fn(() => of(MEMBERSHIP.map((m) => ({ ...m })))),
    createMembershipMapping: jest.fn(() => of({ id: 'mm-new' })),
    updateMembershipMapping: jest.fn(() => of({ id: 'mm1' })),
    deleteMembershipMapping: jest.fn(() => of(void 0)),
    listRoleMappings: jest.fn(() => of(ROLE_MAPPINGS.map((m) => ({ ...m })))),
    createRoleMapping: jest.fn(() => of({ id: 'rm-new' })),
    updateRoleMapping: jest.fn(() => of({ id: 'rm1' })),
    deleteRoleMapping: jest.fn(() => of(void 0)),
    ...over,
  };
}

type ApiMethod = keyof ReturnType<typeof makeApi>;

function makeToast() {
  return toastMock();
}

async function setup(api = makeApi(), toast = makeToast(), can = true) {
  const view = await render(GroupMappingsComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      { provide: AuthService, useValue: { can: () => can } },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const c = view.fixture.componentInstance as any;
  return { ...view, api, toast, c };
}

describe('GroupMappingsComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows three separate sections, each with its own table', async () => {
    await setup();
    for (const name of ['Globale Rollen', 'Team-Mitgliedschaft', 'Team-Rollen']) {
      expect(screen.getByRole('heading', { level: 2, name })).toBeInTheDocument();
    }
    const global = screen.getByRole('group', { name: 'Globale Rollen' });
    expect(within(global).getByText('stupa-vorstand')).toBeInTheDocument();
    expect(within(global).queryByText('StuPa')).toBeNull();
    const membership = screen.getByRole('group', { name: 'Team-Mitgliedschaft' });
    expect(within(membership).getByText('stupa-mitglieder')).toBeInTheDocument();
    const role = screen.getByRole('group', { name: 'Team-Rollen' });
    expect(within(role).getByText('Präsidium')).toBeInTheDocument();
  });

  it('resolves names and never shows a raw id', async () => {
    const { c } = await setup();
    expect(c.globalRows()).toEqual([
      { id: 'm1', oidcGroup: 'stupa-vorstand', roleLabel: 'Vorstand' },
      { id: 'm2', oidcGroup: 'ghost-role', roleLabel: '(unbekannt)' },
    ]);
    expect(c.membershipRows()).toEqual([
      { id: 'mm1', oidcGroup: 'stupa-mitglieder', teamLabel: 'StuPa' },
      { id: 'mm2', oidcGroup: 'ghost-team', teamLabel: '(unbekannt)' },
    ]);
    expect(c.roleRows()).toEqual([
      { id: 'rm1', oidcGroup: 'stupa-praesidium', teamLabel: 'StuPa', roleLabel: 'Präsidium' },
      { id: 'rm2', oidcGroup: 'stupa-alt', teamLabel: 'StuPa', roleLabel: '(unbekannt)' },
      { id: 'rm3', oidcGroup: 'asta-vorstand', teamLabel: 'AStA', roleLabel: 'Vorstand' },
    ]);
  });

  it('loads the roles of each team of the role mappings once, quietly', async () => {
    const { api } = await setup();
    expect(api.listTeamRoles).toHaveBeenCalledTimes(2);
    expect(api.listTeamRoles).toHaveBeenCalledWith('g1', { quiet: true });
    expect(api.listTeamRoles).toHaveBeenCalledWith('g2', { quiet: true });
  });

  /** The reserved prefix is no footnote; the dialog shows it as the error of the group field. */
  it('shows grey rows while a section loads', async () => {
    const api = makeApi();
    api.listGroupMappings = jest.fn(() => NEVER);
    const { c } = await setup(api);
    expect(c.sections()[0].list.state).toBe('loading');
    expect(document.querySelector('app-skeleton')).not.toBeNull();
  });

  it('shows each section as rows "group → target", a team role after its team', async () => {
    const { c } = await setup();
    expect(c.sections().map((sec: { kind: string }) => sec.kind)).toEqual(['global', 'membership', 'role']);
    expect(c.sections()[0].byId.get('m1')).toEqual({ id: 'm1', oidcGroup: 'stupa-vorstand', target: 'Vorstand', role: null });
    expect(c.sections()[2].byId.get('rm1')).toEqual({
      id: 'rm1',
      oidcGroup: 'stupa-praesidium',
      target: 'StuPa',
      role: 'Präsidium',
    });
    const role = screen.getByRole('group', { name: 'Team-Rollen' });
    expect(within(role).getByText('Präsidium').tagName).toBe('STRONG');
    expect(screen.queryByText('Das Präfix „vote:“ ist reserviert.')).not.toBeInTheDocument();
  });

  it('role names follow the locale → de → key fallbacks', async () => {
    const { c } = await setup();
    expect(c.roleOptions()).toEqual([
      { value: 'r1', label: 'Vorstand' },
      { value: 'r2', label: 'officer' },
    ]);
    expect(c.teamOptions()).toEqual([
      { value: 'g1', label: 'StuPa' },
      { value: 'g2', label: 'AStA' },
      { value: 'g3', label: 'FSR' },
    ]);
  });

  it('uses the en labels with the en locale', async () => {
    localStorage.setItem('ap.locale', 'en');
    const { c } = await setup();
    expect(c.roleOptions()[1]).toEqual({ value: 'r2', label: 'Officer' });
    expect(c.roleRows()[0].roleLabel).toBe('Presidium');
  });

  it('falls back to empty sources when roles or teams fail to load', async () => {
    const api = makeApi({
      listRoles: jest.fn(() => throwError(() => new Error('x'))),
      listTeamsOptions: jest.fn(() => throwError(() => new Error('y'))),
      listTeamRoles: jest.fn(() => throwError(() => new Error('z'))),
    });
    const { c } = await setup(api);
    expect(c.roleOptions()).toEqual([]);
    expect(c.teamOptions()).toEqual([]);
    expect(c.roleRows()[0].roleLabel).toBe('(unbekannt)');
  });

  it.each([
    ['listGroupMappings', 'global'],
    ['listMembershipMappings', 'membership'],
    ['listRoleMappings', 'role'],
  ])('a failed %s shows a toast and ends the %s loading state', async (method, kind) => {
    const api = makeApi({ [method]: jest.fn(() => throwError(() => new Error('x'))) });
    const { c } = await setup(api);
    expect(loadErrorToast()).toBe('Die Zuordnungen konnten nicht geladen werden.');
    expect(c.loading()[kind]).toBe(false);
    retryLoadError();
    expect((api as unknown as Record<string, jest.Mock>)[method]).toHaveBeenCalledTimes(2);
  });

  it('shows the empty state of each section', async () => {
    const api = makeApi({
      listGroupMappings: jest.fn(() => of([])),
      listMembershipMappings: jest.fn(() => of([])),
      listRoleMappings: jest.fn(() => of([])),
    });
    await setup(api);
    expect(screen.getByText('Noch keine OIDC-Gruppe einer globalen Rolle zugeordnet.')).toBeInTheDocument();
    expect(screen.getByText(/Noch keine OIDC-Gruppe einem Team zugeordnet/)).toBeInTheDocument();
    expect(screen.getByText('Noch keine OIDC-Gruppe einer Team-Rolle zugeordnet.')).toBeInTheDocument();
  });

  it('the global dialog has a role select and no team field', async () => {
    await setup();
    await userEvent.click(screen.getByRole('button', { name: /^Zuordnung anlegen ?: Globale Rollen$/ }));
    const dialog = screen.getByRole('dialog', { name: 'Zuordnung zu globaler Rolle anlegen' });
    expect(within(dialog).getByLabelText(/OIDC-Gruppe/)).toBeInTheDocument();
    expect(within(dialog).getByText('Rolle')).toBeInTheDocument();
    expect(within(dialog).queryByText('Team')).toBeNull();
  });

  it('the membership dialog has a team select and no role field', async () => {
    await setup();
    await userEvent.click(screen.getByRole('button', { name: /^Zuordnung anlegen ?: Team-Mitgliedschaft$/ }));
    const dialog = screen.getByRole('dialog', { name: 'Zuordnung zu Mitgliedschaft anlegen' });
    expect(within(dialog).getByText('Team')).toBeInTheDocument();
    expect(within(dialog).queryByText('Rolle')).toBeNull();
  });

  it('the role dialog has a team filter, and a team role select', async () => {
    await setup();
    await userEvent.click(screen.getByRole('button', { name: /^Zuordnung anlegen ?: Team-Rollen$/ }));
    const dialog = screen.getByRole('dialog', { name: 'Zuordnung zu Team-Rolle anlegen' });
    expect(within(dialog).getByText('Team')).toBeInTheDocument();
    expect(within(dialog).getByText('Team-Rolle')).toBeInTheDocument();
  });

  it('openAdd resets the form', async () => {
    const { c } = await setup();
    c.oidcGroup.set('x');
    c.roleId.set('r1');
    c.teamId.set('g1');
    c.teamRoleId.set('gr1');
    c.editId.set('m1');
    c.openAdd('membership');
    expect(c.dialog()).toBe('membership');
    expect(c.editId()).toBeNull();
    expect([c.oidcGroup(), c.roleId(), c.teamId(), c.teamRoleId()]).toEqual(['', '', '', '']);
    expect(c.dialogTitle()).toBe('admin.groupMappings.membership.create');
  });

  it('openEdit seeds each kind of dialog', async () => {
    const { c } = await setup();
    c.openEdit('global', 'm1');
    expect([c.dialog(), c.editId(), c.oidcGroup(), c.roleId()]).toEqual(['global', 'm1', 'stupa-vorstand', 'r1']);
    expect(c.dialogTitle()).toBe('admin.groupMappings.global.editTitle');
    c.openEdit('membership', 'mm1');
    expect([c.oidcGroup(), c.teamId(), c.roleId()]).toEqual(['stupa-mitglieder', 'g1', '']);
    c.openEdit('role', 'rm1');
    expect([c.oidcGroup(), c.teamId(), c.teamRoleId()]).toEqual(['stupa-praesidium', 'g1', 'gr1']);
    expect(c.teamRoleOptions()).toEqual([
      { value: 'gr1', label: 'Präsidium' },
      { value: 'gr2', label: 'member' },
    ]);
  });

  it('openEdit ignores an unknown id', async () => {
    const { c } = await setup();
    c.openEdit('role', 'nope');
    expect(c.dialog()).toBeNull();
  });

  /**
   * The same team again keeps the role. g1 and g2 come with the mappings already, so only g3
   * loads. Clearing the team loads nothing.
   */
  it('the team select of the role dialog loads that team roles and clears the role', async () => {
    const { c, api } = await setup();
    c.openAdd('role');
    expect(c.dialogTeamRoles()).toEqual([]);
    c.onDialogTeam('g3');
    expect(api.listTeamRoles).toHaveBeenCalledWith('g3', { quiet: true });
    expect(c.dialogTeamRoles()).toEqual([]);
    c.onDialogTeam('g1');
    c.teamRoleId.set('gr1');
    c.onDialogTeam('g1');
    expect(c.teamRoleId()).toBe('gr1');
    c.onDialogTeam('g2');
    expect(c.teamRoleId()).toBe('');
    expect(api.listTeamRoles).toHaveBeenCalledTimes(3);
    c.onDialogTeam('');
    expect(api.listTeamRoles).toHaveBeenCalledTimes(3);
  });

  it('the membership dialog does not load team roles', async () => {
    const { c, api } = await setup();
    c.openAdd('membership');
    c.onDialogTeam('g3');
    expect(c.teamId()).toBe('g3');
    expect(api.listTeamRoles).toHaveBeenCalledTimes(2);
  });

  it('shows a link to the roles page when the team has no roles', async () => {
    const { c, fixture } = await setup();
    c.openAdd('role');
    c.onDialogTeam('g3');
    fixture.detectChanges();
    expect(screen.getByText('Dieses Team hat noch keine Rollen.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Rollen verwalten' })).toHaveAttribute('href', '/admin/teams/g3/roles');
  });

  it('hides the roles link without teams.team_roles', async () => {
    const { c, fixture } = await setup(makeApi(), makeToast(), false);
    c.openAdd('role');
    c.onDialogTeam('g3');
    fixture.detectChanges();
    expect(screen.getByText('Dieses Team hat noch keine Rollen.')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Rollen verwalten' })).toBeNull();
  });

  it('validates the group name and the select of each kind', async () => {
    const { c } = await setup();
    expect(c.valid()).toBe(false);
    c.openAdd('global');
    c.oidcGroup.set('  ');
    c.roleId.set('r1');
    expect(c.valid()).toBe(false);
    c.oidcGroup.set(' vote:abc ');
    expect(c.groupReserved()).toBe(true);
    expect(c.valid()).toBe(false);
    c.oidcGroup.set('grp');
    expect(c.valid()).toBe(true);
    c.roleId.set('');
    expect(c.valid()).toBe(false);

    c.openAdd('membership');
    c.oidcGroup.set('grp');
    expect(c.valid()).toBe(false);
    c.teamId.set('g1');
    expect(c.valid()).toBe(true);

    c.openAdd('role');
    c.oidcGroup.set('grp');
    c.onDialogTeam('g1');
    expect(c.valid()).toBe(false);
    c.teamRoleId.set('gr1');
    expect(c.valid()).toBe(true);
  });

  it('shows the reserved-prefix error inline', async () => {
    const { c, fixture } = await setup();
    c.openAdd('membership');
    c.oidcGroup.set('vote:x');
    fixture.detectChanges();
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText('Das Präfix „vote:“ ist reserviert.')).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/OIDC-Gruppe/)).toHaveAttribute('aria-invalid', 'true');
  });

  it('save is a no-op without a dialog, when invalid, or while a save runs', async () => {
    const { c, api } = await setup();
    c.save();
    c.openAdd('global');
    c.save();
    c.oidcGroup.set('grp');
    c.roleId.set('r1');
    c.saving.set(true);
    c.save();
    expect(api.createGroupMapping).not.toHaveBeenCalled();
  });

  it.each<[MappingKind, ApiMethod, ApiMethod, Record<string, string>]>([
    ['global', 'createGroupMapping', 'listGroupMappings', { roleId: 'r1' }],
    ['membership', 'createMembershipMapping', 'listMembershipMappings', { teamId: 'g1' }],
    ['role', 'createRoleMapping', 'listRoleMappings', { teamRoleId: 'gr1' }],
  ])('creates a %s mapping with a trimmed group, then reloads that list', async (kind, create, list, extra) => {
    const { c, api, toast } = await setup();
    c.openAdd(kind);
    c.oidcGroup.set('  new-grp ');
    c.roleId.set('r1');
    c.teamId.set('g1');
    c.teamRoleId.set('gr1');
    c.save();
    expect(api[create]).toHaveBeenCalledWith({ oidcGroup: 'new-grp', ...extra });
    expect(c.dialog()).toBeNull();
    expect(c.saving()).toBe(false);
    expect(toast.success).toHaveBeenCalledWith('Zuordnung gespeichert.');
    expect(api[list]).toHaveBeenCalledTimes(2);
  });

  it.each<[MappingKind, string, ApiMethod, Record<string, string>]>([
    ['global', 'm1', 'updateGroupMapping', { oidcGroup: 'stupa-vorstand', roleId: 'r2' }],
    ['membership', 'mm1', 'updateMembershipMapping', { oidcGroup: 'stupa-mitglieder', teamId: 'g2' }],
    ['role', 'rm1', 'updateRoleMapping', { oidcGroup: 'stupa-praesidium', teamRoleId: 'gr2' }],
  ])('updates a %s mapping', async (kind, id, update, body) => {
    const { c, api } = await setup();
    c.openEdit(kind, id);
    if (kind === 'global') c.roleId.set('r2');
    if (kind === 'membership') c.teamId.set('g2');
    if (kind === 'role') c.teamRoleId.set('gr2');
    c.save();
    expect(api[update]).toHaveBeenCalledWith(id, body);
  });

  it.each([
    [409, 'Diese Zuordnung gibt es schon.'],
    [422, 'Ungültiger Gruppenname: leer oder mit dem reservierten Präfix „vote:“.'],
    [404, 'Das Team oder die Rolle gibt es nicht mehr. Lade die Seite neu.'],
    [500, 'Aktion fehlgeschlagen.'],
    [undefined, 'Aktion fehlgeschlagen.'],
  ])('a save that answers %s names the reason and keeps the dialog open', async (status, text) => {
    const api = makeApi({ createMembershipMapping: jest.fn(() => throwError(() => ({ status }))) });
    const { c, toast } = await setup(api);
    c.openAdd('membership');
    c.oidcGroup.set('grp');
    c.teamId.set('g1');
    c.save();
    expect(toast.error).toHaveBeenCalledWith(text);
    expect(c.dialog()).toBe('membership');
    expect(c.saving()).toBe(false);
  });

  it('closeDialog closes the dialog', async () => {
    const { c } = await setup();
    c.openAdd('global');
    c.closeDialog();
    expect(c.dialog()).toBeNull();
  });

  it.each<[MappingKind, string, ApiMethod, ApiMethod]>([
    ['global', 'm1', 'deleteGroupMapping', 'listGroupMappings'],
    ['membership', 'mm1', 'deleteMembershipMapping', 'listMembershipMappings'],
    ['role', 'rm1', 'deleteRoleMapping', 'listRoleMappings'],
  ])('deletes a %s mapping after the confirmation', async (kind, id, del, list) => {
    const { c, api, toast } = await setup();
    c.askDelete(kind, id);
    expect(c.confirmBody()).toBe(`admin.groupMappings.${kind}.deleteBody`);
    c.remove();
    expect(api[del]).toHaveBeenCalledWith(id);
    expect(c.confirm()).toBeNull();
    expect(toast.success).toHaveBeenCalledWith('Zuordnung gelöscht.');
    expect(api[list]).toHaveBeenCalledTimes(2);
  });

  it('remove is a no-op without a confirmation', async () => {
    const { c, api } = await setup();
    expect(c.confirmBody()).toBe('admin.groupMappings.title');
    c.remove();
    expect(api.deleteGroupMapping).not.toHaveBeenCalled();
  });

  it('a failed delete shows a toast and keeps the confirmation', async () => {
    const api = makeApi({ deleteRoleMapping: jest.fn(() => throwError(() => new Error('x'))) });
    const { c, toast } = await setup(api);
    c.askDelete('role', 'rm1');
    c.remove();
    expect(toast.error).toHaveBeenCalledWith('Aktion fehlgeschlagen.');
    expect(c.confirm()).toEqual({ kind: 'role', id: 'rm1' });
  });

  /** The add buttons all read "Zuordnung anlegen"; the section heading names the kind. */
  it('a click on the row opens the edit dialog, the ⋮ menu the delete confirmation', async () => {
    const { c } = await setup();
    expect(screen.getAllByText('Zuordnung anlegen')).toHaveLength(3);
    await userEvent.click(screen.getByRole('button', { name: 'Bearbeiten: stupa-praesidium' }));
    expect(screen.getByRole('dialog', { name: 'Team-Rolle bearbeiten' })).toBeInTheDocument();
    c.closeDialog();
    expect(screen.queryByRole('button', { name: /^Löschen: / })).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: stupa-mitglieder' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Löschen' }));
    expect(c.confirm()).toEqual({ kind: 'membership', id: 'mm1' });
  });
});
