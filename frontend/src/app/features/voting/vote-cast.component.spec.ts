import { signal } from '@angular/core';
import {
  ActivatedRoute,
  type ParamMap,
  Router,
  convertToParamMap,
  provideRouter,
} from '@angular/router';
import { BehaviorSubject, Subject, of, throwError } from 'rxjs';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import { ServerReachabilityService } from '@core/api/server-reachability.service';
import { DelegationsApiService, type VoteDelegationStatus } from '@core/api/delegations.service';
import { AuthService } from '@core/auth/auth.service';
import type { Vote } from '@core/api/models';
import { LiveVoteService, type ConnectionState } from '@core/ws/live-vote.service';
import type { VoteClosedMsg, VoteOpenedMsg, VoteTallyMsg } from '@core/ws/ws-messages';
import { TestBed } from '@angular/core/testing';
import { Announcer, MEDIA, ToastService } from '@stupa-makers/ui-kit';
import { matchMediaQueries } from '../../../testing/meeting-fixtures';
import { VoteCastComponent } from './vote-cast.component';
import { VotingPageService, type ShownVote, type VoteChange } from './voting-page/voting-page.service';
import { RailStatusService } from '../../layout/rail-status.service';
import { NO_LINKED_TODOS } from '../../../testing/todo-fixtures';
import { kindSpies } from '../../../testing/toast';

/** The notices among the toasts: the ones that stay. */
const notices = (toast: { show: jest.Mock }) =>
  toast.show.mock.calls.filter(([o]) => (o as { sticky?: boolean }).sticky);

/** A live-vote channel as signals, driven by the test. */
function fakeSession() {
  return {
    connection: signal<ConnectionState>('open'),
    openVote: signal<VoteOpenedMsg | null>(null),
    tally: signal<VoteTallyMsg | null>(null),
    result: signal<VoteClosedMsg | null>(null),
    close: jest.fn(),
  };
}
type FakeSession = ReturnType<typeof fakeSession>;

const opened = (voteId: string): VoteOpenedMsg => ({
  type: 'vote_opened',
  voteId,
  options: ['yes', 'no', 'abstain'],
  closesAt: null,
});

function vote(overrides: Partial<Vote> = {}): Vote {
  return {
    id: 'v1',
    applicationId: 'a1',
    meetingId: 'm1',
    agendaItemId: 'ag3',
    question: 'Soll der Antrag gefördert werden?',
    eligibleGroup: 'g1',
    config: { options: ['yes', 'no', 'abstain'], majorityRule: 'two_thirds' },
    status: 'open',
    opensAt: null,
    closesAt: null,
    result: null,
    secret: false,
    tally: {
      counts: {},
      eligible: 12,
      voted: 5,
      present: 12,
      revealed: false,
      quorumMet: true,
      leading: null,
    },
    ...overrides,
  };
}

/** A draft standalone vote: the only shape the delete route accepts. */
function draftVote(overrides: Partial<Vote> = {}): Vote {
  return vote({ status: 'draft', meetingId: null, ...overrides });
}

const NO_DELEGATION: VoteDelegationStatus = {
  blocked: false,
  delegatedToName: null,
  exercising: false,
  delegatedByName: null,
};

/**
 * The server sets the capability flags of the caller on GET /votes/{id}. The delete navigates away,
 * so both target routes must resolve.
 */
async function setup(
  opts: {
    vote?: Vote;
    getError?: unknown;
    castError?: unknown;
    /** The server flag `canCast` of the loaded vote (default true). */
    canCast?: boolean;
    /** The server flag `canManage` of the loaded vote (default false). */
    canManage?: boolean;
    delegation?: VoteDelegationStatus;
    delegationError?: boolean;
    routeId?: string | null;
    deleteError?: unknown;
    /** Gremium rights of the caller (`session.manage` gives the beamer). */
    sessionManage?: boolean;
    meetingError?: boolean;
    serverAway?: boolean;
    /** The list page around the pane: `split` side by side. */
    page?: { split: boolean };
    /** The read answers twice, as a vote read ahead does: the kept vote, then this one. */
    newer?: Partial<Vote>;
    /** The reader may read the Haushaltsplan of the vote. */
    planReadable?: boolean;
  } = {},
) {
  const served: Vote = {
    canCast: opts.canCast ?? true,
    canManage: opts.canManage ?? false,
    ...(opts.vote ?? vote()),
  };
  const getVote = opts.getError
    ? jest.fn(() => throwError(() => opts.getError))
    : jest.fn(() => (opts.newer ? of(served, { ...served, ...opts.newer }) : of(served)));
  const castBallot = opts.castError
    ? jest.fn(() => throwError(() => opts.castError))
    : jest.fn(() => of({ status: 'cast' as const }));
  const deleteVote = opts.deleteError
    ? jest.fn(() => throwError(() => opts.deleteError))
    : jest.fn(() => of(void 0));
  const getMeeting = jest.fn(() =>
    opts.meetingError
      ? throwError(() => ({ status: 403 }))
      : of({ id: 'm1', title: '34. Sitzung', gremiumId: 'g1', gremiumName: 'StuPa' }),
  );
  const listAgenda = jest.fn(() =>
    of([
      { id: 'ag1', position: 0 },
      { id: 'ag2', position: 1 },
      { id: 'ag3', position: 2 },
    ]),
  );
  const planOfVersionReadable = jest.fn((_id: string) => of(opts.planReadable ?? false));
  const api = { getVote, castBallot, deleteVote, getMeeting, listAgenda, planOfVersionReadable };
  const voteStatus = opts.delegationError
    ? jest.fn(() => throwError(() => new Error('boom')))
    : jest.fn(() => of(opts.delegation ?? NO_DELEGATION));
  const auth = {
    can: () => false,
    canInGremium: jest.fn(() => opts.sessionManage ?? false),
    canInAnyGremium: jest.fn(() => opts.sessionManage ?? false),
  };
  const toast = kindSpies({ show: jest.fn(() => 7), dismiss: jest.fn() });
  const waiting = signal(opts.serverAway ?? false);
  const railStatus = { refresh: jest.fn() };

  const id = opts.routeId === undefined ? 'v1' : opts.routeId;
  const params = new BehaviorSubject<ParamMap>(convertToParamMap(id === null ? {} : { id }));
  const sessions: FakeSession[] = [];
  const live = {
    open: jest.fn(() => {
      const session = fakeSession();
      sessions.push(session);
      return session;
    }),
  };
  const page = opts.page
    ? {
        split: signal(opts.page.split),
        shown: signal<ShownVote | null>(null),
        notify: jest.fn(),
        changes: new Subject<VoteChange>(),
        get changes$() {
          return this.changes.asObservable();
        },
        follow: jest.fn(() => {
          const session = fakeSession();
          sessions.push(session);
          return session;
        }),
      }
    : null;
  const r = await render(VoteCastComponent, {
    providers: [
      provideRouter([
        { path: 'voting', children: [] },
        { path: 'voting/projector/:id', children: [] },
        { path: 'applications/:id', children: [] },
        { path: 'meetings/:id', children: [] },
      ]),
      { provide: ApiClient, useValue: api },
      { provide: AuthService, useValue: auth },
      { provide: DelegationsApiService, useValue: { voteStatus } },
      { provide: ToastService, useValue: toast },
      { provide: ServerReachabilityService, useValue: { waiting } },
      { provide: RailStatusService, useValue: railStatus },
      { provide: LiveVoteService, useValue: live },
      ...(page ? [{ provide: VotingPageService, useValue: page }] : []),
      { provide: ActivatedRoute, useValue: { paramMap: params } },
      NO_LINKED_TODOS,
    ],
  });
  return {
    ...r,
    getVote,
    castBallot,
    deleteVote,
    getMeeting,
    planOfVersionReadable,
    voteStatus,
    toast,
    waiting,
    railStatus,
    auth,
    params,
    sessions,
    live,
    page,
  };
}

/** Conflict answer with its machine code. */
function conflict(code: string) {
  return {
    status: 409,
    error: { type: `app://error/${code}`, title: 'Conflict', status: 409, code },
  };
}

const own = () => within(screen.getByRole('group', { name: 'Deine Stimme' }));
const confirmButton = () => screen.getByRole('button', { name: /abgeben/ });

async function castOwn(choice = 'Ja'): Promise<void> {
  await userEvent.click(own().getByRole('button', { name: choice }));
  await userEvent.click(confirmButton());
}

describe('VoteCastComponent', () => {
  /** The meeting line links to the meeting, as the header line of a phone does. */
  it('shows the vote as a card with meeting, item and rule (board Arbeit-Abstimmungen)', async () => {
    const { getMeeting } = await setup();
    expect(screen.getByRole('article', { name: 'Abstimmung' })).toBeInTheDocument();
    expect(screen.getByText('Offen')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '34. Sitzung · TOP 3' })).toHaveAttribute(
      'href',
      '/meetings/m1',
    );
    expect(screen.getByText('Zweidrittelmehrheit')).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { level: 2, name: 'Soll der Antrag gefördert werden?' }),
    ).toBeInTheDocument();
    expect(screen.getByText('5 von 12 Anwesenden haben abgestimmt')).toBeInTheDocument();
    expect(getMeeting).toHaveBeenCalledWith('m1', { quiet: true, detail: true });
  });

  it('takes a newer answer behind a vote read ahead: the voting right, one context read', async () => {
    const { getMeeting } = await setup({ canCast: false, newer: { canCast: true } });
    expect(screen.queryByText(/nicht stimmberechtigt/i)).toBeNull();
    expect(getMeeting).toHaveBeenCalledTimes(1);
  });

  it('lists the to-dos that link the vote under it', async () => {
    const { fixture } = await setup();
    const list = fixture.nativeElement.querySelector('.vc__body app-todo-linked-list');
    expect(list).not.toBeNull();
  });

  /** The ballot says thanks itself, so no toast repeats it. */
  it('casts in two steps over REST and reloads the vote', async () => {
    const { castBallot, getVote, railStatus, toast } = await setup();
    await userEvent.click(own().getByRole('button', { name: 'Ja' }));
    expect(castBallot).not.toHaveBeenCalled();
    await userEvent.click(confirmButton());
    expect(castBallot).toHaveBeenCalledWith('v1', 'yes', false);
    expect(screen.getByText('Danke! Deine Stimme: Ja')).toBeInTheDocument();
    expect(railStatus.refresh).toHaveBeenCalled();
    expect(getVote).toHaveBeenLastCalledWith('v1', { quiet: true });
    expect(toast.success).not.toHaveBeenCalled();
  });

  it('restores the lock from the server ballot', async () => {
    await setup({ vote: vote({ myBallot: { cast: true, choice: 'no' } }) });
    expect(screen.getByText('Danke! Deine Stimme: Nein')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /abgeben/ })).not.toBeInTheDocument();
  });

  it('shows a cast secret ballot without its choice', async () => {
    await setup({ vote: vote({ secret: true, myBallot: { cast: true, choice: null } }) });
    expect(screen.getByText('Danke! Deine Stimme ist abgegeben.')).toBeInTheDocument();
  });

  it('gates the own ballot on canCast', async () => {
    await setup({ canCast: false });
    expect(
      screen.getByText('Du bist für diese Abstimmung nicht stimmberechtigt.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Deine Stimme' })).not.toBeInTheDocument();
  });

  it('treats a 403 on load as not eligible', async () => {
    await setup({ getError: { status: 403 } });
    expect(
      screen.getByRole('heading', { name: 'Du bist für diese Abstimmung nicht stimmberechtigt.' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Zu den Abstimmungen' })).toHaveAttribute(
      'href',
      '/voting',
    );
  });

  it('shows an error box when the vote cannot be loaded', async () => {
    await setup({ getError: { status: 500 } });
    expect(screen.getByText('Abstimmung nicht verfügbar')).toBeInTheDocument();
  });

  it('goes straight to the error box without a vote id', async () => {
    const { getVote } = await setup({ routeId: null });
    expect(getVote).not.toHaveBeenCalled();
    expect(screen.getByText('Abstimmung nicht verfügbar')).toBeInTheDocument();
  });

  it('locks the ballot on a 409 already_voted and reloads', async () => {
    const { toast, getVote } = await setup({ castError: conflict('already_voted') });
    getVote.mockClear();
    await castOwn();
    expect(toast.error).toHaveBeenCalledWith('Deine Stimme ist bereits abgegeben.');
    expect(screen.getByText('Danke! Deine Stimme ist abgegeben.')).toBeInTheDocument();
    expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
  });

  it('reports another 409 as a vote that is no longer open', async () => {
    const { toast } = await setup({ castError: conflict('vote_not_open') });
    await castOwn();
    expect(toast.error).toHaveBeenCalledWith('Die Abstimmung ist nicht mehr offen.');
  });

  it('marks not eligible on a 403 from an own cast', async () => {
    const { toast } = await setup({ castError: { status: 403 } });
    await castOwn();
    expect(toast.error).toHaveBeenCalledWith('Du bist für diese Abstimmung nicht stimmberechtigt.');
    expect(screen.queryByRole('group', { name: 'Deine Stimme' })).not.toBeInTheDocument();
  });

  it('hides only the represented row on a 403 from a represented cast and reads the state again', async () => {
    const { getVote, voteStatus, toast } = await setup({
      castError: { status: 403 },
      vote: vote({ myBallot: { cast: true, choice: 'yes' } }),
      delegation: { ...NO_DELEGATION, exercising: true, delegatedByName: 'Jonas Weber' },
    });
    getVote.mockClear();
    voteStatus.mockClear();
    const proxy = within(screen.getByRole('group', { name: 'Als Vertretung für Jonas Weber' }));
    await userEvent.click(proxy.getByRole('button', { name: 'Nein' }));
    await userEvent.click(confirmButton());
    expect(toast.error).toHaveBeenCalledWith('Du bist für diese Abstimmung nicht stimmberechtigt.');
    expect(screen.getByRole('group', { name: 'Deine Stimme' })).toBeInTheDocument();
    expect(
      screen.queryByRole('group', { name: 'Als Vertretung für Jonas Weber' }),
    ).not.toBeInTheDocument();
    expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
    expect(voteStatus).toHaveBeenCalledWith('v1', { detail: false });
  });

  it('explains a voting right handed over after the load, on a 403 from an own cast', async () => {
    const { voteStatus } = await setup({ castError: { status: 403 } });
    voteStatus.mockReturnValue(
      of({ ...NO_DELEGATION, blocked: true, delegatedToName: 'Mara Keller' }),
    );
    await castOwn();
    expect(screen.getByText(/Mara Keller/)).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Deine Stimme' })).not.toBeInTheDocument();
  });

  it('shows the problem detail of another failure, or a generic text', async () => {
    const { toast } = await setup({ castError: { status: 500, error: { detail: 'Kaputt' } } });
    await castOwn();
    expect(toast.error).toHaveBeenCalledWith('Kaputt');
  });

  it('falls back to the generic failure text', async () => {
    const { toast } = await setup({ castError: { status: 500 } });
    await castOwn();
    expect(toast.error).toHaveBeenCalledWith('Stimme konnte nicht gezählt werden.');
  });

  it('explains a handed-over voting right instead of a bare hint', async () => {
    await setup({
      delegation: { ...NO_DELEGATION, blocked: true, delegatedToName: 'Mara Keller' },
    });
    expect(screen.getByText(/Mara Keller/)).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Deine Stimme' })).not.toBeInTheDocument();
  });

  it('names an unknown delegate with a placeholder', async () => {
    await setup({ delegation: { ...NO_DELEGATION, blocked: true } });
    expect(screen.getByText(/an \? übertragen/)).toBeInTheDocument();
  });

  /** (spec 000932) */
  it('casts once for the own ballot and the represented members', async () => {
    const { castBallot } = await setup({
      delegation: {
        ...NO_DELEGATION,
        exercising: true,
        delegatedByName: 'Anna Beispiel, Jonas Weber',
        delegatedByNames: ['Anna Beispiel', 'Jonas Weber'],
      },
    });
    const unit = within(
      screen.getByRole('group', {
        name: 'Deine Stimme, 3 Stimmrechte, auch für Anna Beispiel, Jonas Weber',
      }),
    );
    expect(screen.queryByRole('group', { name: /Als Vertretung/ })).not.toBeInTheDocument();
    await userEvent.click(unit.getByRole('button', { name: 'Nein' }));
    await userEvent.click(confirmButton());
    expect(castBallot).toHaveBeenCalledTimes(1);
    expect(castBallot).toHaveBeenCalledWith('v1', 'no', false);
  });

  it('casts the represented ballot with asDelegation when the own ballot is in', async () => {
    const { castBallot } = await setup({
      vote: vote({ myBallot: { cast: true, choice: 'yes' } }),
      delegation: { ...NO_DELEGATION, exercising: true, delegatedByName: 'Jonas Weber' },
    });
    const proxy = within(screen.getByRole('group', { name: 'Als Vertretung für Jonas Weber' }));
    await userEvent.click(proxy.getByRole('button', { name: 'Enthaltung' }));
    await userEvent.click(confirmButton());
    expect(castBallot).toHaveBeenCalledWith('v1', 'abstain', true);
  });

  it('names an unknown represented member with a placeholder', async () => {
    await setup({ delegation: { ...NO_DELEGATION, exercising: true } });
    expect(screen.getByRole('group', { name: 'Deine Stimme, auch für ?' })).toBeInTheDocument();
  });

  it('restores the represented lock from representedCast', async () => {
    await setup({
      vote: vote({ representedCast: true }),
      delegation: { ...NO_DELEGATION, exercising: true, delegatedByName: 'Jonas Weber' },
    });
    expect(screen.getByText('Für Jonas Weber abgegeben.')).toBeInTheDocument();
  });

  it('keeps the page when the delegation lookup fails', async () => {
    await setup({ delegationError: true });
    expect(screen.getByRole('group', { name: 'Deine Stimme' })).toBeInTheDocument();
  });

  it('shows the result of a closed vote without a ballot; a tie is Abgelehnt', async () => {
    await setup({
      vote: vote({
        status: 'closed',
        result: 'tie',
        tally: {
          counts: { yes: 3, no: 3, abstain: 1 },
          eligible: 12,
          voted: 7,
          present: 0,
          revealed: true,
          quorumMet: true,
          leading: null,
        },
      }),
    });
    expect(screen.getByText('Abgelehnt')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /abgeben/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/stimmberechtigt/)).not.toBeInTheDocument();
  });

  it('has no meeting link on a desktop when the meeting cannot be read', async () => {
    await setup({ meetingError: true });
    expect(
      screen.getByRole('heading', { level: 2, name: 'Soll der Antrag gefördert werden?' }),
    ).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /34\. Sitzung/ })).not.toBeInTheDocument();
    expect(document.querySelector('a[href^="/meetings/"]')).toBeNull();
  });

  describe('standalone vote without a meeting', () => {
    it('links its application and counts the eligible voters', async () => {
      const { getMeeting } = await setup({
        vote: vote({
          meetingId: null,
          agendaItemId: null,
          tally: {
            counts: { yes: 1 },
            eligible: 9,
            voted: 1,
            present: 0,
            revealed: true,
            quorumMet: false,
            leading: 'yes',
          },
        }),
      });
      expect(getMeeting).not.toHaveBeenCalled();
      expect(screen.getByRole('link', { name: 'Antrag öffnen' })).toHaveAttribute(
        'href',
        '/applications/a1',
      );
      expect(screen.getByText('1 von 9 Stimmberechtigten haben abgestimmt')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Beamer-Ansicht' })).not.toBeInTheDocument();
    });
  });

  describe('beamer', () => {
    it('links the beamer of the meeting for a person who runs it', async () => {
      const { auth, fixture } = await setup({ sessionManage: true });
      const router = fixture.debugElement.injector.get(Router);
      const navigate = jest.spyOn(router, 'navigate');
      expect(auth.canInGremium).toHaveBeenCalledWith('g1', 'session.manage');
      await userEvent.click(screen.getByRole('button', { name: 'Beamer-Ansicht' }));
      expect(navigate).toHaveBeenCalledWith(['/voting/projector', 'm1'], {
        queryParams: { from: '/' },
      });
    });

    it('falls back to any gremium when the meeting is not readable', async () => {
      const { auth } = await setup({ sessionManage: true, meetingError: true });
      expect(auth.canInAnyGremium).toHaveBeenCalledWith('session.manage');
      expect(screen.getByRole('button', { name: 'Beamer-Ansicht' })).toBeInTheDocument();
    });

    it('offers no beamer to a member', async () => {
      await setup({ sessionManage: false });
      expect(screen.queryByRole('button', { name: 'Beamer-Ansicht' })).not.toBeInTheDocument();
    });

    it('does nothing without a link', async () => {
      const { fixture } = await setup({ sessionManage: false });
      const router = fixture.debugElement.injector.get(Router);
      const navigate = jest.spyOn(router, 'navigate');
      fixture.componentInstance.goBeamer();
      expect(navigate).not.toHaveBeenCalled();
    });
  });

  describe('phone (board Telefon-Abstimmen)', () => {
    let restore: () => void;
    beforeEach(() => (restore = matchMediaQueries(MEDIA.phone)));
    afterEach(() => restore());

    /**
     * (spec github.com/STUPA-MAKERS/ui-kit:000674): the detail bar of the list/detail layout is the head. The view has no
     * header of its own, and the meeting line stands in the status line below the title.
     */
    it('has no header of its own and names the meeting in the status line', async () => {
      await setup();
      expect(document.querySelector('app-vote-phone-header')).toBeNull();
      expect(screen.queryByRole('link', { name: 'Zurück' })).toBeNull();
      expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
      expect(document.querySelector('app-sheet-bar')).not.toBeNull();
      expect(screen.getByRole('link', { name: '34. Sitzung · TOP 3' })).toHaveAttribute(
        'href',
        '/meetings/m1',
      );
      expect(document.querySelector('.vc__actions')).toBeNull();
      expect(document.querySelector('app-ballot-view')).toHaveClass('ballot--phone');
    });

    it('links the application of a vote without a meeting', async () => {
      await setup({ vote: vote({ meetingId: null, agendaItemId: null }) });
      expect(screen.getByRole('link', { name: 'Antrag öffnen' })).toHaveAttribute(
        'href',
        '/applications/a1',
      );
    });

    it('shows no line when the meeting cannot be read', async () => {
      await setup({ meetingError: true });
      expect(document.querySelector('.vpn__app')).toBeNull();
    });

    it('shows no line for a vote without a meeting and without an application', async () => {
      await setup({ vote: vote({ meetingId: null, agendaItemId: null, applicationId: null }) });
      expect(document.querySelector('.vpn__app')).toBeNull();
    });

    it('names only the meeting when the item is unknown', async () => {
      await setup({ vote: vote({ agendaItemId: null }) });
      expect(screen.getByText('34. Sitzung')).toBeInTheDocument();
    });

    it('puts the delete into the menu', async () => {
      await setup({ vote: draftVote(), canManage: true });
      await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen' }));
      await userEvent.click(screen.getByRole('menuitem', { name: 'Abstimmung löschen' }));
      expect(screen.getByRole('dialog')).toBeInTheDocument();
    });

    it('ignores an unknown menu item', async () => {
      const { fixture } = await setup({ vote: draftVote(), canManage: true });
      fixture.componentInstance.onMenu('other');
      expect(fixture.componentInstance.confirmDelete()).toBe(false);
    });
  });

  describe('delete', () => {
    async function openDelete(): Promise<void> {
      await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen' }));
      await userEvent.click(screen.getByRole('menuitem', { name: 'Abstimmung löschen' }));
    }

    it('deletes a draft standalone vote after the confirmation and goes back to the list', async () => {
      const { deleteVote, toast, fixture, page } = await setup({
        vote: draftVote(),
        canManage: true,
        page: { split: true },
      });
      const router = fixture.debugElement.injector.get(Router);
      const navigate = jest.spyOn(router, 'navigate');
      await openDelete();
      await userEvent.click(
        within(screen.getByRole('dialog', { name: 'Abstimmung löschen?' })).getByRole('button', {
          name: 'Abstimmung löschen',
        }),
      );
      expect(deleteVote).toHaveBeenCalledWith('v1');
      expect(toast.success).toHaveBeenCalledWith('Abstimmung gelöscht.');
      expect(page?.notify).toHaveBeenCalledWith({ id: 'v1', kind: 'deleted' });
      expect(navigate).toHaveBeenCalledWith(['/voting'], { queryParamsHandling: 'preserve' });
    });

    it('falls back to the vote overview when the vote carries no application', async () => {
      const { fixture, deleteVote } = await setup({
        vote: draftVote({ applicationId: null }),
        canManage: true,
      });
      fixture.componentInstance.doDelete();
      expect(deleteVote).toHaveBeenCalledWith('v1');
    });

    it('offers no delete without the server flag canManage', async () => {
      await setup({ vote: draftVote(), canManage: false });
      expect(screen.queryByRole('button', { name: 'Weitere Aktionen' })).not.toBeInTheDocument();
    });

    it('offers no delete for a vote that already opened', async () => {
      await setup({ vote: vote({ meetingId: null }), canManage: true });
      expect(screen.queryByRole('button', { name: 'Weitere Aktionen' })).not.toBeInTheDocument();
    });

    it('offers the delete for a closed standalone vote (spec 003140)', async () => {
      await setup({ vote: draftVote({ status: 'closed', result: 'passed' }), canManage: true });
      expect(screen.getByRole('button', { name: 'Weitere Aktionen' })).toBeInTheDocument();
    });

    it('offers the delete for a cancelled standalone vote', async () => {
      await setup({ vote: draftVote({ status: 'cancelled' }), canManage: true });
      expect(screen.getByRole('button', { name: 'Weitere Aktionen' })).toBeInTheDocument();
    });

    it('offers no delete for a meeting-bound draft', async () => {
      await setup({ vote: draftVote({ meetingId: 'm1' }), canManage: true });
      expect(screen.queryByRole('button', { name: 'Weitere Aktionen' })).not.toBeInTheDocument();
    });

    it.each([
      ['vote_not_deletable', 'Eine offene Abstimmung läuft noch. Brich sie zuerst ab.'],
      [
        'vote_has_successor',
        'Eine erneute Abstimmung oder ein weiterer Wahlgang setzt diese Abstimmung fort. Lösche zuerst die neueste.',
      ],
      ['vote_meeting_bound', 'Diese Abstimmung gehört zu einer Sitzung. Sie wird dort gelöscht.'],
      ['something_else', 'Die Abstimmung ist in einem Zustand, der das Löschen ausschließt.'],
    ])('explains the 409 code %s and reloads the vote', async (code, message) => {
      const { fixture, toast, getVote } = await setup({
        vote: draftVote(),
        canManage: true,
        deleteError: conflict(code),
      });
      getVote.mockClear();
      fixture.componentInstance.doDelete();
      expect(toast.error).toHaveBeenCalledWith(message);
      expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
    });

    it('explains a 409 without a code', async () => {
      const { fixture, toast } = await setup({
        vote: draftVote(),
        canManage: true,
        deleteError: { status: 409 },
      });
      fixture.componentInstance.doDelete();
      expect(toast.error).toHaveBeenCalledWith(
        'Die Abstimmung ist in einem Zustand, der das Löschen ausschließt.',
      );
    });

    it.each([
      [403, 'Keine Berechtigung, diese Abstimmung zu löschen.'],
      [500, 'Die Abstimmung konnte nicht gelöscht werden.'],
    ])('reports a %s failure with its own message', async (status, message) => {
      const { fixture, toast } = await setup({
        vote: draftVote(),
        canManage: true,
        deleteError: { status },
      });
      fixture.componentInstance.doDelete();
      expect(toast.error).toHaveBeenCalledWith(message);
    });

    it('ignores a second delete while one runs', async () => {
      const { fixture, deleteVote } = await setup({ vote: draftVote(), canManage: true });
      fixture.componentInstance.deleting.set(true);
      fixture.componentInstance.doDelete();
      expect(deleteVote).not.toHaveBeenCalled();
    });

    it('cancels the confirmation', async () => {
      const { deleteVote } = await setup({ vote: draftVote(), canManage: true });
      await openDelete();
      await userEvent.click(screen.getAllByRole('button', { name: 'Abbrechen' })[0]);
      expect(deleteVote).not.toHaveBeenCalled();
    });
  });

  describe('in the list page', () => {
    it('is a sheet beside the list, with a flat panel', async () => {
      await setup({ page: { split: true } });
      expect(document.querySelector('.vc')).toHaveClass('vc--sheet');
      expect(document.querySelector('app-vote-panel-view')).toHaveClass('vpn--flat');
    });

    it('keeps the card one pane at a time', async () => {
      await setup({ page: { split: false } });
      expect(document.querySelector('.vc')).not.toHaveClass('vc--sheet');
      expect(document.querySelector('app-vote-panel-view')).not.toHaveClass('vpn--flat');
    });

    it('opens the sheet with the question on the line of its bar, above the meta line', async () => {
      await setup({ page: { split: true } });
      const bar = document.querySelector('app-sheet-bar.sheet-bar--title');
      expect(bar?.querySelector('h2')).toHaveTextContent('Soll der Antrag gefördert werden?');
      expect(bar?.nextElementSibling).toHaveClass('vpn__meta');
    });

    it('tells the list about a cast and stays on the vote', async () => {
      const { page, fixture } = await setup({ page: { split: true } });
      const router = fixture.debugElement.injector.get(Router);
      const navigate = jest.spyOn(router, 'navigate');
      await castOwn();
      expect(page?.notify).toHaveBeenCalledWith({ id: 'v1', kind: 'cast' });
      expect(navigate).not.toHaveBeenCalled();
      expect(screen.getByText('Danke! Deine Stimme: Ja')).toBeInTheDocument();
    });

    it('reads the vote again after a row of the list changed it (spec 003430)', async () => {
      const { page, getVote } = await setup({ page: { split: true } });
      const reads = getVote.mock.calls.length;
      page!.changes.next({ id: 'other', kind: 'updated', fromRow: true });
      page!.changes.next({ id: 'v1', kind: 'updated' });
      expect(getVote.mock.calls.length).toBe(reads);
      page!.changes.next({ id: 'v1', kind: 'updated', fromRow: true });
      expect(getVote.mock.calls.length).toBe(reads + 1);
    });

    it('tells the list which vote it shows, and nothing after it goes away', async () => {
      const { page, fixture } = await setup({ page: { split: true } });
      expect(page?.shown()).toEqual({ id: 'v1', meetingId: 'm1', status: 'open' });
      fixture.destroy();
      expect(page?.shown()).toBeNull();
    });

    it('shares the live channel of the page for its meeting', async () => {
      const { page, live } = await setup({ page: { split: true } });
      expect(page?.follow).toHaveBeenCalledWith('m1');
      expect(live.open).not.toHaveBeenCalled();
    });

    it('loads the next vote when the route moves on, and drops a late answer', async () => {
      const { params, getVote, getMeeting, fixture } = await setup();
      const slow = new Subject<Vote>();
      const slowMeeting = new Subject<never>();
      getVote.mockImplementation(((id: string) =>
        id === 'v2' ? slow : of(vote({ id: 'v3', question: 'Dritte Frage?' }))) as never);
      params.next(convertToParamMap({ id: 'v2' }));
      fixture.detectChanges();
      expect(screen.getByRole('status')).toHaveTextContent('Abstimmung wird geladen …');
      getMeeting.mockReturnValueOnce(slowMeeting as never);
      params.next(convertToParamMap({ id: 'v3' }));
      fixture.detectChanges();
      slow.next(vote({ id: 'v2', question: 'Späte Frage?' }));
      fixture.detectChanges();
      expect(screen.getByRole('heading', { name: 'Dritte Frage?' })).toBeInTheDocument();
      expect(screen.queryByRole('heading', { name: 'Späte Frage?' })).not.toBeInTheDocument();
    });
  });

  describe('without a vote', () => {
    it('sends nothing and reads nothing again', async () => {
      const { fixture, getVote, voteStatus, castBallot, page } = await setup({
        getError: { status: 403 },
        page: { split: false },
      });
      getVote.mockClear();
      voteStatus.mockClear();
      const cmp = fixture.componentInstance;
      cmp.onCastDone();
      cmp.onCastFailed({
        asDelegation: false,
        alreadyVoted: false,
        error: { status: 403 },
      } as never);
      cmp.caster('yes', false).subscribe();
      expect(castBallot).toHaveBeenCalledWith('', 'yes', false);
      expect(getVote).not.toHaveBeenCalled();
      expect(voteStatus).not.toHaveBeenCalled();
      expect(page?.notify).not.toHaveBeenCalled();
    });

    /**
     * A reload of v1 answers after the move to v2. The read of v2 fails late, and its context and
     * its delegation answer late. v3 shows at once.
     */
    it('drops the late answers of the vote it left', async () => {
      const ctx = new Subject<never>();
      const meeting = new Subject<{ id: string; title: string }>();
      const status = new Subject<VoteDelegationStatus>();
      const failing = new Subject<Vote>();
      const reloadSlow = new Subject<Vote>();
      const { params, getVote, getMeeting, voteStatus, fixture } = await setup();
      getVote.mockReturnValueOnce(reloadSlow as never);
      fixture.componentInstance.onCastDone();
      getVote.mockReturnValueOnce(failing as never);
      getMeeting.mockReturnValueOnce(meeting as never);
      voteStatus.mockReturnValueOnce(status as never);
      params.next(convertToParamMap({ id: 'v2' }));
      fixture.detectChanges();
      getVote.mockReturnValue(of(vote({ id: 'v3', question: 'Dritte Frage?' })) as never);
      getMeeting.mockReturnValue(ctx as never);
      params.next(convertToParamMap({ id: 'v3' }));
      fixture.detectChanges();
      reloadSlow.next(vote({ question: 'Alte Frage?' }));
      failing.error({ status: 500 });
      status.next({ ...NO_DELEGATION, blocked: true, delegatedToName: 'Mara Keller' });
      fixture.detectChanges();
      expect(screen.getByRole('heading', { name: 'Dritte Frage?' })).toBeInTheDocument();
      expect(screen.queryByText(/Mara Keller/)).not.toBeInTheDocument();
      expect(screen.queryByText('Abstimmung nicht verfügbar')).not.toBeInTheDocument();
    });

    it('drops the late context of the vote it left', async () => {
      const meeting = new Subject<{ id: string; title: string; gremiumId: string }>();
      const { params, getVote, getMeeting, fixture } = await setup();
      getMeeting.mockReturnValueOnce(meeting as never);
      getVote.mockReturnValueOnce(of(vote({ id: 'v2' })) as never);
      params.next(convertToParamMap({ id: 'v2' }));
      fixture.detectChanges();
      getVote.mockReturnValue(of(vote({ id: 'v3', meetingId: null })) as never);
      params.next(convertToParamMap({ id: 'v3' }));
      fixture.detectChanges();
      meeting.next({ id: 'm1', title: 'Späte Sitzung', gremiumId: 'g1' });
      meeting.complete();
      fixture.detectChanges();
      expect(screen.queryByText(/Späte Sitzung/)).not.toBeInTheDocument();
    });
  });

  describe('live', () => {
    it('follows the meeting of an open vote and shows the turnout of the socket', async () => {
      const { live, sessions, fixture } = await setup();
      expect(live.open).toHaveBeenCalledWith('m1');
      sessions[0].tally.set({
        type: 'vote_tally',
        voteId: 'v1',
        counts: {},
        eligible: 12,
        quorumMet: true,
        leading: null,
        cast: 9,
        present: 12,
        revealed: false,
      });
      fixture.detectChanges();
      expect(screen.getByText('9 von 12 Anwesenden haben abgestimmt')).toBeInTheDocument();
    });

    it('shows the counts the socket revealed', async () => {
      const { sessions, fixture } = await setup();
      sessions[0].tally.set({
        type: 'vote_tally',
        voteId: 'v1',
        counts: { yes: 8, no: 3, abstain: 1 },
        eligible: 12,
        quorumMet: true,
        leading: 'yes',
        revealed: true,
      });
      fixture.detectChanges();
      expect(screen.getByText('5 von 12 Anwesenden haben abgestimmt')).toBeInTheDocument();
      expect(document.querySelector('app-vote-bars-view')).toBeInTheDocument();
    });

    it('ignores the turnout of another vote', async () => {
      const { sessions, fixture } = await setup();
      sessions[0].tally.set({
        type: 'vote_tally',
        voteId: 'other',
        counts: {},
        eligible: 12,
        quorumMet: true,
        leading: null,
        cast: 11,
      });
      fixture.detectChanges();
      expect(screen.getByText('5 von 12 Anwesenden haben abgestimmt')).toBeInTheDocument();
    });

    /** Spec 000518: an open or a close over the socket is read out with the TOP and the vote. */
    it('announces the open of a draft and the close of an open vote', async () => {
      const { sessions, getVote, fixture } = await setup({ vote: draftVote({ meetingId: 'm1' }) });
      const say = jest.spyOn(TestBed.inject(Announcer), 'announce');
      getVote.mockReturnValue(of({ ...vote(), canCast: true, canManage: false }));
      sessions[0].openVote.set(opened('v1'));
      fixture.detectChanges();
      expect(say).toHaveBeenCalledWith(
        expect.stringMatching(/^Abstimmung geöffnet: Soll der Antrag gefördert werden\? – .*TOP 3/),
      );
      getVote.mockReturnValue(
        of({ ...vote({ status: 'closed', result: 'passed' }), canCast: true, canManage: false }),
      );
      sessions[0].result.set({ type: 'vote_closed', voteId: 'v1', result: 'passed', counts: {} });
      fixture.detectChanges();
      expect(say).toHaveBeenLastCalledWith(
        expect.stringMatching(/^Abstimmung beendet: Soll der Antrag gefördert werden\? – .*\. \S/),
      );
    });

    it('says nothing on the first read or a read without a change', async () => {
      const { sessions, getVote, fixture } = await setup();
      const say = jest.spyOn(TestBed.inject(Announcer), 'announce');
      getVote.mockClear();
      sessions[0].result.set({ type: 'vote_closed', voteId: 'v1', result: 'passed', counts: {} });
      fixture.detectChanges();
      expect(getVote).toHaveBeenCalled();
      expect(say).not.toHaveBeenCalled();
    });

    it('reads the vote again on its close', async () => {
      const { sessions, getVote, fixture } = await setup();
      getVote.mockClear();
      sessions[0].result.set({ type: 'vote_closed', voteId: 'v1', result: 'passed', counts: {} });
      fixture.detectChanges();
      expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
    });

    it('reads the vote again when it was cancelled', async () => {
      const { sessions, getVote, fixture } = await setup();
      sessions[0].openVote.set(opened('v1'));
      fixture.detectChanges();
      getVote.mockClear();
      sessions[0].openVote.set(null);
      fixture.detectChanges();
      expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
    });

    it('reads a draft again when it opens', async () => {
      const { sessions, getVote, fixture } = await setup({ vote: draftVote({ meetingId: 'm1' }) });
      getVote.mockClear();
      sessions[0].openVote.set(opened('other'));
      fixture.detectChanges();
      expect(getVote).not.toHaveBeenCalled();
      sessions[0].openVote.set(opened('v1'));
      fixture.detectChanges();
      expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
    });

    it('keeps the turnout hidden while neither the socket nor the read revealed it', async () => {
      const hidden = await setup();
      hidden.sessions[0].tally.set({
        type: 'vote_tally',
        voteId: 'v1',
        counts: { yes: 1 },
        eligible: 12,
        quorumMet: true,
        leading: null,
        cast: 6,
      });
      hidden.fixture.detectChanges();
      expect(screen.getByText('6 von 12 Anwesenden haben abgestimmt')).toBeInTheDocument();
      expect(document.querySelector('app-vote-bars-view')).toBeNull();
    });

    it('shows the counts when an old read has no reveal flag', async () => {
      const { sessions, fixture } = await setup({
        vote: vote({
          tally: { counts: {}, eligible: 12, voted: 5, quorumMet: true, leading: null },
        }),
      });
      sessions[0].tally.set({
        type: 'vote_tally',
        voteId: 'v1',
        counts: { yes: 4, no: 1 },
        eligible: 12,
        quorumMet: true,
        leading: 'yes',
      });
      fixture.detectChanges();
      expect(document.querySelector('app-vote-bars-view')).toBeInTheDocument();
    });

    /** (spec github.com/STUPA-MAKERS/ui-kit:000678): a toast that stays while the connection is lost, and no line in the page. */
    it('shows a lost connection as a toast that stays until the connection is back', async () => {
      jest.useFakeTimers();
      try {
        const { sessions, fixture, toast } = await setup();
        sessions[0].connection.set('reconnecting');
        fixture.detectChanges();
        expect(notices(toast)).toHaveLength(1);
        expect(toast.show).toHaveBeenCalledWith({
          text: 'Verbindung verloren — verbinde neu …',
          kind: 'warning',
          placement: 'top',
          sticky: true,
          closable: false,
        });
        expect(screen.queryByText('Verbindung verloren — verbinde neu …')).toBeNull();
        jest.advanceTimersByTime(60_000);
        fixture.detectChanges();
        expect(toast.dismiss).not.toHaveBeenCalled();
        sessions[0].connection.set('open');
        fixture.detectChanges();
        expect(toast.dismiss).toHaveBeenCalledWith(7);
        expect(notices(toast)).toHaveLength(1);
      } finally {
        jest.useRealTimers();
      }
    });

    it('shows no toast while the server is away, and closes the toast when the view goes', async () => {
      const away = await setup({ serverAway: true });
      away.sessions[0].connection.set('reconnecting');
      away.fixture.detectChanges();
      expect(notices(away.toast)).toHaveLength(0);
      away.waiting.set(false);
      away.fixture.detectChanges();
      expect(notices(away.toast)).toHaveLength(1);
      away.fixture.destroy();
      expect(away.toast.dismiss).toHaveBeenCalledWith(7);
    });

    it('does not follow a closed vote', async () => {
      const { live } = await setup({ vote: vote({ status: 'closed', result: 'passed' }) });
      expect(live.open).not.toHaveBeenCalled();
    });

    it('does not follow a vote without a meeting', async () => {
      const { live } = await setup({ vote: vote({ meetingId: null }) });
      expect(live.open).not.toHaveBeenCalled();
    });

    it('closes its own channel on a new meeting and on destroy', async () => {
      const { params, sessions, getVote, fixture } = await setup();
      getVote.mockReturnValue(of(vote({ id: 'v2', meetingId: 'm2' })));
      params.next(convertToParamMap({ id: 'v2' }));
      fixture.detectChanges();
      await fixture.whenStable();
      expect(sessions).toHaveLength(2);
      expect(sessions[0].close).toHaveBeenCalled();
      fixture.destroy();
      expect(sessions[1].close).toHaveBeenCalled();
    });
  });

  describe('poll of a Gremium', () => {
    const POLL = {
      mode: 'single' as const,
      options: [
        { id: 'o1', label: 'Ulm' },
        { id: 'o2', label: 'Tübingen' },
      ],
      secret: false,
    };
    const pollVote = (over: Partial<Vote> = {}) =>
      vote({
        kind: 'poll',
        poll: POLL,
        meetingId: null,
        agendaItemId: null,
        applicationId: null,
        config: { options: ['o1', 'o2', 'abstain'], majorityRule: 'simple' },
        ...over,
      });

    async function withLifecycle(v: Vote, fail = false) {
      const view = await setup({ vote: v, canManage: true, page: { split: true } });
      const api = view.fixture.debugElement.injector.get(ApiClient) as unknown as Record<
        string,
        jest.Mock
      >;
      const answer = () => (fail ? throwError(() => conflict('vote_not_open')) : of(void 0));
      api['openVote'] = jest.fn(answer);
      api['closeVote'] = jest.fn(answer);
      return { ...view, api };
    }

    it('"Umfrage beenden" closes an open poll before its end', async () => {
      const { api, toast, page, getVote, fixture } = await withLifecycle(pollVote());
      expect(fixture.componentInstance.pollAction()).toBe('close');
      await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen' }));
      await userEvent.click(screen.getByRole('menuitem', { name: 'Umfrage beenden' }));
      expect(api['closeVote']).toHaveBeenCalledWith('v1');
      expect(toast.success).toHaveBeenCalledWith('Umfrage beendet');
      expect(page?.notify).toHaveBeenCalledWith({ id: 'v1', kind: 'updated' });
      expect(getVote).toHaveBeenCalledTimes(2);
    });

    it('"Starten" opens a draft, and a failure says why', async () => {
      const { api, toast, fixture } = await withLifecycle(pollVote({ status: 'draft' }), true);
      expect(fixture.componentInstance.pollAction()).toBe('start');
      fixture.componentInstance.onMenu('start');
      expect(api['openVote']).toHaveBeenCalledWith('v1');
      expect(toast.error).toHaveBeenCalled();
      expect(fixture.componentInstance.pollBusy()).toBe(false);
    });

    describe('self-update', () => {
      const back = () => document.dispatchEvent(new Event('visibilitychange'));

      it('reads an open poll again when the tab comes back, and tells the list about a new status', async () => {
        const { getVote, page } = await setup({ vote: pollVote(), page: { split: true } });
        getVote.mockClear();
        getVote.mockReturnValueOnce(
          of({ ...pollVote(), tally: { ...pollVote().tally!, voted: 9 } }),
        );
        back();
        expect(getVote).toHaveBeenCalledWith('v1', { quiet: true });
        expect(page?.notify).not.toHaveBeenCalled();
        getVote.mockReturnValueOnce(of(pollVote({ status: 'closed', result: 'passed' })));
        back();
        expect(page?.notify).toHaveBeenCalledWith({ id: 'v1', kind: 'updated' });
        getVote.mockClear();
        back();
        expect(getVote).not.toHaveBeenCalled();
      });

      it('reads a draft again, keeps the vote on a failure, and works without the list', async () => {
        const { getVote, fixture } = await setup({ vote: pollVote({ status: 'draft' }) });
        getVote.mockClear();
        getVote.mockReturnValueOnce(throwError(() => new Error('boom')));
        back();
        expect(getVote).toHaveBeenCalledTimes(1);
        getVote.mockReturnValueOnce(of(pollVote({ status: 'open' })));
        back();
        expect(fixture.componentInstance.vote()?.status).toBe('open');
      });

      it('leaves a meeting vote to its channel', async () => {
        const { getVote } = await setup({ vote: vote() });
        getVote.mockClear();
        back();
        expect(getVote).not.toHaveBeenCalled();
      });

      it('drops the answer of a vote it left', async () => {
        const { getVote, params, fixture } = await setup({ vote: pollVote() });
        const late = new Subject<Vote>();
        getVote.mockReturnValueOnce(late);
        back();
        getVote.mockReturnValue(of(pollVote({ id: 'v2', question: 'Andere?' })));
        params.next(convertToParamMap({ id: 'v2' }));
        late.next(pollVote({ status: 'closed' }));
        expect(fixture.componentInstance.vote()?.id).toBe('v2');
      });

      it('reads nothing without a vote', async () => {
        const { getVote } = await setup({ routeId: null });
        back();
        expect(getVote).not.toHaveBeenCalled();
      });
    });

    it.each([
      ['in a meeting', { meetingId: 'm1' }, true],
      ['without the right', {}, false],
      ['after the end', { status: 'closed' as const }, true],
    ])('offers no poll action %s', async (_name, over, canManage) => {
      const { fixture } = await setup({ vote: pollVote(over), canManage });
      expect(fixture.componentInstance.pollAction()).toBeNull();
      if (!canManage) expect(fixture.componentInstance.hasMenu()).toBe(false);
    });

    describe('Umlaufverfahren (spec 000914, 000915)', () => {
      const circular = (over: Partial<Vote> = {}) =>
        vote({
          kind: 'circular',
          meetingId: null,
          agendaItemId: null,
          applicationId: null,
          config: { options: ['yes', 'no', 'abstain'], majorityRule: 'members_majority' },
          ...over,
        });

      async function withApi(
        v: Vote,
        opts: { canManage?: boolean; canCast?: boolean; fail?: boolean } = {},
      ) {
        const view = await setup({
          vote: v,
          canManage: opts.canManage ?? false,
          canCast: opts.canCast ?? true,
          page: { split: true },
        });
        const api = view.fixture.debugElement.injector.get(ApiClient) as unknown as Record<
          string,
          jest.Mock
        >;
        api['openVote'] = jest.fn(() => of(void 0));
        api['objectToCircular'] = jest.fn(() =>
          opts.fail
            ? throwError(() => conflict('vote_not_open'))
            : of(circular({ status: 'cancelled', cancelReason: 'objection' })),
        );
        return { ...view, api };
      }

      it('a manager starts a draft', async () => {
        const draft = await withApi(circular({ status: 'draft' }), { canManage: true });
        expect(draft.fixture.componentInstance.pollAction()).toBe('start');
        draft.fixture.componentInstance.onMenu('start');
        expect(draft.api['openVote']).toHaveBeenCalledWith('v1');
        expect(draft.toast.success).toHaveBeenCalledWith('Umlaufverfahren gestartet');
      });

      it('a manager never ends an open one by hand', async () => {
        const open = await withApi(circular(), { canManage: true });
        expect(open.fixture.componentInstance.pollAction()).toBeNull();
      });

      it('an eligible member objects with a button and a confirmation (spec 000947)', async () => {
        const { api, toast, page, fixture } = await withApi(circular());
        const cmp = fixture.componentInstance;
        expect(cmp.canObject()).toBe(true);
        expect(screen.queryByRole('button', { name: 'Weitere Aktionen' })).toBeNull();
        await userEvent.click(screen.getByRole('button', { name: 'Widersprechen' }));
        expect(cmp.confirmObject()).toBe(true);
        expect(screen.getByText(/beendet die Abstimmung für alle Mitglieder/)).toBeInTheDocument();
        expect(api['objectToCircular']).not.toHaveBeenCalled();
        cmp.doObject();
        expect(api['objectToCircular']).toHaveBeenCalledWith('v1');
        expect(cmp.confirmObject()).toBe(false);
        expect(cmp.vote()?.status).toBe('cancelled');
        expect(toast.success).toHaveBeenCalledWith('Umlaufverfahren durch Widerspruch abgebrochen');
        expect(page?.notify).toHaveBeenCalledWith({ id: 'v1', kind: 'updated' });
      });

      it('a refused objection says why and reads the vote again', async () => {
        const { toast, getVote, fixture } = await withApi(circular(), { fail: true });
        const cmp = fixture.componentInstance;
        cmp.confirmObject.set(true);
        cmp.doObject();
        expect(toast.error).toHaveBeenCalled();
        expect(cmp.objecting()).toBe(false);
        expect(cmp.confirmObject()).toBe(false);
        expect(getVote).toHaveBeenCalledTimes(2);
      });

      it.each([
        ['without a ballot', circular(), false],
        ['on a closed one', circular({ status: 'closed', result: 'passed' }), true],
        ['on a motion', vote(), true],
      ])('offers no objection %s', async (_name, v, canCast) => {
        const { fixture } = await withApi(v, { canCast });
        expect(fixture.componentInstance.canObject()).toBe(false);
      });

      it('objects to nothing without a vote', async () => {
        const { fixture } = await setup({ routeId: null });
        fixture.componentInstance.doObject();
        expect(fixture.componentInstance.objecting()).toBe(false);
      });
    });
  });

  describe('vote on a step of a Haushaltsplan (spec 000838)', () => {
    const planVote = (over: Partial<Vote> = {}) =>
      vote({
        meetingId: null,
        agendaItemId: null,
        applicationId: null,
        planVersionId: 'pv1',
        status: 'draft',
        ...over,
      });

    async function withPlan(
      v: Vote,
      opts: { readable?: boolean; canManage?: boolean; fail?: boolean } = {},
    ) {
      const view = await setup({
        vote: v,
        canManage: opts.canManage ?? true,
        planReadable: opts.readable ?? true,
        page: { split: true },
      });
      const api = view.fixture.debugElement.injector.get(ApiClient) as unknown as Record<
        string,
        jest.Mock
      >;
      const answer = () => (opts.fail ? throwError(() => conflict('vote_not_open')) : of(void 0));
      api['openVote'] = jest.fn(answer);
      api['closeVote'] = jest.fn(answer);
      const navigate = jest
        .spyOn(view.fixture.debugElement.injector.get(Router), 'navigate')
        .mockResolvedValue(true);
      return { ...view, api, navigate };
    }
    const items = async () => {
      await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen' }));
      return screen.getAllByRole('menuitem').map((i) => i.textContent?.trim());
    };

    it('offers no start and no end on the vote page, because the vote runs in its meeting', async () => {
      await withPlan(planVote({ meetingId: 'm1' }));
      expect(await items()).not.toContain('Starten');
      await userEvent.keyboard('{Escape}');
      TestBed.resetTestingModule();
      await withPlan(planVote({ status: 'open' }));
      expect(await items()).toEqual(['Haushaltsplan öffnen']);
    });

    it('opens the Haushaltsplan of the vote for a reader of the plan', async () => {
      const view = await withPlan(planVote({ status: 'open' }), { canManage: false });
      expect(await items()).toEqual(['Haushaltsplan öffnen']);
      await userEvent.click(screen.getByRole('menuitem', { name: 'Haushaltsplan öffnen' }));
      expect(view.navigate).toHaveBeenCalledWith(['/budget/plan'], {
        queryParams: { planVersion: 'pv1' },
      });
    });

    it('offers no link to a member who cannot read the plan, and asks nothing for another vote', async () => {
      const member = await withPlan(planVote({ status: 'open' }), {
        canManage: false,
        readable: false,
      });
      expect(member.planOfVersionReadable).toHaveBeenCalledWith('pv1');
      expect(screen.queryByRole('button', { name: 'Weitere Aktionen' })).toBeNull();
      TestBed.resetTestingModule();
      const other = await setup({ vote: draftVote(), canManage: true });
      expect(other.planOfVersionReadable).not.toHaveBeenCalled();
    });

    it('drops the answer of the plan read when the page shows another vote', async () => {
      const late = new Subject<boolean>();
      const view = await setup({ vote: planVote({ status: 'open' }) });
      view.planOfVersionReadable.mockReturnValueOnce(late);
      view.getVote.mockReturnValue(
        of({
          ...planVote({ id: 'v2', planVersionId: 'pv2', status: 'open' }),
          canCast: true,
          canManage: false,
        }),
      );
      view.params.next(convertToParamMap({ id: 'v2' }));
      view.getVote.mockReturnValue(
        of({ ...vote({ id: 'v3', meetingId: null }), canCast: true, canManage: false }),
      );
      view.params.next(convertToParamMap({ id: 'v3' }));
      late.next(true);
      view.fixture.detectChanges();
      expect(screen.queryByRole('button', { name: 'Weitere Aktionen' })).toBeNull();
    });
  });
});
