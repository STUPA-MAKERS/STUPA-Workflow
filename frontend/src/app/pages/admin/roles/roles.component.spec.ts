import { of, throwError } from 'rxjs';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { loadErrorToast, retryLoadError, toastWith } from '../../../../testing/load-error';
import { ToastService, UnsavedChanges } from '@stupa-makers/ui-kit';
import type { Role, RoleTerms } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { AdminRolesComponent } from './roles.component';
import { toastMock } from '../../../../testing/toast';

const MANUAL: RoleTerms = { source: 'manual', holderLimit: null, termEndDay: null, termEndMonth: null };

const ROLES: Role[] = [
  { id: 'r-admin', key: 'admin', label: { de: 'administrator', en: 'administrator' }, permissions: ['org.admin.role.manage'] },
  { id: 'r-member', key: 'member', label: { de: 'mitglied', en: 'member' }, permissions: ['org.application.view'] },
  { id: 'r-ref', key: 'referent', label: { en: 'officer' }, permissions: [], terms: MANUAL },
];

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listRoles: jest.fn(() => of(ROLES.map((r) => ({ ...r, permissions: [...r.permissions] })))),
    listPermissions: jest.fn(() => of(['org.admin.role.manage', 'org.application.view', 'org.admin.flow.manage'])),
    saveRolePermissions: jest.fn((id: string, perms: string[]) => of({ ...ROLES[1], id, permissions: perms })),
    renameRole: jest.fn((id: string, label: Record<string, string>) => of({ ...ROLES[1], id, label })),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    createRole: jest.fn((body: any) => of({ id: 'r-new', key: body.key, label: body.label, permissions: [] })),
    deleteRole: jest.fn(() => of(void 0)),
    saveRoleTerms: jest.fn((id: string, terms: RoleTerms) => of({ ...ROLES[2], id, terms })),
    listRoleMemberships: jest.fn(() => of([])),
    ...over,
  };
}

function makeToast() {
  return toastMock();
}

async function setup(api = makeApi(), toast = makeToast()) {
  const view = await render(AdminRolesComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const inst = view.fixture.componentInstance as any;
  return { ...view, api, toast, inst };
}

describe('AdminRolesComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('lists roles with capitalized labels and loads the permission catalog', async () => {
    const { inst } = await setup();
    expect(screen.getAllByText('Administrator').length).toBeGreaterThan(0);
    expect(screen.getByText('admin · 3 / 3')).toBeInTheDocument();
    expect(inst.permissions()).toEqual(['org.admin.role.manage', 'org.application.view', 'org.admin.flow.manage']);
  });

  /** Without a de label the fallback is the key; the en label is not a fallback. */
  it('roleLabel falls back locale→de→key', async () => {
    const { inst } = await setup();
    expect(inst.roleLabel(ROLES[0])).toBe('administrator');
    expect(inst.roleLabel({ label: { de: 'x' }, key: 'k' })).toBe('x');
    expect(inst.roleLabel({ label: { en: 'y' }, key: 'k' })).toBe('k');
    expect(inst.roleLabel({ label: {}, key: 'k' })).toBe('k');
  });

  it('roleLabel uses en when locale en', async () => {
    localStorage.setItem('ap.locale', 'en');
    const { inst } = await setup();
    expect(inst.roleLabel(ROLES[2])).toBe('officer');
  });

  it('isLocked is true only for admin', async () => {
    const { inst } = await setup();
    expect(inst.isLocked({ key: 'admin' })).toBe(true);
    expect(inst.isLocked({ key: 'member' })).toBe(false);
  });

  /** The member row has no ⋮ menu; the admin row has only "Inhaber" (spec 003549). */
  it('marks admin and member as fixed, without a delete menu', async () => {
    const { inst } = await setup();
    expect(inst.isFixed({ key: 'admin' })).toBe(true);
    expect(inst.isFixed({ key: 'member' })).toBe(true);
    expect(inst.isFixed({ key: 'referent' })).toBe(false);
    expect(screen.getAllByText('fest')).toHaveLength(2);
    const menus = screen.getAllByRole('button', { name: /^Weitere Aktionen: / });
    expect(menus.map((b) => b.getAttribute('aria-label'))).toEqual([
      'Weitere Aktionen: Administrator',
      'Weitere Aktionen: Referent',
    ]);
    await userEvent.click(menus[0]);
    expect(await screen.findByRole('menuitem', { name: 'Inhaber' })).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'Rolle löschen' })).toBeNull();
    await userEvent.keyboard('{Escape}');
    await userEvent.click(menus[1]);
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Rolle löschen' }));
    expect(inst.confirmRole()).toEqual(ROLES[2]);
  });

  it('opens the dialog of the holders from the row menu (spec 003549)', async () => {
    const { inst } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Referent' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Inhaber' }));
    expect(inst.holdersOf()).toMatchObject({ id: 'r-ref' });
    expect(await screen.findByRole('dialog', { name: 'Inhaber: Referent' })).toBeInTheDocument();
    expect(inst.savedTerms(inst.holdersOf())).toEqual(MANUAL);
  });

  it('shows the source, the holder limit and the default end in the opened role and saves them (spec 003528)', async () => {
    const { inst, api, fixture } = await setup();
    inst.toggle('r-ref');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(screen.getByText('Herkunft')).toBeInTheDocument();
    const terms = { ...MANUAL, holderLimit: 3, termEndDay: 31 };
    inst.patchTerms(ROLES[2], terms);
    expect(inst.rolesDirty()).toBe(true);
    expect(inst.actions().find((a: { key: string }) => a.key === 'save').disabled).toBe(true);
    inst.saveRoles();
    expect(api.saveRoleTerms).not.toHaveBeenCalled();
    const whole = { ...terms, termEndMonth: 3 };
    inst.patchTerms(ROLES[2], whole);
    inst.saveRoles();
    expect(api.saveRoleTerms).toHaveBeenCalledWith('r-ref', whole);
    expect(api.saveRolePermissions).not.toHaveBeenCalled();
    expect(inst.rolesDirty()).toBe(false);
    expect(inst.savedTerms(ROLES[2])).toEqual(whole);
  });

  it('saves the rights, then the fields, then the name of the same role', async () => {
    const calls: string[] = [];
    const api = makeApi({
      saveRolePermissions: jest.fn((id: string, perms: string[]) => (calls.push('perms'), of({ ...ROLES[2], id, permissions: perms }))),
      saveRoleTerms: jest.fn((id: string, terms: RoleTerms) => (calls.push('terms'), of({ ...ROLES[2], id, terms }))),
      renameRole: jest.fn((id: string, label: Record<string, string>) => (calls.push('name'), of({ ...ROLES[2], id, label }))),
    });
    const { inst } = await setup(api);
    inst.togglePerm(inst.roleOf('r-ref'), 'org.application.view', true);
    inst.patchTerms(ROLES[2], { ...MANUAL, holderLimit: 1 });
    inst.patchName(ROLES[2], { de: 'Neu' });
    inst.saveRoles();
    expect(calls).toEqual(['perms', 'terms', 'name']);
  });

  it('names a refused change of the source', async () => {
    const err = { status: 409, error: { code: 'role_source_in_use' } };
    const { inst, toast } = await setup(makeApi({ saveRoleTerms: jest.fn(() => throwError(() => err)) }));
    inst.patchTerms(ROLES[2], { source: 'oidc', holderLimit: null, termEndDay: null, termEndMonth: null });
    inst.saveRoles();
    expect(toast.error).toHaveBeenCalledWith(
      'Die Herkunft lässt sich nicht ändern, solange die Rolle Inhaber oder eine Zuordnung hat.',
    );
    expect(inst.rolesDirty()).toBe(true);
  });

  it('breaks a permission key only after a dot or an underscore', async () => {
    const { inst } = await setup();
    expect(inst.permParts('org.application.edit_locked')).toEqual(['org.', 'application.', 'edit_', 'locked']);
  });

  it('opens and closes a row with its toggle', async () => {
    const { inst } = await setup();
    const toggle = screen.getByRole('button', { name: /^Referent/ });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(inst.isOpen(ROLES[2])).toBe(true);
    expect(screen.getByRole('textbox', { name: 'Bezeichnung (DE)' })).toBeInTheDocument();
    await userEvent.click(toggle);
    expect(inst.isOpen(ROLES[2])).toBe(false);
  });

  /** The role still holds a key that the server removed. It never shows and never counts. */
  it('shows the rights of the API catalogue in sections, and only those', async () => {
    const api = makeApi({
      listPermissions: jest.fn(() =>
        of(['org.application.view', 'org.finance.budget.view', 'team.meeting.view', 'org.admin.role.manage', 'org.audit.view', 'x.new']),
      ),
      listRoles: jest.fn(() =>
        of([{ id: 'r-ref', key: 'referent', label: { de: 'Referent' }, permissions: ['org.finance.budget.view', 'team.vote.cast'] }]),
      ),
    });
    const { fixture } = await setup(api);
    expect(screen.getByText('referent · 1 / 6')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /^Referent/ }));
    await fixture.whenStable();
    fixture.detectChanges();
    for (const name of ['Anträge', 'Budget', 'Sitzungen und Abstimmungen', 'Verwaltung', 'Sicherheit und Daten', 'Weitere']) {
      expect(screen.getByRole('group', { name })).toBeInTheDocument();
    }
    expect(within(screen.getByRole('group', { name: 'Weitere' })).getByRole('checkbox', { name: 'x.new' })).toBeInTheDocument();
    expect(screen.queryByText('team.vote.cast')).toBeNull();
    expect(screen.getByRole('checkbox', { name: 'Haushalt lesen' })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: 'Anträge lesen' })).not.toBeChecked();
  });

  /** F/administration/admin/003018: the name labels the box, the key describes it. */
  describe('permission names', () => {
    async function openReferent(locale: string) {
      localStorage.setItem('ap.locale', locale);
      const api = makeApi({ listPermissions: jest.fn(() => of(['org.finance.plan.manage', 'x.new'])) });
      const { fixture, inst } = await setup(api);
      await userEvent.click(screen.getByRole('button', { name: /^Referent|^Officer/ }));
      await fixture.whenStable();
      fixture.detectChanges();
      return inst;
    }

    it('labels a box with the name and describes it with the key', async () => {
      await openReferent('de');
      const box = screen.getByRole('checkbox', { name: 'Status des Haushaltsplans setzen' });
      expect(box).toHaveAccessibleDescription('org.finance.plan.manage');
    });

    it('uses the name of the UI language', async () => {
      const inst = await openReferent('en');
      expect(inst.permName('org.finance.plan.manage')).toBe('Set the budget plan status');
      expect(screen.getByRole('checkbox', { name: 'Set the budget plan status' })).toBeInTheDocument();
    });

    it('shows a key without a name as the label, without a key line', async () => {
      const inst = await openReferent('de');
      expect(inst.permName('x.new')).toBeNull();
      const box = screen.getByRole('checkbox', { name: 'x.new' });
      expect(box).not.toHaveAccessibleDescription();
    });
  });

  /** ngModel writes the value and the disabled state in a microtask. */
  it('shows the admin role with every right, read-only', async () => {
    const { fixture } = await setup();
    expect(screen.getAllByText(/ · 3 \/ 3$/).length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole('button', { name: /^Administrator/ }));
    await fixture.whenStable();
    fixture.detectChanges();
    const boxes = screen.getAllByRole('checkbox');
    expect(boxes.every((b) => (b as HTMLInputElement).checked && (b as HTMLInputElement).disabled)).toBe(true);
    expect(screen.getByText(/hat immer alle Rechte und ist hier nicht bearbeitbar/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('saves only keys of the catalogue', async () => {
    const { inst, api } = await setup();
    inst.togglePerm(ROLES[2], 'removed.key', true);
    inst.togglePerm(inst.roles().find((r: Role) => r.id === 'r-ref'), 'org.admin.flow.manage', true);
    inst.saveRoles();
    expect(api.saveRolePermissions).toHaveBeenCalledWith('r-ref', ['org.admin.flow.manage']);
  });

  it('opens the new role after the create, so its rights are next', async () => {
    const { inst } = await setup();
    inst.openAdd();
    inst.patchDraft('key', 'kultur');
    inst.createRole();
    expect(inst.expanded.has('r-new')).toBe(true);
  });

  /** A change of the key clears the answer of the server. */
  it('shows a 422 and a 409 of the create under the key field', async () => {
    const api = makeApi({ createRole: jest.fn(() => throwError(() => ({ status: 422 }))) });
    const { inst, toast } = await setup(api);
    inst.openAdd();
    inst.patchDraft('key', 'kultur');
    inst.createRole();
    expect(inst.keyError()).toContain('Der Schlüssel muss mit einem Kleinbuchstaben beginnen');
    expect(toast.error).not.toHaveBeenCalled();
    inst.patchDraft('key', 'kultur2');
    expect(inst.keyError()).toBe('');
    api.createRole.mockReturnValue(throwError(() => ({ status: 409 })));
    inst.createRole();
    expect(inst.keyError()).toBe('Diesen Schlüssel gibt es schon.');
    expect(inst.addOpen()).toBe(true);
  });

  it('creates a role from the dialog', async () => {
    const { api } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Rolle anlegen' }));
    await userEvent.type(screen.getByRole('textbox', { name: /Schlüssel/ }), 'kultur');
    await userEvent.click(screen.getByRole('button', { name: 'Anlegen' }));
    expect(api.createRole).toHaveBeenCalledWith({ key: 'kultur', label: {}, permissions: [] });
  });

  it('togglePerm adds and removes a permission on the local role', async () => {
    const { inst } = await setup();
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    let role = inst.roles().find((r: Role) => r.id === 'r-member');
    expect(role.permissions).toContain('org.admin.flow.manage');
    inst.togglePerm(role, 'org.application.view', false);
    role = inst.roles().find((r: Role) => r.id === 'r-member');
    expect(role.permissions).not.toContain('org.application.view');
    expect(role.permissions).toContain('org.admin.flow.manage');
  });

  it('"Speichern" replaces "Rolle anlegen" while a role has changes, and saves them', async () => {
    const { fixture, inst, api, toast } = await setup();
    expect(screen.getByRole('button', { name: 'Rolle anlegen' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    inst.togglePerm(inst.roles().find((r: Role) => r.id === 'r-member'), 'org.application.view', false);
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Rolle anlegen' })).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.saveRolePermissions).toHaveBeenCalledWith('r-member', ['org.admin.flow.manage']);
    expect(api.renameRole).not.toHaveBeenCalled();
    expect(toast.success).toHaveBeenCalledTimes(1);
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Rolle anlegen' })).toBeInTheDocument();
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000635) */
  it('"Verwerfen" sets the rights back and hides with "Speichern"', async () => {
    const { fixture, inst, api } = await setup();
    const before = inst.roles().find((r: Role) => r.id === 'r-member').permissions;
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    expect(inst.roles().find((r: Role) => r.id === 'r-member').permissions).toEqual(before);
    expect(api.saveRolePermissions).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Verwerfen' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Rolle anlegen' })).toBeInTheDocument();
  });

  it('a right switched on and off again is no change', async () => {
    const { inst } = await setup();
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    inst.togglePerm(inst.roles().find((r: Role) => r.id === 'r-member'), 'org.admin.flow.manage', false);
    expect(inst.rolesDirty()).toBe(false);
  });

  it('a failed save of the rights shows an error toast and keeps the change', async () => {
    const api = makeApi({ saveRolePermissions: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst, toast } = await setup(api);
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    inst.saveRoles();
    expect(toast.error).toHaveBeenCalled();
    expect(inst.rolesDirty()).toBe(true);
    expect(inst.savingRoles()).toBe(false);
  });

  it('nameDraft returns label-derived default then the patched draft', async () => {
    const { inst } = await setup();
    expect(inst.nameDraft(ROLES[1])).toEqual({ de: 'mitglied', en: 'member' });
    expect(inst.nameDraft(ROLES[2])).toEqual({ de: '', en: 'officer' });
    expect(inst.nameDraft({ id: 'r-x', key: 'x', label: {}, permissions: [] })).toEqual({ de: '', en: '' });
    inst.patchName(ROLES[1], { ...inst.nameDraft(ROLES[1]), de: 'Mitglied!' });
    expect(inst.nameDraft(ROLES[1])).toEqual({ de: 'Mitglied!', en: 'member' });
    inst.patchName(ROLES[1], { ...inst.nameDraft(ROLES[1]), en: 'Member!' });
    expect(inst.nameDraft(ROLES[1])).toEqual({ de: 'Mitglied!', en: 'Member!' });
  });

  it('saves a new name with "Speichern" and updates the role', async () => {
    const { inst, api, toast } = await setup();
    inst.patchName(ROLES[1], { ...inst.nameDraft(ROLES[1]), de: 'Mitglied' });
    inst.patchName(ROLES[1], { ...inst.nameDraft(ROLES[1]), en: 'Member' });
    expect(inst.rolesDirty()).toBe(true);
    inst.saveRoles();
    expect(api.renameRole).toHaveBeenCalledWith('r-member', { de: 'Mitglied', en: 'Member' });
    expect(api.saveRolePermissions).not.toHaveBeenCalled();
    expect(toast.success).toHaveBeenCalled();
    const updated = inst.roles().find((r: Role) => r.id === 'r-member');
    expect(updated.label).toEqual({ de: 'Mitglied', en: 'Member' });
    expect(inst.rolesDirty()).toBe(false);
  });

  it('saves the rights before the name of the same role', async () => {
    const { inst, api } = await setup();
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    inst.patchName(ROLES[1], { ...inst.nameDraft(ROLES[1]), de: 'Mitglied' });
    inst.saveRoles();
    expect(api.saveRolePermissions).toHaveBeenCalledWith('r-member', ['org.application.view', 'org.admin.flow.manage']);
    expect(api.renameRole).toHaveBeenCalledWith('r-member', { de: 'Mitglied', en: 'member' });
    expect(api.saveRolePermissions.mock.invocationCallOrder[0]).toBeLessThan(
      api.renameRole.mock.invocationCallOrder[0],
    );
  });

  it('a failed rename shows an error toast', async () => {
    const api = makeApi({ renameRole: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst, toast } = await setup(api);
    inst.patchName(ROLES[1], { ...inst.nameDraft(ROLES[1]), de: 'Neu' });
    inst.saveRoles();
    expect(toast.error).toHaveBeenCalled();
  });

  it('openAdd resets the draft and patchDraft mutates it', async () => {
    const { inst } = await setup();
    inst.openAdd();
    expect(inst.addOpen()).toBe(true);
    expect(inst.draft()).toEqual({ key: '', label: {} });
    inst.patchDraft('key', 'x');
    expect(inst.draft().key).toBe('x');
  });

  it('createRole is a no-op when the key is blank', async () => {
    const { inst, api } = await setup();
    inst.openAdd();
    inst.patchDraft('key', '   ');
    inst.createRole();
    expect(api.createRole).not.toHaveBeenCalled();
  });

  /** A blank key shows no error yet. */
  it('refuses a key that breaks the role-key pattern and shows why', async () => {
    const { inst, api } = await setup();
    inst.openAdd();
    expect(inst.keyValid()).toBe(false);
    expect(inst.keyError()).toBe('');
    for (const bad of ['Kasse', 'kasse-x', '1kasse', '_kasse', 'kas se']) {
      inst.patchDraft('key', bad);
      expect(inst.keyValid()).toBe(false);
      expect(inst.keyError()).not.toBe('');
      inst.createRole();
    }
    expect(api.createRole).not.toHaveBeenCalled();
    inst.patchDraft('key', ' kasse_2 ');
    expect(inst.keyValid()).toBe(true);
    expect(inst.keyError()).toBe('');
  });

  it('creates a role with only the labels that are non-empty', async () => {
    const { inst, api, toast } = await setup();
    inst.openAdd();
    inst.patchDraft('key', 'referent');
    inst.patchDraft('label', { de: 'Referent', en: ' ' });
    inst.createRole();
    expect(api.createRole).toHaveBeenCalledWith({ key: 'referent', label: { de: 'Referent' }, permissions: [] });
    expect(inst.roles().some((r: Role) => r.id === 'r-new')).toBe(true);
    expect(inst.addOpen()).toBe(false);
    expect(toast.success).toHaveBeenCalled();
  });

  it('createRole includes both labels when both set', async () => {
    const { inst, api } = await setup();
    inst.openAdd();
    inst.patchDraft('key', 'kasse');
    inst.patchDraft('label', { de: 'Kasse', en: 'Treasury', fr: '' });
    inst.createRole();
    expect(api.createRole).toHaveBeenCalledWith({
      key: 'kasse',
      label: { de: 'Kasse', en: 'Treasury' },
      permissions: [],
    });
  });

  it('createRole with no labels sends an empty label map', async () => {
    const { inst, api } = await setup();
    inst.openAdd();
    inst.patchDraft('key', 'bare');
    inst.createRole();
    expect(api.createRole).toHaveBeenCalledWith({ key: 'bare', label: {}, permissions: [] });
  });

  it('createRole error path shows an error toast and keeps dialog open', async () => {
    const api = makeApi({ createRole: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst, toast } = await setup(api);
    inst.openAdd();
    inst.patchDraft('key', 'x');
    inst.createRole();
    expect(toast.error).toHaveBeenCalled();
    expect(inst.addOpen()).toBe(true);
  });

  it('askDelete + confirmDelete removes the role; no-op without target', async () => {
    const { inst, api, toast } = await setup();
    inst.confirmDelete();
    expect(api.deleteRole).not.toHaveBeenCalled();

    inst.askDelete(ROLES[1]);
    expect(inst.confirmRole()).toEqual(ROLES[1]);
    inst.confirmDelete();
    expect(api.deleteRole).toHaveBeenCalledWith('r-member');
    expect(inst.roles().some((r: Role) => r.id === 'r-member')).toBe(false);
    expect(inst.confirmRole()).toBeNull();
    expect(toast.success).toHaveBeenCalled();
  });

  it('confirmDelete error path shows an error toast', async () => {
    const api = makeApi({ deleteRole: jest.fn(() => throwError(() => new Error('x'))) });
    const { inst, toast } = await setup(api);
    inst.askDelete(ROLES[1]);
    inst.confirmDelete();
    expect(toast.error).toHaveBeenCalled();
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000576) and (spec 003279): a failed read is a toast with a retry. */
  it('names a failed read in a toast with a retry', async () => {
    const api = makeApi();
    api.listRoles.mockReturnValueOnce(throwError(() => new Error('boom')));
    await setup(api);
    expect(loadErrorToast()).toBe('Rollen konnten nicht geladen werden.');
    retryLoadError();
    expect(api.listRoles).toHaveBeenCalledTimes(2);
  });

  it('shows the empty state without roles, and "Rolle anlegen" opens the dialog', async () => {
    const api = makeApi();
    api.listRoles.mockReturnValueOnce(of([]));
    const { inst } = await setup(api);
    expect(screen.getByText('Noch keine globalen Rollen.')).toBeInTheDocument();
    inst.onAction('add');
    expect(inst.addOpen()).toBe(true);
  });

  it('gives the records screen loading rows, and saves nothing without a change', async () => {
    const { inst, api } = await setup();
    inst.loading.set(true);
    expect(inst.rows()).toEqual({ state: 'loading' });
    inst.onAction('save');
    expect(api.saveRolePermissions).not.toHaveBeenCalled();
  });

  it('asks "Änderungen verwerfen?" while a role has changes (spec 003528)', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const inst = fixture.componentInstance as any;
    const unsaved = fixture.debugElement.injector.get(UnsavedChanges);
    expect(unsaved.dirty()).toBe(false);
    inst.togglePerm(ROLES[1], 'org.admin.flow.manage', true);
    fixture.detectChanges();
    expect(unsaved.dirty()).toBe(true);

    const stay = unsaved.confirmLeave();
    await Promise.resolve();
    expect(inst.leaveAnswer()).not.toBeNull();
    inst.answerLeave(false);
    expect(await stay).toBe(false);
    expect(inst.rolesDirty()).toBe(true);

    const leave = unsaved.confirmLeave();
    await Promise.resolve();
    inst.answerLeave(true);
    expect(await leave).toBe(true);
    expect(inst.rolesDirty()).toBe(false);
    fixture.detectChanges();
    expect(unsaved.dirty()).toBe(false);
    inst.answerLeave(true);
  });
});
