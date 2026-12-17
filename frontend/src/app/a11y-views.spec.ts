/**
 * a11y scan of the composite core views (WCAG 2.1 AA).
 *
 * This scan adds the composed views to the primitive scan in `shared/ui/a11y.spec.ts`.
 * It covers the shell landmarks for anonymous and authenticated users. It also covers
 * the 403 and 404 error pages, the multi-step apply wizard and the live regions of the
 * live-vote view.
 *
 * The shell tests keep the `region` rule active to check the landmark structure. A
 * component without its own `<main>` gets a `<main>` wrapper, so the content sits inside
 * a landmark.
 */
import { ChangeDetectionStrategy, Component } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, Subject } from 'rxjs';
import { TeamsApiService } from './core/api/teams.service';
import { MOCK_TEAM_LIST } from './core/api/mock-teams';
import { SwUpdate } from '@angular/service-worker';
import { render } from '@testing-library/angular';
import { runAxe } from '../testing/a11y';
import { ShellComponent } from './layout/shell.component';
import { ForbiddenComponent } from './pages/forbidden.component';
import { NotFoundComponent } from './pages/not-found.component';
import { ApplyWizardComponent } from './features/apply/apply-wizard.component';
import { VoteCastComponent } from './features/voting/vote-cast.component';
import { BeamerComponent } from './features/voting/beamer.component';
import { AdminHomeComponent } from './pages/admin/admin-home.component';
import { UsersComponent } from './pages/admin/users/users.component';
import { FlowEditorComponent } from './pages/admin/flow/flow-editor.component';
import { BrandingEditorComponent } from './pages/admin/branding/branding-editor.component';
import { AdminTeamsComponent } from './pages/admin/teams/teams.component';
import { TeamMembersComponent } from './pages/admin/teams/team-members.component';
import { DelegationsComponent } from './pages/admin/delegations/delegations.component';
import { MOCK_TEAM_STUPA_ID } from './pages/admin/admin.mock';
import { AdminApiService } from './pages/admin/admin-api.service';
import { BudgetTreeApi } from './pages/budget/budget-tree.api';
import { USE_MOCK_API } from '@core/api/api.config';
import { ApiClient } from '@core/api/api-client.service';
import { DelegationsApiService } from '@core/api/delegations.service';
import { AuthService } from '@core/auth/auth.service';
import { provideFormly } from '@shared/formly/formly.providers';
import { LIVE_VOTE_SOURCE, type LiveVoteSource } from '@core/ws/live-vote.source';
import type { MeetingChannel } from '@core/ws/ws.service';
import type { ClientMessage, ServerMessage } from '@core/ws/ws-messages';
import type { ApplicationType, EffectiveForm, Principal } from '@core/api/models';

const MEMBER: Principal = {
  sub: '1',
  display_name: 'Mia Member',
  email: 'mia@stupa',
  roles: ['member'],
  permissions: ['org.application.view', 'team.vote.cast'],
  groups: [],
};

describe('Kern-Views a11y (axe)', () => {
  /** The shell holds the update prompt, and the prompt needs SwUpdate. */
  describe('Shell (Landmarks)', () => {
    async function setupShell() {
      const view = await render(ShellComponent, {
        providers: [
          provideRouter([]),
          provideHttpClient(),
          provideHttpClientTesting(),
          { provide: USE_MOCK_API, useValue: false },
          { provide: SwUpdate, useValue: { isEnabled: false } },
        ],
      });
      const http = view.fixture.debugElement.injector.get(HttpTestingController);
      return { view, http };
    }

    it('anonymous shell (public frame) has valid landmarks and no violations', async () => {
      const { view, http } = await setupShell();
      http.expectOne('/api/auth/me').flush(null, { status: 401, statusText: 'Unauthorized' });
      view.fixture.detectChanges();
      expect(await runAxe(view.container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    /** The open account popover is checked too, because it holds a select and a switch. */
    it('authenticated shell (rail and account menu) has no violations', async () => {
      const { view, http } = await setupShell();
      http.expectOne('/api/auth/me').flush(MEMBER);
      view.fixture.detectChanges();
      expect(await runAxe(view.container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
      (view.container.querySelector('.am__trigger') as HTMLButtonElement).click();
      view.fixture.detectChanges();
      expect(view.container.querySelector('.am--popover')).not.toBeNull();
      expect(await runAxe(view.container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });
  });

  describe('Fehlerseiten', () => {
    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [ForbiddenComponent],
      template: `<main><app-forbidden /></main>`,
    })
    class ForbiddenHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [NotFoundComponent],
      template: `<main><app-not-found /></main>`,
    })
    class NotFoundHost {}

    it('403 /forbidden has no violations', async () => {
      const { container } = await render(ForbiddenHost, { providers: [provideRouter([])] });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    it('404 not-found has no violations', async () => {
      const { container } = await render(NotFoundHost, { providers: [provideRouter([])] });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });
  });

  /**
   * The wizard constructor calls AuthService.ensureLoaded(), so the fake returns an anonymous
   * session. The branding info below the type selection stays empty.
   */
  describe('Apply-Wizard', () => {
    const TYPES: ApplicationType[] = [
      {
        id: 't1',
        name: 'Finanzantrag',
        active: true,
        hasBudget: true,
        activeFormVersionId: 'v1',
        key: null,
        teamId: null,
      },
    ];
    const EFF: EffectiveForm = {
      applicationTypeId: 't1',
      formVersionId: 'v1',
      hasBudget: true,
      sections: [
        {
          key: 'main',
          label: { de: 'Antrag' },
          fields: [
            { key: 'title', type: 'text', label: { de: 'Titel' }, required: true },
            { key: 'amount', type: 'currency', label: { de: 'Betrag' }, required: true },
          ],
        },
      ],
    };
    const fakeApi: Partial<ApiClient> = {
      applicationTypes: () => of(TYPES),
      applicationTypeGroups: () => of([]),
      effectiveForm: () => of(EFF),
      me: (() => of(null)) as unknown as ApiClient['me'],
      publicSiteConfig: () => of({ version: 1, branding: null }),
    };

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [ApplyWizardComponent],
      template: `<main><app-apply-wizard /></main>`,
    })
    class WizardHost {}

    it('wizard has no violations', async () => {
      const { container } = await render(WizardHost, {
        providers: [provideRouter([]), provideFormly(), { provide: ApiClient, useValue: fakeApi }],
      });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });
  });

  describe('Live-Vote', () => {
    class FakeChannel implements MeetingChannel {
      readonly subject = new Subject<ServerMessage>();
      readonly messages$ = this.subject.asObservable();
      send(_msg: ClientMessage): void {}
      close(): void {
        this.subject.complete();
      }
    }
    class FakeSource implements LiveVoteSource {
      readonly channels: FakeChannel[] = [];
      connectMeeting(): MeetingChannel {
        const ch = new FakeChannel();
        this.channels.push(ch);
        return ch;
      }
    }
    const OPEN_VOTE: ServerMessage = {
      type: 'vote_opened',
      voteId: 'v1',
      applicationId: 'a1',
      options: ['yes', 'no', 'abstain'],
      closesAt: null,
    };

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [VoteCastComponent],
      template: `<main><app-vote-cast /></main>`,
    })
    class LiveVoteHost {}

    /** The open meeting vote follows its meeting over the live channel. */
    it('open meeting vote (ballot with a represented row) has no violations', async () => {
      const source = new FakeSource();
      const view = await render(LiveVoteHost, {
        providers: [
          provideRouter([]),
          provideHttpClient(),
          provideHttpClientTesting(),
          { provide: LIVE_VOTE_SOURCE, useValue: source },
          {
            provide: ApiClient,
            useValue: {
              getMeeting: () => of({ id: 'm1', title: 'Sitzung', canVote: true, votes: [] }),
              listAgenda: () => of([{ id: 'ag1', position: 0 }]),
              listAttendance: () => of([]),
              getVote: () =>
                of({
                  id: 'v1',
                  applicationId: 'a1',
                  meetingId: 'm1',
                  agendaItemId: 'ag1',
                  question: 'Beschlussfrage?',
                  eligibleGroup: 'g1',
                  config: { options: ['yes', 'no', 'abstain'], majorityRule: 'simple' },
                  status: 'open',
                  opensAt: null,
                  closesAt: null,
                  result: null,
                  secret: false,
                  tally: { counts: {}, eligible: 9, voted: 3, present: 9, revealed: false, quorumMet: false, leading: null },
                  canCast: true,
                  myBallot: { cast: false, choice: null },
                }),
            },
          },
          {
            provide: DelegationsApiService,
            useValue: {
              voteStatus: () =>
                of({ blocked: false, delegatedToName: null, exercising: true, delegatedByName: 'Jonas Weber' }),
            },
          },
          {
            provide: ActivatedRoute,
            useValue: {
              paramMap: of(convertToParamMap({ id: 'v1' })),
              snapshot: { paramMap: convertToParamMap({ id: 'v1' }) },
            },
          },
        ],
      });
      source.channels[0].subject.next(OPEN_VOTE);
      view.fixture.detectChanges();
      expect(await runAxe(view.container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [BeamerComponent],
      template: `<main><app-beamer /></main>`,
    })
    class BeamerHost {}

    /** The open meeting vote follows its meeting over the live channel. */
    it('beamer view (high-contrast/large, read-only) has no violations', async () => {
      const source = new FakeSource();
      const view = await render(BeamerHost, {
        providers: [
          provideRouter([]),
          { provide: LIVE_VOTE_SOURCE, useValue: source },
          {
            provide: ApiClient,
            useValue: {
              getMeeting: () => of({ id: 'm1', title: 'Sitzung', votes: [], currentAgendaItemId: 'ag1' }),
              listAgenda: () => of([{ id: 'ag1', title: 'Haushalt', position: 0 }]),
              listAttendance: () => of([]),
              getVote: () =>
                of({
                  id: 'v1',
                  applicationId: 'a1',
                  meetingId: 'm1',
                  agendaItemId: 'ag1',
                  question: 'Beschlussfrage?',
                  eligibleGroup: 'g1',
                  config: { options: ['yes', 'no', 'abstain'], majorityRule: 'simple' },
                  status: 'open',
                  opensAt: null,
                  closesAt: null,
                  result: null,
                  secret: false,
                  tally: { counts: {}, eligible: 9, voted: 3, present: 9, revealed: false, quorumMet: true, leading: null },
                }),
            },
          },
          {
            provide: ActivatedRoute,
            useValue: {
              paramMap: of(convertToParamMap({ id: 'v1' })),
              snapshot: {
                paramMap: convertToParamMap({ id: 'v1' }),
                queryParamMap: convertToParamMap({}),
              },
            },
          },
        ],
      });
      source.channels[0].subject.next(OPEN_VOTE);
      view.fixture.detectChanges();
      expect(await runAxe(view.container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });
  });

  /**
   * The reads come from admin.mock (USE_MOCK_API) or from a fake. The views must render their full
   * structure of headings, tables and forms.
   */
  describe('Admin-Views (Admin/Flow-Editor)', () => {
    const adminHttp = [provideHttpClient(), provideHttpClientTesting()];

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [AdminHomeComponent],
      template: `<main><app-admin-home /></main>`,
    })
    class AdminHomeHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [UsersComponent],
      template: `<main><app-admin-users /></main>`,
    })
    class UsersHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [FlowEditorComponent],
      template: `<main><app-flow-editor /></main>`,
    })
    class FlowEditorHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [BrandingEditorComponent],
      template: `<main><app-branding-editor /></main>`,
    })
    class BrandingHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [AdminTeamsComponent],
      template: `<main><app-admin-teams /></main>`,
    })
    class TeamsHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [TeamMembersComponent],
      template: `<main><app-team-members /></main>`,
    })
    class MembersHost {}

    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [DelegationsComponent],
      template: `<main><app-delegations /></main>`,
    })
    class DelegationsHost {}

    /** An admin: every page shows all its parts. */
    const adminAuth = { provide: AuthService, useValue: { can: () => true, canInTeam: () => true } };
    /** The delegations and the pool of the teams pages, without HTTP. */
    const fakeDelegations = {
      provide: DelegationsApiService,
      useValue: {
        list: () =>
          of([
            {
              id: 'd-1',
              meetingId: 'm-1',
              meetingTitle: '35. Sitzung',
              meetingDate: '2999-01-01',
              teamId: MOCK_TEAM_STUPA_ID,
              teamName: 'Studierendenparlament',
              delegatorId: 'p-1',
              delegatorName: 'Alex',
              delegateId: 'p-2',
              delegateName: 'Robin',
              delegateVoting: true,
              viaPool: true,
              createdAt: '2026-01-01T00:00:00Z',
              revocable: true,
              direction: null,
            },
          ]),
        substitutes: () =>
          of([
            {
              id: 's-1',
              teamId: MOCK_TEAM_STUPA_ID,
              memberId: null,
              memberName: null,
              substituteId: 'p-3',
              substituteName: 'Sam',
            },
          ]),
      },
    };

    function fakeAdminApi(): Partial<AdminApiService> {
      const role = {
        id: 'r-admin',
        key: 'admin',
        label: { de: 'administrator', en: 'administrator' },
        permissions: ['org.admin.role.manage'],
      };
      const principal = {
        id: 'p-1',
        sub: 'kc|alex',
        email: 'alex@x.de',
        displayName: 'Alex Admin',
        lastLogin: null,
        assignments: [],
        oidcGroups: ['stupa'],
      };
      return {
        listRoles: jest.fn(() => of([role])),
        listPermissions: jest.fn(() => of(['org.admin.role.manage', 'org.application.view'])),
        listPrincipals: jest.fn(() => of([principal])),
        listTeamsOptions: jest.fn(() => of([{ id: 'g-1', name: 'StuPa' }])),
        listGroupMappings: jest.fn(() => of([])),
        saveRolePermissions: jest.fn(() => of(role)),
        listApplicationTypes: jest.fn(() => of([{ id: 't1', name: 'Finanzantrag' }])),
        listTeamRoles: jest.fn(() => of([])),
        getGlobalFlow: jest.fn(() => of(null)),
        createGlobalFlowVersion: jest.fn(() => of({ id: 'gfv1' })),
        listWebhooks: jest.fn(() => of([])),
        listConfigRevisions: jest.fn(() => of([])),
      } as unknown as Partial<AdminApiService>;
    }

    it('/admin home has no violations', async () => {
      const { container } = await render(AdminHomeHost, {
        providers: [provideRouter([]), ...adminHttp, { provide: USE_MOCK_API, useValue: true }],
      });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    it('/admin/users has no violations', async () => {
      const { container } = await render(UsersHost, {
        providers: [provideRouter([]), ...adminHttp, { provide: AdminApiService, useValue: fakeAdminApi() }],
      });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    /** The guard labels need cost center names. An empty tree is enough. */
    it('flow-editor has no violations', async () => {
      const { container } = await render(FlowEditorHost, {
        providers: [
          provideRouter([]),
          { provide: AdminApiService, useValue: fakeAdminApi() },
          { provide: BudgetTreeApi, useValue: { tree: () => of([]) } },
        ],
      });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    it('/admin/teams (the list of the teams, each a link to its page) has no violations', async () => {
      const { container, fixture } = await render(TeamsHost, {
        providers: [
          provideRouter([]),
          ...adminHttp,
          { provide: USE_MOCK_API, useValue: true },
          adminAuth,
          { provide: TeamsApiService, useValue: { list: () => of(MOCK_TEAM_LIST) } },
        ],
      });
      await fixture.whenStable();
      fixture.detectChanges();
      expect(container.querySelector('a[href^="/admin/teams/"]')).not.toBeNull();
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    it('/admin/teams/:id/members (with the substitute pool) has no violations', async () => {
      const { container, fixture } = await render(MembersHost, {
        providers: [
          provideRouter([]),
          ...adminHttp,
          { provide: USE_MOCK_API, useValue: true },
          adminAuth,
          fakeDelegations,
          {
            provide: ActivatedRoute,
            useValue: {
              snapshot: {
                paramMap: convertToParamMap({ id: MOCK_TEAM_STUPA_ID }),
                pathFromRoot: [
                  { url: [] },
                  { url: [{ path: 'admin' }] },
                  { url: [{ path: 'teams' }, { path: MOCK_TEAM_STUPA_ID }, { path: 'members' }] },
                ],
              },
            },
          },
        ],
      });
      await fixture.whenStable();
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    it('/admin/delegations has no violations', async () => {
      const { container, fixture } = await render(DelegationsHost, {
        providers: [provideRouter([]), ...adminHttp, { provide: USE_MOCK_API, useValue: true }, adminAuth, fakeDelegations],
      });
      await fixture.whenStable();
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });

    it('branding-editor has no violations', async () => {
      const { container } = await render(BrandingHost, {
        providers: [provideRouter([]), ...adminHttp, { provide: USE_MOCK_API, useValue: true }],
      });
      expect(await runAxe(container, { rules: { region: { enabled: true } } })).toHaveNoViolations();
    });
  });
});
