import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { NEVER, of, throwError } from 'rxjs';
import { ToastService } from '@stupa-makers/ui-kit';
import type { OidcMapping, TeamRoleOption } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { GroupMappingsComponent } from './group-mappings.component';

const MAPPINGS: OidcMapping[] = [
  { id: 'm1', oidcGroup: 'stupa-praesidium', roleId: 'gr1', roleKey: 'board', teamId: 'g1', teamName: 'StuPa' },
  { id: 'm2', oidcGroup: 'stupa-alt', roleId: 'gr-x', roleKey: 'old', teamId: 'g1', teamName: '' },
  { id: 'm3', oidcGroup: 'stupa-praesidium', roleId: 'gr2', roleKey: 'member', teamId: 'g2', teamName: 'AStA' },
];

const ROLES: TeamRoleOption[] = [
  { id: 'gr1', teamId: 'g1', key: 'board', name: { de: 'Präsidium', en: 'Presidium' }, teamName: 'StuPa', source: 'oidc' },
  { id: 'gr2', teamId: 'g2', key: 'member', name: { de: 'Mitglied' }, teamName: 'AStA', source: 'oidc' },
  { id: 'gr3', teamId: 'g2', key: 'chair', name: { de: 'Vorsitz' }, teamName: 'AStA', source: 'manual' },
];

async function setup(over: Partial<Record<string, jest.Mock>> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const api = {
    listOidcMappings: jest.fn(() => of(MAPPINGS)),
    listAllRoles: jest.fn(() => of(ROLES)),
    createOidcMapping: jest.fn(() => of(MAPPINGS[0])),
    deleteOidcMapping: jest.fn(() => of(void 0)),
    ...over,
  };
  const view = await render(GroupMappingsComponent, {
    providers: [provideRouter([]), { provide: AdminApiService, useValue: api }],
  });
  const toast = jest.spyOn(view.fixture.debugElement.injector.get(ToastService), 'show');
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  return { ...view, api, cmp, toast };
}

const conflict = (status: number) => throwError(() => ({ status, error: {} }));

describe('GroupMappingsComponent (spec 003704)', () => {
  afterEach(() => jest.restoreAllMocks());

  it('shows one entry for each OIDC group, with its roles below (spec 003528)', async () => {
    const { container, cmp } = await setup();
    expect(cmp.groups().map((g: { group: string }) => g.group)).toEqual(['stupa-alt', 'stupa-praesidium']);
    const entries = [...container.querySelectorAll('app-section')];
    expect(entries.map((e) => e.querySelector('h2')?.textContent?.trim())).toEqual(['stupa-alt', 'stupa-praesidium']);
    expect(entries[0].textContent).toContain('(unbekannt)');
    expect(entries[1].querySelectorAll('app-field-row')).toHaveLength(2);
    expect(entries[1].textContent).toContain('AStA');
    expect(entries[1].textContent).toContain('Präsidium');
  });

  it('offers only the roles with the source oidc, by team', async () => {
    const { cmp } = await setup();
    expect(cmp.roleOptions()).toEqual([
      { value: 'gr2', label: 'AStA · Mitglied' },
      { value: 'gr1', label: 'StuPa · Präsidium' },
    ]);
  });

  it('adds a role to a group, without the roles that the group gives', async () => {
    const { cmp, api } = await setup({ listOidcMappings: jest.fn(() => of(MAPPINGS.slice(0, 2))) });
    screen.getByRole('button', { name: 'Rolle hinzufügen: stupa-praesidium' }).click();
    expect(cmp.forGroup()).toBe('stupa-praesidium');
    expect(cmp.dialogHeading()).toBe('Rolle hinzufügen');
    expect(cmp.roleOptions()).toEqual([{ value: 'gr2', label: 'AStA · Mitglied' }]);
    cmp.roleId.set('gr2');
    cmp.save();
    expect(api.createOidcMapping).toHaveBeenCalledWith({ oidcGroup: 'stupa-praesidium', roleId: 'gr2' });
  });

  it('asks before it removes a role of a group', async () => {
    const { cmp } = await setup();
    screen.getByRole('button', { name: 'Entfernen: stupa-alt, (unbekannt) · old' }).click();
    expect(cmp.confirm()).toBe(MAPPINGS[1]);
  });

  it('makes a mapping, and refuses the reserved prefix', async () => {
    const { cmp, api, toast } = await setup();
    cmp.openAdd(null);
    cmp.oidcGroup.set('vote:x');
    cmp.roleId.set('gr1');
    expect(cmp.groupError()).toBe('Das Präfix „vote:“ ist reserviert.');
    expect(cmp.valid()).toBe(false);
    cmp.save();
    expect(api.createOidcMapping).not.toHaveBeenCalled();
    cmp.oidcGroup.set(' stupa-neu ');
    cmp.save();
    expect(api.createOidcMapping).toHaveBeenCalledWith({
      oidcGroup: 'stupa-neu',
      roleId: 'gr1',
    });
    expect(cmp.dialogOpen()).toBe(false);
    expect(toast).toHaveBeenCalledWith('Zuordnung gespeichert.', 'success');
    expect(api.listOidcMappings).toHaveBeenCalledTimes(2);
  });

  it.each([
    [409, 'Diese Zuordnung gibt es schon.'],
    [404, 'Das Team oder die Rolle gibt es nicht mehr. Lade die Seite neu.'],
    [422, 'Ungültiger Gruppenname: leer oder mit dem reservierten Präfix „vote:“.'],
    [500, 'Aktion fehlgeschlagen.'],
  ])('names the cause of a refused save (%s)', async (status, text) => {
    const { cmp, toast } = await setup({ createOidcMapping: jest.fn(() => conflict(status)) });
    cmp.openAdd(null);
    cmp.oidcGroup.set('g');
    cmp.roleId.set('gr1');
    cmp.save();
    expect(toast).toHaveBeenCalledWith(text, 'error');
    expect(cmp.dialogOpen()).toBe(true);
    cmp.closeDialog();
    expect(cmp.dialogOpen()).toBe(false);
  });

  it('deletes a mapping after the confirmation', async () => {
    const { cmp, api, toast } = await setup();
    cmp.remove();
    expect(api.deleteOidcMapping).not.toHaveBeenCalled();
    cmp.confirm.set(MAPPINGS[0]);
    cmp.remove();
    expect(api.deleteOidcMapping).toHaveBeenCalledWith('m1');
    expect(toast).toHaveBeenCalledWith('Zuordnung gelöscht.', 'success');
  });

  it('reports a refused delete', async () => {
    const { cmp, toast } = await setup({ deleteOidcMapping: jest.fn(() => conflict(404)) });
    cmp.confirm.set(MAPPINGS[0]);
    cmp.remove();
    expect(toast).toHaveBeenCalledWith('Das Team oder die Rolle gibt es nicht mehr. Lade die Seite neu.', 'error');
  });

  it('says why the mapping of the last person who manages roles stays (spec 003909)', async () => {
    const last = () => throwError(() => ({ status: 409, error: { code: 'last_role_admin' } }));
    const { cmp, toast } = await setup({ deleteOidcMapping: jest.fn(last) });
    cmp.confirm.set(MAPPINGS[0]);
    cmp.remove();
    expect(toast).toHaveBeenCalledWith('Das ist die letzte Person, die Rollen verwaltet.', 'error');
  });

  it('shows the loading rows until the mappings are read', async () => {
    const { cmp } = await setup({ listOidcMappings: jest.fn(() => NEVER) });
    expect(cmp.rows()).toEqual({ state: 'loading' });
  });

  it('shows the empty list, and a failed read', async () => {
    const empty = await setup({ listOidcMappings: jest.fn(() => of([])), listAllRoles: jest.fn(() => conflict(500)) });
    expect(empty.cmp.rows()).toMatchObject({ state: 'empty', heading: 'Noch keine OIDC-Gruppe einer Rolle zugeordnet.' });
    expect(empty.cmp.roleOptions()).toEqual([]);
  });

  it('reads again after a failed read', async () => {
    const list = jest.fn().mockReturnValueOnce(conflict(500)).mockReturnValue(of(MAPPINGS));
    const { cmp } = await setup({ listOidcMappings: list });
    expect(cmp.rows().state).toBe('error');
    cmp.rows().retry();
    expect(cmp.rows().state).toBe('ready');
  });
});
