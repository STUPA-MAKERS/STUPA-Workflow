import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { firstValueFrom, NEVER, of, throwError } from 'rxjs';
import { ToastService } from '@stupa-makers/ui-kit';
import { AuthService } from '@core/auth/auth.service';
import { localToday } from '@shared/date-format';
import { toastWith } from '../../../../testing/load-error';
import { toastMock } from '../../../../testing/toast';
import { AdminApiService } from '../admin-api.service';
import type { RoleMembership, RoleTerms, TeamRoleOption } from '../admin.models';
import { RoleHoldersComponent } from './role-holders.component';

const MANUAL: RoleTerms = { source: 'manual', holderLimit: 2, termEndDay: null, termEndMonth: null };
const OIDC: RoleTerms = { source: 'oidc', holderLimit: null, termEndDay: null, termEndMonth: null };
const m = (id: string, name: string | null, validFrom: string, validUntil: string | null, source: RoleMembership['source'] = 'manual'): RoleMembership => ({
  id,
  roleId: 'r-1',
  principalId: `p-${id}`,
  displayName: name,
  validFrom,
  validUntil,
  source,
  represents: [],
});
const LIST = [
  m('a', 'Alex Admin', '2020-01-01', null),
  m('b', 'Kim Kasse', '2999-01-01', '2999-12-31'),
  m('c', null, '2019-01-01', '2019-12-31'),
  m('d', 'Robin Sync', '2020-01-01', null, 'oidc'),
];

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listRoleMemberships: jest.fn(() => of(LIST)),
    addMembership: jest.fn(() => of(LIST[0])),
    updateMembership: jest.fn(() => of(LIST[0])),
    removeMembership: jest.fn(() => of(void 0)),
    listPrincipals: jest.fn(() =>
      of([
        { id: 'p-9', sub: 's9', email: 'sam@example.org', displayName: 'Sam Neu' },
        { id: 'p-8', sub: 's8', email: 'mail@example.org', displayName: null },
        { id: 'p-7', sub: 's7', email: null, displayName: null },
        { id: 'p-6', sub: 's6', email: null, displayName: 'Off', active: false },
        { id: 'p-5', sub: 's5', email: null, displayName: 'Merged', mergedIntoId: 'p-9' },
      ]),
    ),
    ...over,
  };
}

const role = (more: Partial<TeamRoleOption> = {}): TeamRoleOption => ({
  id: 'r-1',
  teamId: 'root',
  teamName: 'Musterschaft',
  key: 'vorstand',
  name: { de: 'Vorstand' },
  source: 'manual',
  permissions: ['org.application.view'],
  terms: MANUAL,
  ...more,
});

async function setup(more: Partial<TeamRoleOption> = {}, api = makeApi(), can = true) {
  localStorage.setItem('ap.locale', 'de');
  const toast = toastMock();
  const full = { getRole: jest.fn(() => of(role(more))), ...api };
  const view = await render(RoleHoldersComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: full },
      { provide: AuthService, useValue: { can: () => can } },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap({ id: 'r-1' }) } } },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return { ...view, api: full, toast, inst: view.fixture.componentInstance as any };
}

const former = async () => {
  await userEvent.click(screen.getByRole('button', { name: /Zeitraum/ }));
  await userEvent.click(await screen.findByRole('option', { name: 'Früher' }));
};

describe('RoleHoldersComponent (spec 003549)', () => {
  it('lists the current memberships and, with the chip, the earlier ones with the person and the term', async () => {
    const { api } = await setup();
    expect(api.getRole).toHaveBeenCalledWith('r-1');
    expect(api.listRoleMemberships).toHaveBeenCalledWith('r-1');
    expect(screen.getByRole('heading', { name: 'Inhaber: Vorstand' })).toBeInTheDocument();
    expect(screen.getAllByText('seit 01.01.2020')).toHaveLength(2);
    expect(screen.getByText('01.01.2999 – 31.12.2999')).toBeInTheDocument();
    expect(screen.queryByText('01.01.2019 – 31.12.2019')).toBeNull();
    await former();
    expect(screen.getByText('Ohne Namen')).toBeInTheDocument();
    expect(screen.getByText('01.01.2019 – 31.12.2019')).toBeInTheDocument();
    expect(screen.queryByText('Alex Admin')).toBeNull();
    expect(screen.queryByRole('button', { name: /^Amtszeit ändern: / })).toBeNull();
  });

  it('lists no holders in a dialog', async () => {
    await setup();
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('offers the change and the remove only for a membership by hand', async () => {
    await setup();
    expect(screen.getAllByRole('button', { name: /^Amtszeit ändern: / })).toHaveLength(2);
    expect(screen.queryByRole('button', { name: 'Weitere Aktionen: Robin Sync' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Weitere Aktionen: Alex Admin' })).toBeInTheDocument();
  });

  it('is read-only for a role with the source oidc and says where the holders come from', async () => {
    await setup({ terms: OIDC });
    expect(screen.getByText('Die Inhaber dieser Rolle kommen aus den Zuordnungen der OIDC-Gruppen.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Inhaber hinzufügen/ })).toBeNull();
    expect(screen.queryByRole('button', { name: /^Amtszeit ändern: / })).toBeNull();
  });

  it.each([
    'org.admin.user.manage',
    'org.backup.manage',
    'org.privacy.erase',
    'org.audit.revert',
  ])('is read-only for a person who gives offices when the role has %s (spec 003547)', async (key) => {
    await setup({ permissions: [key] }, makeApi(), false);
    expect(screen.queryByRole('button', { name: /Inhaber hinzufügen/ })).toBeNull();
    expect(screen.queryByRole('button', { name: /^Weitere Aktionen: / })).toBeNull();
  });

  it('lets a person who gives offices assign a role without such a permission', async () => {
    await setup({}, makeApi(), false);
    expect(screen.getByRole('button', { name: /Inhaber hinzufügen/ })).toBeInTheDocument();
  });

  it('says that nobody holds or held the role', async () => {
    await setup({}, makeApi({ listRoleMemberships: jest.fn(() => of([])) }));
    expect(screen.getByText('Niemand hat diese Rolle.')).toBeInTheDocument();
    await former();
    expect(screen.getByText('Niemand hatte diese Rolle.')).toBeInTheDocument();
  });

  it('searches the holders by name', async () => {
    const { inst, fixture } = await setup();
    inst.search.set('kim');
    fixture.detectChanges();
    expect(screen.getByText('Kim Kasse')).toBeInTheDocument();
    expect(screen.queryByText('Alex Admin')).toBeNull();
    inst.setPeriod('x');
    expect(inst.period()).toBe('current');
  });

  it('shows the loading rows until the memberships are read', async () => {
    const { inst } = await setup({}, makeApi({ listRoleMemberships: jest.fn(() => NEVER) }));
    expect(inst.rows()).toEqual({ state: 'loading' });
  });

  it('names a role that cannot be read', async () => {
    const api = { ...makeApi(), getRole: jest.fn(() => throwError(() => ({ status: 404 }))) };
    await setup({}, api);
    expect(screen.getByText('Die Inhaber konnten nicht geladen werden.')).toBeInTheDocument();
  });

  it('names a failed read and reads again on the retry', async () => {
    const list = jest.fn().mockReturnValueOnce(throwError(() => ({ status: 500 }))).mockReturnValue(of(LIST));
    const { inst, fixture } = await setup({}, makeApi({ listRoleMemberships: list }));
    expect(inst.rows().state).toBe('error');
    inst.rows().retry();
    fixture.detectChanges();
    expect(inst.rows().state).toBe('ready');
    expect(list).toHaveBeenCalledTimes(2);
  });

  it('adds a membership with the person, the start and the default end of the role (spec 003512)', async () => {
    const terms = { ...MANUAL, termEndDay: 30, termEndMonth: 9 };
    const { api, inst, toast } = await setup({ terms });
    await userEvent.click(screen.getByRole('button', { name: /Inhaber hinzufügen/ }));
    expect(inst.form().from).toBe(localToday());
    expect(inst.form().until).toMatch(/-09-30$/);
    expect(inst.formValid()).toBe(false);
    inst.setFrom('2027-10-01');
    expect(inst.form().until).toBe('2028-09-30');
    inst.patch({ until: '2028-01-31' });
    inst.setFrom('2027-11-01');
    expect(inst.form().until).toBe('2028-01-31');
    inst.patch({ person: { value: 'p-9', label: 'Sam Neu' } });
    expect(inst.formValid()).toBe(true);
    inst.save();
    expect(api.addMembership).toHaveBeenCalledWith('r-1', 'p-9', '2027-11-01', '2028-01-31');
    expect(toast.success).toHaveBeenCalledWith('Gespeichert.');
    expect(inst.form()).toBeNull();
    expect(api.listRoleMemberships).toHaveBeenCalledTimes(2);
  });

  it('adds a membership without an end and refuses an end before the start', async () => {
    const { api, inst } = await setup();
    inst.openAdd();
    expect(inst.form().until).toBe('');
    inst.patch({ person: { value: 'p-9', label: 'Sam Neu' }, until: '2000-01-01' });
    expect(inst.formValid()).toBe(false);
    inst.save();
    expect(api.addMembership).not.toHaveBeenCalled();
    inst.patch({ until: '' });
    inst.setFrom(null);
    expect(inst.formValid()).toBe(false);
    inst.setFrom('2027-01-01');
    inst.save();
    expect(api.addMembership).toHaveBeenCalledWith('r-1', 'p-9', '2027-01-01', null);
  });

  it('changes the term of a membership', async () => {
    const { api, inst } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Amtszeit ändern: Alex Admin' }));
    expect(screen.getByRole('dialog', { name: 'Amtszeit ändern' })).toBeInTheDocument();
    expect(inst.form()).toMatchObject({ id: 'a', name: 'Alex Admin', from: '2020-01-01', until: '' });
    inst.patch({ until: '2027-03-31' });
    inst.save();
    expect(api.updateMembership).toHaveBeenCalledWith('a', { validFrom: '2020-01-01', validUntil: '2027-03-31' });
  });

  it.each([
    [{ status: 409, error: { code: 'holder_limit_exceeded' } }, 'Die Höchstzahl der Inhaber ist in dieser Zeit schon erreicht.'],
    [{ status: 403 }, 'Das darfst du nicht. Sich selbst gibt man keine Rolle.'],
  ])('names the refusal of a save and keeps the form (%j)', async (err, text) => {
    const { inst, toast } = await setup({}, makeApi({ updateMembership: jest.fn(() => throwError(() => err)) }));
    inst.openEdit(LIST[0]);
    inst.save();
    expect(toast.error).toHaveBeenCalledWith(text);
    expect(inst.form()).not.toBeNull();
    expect(inst.saving()).toBe(false);
  });

  it('removes a membership after the confirmation', async () => {
    const { api, toast, inst } = await setup();
    inst.remove();
    expect(api.removeMembership).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Alex Admin' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Entfernen' }));
    const confirm = await screen.findByRole('dialog', { name: 'Inhaber entfernen?' });
    await userEvent.click(within(confirm).getByRole('button', { name: 'Entfernen' }));
    expect(api.removeMembership).toHaveBeenCalledWith('a');
    expect(toast.success).toHaveBeenCalledWith('Inhaber entfernt.');
    await waitFor(() => expect(inst.removing()).toBeNull());
  });

  it('names a refused remove', async () => {
    const err = { status: 409, error: { code: 'membership_ended' } };
    const { inst, toast } = await setup({}, makeApi({ removeMembership: jest.fn(() => throwError(() => err)) }));
    inst.removing.set(LIST[0]);
    inst.remove();
    expect(toast.error).toHaveBeenCalledWith('Diese Amtszeit ist schon zu Ende.');
    expect(inst.removing()).toBeNull();
  });

  it('searches the active accounts by name or e-mail from two characters on', async () => {
    const { api, inst } = await setup();
    expect(await firstValueFrom(inst.persons('s'))).toEqual([]);
    expect(api.listPrincipals).not.toHaveBeenCalled();
    expect(await firstValueFrom(inst.persons('sa'))).toEqual([
      { value: 'p-9', label: 'Sam Neu', detail: 'sam@example.org' },
      { value: 'p-8', label: 'mail@example.org', detail: undefined },
      { value: 'p-7', label: 's7', detail: undefined },
    ]);
    api.listPrincipals.mockReturnValue(throwError(() => ({ status: 500 })));
    expect(await firstValueFrom(inst.persons('sam'))).toEqual([]);
  });

  it('ignores a save without a form', async () => {
    const { inst, api } = await setup();
    inst.save();
    inst.patch({ until: 'x' });
    inst.setFrom('2027-01-01');
    expect(inst.form()).toBeNull();
    expect(api.addMembership).not.toHaveBeenCalled();
  });
});
