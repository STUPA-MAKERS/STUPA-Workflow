import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { type DelegationSubstitute, DelegationsApiService } from '@core/api/delegations.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { AdminPrincipal } from '../admin.models';
import { PageFrameService } from '../../../layout/page-frame.service';
import { SubstitutePoolComponent } from './substitute-pool.component';
import { optionLabels, pickOption } from '../../../../testing/select';
import { loadErrorToast, retryLoadError, toastWith } from '../../../../testing/load-error';

const ENTRIES: DelegationSubstitute[] = [
  {
    id: 's-1',
    teamId: 'g-1',
    memberId: null,
    memberName: null,
    substituteId: 'p-9',
    substituteName: 'Fabi Fachschaft',
  },
  {
    id: 's-2',
    teamId: 'g-1',
    memberId: 'p-2',
    memberName: 'Robin',
    substituteId: 'p-3',
    substituteName: 'Sam',
  },
  {
    id: 's-3',
    teamId: 'g-1',
    memberId: 'p-4',
    memberName: null,
    substituteId: 'p-5',
    substituteName: null,
  },
];
const PEOPLE: AdminPrincipal[] = [
  {
    id: 'p-7',
    sub: 'kc|kim',
    email: 'kim@x.de',
    displayName: 'Kim',
    assignments: [],
    oidcGroups: [],
  },
  { id: 'p-8', sub: 'kc|ki', email: null, displayName: '', assignments: [], oidcGroups: [] },
  {
    id: 'p-0',
    sub: 'kc|off',
    email: 'off@x.de',
    displayName: 'Off',
    active: false,
    assignments: [],
    oidcGroups: [],
  },
];

const clone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

function makeDelegations(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    substitutes: jest.fn(() => of(clone(ENTRIES))),
    ...over,
  };
}

/** A deactivated member represents nobody, so it is no choice. */
function makeAdmin(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    listTeamsOptions: jest.fn(() => of([{ id: 'g-1', name: 'Studierendenparlament' }])),
    listPrincipals: jest.fn(() => of(clone(PEOPLE))),
    listTeamRoles: jest.fn(() =>
      of([
        { id: 'r-member', teamId: 'g-1', key: 'member', name: {}, permissions: ['team.vote.cast'] },
        { id: 'r-sub', teamId: 'g-1', key: 'vertretung', name: {}, permissions: ['team.vote.substitute'] },
      ]),
    ),
    addMembership: jest.fn((roleId: string, principalId: string) =>
      of({ id: 's-new', roleId, principalId, represents: [] }),
    ),
    setRepresents: jest.fn((id: string, represents: string[]) => of({ id, represents })),
    removeMembership: jest.fn(() => of(void 0)),
    listTeamMemberships: jest.fn(() =>
      of([
        {
          id: 'm1',
          principalId: 'p-4',
          teamId: 'g-1',
          teamRoleId: 'r',
          displayName: 'Toni',
          email: null,
        },
        {
          id: 'm2',
          principalId: 'p-2',
          teamId: 'g-1',
          teamRoleId: 'r',
          displayName: null,
          email: 'robin@x.de',
        },
        {
          id: 'm3',
          principalId: 'p-2',
          teamId: 'g-1',
          teamRoleId: 'r2',
          displayName: null,
          email: 'robin@x.de',
        },
        {
          id: 'm4',
          principalId: 'p-6',
          teamId: 'g-1',
          teamRoleId: 'r',
          displayName: null,
          email: null,
        },
        {
          id: 'm5',
          principalId: 'p-9',
          teamId: 'g-1',
          teamRoleId: 'r',
          displayName: 'Ehemalig',
          email: null,
          active: false,
        },
      ]),
    ),
    ...over,
  };
}

/** NgModel writes its value after a microtask. */
async function setup(
  opts: {
    delegations?: ReturnType<typeof makeDelegations>;
    admin?: ReturnType<typeof makeAdmin>;
  } = {},
) {
  const delegations = opts.delegations ?? makeDelegations();
  const admin = opts.admin ?? makeAdmin();
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(SubstitutePoolComponent, {
    providers: [
      provideRouter([]),
      { provide: DelegationsApiService, useValue: delegations },
      { provide: AdminApiService, useValue: admin },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: {
            paramMap: convertToParamMap({ id: 'g-1' }),
            pathFromRoot: [
              { url: [] },
              { url: [{ path: 'admin' }] },
              { url: [{ path: 'teams' }, { path: 'g-1' }, { path: 'substitutes' }] },
            ],
          },
        },
      },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, delegations, admin, toast };
}

describe('SubstitutePoolComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * An entry for the whole Team reads "Für alle Mitglieder → substitute". There is one heading
   * only: no "Einzelne Einträge", and no column names over the rows. A missing name falls back to
   * the member list, then to a placeholder.
   */
  it('lists the entries as "member → substitute" under one heading', async () => {
    await setup();
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Stellvertretungen: Studierendenparlament',
    );
    const rows = within(screen.getByRole('list', { name: /^Stellvertretungen/ })).getAllByRole(
      'listitem',
    );
    expect(rows[0]).toHaveTextContent(/^Für alle Mitglieder\s*vertreten durch.*Fabi Fachschaft$/);
    expect(screen.getAllByRole('heading')).toHaveLength(1);
    expect(screen.queryByText('Einzelne Einträge')).toBeNull();
    expect(document.querySelector('.cap')).toBeNull();
    expect(rows[1]).toHaveTextContent('Robin');
    expect(rows[2]).toHaveTextContent('Toni');
    expect(rows[2]).toHaveTextContent('(ohne Namen)');
  });

  /** The pool is the memberships of the substitute role (spec 003524): a remove ends the membership. */
  it('removes an entry at once: the membership of the substitute role ends', async () => {
    const { admin, toast } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Sam' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Eintrag entfernen' }));
    expect(admin.removeMembership).toHaveBeenCalledWith('s-2');
    expect(admin.setRepresents).not.toHaveBeenCalled();
    expect(screen.queryByText('Sam')).toBeNull();
    expect(toast.success).toHaveBeenCalledWith('Eintrag entfernt.');
  });

  /** A membership that names two members has two rows with one id (spec 003563). */
  it('takes one member out of a membership that represents two, and keeps the membership', async () => {
    const two = [
      { ...ENTRIES[1], memberId: 'p-2', memberName: 'Robin' },
      { ...ENTRIES[1], memberId: 'p-4', memberName: 'Toni' },
    ];
    const { admin } = await setup({ delegations: makeDelegations({ substitutes: jest.fn(() => of(two)) }) });
    const rows = screen.getAllByRole('listitem');
    expect(rows).toHaveLength(2);
    await userEvent.click(within(rows[0]).getByRole('button', { name: 'Weitere Aktionen: Sam' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Eintrag entfernen' }));
    expect(admin.setRepresents).toHaveBeenCalledWith('s-2', ['p-4']);
    expect(admin.removeMembership).not.toHaveBeenCalled();
    expect(screen.getAllByRole('listitem')).toHaveLength(1);
    expect(screen.getByText('Toni')).toBeInTheDocument();
  });

  it('has no add action while the team has no role with team.vote.substitute', async () => {
    const admin = makeAdmin({ listTeamRoles: jest.fn(() => of([])) });
    await setup({ admin });
    expect(screen.queryByRole('button', { name: /Stellvertretung hinzufügen/ })).toBeNull();
  });

  it('has no add action when the roles of the team do not load or hold no permissions', async () => {
    await setup({ admin: makeAdmin({ listTeamRoles: jest.fn(() => throwError(() => ({ status: 500 }))) }) });
    expect(screen.queryByRole('button', { name: /Stellvertretung hinzufügen/ })).toBeNull();
  });

  it('has no add action for a role without a list of permissions', async () => {
    await setup({ admin: makeAdmin({ listTeamRoles: jest.fn(() => of([{ id: 'r-9', key: 'leer' }])) }) });
    expect(screen.queryByRole('button', { name: /Stellvertretung hinzufügen/ })).toBeNull();
  });

  it('keeps an entry when the remove fails', async () => {
    const admin = makeAdmin({
      removeMembership: jest.fn(() => throwError(() => ({ status: 403 }))),
    });
    const { toast } = await setup({ admin });
    await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen: Sam' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Eintrag entfernen' }));
    expect(screen.getByText('Sam')).toBeInTheDocument();
    expect(toast.error).toHaveBeenCalledWith('Aktion fehlgeschlagen.');
  });

  /**
   * An inactive person is no choice. A nameless account reads "Ohne Namen", never its sub, and
   * keeps the subject in the tooltip. The members are the choices of "Vertritt", one per person.
   */
  it('adds an entry for one member through the person search', async () => {
    const { delegations, admin, toast } = await setup();
    await userEvent.click(screen.getByRole('button', { name: /Stellvertretung hinzufügen/ }));
    const dialog = screen.getByRole('dialog', { name: 'Stellvertretung hinzufügen' });
    const add = within(dialog).getByText('Hinzufügen').closest('button')!;
    expect(add).toBeDisabled();
    await userEvent.type(within(dialog).getByRole('searchbox', { name: /Person suchen/ }), 'ki');
    await waitFor(() => expect(admin.listPrincipals).toHaveBeenCalledWith('ki'));
    expect(await within(dialog).findByRole('button', { name: /Kim/ })).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Ohne Namen' })).toBeInTheDocument();
    expect(within(dialog).queryByText('kc|ki')).toBeNull();
    expect(
      within(dialog).getByRole('button', { name: 'Ohne Namen' }).closest('app-list-item'),
    ).toHaveAttribute('title', 'kc|ki');
    expect(within(dialog).queryByRole('button', { name: /Off/ })).toBeNull();
    await userEvent.click(within(dialog).getByRole('button', { name: /Kim/ }));
    expect(within(dialog).getByRole('status')).toHaveTextContent('Gewählt: Kim');
    const select = within(dialog).getByRole('combobox', { name: 'Vertritt' });
    expect(await optionLabels(select)).toEqual([
      'Für alle Mitglieder',
      '(ohne Namen)',
      'robin@x.de',
      'Toni',
    ]);
    await pickOption(select, 'Toni');
    await userEvent.click(add);
    expect(admin.addMembership).toHaveBeenCalledWith('r-sub', 'p-7', expect.stringMatching(/^\d{4}-\d{2}-\d{2}$/));
    expect(admin.setRepresents).toHaveBeenCalledWith('s-new', ['p-4']);
    expect(delegations.substitutes).toHaveBeenCalledTimes(2);
    expect(toast.success).toHaveBeenCalledWith('Eintrag hinzugefügt.');
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('adds a member to the membership that a substitute already has, with no second membership', async () => {
    const { admin, fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.pick({ ...PEOPLE[0], id: 'p-3' });
    c.memberId.set('p-4');
    c.add();
    expect(admin.addMembership).not.toHaveBeenCalled();
    expect(admin.setRepresents).toHaveBeenCalledWith('s-2', ['p-2', 'p-4']);
    c.pick({ ...PEOPLE[0], id: 'p-3' });
    c.memberId.set('');
    c.add();
    expect(admin.setRepresents).toHaveBeenLastCalledWith('s-2', []);
  });

  it('makes a membership for each member and sets no list', async () => {
    const { admin, fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.pick(PEOPLE[0]);
    c.add();
    expect(admin.addMembership).toHaveBeenCalledTimes(1);
    expect(admin.setRepresents).not.toHaveBeenCalled();
  });

  it('names a row that the pool already has, with no request', async () => {
    const { admin, fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.pick({ ...PEOPLE[0], id: 'p-9' });
    c.memberId.set('p-4');
    c.add();
    expect(c.addError()).toBe('Dieser Eintrag existiert bereits.');
    expect(admin.addMembership).not.toHaveBeenCalled();
    expect(admin.setRepresents).not.toHaveBeenCalled();
  });

  it('names a duplicate, a self-substitution and another failure in the dialog', async () => {
    const admin = makeAdmin({
      addMembership: jest
        .fn()
        .mockReturnValueOnce(throwError(() => ({ status: 409 })))
        .mockReturnValueOnce(throwError(() => ({ status: 422 })))
        .mockReturnValueOnce(throwError(() => ({ status: 500 }))),
    });
    const { toast } = await setup({ admin });
    await userEvent.click(screen.getByRole('button', { name: /Stellvertretung hinzufügen/ }));
    const dialog = screen.getByRole('dialog');
    await userEvent.type(within(dialog).getByRole('searchbox', { name: /Person suchen/ }), 'kim');
    await userEvent.click(await within(dialog).findByRole('button', { name: /Kim/ }));
    const add = within(dialog).getByText('Hinzufügen').closest('button')!;
    await userEvent.click(add);
    expect(within(dialog).getByRole('alert')).toHaveTextContent(
      'Dieser Eintrag existiert bereits.',
    );
    await userEvent.click(add);
    expect(within(dialog).getByRole('alert')).toHaveTextContent(
      'Eine Person kann sich nicht selbst vertreten.',
    );
    await userEvent.click(add);
    expect(within(dialog).queryByRole('alert')).toBeNull();
    expect(toast.error).toHaveBeenCalledWith('Aktion fehlgeschlagen.');
  });

  /** The stream lives on after a failure. One character sends no request and says nothing yet. */
  it('says so when the search finds nobody and when it fails', async () => {
    const admin = makeAdmin({
      listPrincipals: jest
        .fn()
        .mockReturnValueOnce(of([]))
        .mockReturnValueOnce(throwError(() => ({ status: 500 })))
        .mockReturnValue(of(clone(PEOPLE))),
    });
    await setup({ admin });
    await userEvent.click(screen.getByRole('button', { name: /Stellvertretung hinzufügen/ }));
    const search = within(screen.getByRole('dialog')).getByRole('searchbox', {
      name: /Person suchen/,
    });
    await userEvent.type(search, 'zz');
    expect(await screen.findByText('Keine Person gefunden.')).toBeInTheDocument();
    await userEvent.type(search, 'z');
    await waitFor(() => expect(admin.listPrincipals).toHaveBeenCalledTimes(2));
    await userEvent.clear(search);
    expect(screen.queryByText('Keine Person gefunden.')).toBeNull();
    await userEvent.type(search, 'k');
    expect(admin.listPrincipals).toHaveBeenCalledTimes(2);
    expect(screen.queryByText('Keine Person gefunden.')).toBeNull();
    await userEvent.type(search, 'i');
    expect(await screen.findByRole('button', { name: /Kim/ })).toBeInTheDocument();
  });

  /** (spec 002690), (spec 002691): the search of Benutzer filters by member and substitute. */
  it('searches the entries by member and substitute', async () => {
    const { fixture } = await setup();
    const pill = screen.getByRole('searchbox', { name: 'Stellvertretungen durchsuchen' });
    await userEvent.type(pill, 'robin');
    fixture.detectChanges();
    expect(screen.getAllByRole('listitem')).toHaveLength(1);
    await userEvent.clear(pill);
    await userEvent.type(pill, 'alle fabi');
    fixture.detectChanges();
    expect(screen.getAllByRole('listitem')[0]).toHaveTextContent('Fabi Fachschaft');
    await userEvent.clear(pill);
    await userEvent.type(pill, 'nobody');
    fixture.detectChanges();
    expect(screen.getByText('Keine Treffer.')).toBeInTheDocument();
  });

  it('names a failed load and an empty pool', async () => {
    const substitutes = jest.fn(() => throwError(() => ({ status: 403 })));
    const { fixture } = await setup({ delegations: makeDelegations({ substitutes }) });
    expect(loadErrorToast()).toContain('Die Stellvertretungen konnten nicht geladen werden.');
    retryLoadError();
    fixture.detectChanges();
    expect(substitutes).toHaveBeenCalledTimes(2);
  });

  it('names a failed load and an empty pool (2)', async () => {
    await setup({
      delegations: makeDelegations({ substitutes: jest.fn(() => of([])) }),
      admin: makeAdmin({
        listTeamMemberships: jest.fn(() => throwError(() => ({ status: 403 }))),
      }),
    });
    expect(screen.getByText('Keine Stellvertretungen benannt.')).toBeInTheDocument();
  });

  it('names the team in the last crumb and clears it on leave', async () => {
    const { fixture } = await setup();
    const frame = fixture.debugElement.injector.get(PageFrameService);
    expect(frame.crumbLabel()).toEqual({
      url: '/admin/teams/g-1/substitutes',
      label: 'Studierendenparlament',
    });
    fixture.destroy();
    expect(frame.crumbLabel()).toBeNull();
  });

  it('shows an ellipsis for an unknown team', async () => {
    await setup({
      admin: makeAdmin({ listTeamsOptions: jest.fn(() => throwError(() => ({ status: 500 }))) }),
    });
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Stellvertretungen: …');
  });

  /** A nameless account reads "Ohne Namen", never its sub. */
  it('guards add and remove and drops a choice when the search text changes', async () => {
    const { fixture, admin } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.add();
    expect(admin.addMembership).not.toHaveBeenCalled();
    c.pick(PEOPLE[0]);
    expect(c.selected()).toEqual(PEOPLE[0]);
    c.onSearch('Kim');
    expect(c.selected()).toEqual(PEOPLE[0]);
    c.onSearch('Kimberly');
    expect(c.selected()).toBeNull();
    c.onSearch('  ');
    expect(c.search.pending()).toBe(false);
    c.adding.set(true);
    c.pick(PEOPLE[0]);
    c.add();
    expect(admin.addMembership).not.toHaveBeenCalled();
    c.removing.set(new Set(['s-1:']));
    c.remove(ENTRIES[0]);
    expect(admin.removeMembership).not.toHaveBeenCalled();
    expect(c.label({ ...PEOPLE[1], sub: 'kc|x' })).toBe('Ohne Namen');
    expect(c.label({ ...PEOPLE[1], email: 'e@x.de' })).toBe('e@x.de');
  });
});
