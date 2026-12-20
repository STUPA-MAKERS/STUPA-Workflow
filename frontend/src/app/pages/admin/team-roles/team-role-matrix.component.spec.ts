import { provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { TeamRole } from '../admin.models';
import { TeamRoleMatrixComponent } from './team-role-matrix.component';
import { loadErrorToast, toastWith } from '../../../../testing/load-error';

/** The 16 keys of the scope `team` (spec 003537), as `GET /permissions` gives them. */
const ALL = [
  'team.view',
  'team.role.manage',
  'team.info.edit',
  'team.member.notify',
  'team.meeting.view',
  'team.meeting.edit',
  'team.meeting.run',
  'team.meeting.delete_final',
  'team.vote.run',
  'team.vote.cast',
  'team.protocol.edit',
  'team.protocol.finalize',
  'team.board.view',
  'team.board.edit',
  'team.board.configure',
  'team.vote.substitute',
];;
const ROLES: TeamRole[] = [
  {
    id: 'gr-p',
    teamId: 'g-1',
    key: 'protokoll',
    name: { de: 'Protokoll' },
    forced: false,
    permissions: ['team.vote.cast', 'team.protocol.edit'],
  },
  {
    id: 'gr-m',
    teamId: 'g-1',
    key: 'member',
    name: { de: 'Mitglied' },
    forced: true,
    permissions: ['team.vote.cast'],
  },
  {
    id: 'gr-v',
    teamId: 'g-1',
    key: 'vorstand',
    name: { de: 'Vorstand' },
    forced: true,
    permissions: [...ALL],
  },
  { id: 'gr-x', teamId: 'g-1', key: 'kasse', name: {}, permissions: undefined },
];

const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listTeamRoles: jest.fn(() => of(clone(ROLES))),
    listTeamPermissions: jest.fn(() => of(ALL)),
    listRoleMappings: jest.fn(() =>
      of([
        { id: 'm1', teamId: 'g-1', teamRoleId: 'gr-v', oidcGroup: 'stupa-vorstand' },
        { id: 'm2', teamId: 'g-1', teamRoleId: 'gr-v', oidcGroup: 'stupa-sprecher' },
        { id: 'm3', teamId: 'g-2', teamRoleId: 'gr-o', oidcGroup: 'other' },
      ]),
    ),
    listMembershipMappings: jest.fn(() => of([{ id: 'mm', teamId: 'g-1', oidcGroup: 'stupa' }])),
    updateTeamRole: jest.fn((id: string, b: Partial<TeamRole>) =>
      of({ ...clone(ROLES.find((r) => r.id === id)!), ...b }),
    ),
    createTeamRole: jest.fn((gid: string, b: Partial<TeamRole>) =>
      of({ id: 'gr-new', teamId: gid, forced: false, ...b }),
    ),
    deleteTeamRole: jest.fn(() => of(void 0)),
    listRoleMemberships: jest.fn(() => of([])),
    ...over,
  };
}

/** NgModel writes its value after a microtask. */
async function setup(
  opts: {
    api?: ReturnType<typeof makeApi>;
    perms?: string[];
    inputs?: Record<string, unknown>;
  } = {},
) {
  const api = opts.api ?? makeApi();
  const perms = opts.perms ?? ['org.admin.role.manage', 'org.admin.role.manage'];
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(TeamRoleMatrixComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      { provide: AuthService, useValue: { can: (p: string) => perms.includes(p) } },
    ],
    componentInputs: { teamId: 'g-1', teamName: 'Studierendenparlament', ...opts.inputs },
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  const counts: number[] = [];
  view.fixture.componentInstance.countChange.subscribe((n) => counts.push(n));
  return { ...view, api, toast, counts };
}

const row = (name: string) =>
  screen
    .getByRole('rowheader', { name: new RegExp(`^${name}`) })
    .closest('[role=row]') as HTMLElement;

describe('TeamRoleMatrixComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows one column per team key of the catalogue of the API (spec 003537)', async () => {
    await setup();
    const heads = screen
      .getAllByRole('columnheader')
      .map((h) => (h.querySelector('.rm__colLabel') ?? h).textContent?.trim());
    expect(heads).toEqual([
      'Rolle · OIDC-Gruppen',
      'Team lesen',
      'Rollen des Teams verwalten',
      'Info bearbeiten',
      'Mitglieder benachrichtigen',
      'Sitzungen lesen',
      'Sitzungen vorbereiten',
      'Sitzungen leiten',
      'Abgeschlossene Sitzungen löschen',
      'Abstimmungen führen',
      'Abstimmen',
      'Protokoll führen',
      'Protokoll finalisieren & senden',
      'Board lesen',
      'Karten bearbeiten',
      'Board einrichten',
      'Stellvertretung',
      'Aktionen',
    ]);
    const keys = [...document.querySelectorAll('.rm__colKey')].map((k) => k.textContent);
    expect(keys).toEqual(ALL);
    expect(keys).not.toContain('team.manage');
  });

  /** `PATCH /roles/{id}` replaces the whole list, so a box must send each other key of the role. */
  it('changes only the key of the box and keeps each other key of the role', async () => {
    const held = ['team.view', 'team.board.view', 'team.meeting.view', 'team.vote.substitute', 'team.later.key'];
    const api = makeApi({
      listTeamRoles: jest.fn(() => of([{ ...clone(ROLES[0]), permissions: held }])),
      listTeamPermissions: jest.fn(() => of(ALL.filter((k) => k !== 'team.board.view'))),
    });
    await setup({ api });
    await userEvent.click(screen.getByRole('checkbox', { name: 'Abstimmen: Protokoll' }));
    expect(api.updateTeamRole).toHaveBeenCalledWith('gr-p', { permissions: [...held, 'team.vote.cast'] });
    await userEvent.click(screen.getByRole('checkbox', { name: 'Team lesen: Protokoll' }));
    expect(api.updateTeamRole).toHaveBeenLastCalledWith('gr-p', {
      permissions: [...held.filter((k) => k !== 'team.view'), 'team.vote.cast'],
    });
  });

  /** A grid with fewer columns than rights wraps every row into a second line (spec 003528). */
  it('oneColumnPerRight: gives every role one cell per right, so it stays on one line', async () => {
    await setup();
    for (const row of screen.getAllByRole('row').slice(1)) {
      expect(within(row).getAllByRole('cell')).toHaveLength(ALL.length + 1);
    }
  });

  /** The member role names the groups that give the membership. */
  it('sorts the forced roles first and shows the groups of each role', async () => {
    await setup();
    const names = screen
      .getAllByRole('rowheader')
      .map((h) => h.querySelector('.rm__name')?.textContent?.trim());
    expect(names).toEqual(['Vorstand', 'Mitglied', 'Kasse', 'Protokoll']);
    expect(within(row('Vorstand')).getByText('stupa-vorstand, stupa-sprecher')).toBeInTheDocument();
    expect(within(row('Vorstand')).getByText('Pflichtrolle')).toBeInTheDocument();
    expect(within(row('Mitglied')).getByText(/Mitgliedschaft über/)).toHaveTextContent(
      'Mitgliedschaft über stupa',
    );
    expect(within(row('Protokoll')).queryByText('Pflichtrolle')).toBeNull();
  });

  it('saves a box at once and puts it back when the save fails', async () => {
    const api = makeApi();
    const { toast } = await setup({ api });
    const box = screen.getByRole('checkbox', { name: 'Protokoll finalisieren & senden: Protokoll' });
    expect(box).not.toBeChecked();
    await userEvent.click(box);
    expect(api.updateTeamRole).toHaveBeenCalledWith('gr-p', {
      permissions: ['team.vote.cast', 'team.protocol.edit', 'team.protocol.finalize'],
    });
    expect(screen.getByRole('checkbox', { name: 'Protokoll finalisieren & senden: Protokoll' })).toBeChecked();

    api.updateTeamRole.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    await userEvent.click(screen.getByRole('checkbox', { name: 'Abstimmen: Protokoll' }));
    expect(screen.getByRole('checkbox', { name: 'Abstimmen: Protokoll' })).toBeChecked();
    expect(toast.error).toHaveBeenCalledWith('Speichern fehlgeschlagen.');
  });

  it('is read-only without teams.team_roles and hides the groups without admin.group_mappings', async () => {
    const api = makeApi();
    await setup({ api, perms: [] });
    for (const box of screen.getAllByRole('checkbox')) expect(box).toBeDisabled();
    expect(screen.queryByRole('button', { name: /Team-Rolle anlegen/ })).toBeNull();
    expect(screen.queryByRole('button', { name: /^Bearbeiten:/ })).toBeNull();
    expect(screen.queryByText('stupa-vorstand, stupa-sprecher')).toBeNull();
    expect(api.listRoleMappings).not.toHaveBeenCalled();
  });

  it('moves the add action to the floating button on the roles page', async () => {
    const { container } = await setup({ inputs: { heading: false, fab: true } });
    expect(container.querySelector('.rm__head')).toBeNull();
    expect(screen.getAllByRole('button', { name: /Team-Rolle anlegen/ })).toHaveLength(1);
    await userEvent.click(screen.getByRole('button', { name: 'Team-Rolle anlegen' }));
    expect(screen.getByRole('textbox', { name: /Schlüssel/ })).toBeInTheDocument();
  });

  it('shows no floating button without teams.team_roles', async () => {
    await setup({ perms: [], inputs: { heading: false, fab: true } });
    expect(screen.queryByRole('button', { name: 'Team-Rolle anlegen' })).toBeNull();
  });

  it('keeps the delete of a forced role disabled', async () => {
    await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Vorstand' }));
    expect(await screen.findByRole('menuitem', { name: 'Rolle löschen' })).toHaveAttribute(
      'aria-disabled',
      'true',
    );
    await userEvent.keyboard('{Escape}');
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Protokoll' }));
    expect(await screen.findByRole('menuitem', { name: 'Rolle löschen' })).not.toHaveAttribute(
      'aria-disabled',
    );
  });

  it('opens the dialog of the holders from the row menu (spec 003549)', async () => {
    const { api } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Protokoll' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Inhaber' }));
    expect(await screen.findByRole('dialog', { name: 'Inhaber: Protokoll' })).toBeInTheDocument();
    expect(api.listRoleMemberships).toHaveBeenCalledWith('gr-p');
  });

  it('deletes an own role after the confirmation', async () => {
    const api = makeApi();
    const { counts } = await setup({ api });
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Protokoll' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Rolle löschen' }));
    const dialog = screen.getByRole('dialog', { name: 'Team-Rolle löschen?' });
    await userEvent.click(within(dialog).getByRole('button', { name: 'Löschen' }));
    expect(api.deleteTeamRole).toHaveBeenCalledWith('gr-p');
    expect(screen.queryByRole('rowheader', { name: /^Protokoll/ })).toBeNull();
    expect(counts).toEqual([3]);
  });

  it('names a role in use when the server answers 409', async () => {
    const api = makeApi({ deleteTeamRole: jest.fn(() => throwError(() => ({ status: 409 }))) });
    const { toast } = await setup({ api });
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Protokoll' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Rolle löschen' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Löschen' }));
    expect(toast.error).toHaveBeenCalledWith(
      'Eine Mitgliedschaft oder eine Gruppen-Zuordnung verwendet die Rolle noch.',
    );
  });

  it('names a failed delete for each other answer', async () => {
    const api = makeApi({ deleteTeamRole: jest.fn(() => throwError(() => ({ status: 500 }))) });
    const { toast } = await setup({ api });
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Protokoll' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Rolle löschen' }));
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Löschen' }));
    expect(toast.error).toHaveBeenCalledWith('Die Rolle konnte nicht gelöscht werden.');
  });

  it('adds a role through the dialog and edits one', async () => {
    const api = makeApi();
    const { counts, toast } = await setup({ api });
    await userEvent.click(screen.getByRole('button', { name: /Team-Rolle anlegen/ }));
    await userEvent.type(screen.getByRole('textbox', { name: /Schlüssel/ }), 'beisitz');
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.createTeamRole).toHaveBeenCalledWith(
      'g-1',
      expect.objectContaining({ key: 'beisitz' }),
    );
    expect(screen.getByRole('rowheader', { name: /^Beisitz/ })).toBeInTheDocument();
    expect(counts).toEqual([5]);
    expect(toast.success).toHaveBeenCalledWith('Rolle gespeichert.');

    await userEvent.click(screen.getByRole('button', { name: 'Bearbeiten: Protokoll' }));
    const name = screen.getByRole('textbox', { name: 'Bezeichnung (DE)' });
    await userEvent.clear(name);
    await userEvent.type(name, 'Schriftführung');
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.updateTeamRole).toHaveBeenCalledWith(
      'gr-p',
      expect.objectContaining({ name: { de: 'Schriftführung', en: 'Schriftführung' } }),
    );
    expect(screen.getByRole('rowheader', { name: /^Schriftführung/ })).toBeInTheDocument();
  });

  it('asks for a delete from the dialog', async () => {
    await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Bearbeiten: Protokoll' }));
    await userEvent.click(screen.getByText('Rolle löschen', { selector: '.btn__label' }));
    expect(screen.getByRole('dialog', { name: 'Team-Rolle löschen?' })).toBeInTheDocument();
  });

  it('reads the roles of the new team when the team changes', async () => {
    const api = makeApi();
    const { fixture } = await setup({ api });
    const other: TeamRole[] = [{ id: 'gr-o', teamId: 'g-2', key: 'leitung', name: { de: 'Leitung' }, forced: false, permissions: [] }];
    api.listTeamRoles.mockReturnValue(of(other));
    fixture.componentRef.setInput('teamId', 'g-2');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(api.listTeamRoles).toHaveBeenLastCalledWith('g-2', { quiet: true });
    expect(screen.getByRole('rowheader', { name: /^Leitung/ })).toBeTruthy();
    expect(screen.queryByRole('rowheader', { name: /^Protokoll/ })).toBeNull();
  });

  it('names a failed load', async () => {
    await setup({
      api: makeApi({ listTeamRoles: jest.fn(() => throwError(() => ({ status: 403 }))) }),
    });
    expect(loadErrorToast()).toContain('Die Rollen konnten nicht geladen werden.');
  });

  it('shows the heading by default and leaves it out on the roles page', async () => {
    await setup();
    expect(
      screen.getByRole('heading', { name: 'Teamrollen und Berechtigungen' }),
    ).toBeInTheDocument();
  });

  it('shows the heading by default and leaves it out on the roles page (2)', async () => {
    await setup({ inputs: { heading: false } });
    const heading = screen.getByRole('heading', { name: 'Teamrollen und Berechtigungen' });
    expect(heading.closest('.section__head')).toHaveClass('section__head--hidden');
  });

  it('ignores the mapping reads when they fail', async () => {
    const api = makeApi({
      listRoleMappings: jest.fn(() => throwError(() => ({ status: 500 }))),
      listMembershipMappings: jest.fn(() => throwError(() => ({ status: 500 }))),
    });
    await setup({ api });
    expect(within(row('Mitglied')).getByText(/Mitgliedschaft über/)).toHaveTextContent(
      'Mitgliedschaft über —',
    );
  });

  it('guards a toggle without the right or during a save and a delete of a forced role', async () => {
    const api = makeApi();
    const { fixture } = await setup({ api });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const role = ROLES[0];
    c.busy.set(new Set([role.id]));
    c.toggle(role, 'team.vote.run', { target: { checked: true } });
    expect(api.updateTeamRole).not.toHaveBeenCalled();
    c.askDelete(ROLES[1]);
    expect(c.confirmDelete()).toBeNull();
    c.doDelete();
    expect(api.deleteTeamRole).not.toHaveBeenCalled();
    c.openAdd();
    c.closeDialog();
    expect(c.dialogRole()).toBeUndefined();
    expect(c.groupsOf(null)).toEqual([]);
    expect(c.keyTail('x')).toBe('');
  });
});
