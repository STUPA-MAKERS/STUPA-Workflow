import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { ToastService } from '@stupa-makers/ui-kit';
import type { OidcMapping, TeamRoleOption } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { GroupMappingsComponent } from './group-mappings.component';

const MAPPINGS: OidcMapping[] = [
  { id: 'm1', oidcGroup: 'stupa-praesidium', roleId: 'gr1', roleKey: 'board', teamId: 'g1', teamName: 'StuPa', requiredGroups: ['stupa-mitglieder'], excludedGroups: ['stupa-gast', 'stupa-alt'] },
  { id: 'm2', oidcGroup: 'stupa-alt', roleId: 'gr-x', roleKey: 'old', teamId: 'g1', teamName: '', requiredGroups: [], excludedGroups: [] },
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
    updateOidcMapping: jest.fn(() => of(MAPPINGS[0])),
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

  it('lists each OIDC mapping as group → team · role', async () => {
    const { container } = await setup();
    expect(screen.getByText('stupa-praesidium')).toBeInTheDocument();
    expect(container.textContent).toContain('StuPa · Präsidium');
    expect(container.textContent).toContain('(unbekannt) · old');
  });

  it('offers only the roles with the source oidc, by team', async () => {
    const { cmp } = await setup();
    expect(cmp.roleOptions()).toEqual([
      { value: 'gr2', label: 'AStA · Mitglied' },
      { value: 'gr1', label: 'StuPa · Präsidium' },
    ]);
  });

  it('makes a mapping, and refuses the reserved prefix', async () => {
    const { cmp, api, toast } = await setup();
    cmp.openAdd();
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
      requiredGroups: [],
      excludedGroups: [],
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
    cmp.openAdd();
    cmp.oidcGroup.set('g');
    cmp.roleId.set('gr1');
    cmp.save();
    expect(toast).toHaveBeenCalledWith(text, 'error');
    expect(cmp.dialogOpen()).toBe(true);
    cmp.closeDialog();
    expect(cmp.dialogOpen()).toBe(false);
  });

  it('shows the required and the excluded groups below a row (spec 003710)', async () => {
    const { container, cmp } = await setup();
    const lines = [...container.querySelectorAll('.gm__conditions')].map((e) => e.textContent);
    expect(lines).toEqual(['Nur mit: stupa-mitglieder · Nicht mit: stupa-gast, stupa-alt']);
    expect(cmp.conditionsOf({ ...MAPPINGS[1], excludedGroups: ['x'] })).toBe('Nicht mit: x');
  });

  it('changes the two lists in the dialog of the row menu (spec 003528)', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onMenu(MAPPINGS[0], { id: 'edit', label: '' });
    expect(cmp.editing()).toBe(MAPPINGS[0]);
    expect(cmp.requiredGroups()).toEqual(['stupa-mitglieder']);
    expect(cmp.excludedGroups()).toEqual(['stupa-gast', 'stupa-alt']);
    cmp.requiredGroups.set(['a', 'b']);
    cmp.excludedGroups.set([]);
    cmp.save();
    expect(api.updateOidcMapping).toHaveBeenCalledWith('m1', { requiredGroups: ['a', 'b'], excludedGroups: [] });
    expect(api.createOidcMapping).not.toHaveBeenCalled();
    expect(toast).toHaveBeenCalledWith('Zuordnung gespeichert.', 'success');
    cmp.onMenu(MAPPINGS[1], { id: 'delete', label: '' });
    expect(cmp.confirm()).toBe(MAPPINGS[1]);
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
