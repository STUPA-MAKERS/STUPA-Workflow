import { errorToasts } from '../../../../testing/load-error';
import { provideRouter } from '@angular/router';
import { render, screen, waitFor } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { RoleTerms, TeamRole } from '../admin.models';
import { TeamRoleDialogComponent } from './team-role-dialog.component';

const MANUAL: RoleTerms = { source: 'manual', holderLimit: null, termEndDay: null, termEndMonth: null };
const OWN: TeamRole = {
  terms: MANUAL,
  id: 'gr-p',
  teamId: 'g-1',
  key: 'protokoll',
  name: { de: 'Protokoll', en: 'Minutes' },
  forced: false,
  permissions: ['team.vote.cast', 'team.protocol.edit'],
};
const FORCED: TeamRole = {
  ...OWN,
  id: 'gr-m',
  key: 'member',
  name: { de: 'Mitglied' },
  forced: true,
  permissions: ['team.vote.cast'],
};

const CATALOGUE = ['team.view', 'team.meeting.run', 'team.vote.run', 'team.vote.cast', 'team.protocol.edit', 'team.protocol.finalize'];

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    createTeamRole: jest.fn((gid: string, b: Partial<TeamRole>) =>
      of({ id: 'gr-new', teamId: gid, ...b }),
    ),
    updateTeamRole: jest.fn((id: string, b: Partial<TeamRole>) => of({ ...OWN, id, ...b })),
    ...over,
  };
}

/** NgModel writes its value after a microtask. */
async function setup(
  role: TeamRole | null,
  api = makeApi(),
  inputs: Record<string, unknown> = {},
) {
  const view = await render(TeamRoleDialogComponent, {
    providers: [provideRouter([]), { provide: AdminApiService, useValue: api }],
    componentInputs: {
      open: true,
      role,
      teamId: 'g-1',
      teamName: 'Studierendenparlament',
      groups: ['stupa-protokoll'],
      showGroups: true,
      permissions: CATALOGUE,
      ...inputs,
    },
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  const saved = jest.fn();
  const deleteRequested = jest.fn();
  const closed = jest.fn();
  view.fixture.componentInstance.saved.subscribe(saved);
  view.fixture.componentInstance.deleteRequested.subscribe(deleteRequested);
  view.fixture.componentInstance.closed.subscribe(closed);
  return { ...view, api, saved, deleteRequested, closed };
}

describe('TeamRoleDialogComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /** NgModel applies `disabled` after a microtask. */
  it('edits a role: the key is fixed, every right of the catalogue shows, the groups link out', async () => {
    const { api, saved } = await setup(OWN);
    expect(screen.getByRole('heading', { name: 'Team-Rolle bearbeiten' })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('textbox', { name: 'Schlüssel' })).toBeDisabled());
    expect(screen.getByText('Berechtigungen im Studierendenparlament')).toBeInTheDocument();
    for (const name of [
      'Team lesen',
      'Sitzungen leiten',
      'Abstimmungen führen',
      'Abstimmen',
      'Protokoll führen',
      'Protokoll finalisieren & senden',
    ]) {
      expect(screen.getByRole('checkbox', { name })).toBeInTheDocument();
    }
    expect(screen.getByRole('checkbox', { name: 'Protokoll führen' })).toBeChecked();
    expect(screen.getByText('stupa-protokoll')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'In den Zuordnungen ändern' })).toHaveAttribute(
      'href',
      '/admin/roles?tab=mappings',
    );

    await userEvent.click(screen.getByRole('checkbox', { name: 'Protokoll finalisieren & senden' }));
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.updateTeamRole).toHaveBeenCalledWith('gr-p', {
      name: { de: 'Protokoll', en: 'Minutes' },
      permissions: ['team.vote.cast', 'team.protocol.edit', 'team.protocol.finalize'],
    });
    expect(saved).toHaveBeenCalled();
  });

  /** The save replaces the whole list, so a key that the dialog does not show must stay. */
  it('keeps a key of the role that the catalogue of the dialog does not list', async () => {
    const role = { ...OWN, permissions: ['team.board.view', 'team.vote.cast'] };
    const { api } = await setup(role);
    await userEvent.click(screen.getByRole('checkbox', { name: 'Abstimmen' }));
    await userEvent.click(screen.getByRole('checkbox', { name: 'Team lesen' }));
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.updateTeamRole).toHaveBeenCalledWith('gr-p', {
      name: { de: 'Protokoll', en: 'Minutes' },
      permissions: ['team.board.view', 'team.view'],
    });
  });

  it('offers "Rolle löschen" for an own role and asks the parent', async () => {
    const { deleteRequested } = await setup(OWN);
    await userEvent.click(screen.getByRole('button', { name: 'Rolle löschen' }));
    expect(deleteRequested).toHaveBeenCalledWith(OWN);
  });

  it('has no delete for a forced role and names it as such', async () => {
    await setup(FORCED, makeApi(), { groups: ['stupa-mitglieder'] });
    expect(screen.queryByRole('button', { name: 'Rolle löschen' })).toBeNull();
    expect(
      screen.getByText(/Pflichtrolle: Die Rolle ist in jedem Team vorhanden/),
    ).toBeInTheDocument();
    expect(screen.getByText('Mitgliedschaft über')).toBeInTheDocument();
  });

  /** A new role can vote by default. */
  it('creates a role: the key must match the pattern', async () => {
    const { api, saved } = await setup(null);
    const key = screen.getByRole('textbox', { name: /Schlüssel/ });
    const save = screen.getByRole('button', { name: 'Speichern' });
    expect(save).toBeDisabled();
    await userEvent.type(key, 'Kassen Prüfung');
    expect(screen.getByRole('alert')).toHaveTextContent(/Kleinbuchstaben/);
    expect(save).toBeDisabled();
    await userEvent.clear(key);
    await userEvent.type(key, 'kasse');
    await userEvent.type(screen.getByRole('textbox', { name: 'Bezeichnung (DE)' }), 'Kasse');
    expect(screen.getByRole('checkbox', { name: 'Abstimmen' })).toBeChecked();
    await userEvent.click(save);
    expect(api.createTeamRole).toHaveBeenCalledWith('g-1', {
      key: 'kasse',
      name: { de: 'Kasse', en: 'Kasse' },
      permissions: ['team.vote.cast'],
    });
    expect(saved).toHaveBeenCalled();
  });

  /** A new key clears the answer of the server. */
  it('shows a 409 and a 422 of the server under the key', async () => {
    const api = makeApi({
      createTeamRole: jest
        .fn()
        .mockReturnValueOnce(throwError(() => ({ status: 409 })))
        .mockReturnValueOnce(throwError(() => ({ status: 422 }))),
    });
    await setup(null, api);
    await userEvent.type(screen.getByRole('textbox', { name: /Schlüssel/ }), 'vorstand');
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(screen.getByRole('alert')).toHaveTextContent(
      'Diesen Schlüssel gibt es in diesem Team schon.',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(screen.getByRole('alert')).toHaveTextContent(/Kleinbuchstaben/);
    await userEvent.type(screen.getByRole('textbox', { name: /Schlüssel/ }), 'x');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('shows another failure as a toast', async () => {
    const api = makeApi({ updateTeamRole: jest.fn(() => throwError(() => ({ status: 500 }))) });
    const { saved } = await setup(OWN, api);
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(errorToasts()).toEqual(['Speichern fehlgeschlagen.']);
    expect(saved).not.toHaveBeenCalled();
  });

  /**
   * The test clicks the text button of the footer, because the close icon of the dialog has the
   * same name.
   */
  it('shows the fields of the role and sends them only when they change (spec 003528)', async () => {
    const { api, fixture } = await setup(OWN);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const inst = fixture.componentInstance as any;
    expect(screen.getByText('Herkunft')).toBeInTheDocument();
    inst.save();
    expect(api.updateTeamRole.mock.calls[0][1]).not.toHaveProperty('terms');
    inst.patchTerms({ ...MANUAL, termEndDay: 30 });
    expect(inst.valid()).toBe(false);
    inst.save();
    expect(api.updateTeamRole).toHaveBeenCalledTimes(1);
    const terms = { ...MANUAL, holderLimit: 1, termEndDay: 30, termEndMonth: 9 };
    inst.patchTerms(terms);
    inst.save();
    expect(api.updateTeamRole.mock.calls[1][1]).toMatchObject({ terms });
  });

  it('shows no fields of the role for a new role', async () => {
    await setup(null);
    expect(screen.queryByText('Herkunft')).toBeNull();
  });

  it('names a refused change of an existing role', async () => {
    const err = { status: 409, error: { code: 'holder_limit_exceeded' } };
    const { fixture } = await setup(OWN, makeApi({ updateTeamRole: jest.fn(() => throwError(() => err)) }));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (fixture.componentInstance as any).save();
    expect(errorToasts()).toContain('Die Höchstzahl der Inhaber ist in dieser Zeit schon erreicht.');
  });

  it('hides the groups without the mappings permission and closes on cancel', async () => {
    const { closed } = await setup(OWN, makeApi(), { showGroups: false });
    expect(screen.queryByText('OIDC-Gruppen')).toBeNull();
    await userEvent.click(screen.getByText('Abbrechen'));
    expect(closed).toHaveBeenCalled();
  });

  it('shows "no group" for a role without a mapping', async () => {
    await setup(OWN, makeApi(), { groups: [] });
    expect(screen.getByText('Keine Gruppe zugeordnet.')).toBeInTheDocument();
  });

  it('guards the save of an invalid key and the delete of a forced role', async () => {
    const api = makeApi();
    const { fixture, deleteRequested } = await setup(FORCED, api);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.askDelete();
    expect(deleteRequested).not.toHaveBeenCalled();
    c.togglePerm('team.vote.cast', false);
    expect(c.draft().permissions).toEqual([]);
    c.saving.set(true);
    c.save();
    expect(api.updateTeamRole).not.toHaveBeenCalled();
  });
});
