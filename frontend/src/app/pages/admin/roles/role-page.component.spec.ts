import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ToastService, UnsavedChanges } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { TeamRoleOption } from '../admin.models';
import { RolePageComponent } from './role-page.component';

const role = (more: Partial<TeamRoleOption> = {}): TeamRoleOption => ({
  id: 'r1',
  teamId: 'root',
  teamName: 'Musterschaft',
  key: 'kasse',
  name: { de: 'Kasse' },
  source: 'manual',
  permissions: ['org.application.view'],
  terms: { source: 'manual', holderLimit: 2, termEndDay: 30, termEndMonth: 9 },
  ...more,
});

const conflict = (code: string) => ({ status: 409, error: { code, detail: code } });

async function setup(id: string | null, over: Partial<Record<string, jest.Mock>> = {}, team: string | null = null) {
  localStorage.setItem('ap.locale', 'de');
  const navigate = jest.spyOn(Router.prototype, 'navigate').mockResolvedValue(true);
  const api = {
    getRole: jest.fn(() => of(role())),
    rootTeamId: jest.fn(() => of('root')),
    listPermissions: jest.fn(() => of(['org.application.view', 'org.application.edit'])),
    listTeamPermissions: jest.fn(() => of(['team.view'])),
    createTeamRole: jest.fn(() => of(role({ id: 'new' }))),
    updateTeamRole: jest.fn((_id: string, body: object) => of(role(body))),
    ...over,
  };
  const view = await render(RolePageComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: {
            paramMap: convertToParamMap(id ? { id } : {}),
            queryParamMap: convertToParamMap(team ? { team } : {}),
          },
        },
      },
    ],
  });
  const toast = jest.spyOn(view.fixture.debugElement.injector.get(ToastService), 'show');
  const unsaved = view.fixture.debugElement.injector.get(UnsavedChanges);
  return { ...view, api, navigate, toast, unsaved };
}

const save = () => userEvent.click(screen.getByRole('button', { name: 'Speichern' }));

describe('RolePageComponent (spec 003903)', () => {
  it('shows the name, the source, the terms and the permissions of a role of the root team', async () => {
    const { api } = await setup('r1');
    expect(screen.getByRole('heading', { name: 'Kasse' })).toBeInTheDocument();
    expect(screen.getByLabelText('Schlüssel')).toBeDisabled();
    expect(screen.getByLabelText('Bezeichnung (DE)')).toHaveValue('Kasse');
    expect(screen.getByLabelText('Höchstzahl')).toHaveValue(2);
    expect(screen.getByRole('switch', { name: /Anträge lesen/ })).toBeChecked();
    expect(screen.getByRole('switch', { name: /Anträge bearbeiten/ })).not.toBeChecked();
    expect(api.listPermissions).toHaveBeenCalled();
    expect(api.listTeamPermissions).not.toHaveBeenCalled();
  });

  it('is the same page for a role of a different team, with the permissions of a team', async () => {
    const { api } = await setup('r1', { getRole: jest.fn(() => of(role({ teamId: 't1', permissions: [] }))) });
    expect(screen.getByLabelText('Höchstzahl')).toBeInTheDocument();
    expect(screen.getByRole('switch', { name: /Team lesen/ })).not.toBeChecked();
    expect(api.listTeamPermissions).toHaveBeenCalled();
  });

  it('saves only the changed parts and keeps the page', async () => {
    const { api, toast } = await setup('r1');
    await userEvent.click(screen.getByRole('switch', { name: /Anträge bearbeiten/ }));
    await save();
    expect(api.updateTeamRole).toHaveBeenCalledWith('r1', {
      permissions: ['org.application.view', 'org.application.edit'],
    });
    expect(toast).toHaveBeenCalledWith('Gespeichert.', 'success');
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('saves the name and the terms', async () => {
    const { api } = await setup('r1');
    await userEvent.type(screen.getByLabelText('Bezeichnung (EN)'), 'Cash');
    await userEvent.clear(screen.getByLabelText('Höchstzahl'));
    await userEvent.type(screen.getByLabelText('Höchstzahl'), '3');
    await save();
    expect(api.updateTeamRole).toHaveBeenCalledWith('r1', {
      name: { de: 'Kasse', en: 'Cash' },
      terms: { source: 'manual', holderLimit: 3, termEndDay: 30, termEndMonth: 9 },
    });
  });

  it('takes a ticked permission off again and discards the changes', async () => {
    await setup('r1');
    await userEvent.click(screen.getByRole('switch', { name: /Anträge lesen/ }));
    expect(screen.getByRole('switch', { name: /Anträge lesen/ })).not.toBeChecked();
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    expect(screen.getByRole('switch', { name: /Anträge lesen/ })).toBeChecked();
  });

  it('does not save a default end with a day and no month', async () => {
    const { api } = await setup('r1', {
      getRole: jest.fn(() => of(role({ terms: { source: 'manual', holderLimit: null, termEndDay: null, termEndMonth: null } }))),
    });
    await userEvent.type(screen.getByLabelText('Amtsende: Tag'), '30');
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeDisabled();
    await save();
    expect(api.updateTeamRole).not.toHaveBeenCalled();
  });

  it('says why the source stays for a role with a holder', async () => {
    const { toast } = await setup('r1', { updateTeamRole: jest.fn(() => throwError(() => conflict('role_source_in_use'))) });
    await userEvent.type(screen.getByLabelText('Bezeichnung (EN)'), 'Cash');
    await save();
    expect(screen.getByRole('alert')).toHaveTextContent('Die Herkunft lässt sich nicht ändern');
    expect(screen.getByLabelText('Bezeichnung (EN)')).toHaveValue('Cash');
    expect(toast).not.toHaveBeenCalled();
  });

  it('asks before the person leaves the page with changes, and keeps them on Abbrechen', async () => {
    const { unsaved, fixture } = await setup('r1');
    expect(unsaved.dirty()).toBe(false);
    await userEvent.click(screen.getByRole('switch', { name: /Anträge bearbeiten/ }));
    expect(unsaved.dirty()).toBe(true);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const inst = fixture.componentInstance as any;
    const stay = unsaved.confirmLeave();
    await Promise.resolve();
    expect(inst.leaveAnswer()).not.toBeNull();
    inst.answerLeave(false);
    expect(await stay).toBe(false);
    fixture.detectChanges();
    expect(screen.getByRole('switch', { name: /Anträge bearbeiten/ })).toBeChecked();
    const leave = unsaved.confirmLeave();
    await Promise.resolve();
    inst.answerLeave(true);
    expect(await leave).toBe(true);
    fixture.detectChanges();
    expect(screen.getByRole('switch', { name: /Anträge bearbeiten/ })).not.toBeChecked();
    expect(unsaved.dirty()).toBe(false);
    inst.answerLeave(true);
  });

  it('holds each permission for the role admin of the root team and changes none', async () => {
    await setup('r1', { getRole: jest.fn(() => of(role({ key: 'admin', forced: true, permissions: [] }))) });
    expect(screen.getByRole('switch', { name: /Anträge bearbeiten/ })).toBeChecked();
    expect(screen.getByRole('switch', { name: /Anträge bearbeiten/ })).toBeDisabled();
    expect(screen.getByText(/hat immer alle Rechte/)).toBeInTheDocument();
  });

  it('makes a new role of the team of the address and opens the list of this team', async () => {
    const { api, navigate, toast } = await setup(null, {}, 't1');
    expect(screen.getByRole('heading', { name: 'Neue Rolle' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Schlüssel/), 'Kasse');
    expect(screen.getByText(/Der Schlüssel muss mit einem Kleinbuchstaben beginnen/)).toBeInTheDocument();
    await userEvent.clear(screen.getByLabelText(/Schlüssel/));
    await userEvent.type(screen.getByLabelText(/Schlüssel/), 'kasse');
    await userEvent.type(screen.getByLabelText('Bezeichnung (DE)'), 'Kasse');
    await userEvent.click(screen.getByRole('switch', { name: /Team lesen/ }));
    await save();
    expect(api.createTeamRole).toHaveBeenCalledWith('t1', {
      key: 'kasse',
      name: { de: 'Kasse' },
      permissions: ['team.view'],
      terms: { source: 'manual', holderLimit: null, termEndDay: null, termEndMonth: null },
    });
    expect(toast).toHaveBeenCalledWith('Rolle angelegt.', 'success');
    expect(navigate).toHaveBeenCalledWith(['/admin/roles'], { queryParams: { team: 't1' } });
  });

  it('makes a new role of the root team without a team in the address', async () => {
    const { api, navigate } = await setup(null);
    await userEvent.type(screen.getByLabelText(/Schlüssel/), 'kasse');
    await save();
    expect(api.createTeamRole).toHaveBeenCalledWith('root', expect.objectContaining({ key: 'kasse' }));
    expect(navigate).toHaveBeenCalledWith(['/admin/roles'], { queryParams: {} });
  });

  it.each([
    [conflict('role_key_exists'), 'Diesen Schlüssel gibt es schon.'],
    [{ status: 422 }, 'Der Schlüssel muss mit einem Kleinbuchstaben beginnen'],
  ])('shows a refused key at its field', async (err, text) => {
    await setup(null, { createTeamRole: jest.fn(() => throwError(() => err)) });
    await userEvent.type(screen.getByLabelText(/Schlüssel/), 'kasse');
    await save();
    expect(screen.getByText(new RegExp(text))).toBeInTheDocument();
  });

  it('names each other cause of a refused new role above the fields', async () => {
    await setup(null, { createTeamRole: jest.fn(() => throwError(() => ({ status: 500 }))) });
    await userEvent.type(screen.getByLabelText(/Schlüssel/), 'kasse');
    await save();
    expect(screen.getByRole('alert')).toHaveTextContent('Speichern fehlgeschlagen');
  });

  it.each([
    [404, 'Die Rolle gibt es nicht.'],
    [500, 'Rollen konnten nicht geladen werden.'],
  ])('shows the failed read (%s)', async (status, text) => {
    await setup('gone', { getRole: jest.fn(() => throwError(() => ({ status }))) });
    expect(screen.getByText(text)).toBeInTheDocument();
  });
});
