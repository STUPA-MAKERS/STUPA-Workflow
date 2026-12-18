import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { type Team, type TeamMeetingSettings, TeamsApiService } from '@core/api/teams.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { of, throwError } from 'rxjs';
import { AdminApiService } from '../../admin-api.service';
import { TeamSettingsComponent } from './team-settings.component';

function team(id: string, name: string, more: Partial<Team> = {}): Team {
  return {
    id,
    name,
    parentId: 'root',
    parentName: null,
    boardId: null,
    memberCount: 0,
    isMember: false,
    roleKey: null,
    roleName: null,
    live: false,
    nextMeeting: null,
    logoUrl: null,
    features: [],
    isRoot: false,
    archived: false,
    defaultLang: 'de',
    cdVariantId: null,
    ...more,
  };
}

const TEAMS = [
  team('root', 'Studierendenschaft', { parentId: null, isRoot: true, features: ['info'] }),
  team('stupa', 'Studierendenparlament', { features: ['meetings', 'board'] }),
  team('hha', 'Haushaltsausschuss', { parentId: 'stupa', features: ['meetings'] }),
  team('kultur', 'Referat Kultur', { features: ['board', 'info'] }),
  team('wa', 'Wahlausschuss', { parentId: 'stupa', archived: true, features: ['meetings'] }),
];

const SETTINGS: TeamMeetingSettings = {
  chairRoleId: 'r-chair',
  termStartMonth: 10,
  protocolsPublic: false,
  guestsMayVote: false,
  allowVoteDelegation: true,
  delegationLeadMinutes: 60,
  delegationAllowExternal: false,
  delegationMaxPerDelegate: 2,
  delegationInElections: false,
  quorumPercent: 50,
  quorumMinPresent: null,
  repeatQuorumPercent: null,
};

const conflict = (code: string) => ({ status: 409, error: { code, detail: code } });

async function setup(id: string | null, over: Partial<Record<string, jest.Mock>> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const navigate = jest.spyOn(Router.prototype, 'navigate').mockResolvedValue(true);
  const api = {
    detail: jest.fn((tid: string) => {
      const t = TEAMS.find((x) => x.id === tid);
      return t ? of({ team: t, subTeams: [] }) : throwError(() => ({ status: 404 }));
    }),
    list: jest.fn(() => of(TEAMS.filter((t) => !t.archived))),
    meetingSettings: jest.fn(() => of(SETTINGS)),
    mailRecipients: jest.fn(() => of({ recipients: ['presse@example.org'] })),
    create: jest.fn((body: Partial<Team>) =>
      of({ team: team('new-id', body.name ?? '', body), subTeams: [] }),
    ),
    patch: jest.fn((tid: string) => of({ team: TEAMS.find((x) => x.id === tid), subTeams: [] })),
    patchMeetingSettings: jest.fn(() => of(SETTINGS)),
    saveMailRecipients: jest.fn((_id: string, body: object) => of(body)),
    publicPreview: jest.fn(() => of({ finalCount: 6, missingCount: 2 })),
    ...over,
  };
  const admin = {
    listCdVariantOptions: jest.fn(() => of([{ id: 'cd-1', key: 'stupa', name: 'StuPa' }])),
    getTeamDefaults: jest.fn(() =>
      of({
        quorumPercent: 40,
        repeatQuorumPercent: 25,
        guestsMayVote: false,
        allowVoteDelegation: false,
        delegationLeadMinutes: 120,
        delegationMaxPerDelegate: 3,
      }),
    ),
    listTeamRoles: jest.fn(() =>
      of([
        {
          id: 'r-chair',
          teamId: 'stupa',
          key: 'vorsitz',
          name: { de: 'Vorsitz' },
          forced: false,
          permissions: [],
        },
      ]),
    ),
  };
  const view = await render(TeamSettingsComponent, {
    providers: [
      provideRouter([]),
      { provide: TeamsApiService, useValue: api },
      { provide: AdminApiService, useValue: admin },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: convertToParamMap(id ? { id } : {}) } },
      },
    ],
  });
  const toast = jest.spyOn(view.fixture.debugElement.injector.get(ToastService), 'show');
  await view.fixture.whenStable();
  view.detectChanges();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  /** Set form values as the form would emit them, and show the result. */
  const type = async (values: Record<string, unknown>) => {
    cmp.change(values);
    view.detectChanges();
    await view.fixture.whenStable();
  };
  return { ...view, api, admin, cmp, navigate, toast, type };
}

/** The keys of the fields of each section of the form. */
function fields(cmp: { form: () => { sections: { key: string; fields: { key: string }[] }[] } }) {
  return Object.fromEntries(cmp.form().sections.map((s) => [s.key, s.fields.map((f) => f.key)]));
}

const EACH_TEAM = ['name', 'parentId', 'features', 'defaultLang', 'cdVariantId'];

describe('TeamSettingsComponent (spec 003598, 003599)', () => {
  afterEach(() => jest.restoreAllMocks());

  it('shows each setting of a team with meetings on', async () => {
    const { cmp, api } = await setup('stupa');
    expect(cmp.state()).toEqual({ state: 'ready' });
    expect(cmp.heading()).toBe('Studierendenparlament');
    expect(fields(cmp)).toEqual({
      team: EACH_TEAM,
      meetings: ['chairRoleId', 'termStartMonth', 'protocolsPublic', 'guestsMayVote'],
      delegation: [
        'allowVoteDelegation',
        'delegationLeadMinutes',
        'delegationMaxPerDelegate',
        'delegationAllowExternal',
        'delegationInElections',
      ],
      quorum: ['quorumPercent', 'quorumMinPresent', 'repeatQuorumPercent'],
      mail: ['mailRecipients'],
    });
    expect(cmp.value()['mailRecipients']).toBe('presse@example.org');
    expect(api.meetingSettings).toHaveBeenCalledWith('stupa');
    expect(screen.getByText('Beschlussfähigkeit')).toBeInTheDocument();
    expect(cmp.dirty()).toBe(false);
  });

  it('shows only the settings of each team for a team with meetings off', async () => {
    const { cmp, api } = await setup('kultur');
    expect(fields(cmp)).toEqual({ team: EACH_TEAM });
    expect(api.meetingSettings).not.toHaveBeenCalled();
    const parents = cmp
      .form()
      .sections[0].fields.find((f: { key: string }) => f.key === 'parentId').options;
    expect(parents.map((o: { value: string }) => o.value)).not.toContain('kultur');
  });

  it('has no parent for the root team', async () => {
    const { cmp } = await setup('root');
    expect(fields(cmp)['team']).not.toContain('parentId');
  });

  it('offers no team below a team as its parent', async () => {
    const { cmp } = await setup('stupa');
    const parents = cmp
      .form()
      .sections[0].fields.find((f: { key: string }) => f.key === 'parentId').options;
    expect(parents.map((o: { value: string }) => o.value)).toEqual(['root', 'kultur']);
  });

  it('sends only the changed parts to the routes of /api/teams', async () => {
    const { cmp, api, type, toast } = await setup('stupa');
    await type({
      name: 'StuPa',
      quorumPercent: 60,
      mailRecipients: 'a@example.org; b@example.org',
    });
    expect(cmp.dirty()).toBe(true);
    cmp.save();
    expect(api.patch).toHaveBeenCalledWith('stupa', { name: 'StuPa' });
    expect(api.patchMeetingSettings).toHaveBeenCalledWith('stupa', { quorumPercent: 60 });
    expect(api.saveMailRecipients).toHaveBeenCalledWith('stupa', {
      recipients: ['a@example.org', 'b@example.org'],
    });
    expect(toast).toHaveBeenCalledWith('Team gespeichert.', 'success');
    expect(api.detail).toHaveBeenCalledTimes(2);
  });

  it('shows the cause of a refused save and keeps the typed values', async () => {
    const { cmp, type, container, detectChanges } = await setup('stupa', {
      patch: jest.fn(() => throwError(() => conflict('team_cycle'))),
    });
    await type({ parentId: 'hha' });
    cmp.save();
    detectChanges();
    expect(cmp.notice()).toEqual({
      kind: 'error',
      text: 'Ein Team kann nicht unter sich selbst oder seinen Sub-Teams stehen.',
    });
    expect(container.textContent).toContain('Ein Team kann nicht unter sich selbst');
    expect(cmp.value()['parentId']).toBe('hha');
    expect(cmp.dirty()).toBe(true);
    cmp.discard();
    expect(cmp.notice()).toBeNull();
    expect(cmp.value()['parentId']).toBe('root');
  });

  it('puts the field errors of a 422 at their fields', async () => {
    const { cmp, type } = await setup('stupa', {
      patch: jest.fn(() =>
        throwError(() => ({
          status: 422,
          error: { errors: [{ field: 'body.name', msg: 'Zu lang' }] },
        })),
      ),
    });
    await type({ name: 'x'.repeat(10) });
    cmp.save();
    expect(cmp.errors()).toEqual({ name: 'Zu lang' });
  });

  it('shows "not found" for an unknown id', async () => {
    const { cmp, container } = await setup('nope');
    expect(cmp.state()).toMatchObject({ state: 'error', message: 'Team nicht gefunden' });
    expect(container.textContent).toContain('Team nicht gefunden');
  });

  it('shows a load error, and reads again', async () => {
    const list = jest
      .fn()
      .mockReturnValueOnce(throwError(() => ({ status: 500 })))
      .mockReturnValue(of(TEAMS));
    const { cmp } = await setup('stupa', { list });
    expect(cmp.state()).toMatchObject({
      state: 'error',
      message: 'Das Team konnte nicht geladen werden.',
    });
    cmp.state().retry();
    expect(cmp.state()).toEqual({ state: 'ready' });
  });

  it('shows the settings of an archived team but does not change them', async () => {
    const { cmp, api } = await setup('wa');
    expect(cmp.notice()).toEqual({
      kind: 'warn',
      text: 'Das Team ist archiviert. Seine Einstellungen lassen sich nicht ändern.',
    });
    expect(
      cmp
        .form()
        .sections.every((s: { fields: { disabled?: boolean }[] }) =>
          s.fields.every((f) => f.disabled),
        ),
    ).toBe(true);
    expect(cmp.dirty()).toBe(false);
    cmp.save();
    expect(api.patch).not.toHaveBeenCalled();
  });

  it('asks before the protocols go public, with the number of protocols', async () => {
    const { cmp, api, type, detectChanges } = await setup('stupa');
    await type({ protocolsPublic: true });
    cmp.save();
    detectChanges();
    expect(api.publicPreview).toHaveBeenCalledWith('stupa');
    expect(cmp.publicAsk()).toContain('6 finalisierte Protokolle');
    expect(cmp.publicAsk()).toContain('Für 2 davon');
    expect(api.patchMeetingSettings).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Veröffentlichen' }));
    expect(api.patchMeetingSettings).toHaveBeenCalledWith('stupa', { protocolsPublic: true });
  });

  it('turns meetings on for a team and sends its whole meeting settings', async () => {
    const { cmp, api, type } = await setup('kultur');
    await type({ features: ['meetings', 'board', 'info'] });
    expect(fields(cmp)['meetings']).toEqual([
      'chairRoleId',
      'termStartMonth',
      'protocolsPublic',
      'guestsMayVote',
    ]);
    expect(cmp.value()['quorumPercent']).toBe(40);
    await type({ guestsMayVote: true });
    cmp.save();
    expect(api.patch).toHaveBeenCalledWith('kultur', { features: ['meetings', 'board', 'info'] });
    expect(api.patchMeetingSettings).toHaveBeenCalledWith(
      'kultur',
      expect.objectContaining({
        quorumPercent: 40,
        guestsMayVote: false,
        delegationMaxPerDelegate: 3,
      }),
    );
    expect(api.saveMailRecipients).not.toHaveBeenCalled();
  });

  it('makes a new team on the first save and opens its page', async () => {
    const { cmp, api, type, navigate, toast } = await setup(null);
    expect(cmp.heading()).toBe('Neues Team');
    expect(cmp.value()['parentId']).toBe('root');
    expect(fields(cmp)['meetings']).toBeUndefined();
    expect(cmp.named()).toBe(false);
    cmp.save();
    expect(api.create).not.toHaveBeenCalled();
    await type({
      name: 'Finanzreferat',
      features: ['meetings'],
      mailRecipients: 'fin@example.org',
    });
    expect(fields(cmp)['meetings']).not.toContain('chairRoleId');
    cmp.save();
    expect(cmp.publicAsk()).toBeNull();
    expect(api.create).toHaveBeenCalledWith({
      name: 'Finanzreferat',
      parentId: 'root',
      features: ['meetings'],
      defaultLang: 'de',
      cdVariantId: null,
    });
    expect(api.patchMeetingSettings).toHaveBeenCalledWith(
      'new-id',
      expect.objectContaining({ quorumPercent: 40 }),
    );
    expect(api.saveMailRecipients).toHaveBeenCalledWith('new-id', {
      recipients: ['fin@example.org'],
    });
    expect(toast).toHaveBeenCalledWith('Team angelegt.', 'success');
    expect(navigate).toHaveBeenCalledWith(['/admin/teams', 'new-id'], { replaceUrl: true });
  });

  it('asks before a new team publishes its protocols, without a number', async () => {
    const { cmp, api, type } = await setup(null);
    await type({ name: 'Neu', features: ['meetings'], protocolsPublic: true });
    cmp.save();
    expect(api.publicPreview).not.toHaveBeenCalled();
    expect(cmp.publicAsk()).toContain('alle finalisierten Protokolle von Neu');
    cmp.publicAsk.set(null);
    expect(api.create).not.toHaveBeenCalled();
  });

  it('keeps a quorum and the guest ballot apart', async () => {
    const { cmp, type } = await setup('stupa');
    const guests = () =>
      cmp.form().sections[1].fields.find((f: { key: string }) => f.key === 'guestsMayVote');
    expect(guests().disabled).toBe(true);
    await type({ quorumPercent: null });
    expect(guests().disabled).toBe(false);
  });
  it('asks without the missing part when each protocol has its public file', async () => {
    const { cmp, type } = await setup('stupa', {
      publicPreview: jest.fn(() => of({ finalCount: 3, missingCount: 0 })),
    });
    await type({ protocolsPublic: true });
    cmp.save();
    expect(cmp.publicAsk()).toContain('3 finalisierte Protokolle');
    expect(cmp.publicAsk()).not.toContain('davon');
  });

  it('asks the generic question when the preview fails', async () => {
    const { cmp, type } = await setup('stupa', {
      publicPreview: jest.fn(() => throwError(() => ({ status: 500 }))),
    });
    await type({ protocolsPublic: true });
    cmp.save();
    expect(cmp.publicAsk()).toContain('alle finalisierten Protokolle von Studierendenparlament');
  });

  it('starts a team with the built-in values when the defaults fail to load', async () => {
    const { cmp, admin, fixture } = await setup(null);
    admin.getTeamDefaults.mockReturnValue(throwError(() => ({ status: 500 })));
    cmp.load();
    await fixture.whenStable();
    expect(cmp.state()).toEqual({ state: 'ready' });
    expect(cmp.heading()).toBe('Neues Team');
  });

  it('keeps the typed values when the create is refused', async () => {
    const { cmp, api, type, navigate } = await setup(null, {
      create: jest.fn(() => throwError(() => conflict('team_name_taken'))),
    });
    await type({ name: 'Doppelt' });
    cmp.save();
    expect(api.create).toHaveBeenCalled();
    expect(cmp.saving()).toBe(false);
    expect(cmp.cause()).toBeTruthy();
    expect(cmp.value()['name']).toBe('Doppelt');
    expect(navigate).not.toHaveBeenCalled();
  });

  /** The team is made once: its page opens with the typed values and the cause of the refused step. */
  it('opens the page of the made team when a later step of the first save is refused', async () => {
    const refused = {
      status: 422,
      error: { detail: 'Quorum zu hoch', errors: [{ field: 'body.quorumPercent', msg: 'Zu hoch' }] },
    };
    const { cmp, api, type, navigate } = await setup(null, {
      patchMeetingSettings: jest.fn(() => throwError(() => refused)),
    });
    await type({ name: 'Finanzreferat', features: ['meetings'], quorumPercent: 400 });
    cmp.save();
    expect(api.create).toHaveBeenCalledTimes(1);
    expect(cmp.saving()).toBe(false);
    expect(navigate).toHaveBeenCalledWith(['/admin/teams', 'new-id'], {
      replaceUrl: true,
      state: {
        teamCreateRest: {
          value: expect.objectContaining({ name: 'Finanzreferat', quorumPercent: 400 }),
          errors: { quorumPercent: 'Zu hoch' },
          cause: 'Quorum zu hoch',
        },
      },
    });
  });

  it('shows the rest of a first save on the page of the made team and saves it there', async () => {
    jest.spyOn(Router.prototype, 'getCurrentNavigation').mockReturnValue({
      extras: {
        state: {
          teamCreateRest: {
            value: { quorumPercent: 400 },
            errors: { quorumPercent: 'Zu hoch' },
            cause: 'Quorum zu hoch',
          },
        },
      },
    } as unknown as ReturnType<Router['getCurrentNavigation']>);
    const { cmp, api, type } = await setup('stupa');
    expect(cmp.notice()).toEqual({ kind: 'error', text: 'Quorum zu hoch' });
    expect(cmp.errors()).toEqual({ quorumPercent: 'Zu hoch' });
    expect(cmp.value()['quorumPercent']).toBe(400);
    expect(cmp.dirty()).toBe(true);
    await type({ quorumPercent: 60 });
    cmp.save();
    expect(api.create).not.toHaveBeenCalled();
    expect(api.patchMeetingSettings).toHaveBeenCalledWith('stupa', { quorumPercent: 60 });
    expect(cmp.notice()).toBeNull();
  });
});
