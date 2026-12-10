import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { NEVER, of, throwError } from 'rxjs';
import { fireEvent, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import { AuthService } from '@core/auth/auth.service';
import type { Meeting, Page, Vote, VoteListItem, VoteListQuery } from '@core/api/models';
import { LiveVoteService, type ConnectionState } from '@core/ws/live-vote.service';
import type { VoteClosedMsg, VoteOpenedMsg, VoteTallyMsg } from '@core/ws/ws-messages';
import { Announcer, LIVE_SEARCH_DEBOUNCE_MS, MEDIA, ToastService } from '@stupa-makers/ui-kit';
import { voteActions } from '../vote-actions.util';
import { matchMediaQueries } from '../../../../testing/meeting-fixtures';
import { VotingComponent, VOTE_LIVE_DEBOUNCE, VOTE_MAX_LIMIT } from './voting.component';
import { VotingNoneComponent } from './voting-none.component';
import { VOTE_POLL_MS, VotingPageService } from './voting-page.service';
import { loadErrorToast } from '../../../../testing/load-error';

/** The detail of the outlet. The detail has its own spec; here only the route matters. */
@Component({
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: true, template: '<p>detail</p>'
})
class DetailStub {}

/** A fixed local "now" (5 Oct 2026, 12:00), so that no case depends on the time of the run. */
const NOW = new Date(2026, 9, 5, 12, 0).getTime();
const today = (h: number, m = 0) => new Date(2026, 9, 5, h, m).toISOString();

function item(id: string, over: Partial<VoteListItem> = {}): VoteListItem {
  return {
    id,
    question: `Frage ${id}?`,
    status: 'open',
    result: null,
    secret: false,
    applicationId: 'a1',
    meetingId: null,
    meetingTitle: null,
    agendaItemId: null,
    agendaPosition: null,
    gremiumId: 'g1',
    gremiumName: 'Studierendenparlament',
    createdAt: '2026-09-01T10:00:00Z',
    openedAt: '2026-09-01T10:00:00Z',
    closedAt: null,
    closesAt: null,
    canCast: true,
    myBallot: { cast: false, choice: null },
    ...over,
  };
}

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

/** A `vote_opened` frame; `replay` marks the state that a channel sends on a connect. */
const opened = (voteId: string, replay = false): VoteOpenedMsg => ({
  type: 'vote_opened',
  voteId,
  options: ['yes', 'no', 'abstain'],
  closesAt: null,
  ...(replay ? { replay: true } : {}),
});

interface Opts {
  /** The answers of the list requests in order; the last one repeats. */
  pages?: Page<VoteListItem>[];
  listError?: boolean;
  live?: Partial<Meeting>[];
  timelineError?: boolean;
  manager?: boolean;
  gremien?: { id: string; name: string }[];
  /** `GET /votes/{id}` of a vote that opened on a channel (default: a ballot to cast). */
  fresh?: Partial<Vote> | 'error';
  /** The requests of the row menu (spec 003430). */
  rowApi?: Partial<Record<'openVote' | 'closeVote' | 'deleteVote', jest.Mock>>;
}

const page = (items: VoteListItem[], total = items.length, offset = 0): Page<VoteListItem> => ({
  items,
  total,
  limit: 30,
  offset,
});

async function start(url: string, opts: Opts = {}) {
  let call = 0;
  const pages = opts.pages ?? [page([])];
  const listVotes = jest.fn((_q: VoteListQuery) => {
    if (opts.listError) return throwError(() => new Error('boom'));
    const answer = pages[Math.min(call, pages.length - 1)];
    call++;
    return of(answer);
  });
  const listMeetingsTimeline = jest.fn(() =>
    opts.timelineError
      ? throwError(() => new Error('boom'))
      : of({ items: (opts.live ?? []) as Meeting[], nextCursor: null }),
  );
  const getVote = jest.fn((id: string) =>
    opts.fresh === 'error'
      ? throwError(() => new Error('boom'))
      : of({ id, canCast: true, myBallot: { cast: false, choice: null }, ...opts.fresh } as Vote),
  );
  const rowApi = {
    openVote: jest.fn(() => of(null)),
    closeVote: jest.fn(() => of(null)),
    deleteVote: jest.fn(() => of(null)),
    ...opts.rowApi,
  };
  const sessions = new Map<string, FakeSession>();
  const live = {
    open: jest.fn((id: string) => {
      const s = fakeSession();
      sessions.set(id, s);
      return s;
    }),
  };
  const auth = {
    gremien: signal(opts.gremien ?? [{ id: 'g1', name: 'Studierendenparlament' }]),
    isAdmin: signal(false),
    canInAnyGremium: jest.fn((perm: string) => opts.manager === true && perm === 'vote.manage'),
  };
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'voting',
          component: VotingComponent,
          children: [
            { path: '', component: VotingNoneComponent },
            { path: ':id', component: DetailStub },
          ],
        },
      ]),
      { provide: ApiClient, useValue: { listVotes, listMeetingsTimeline, getVote, ...rowApi } },
      { provide: AuthService, useValue: auth },
      { provide: LiveVoteService, useValue: live },
    ],
  });
  const harness = await RouterTestingHarness.create();
  const cmp = await harness.navigateByUrl(url, VotingComponent);
  harness.detectChanges();
  const router = TestBed.inject(Router);
  const pageService = harness.routeDebugElement!.injector.get(VotingPageService);
  const settle = async () => {
    await harness.fixture.whenStable();
    harness.detectChanges();
  };
  const toast = jest.spyOn(harness.routeDebugElement!.injector.get(ToastService), 'show');
  return { harness, cmp, router, pageService, listVotes, listMeetingsTimeline, getVote, sessions, live, settle, rowApi, toast };
}

describe('VotingComponent', () => {
  beforeEach(() => {
    localStorage.setItem('ap.locale', 'de');
    jest.spyOn(Date, 'now').mockReturnValue(NOW);
  });
  afterEach(() => jest.restoreAllMocks());

  /** The one-tap way to the pull to refresh (app spec 000514). */
  it('reloads the list from "Aktualisieren" in the phone menu', async () => {
    const { cmp } = await start('/voting');
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = cmp as any;
    expect(c.phoneMenu()[0].items.map((i: { id: string }) => i.id)).toEqual(['refresh']);
    const reload = jest.spyOn(c, 'reload');
    c.onPhoneMenu({ id: 'other', label: '' });
    expect(reload).not.toHaveBeenCalled();
    c.onPhoneMenu({ id: 'refresh', label: 'Aktualisieren' });
    expect(reload).toHaveBeenCalled();
  });

  describe('row menu (spec 003430)', () => {
    const t = (k: string) => k;
    const menuOf = (title: string) => screen.queryByRole('button', { name: `Weitere Aktionen: ${title}` });
    const draftPoll = item('p1', { kind: 'poll', status: 'draft', question: 'Umfrage A', canManage: true, openedAt: null });
    const openPoll = item('p2', { kind: 'poll', status: 'open', question: 'Umfrage B', canManage: true });
    const closedPoll = item('p3', { kind: 'poll', status: 'closed', question: 'Umfrage C', canManage: true, closedAt: today(9) });
    const meetingVote = item('v1', { status: 'closed', meetingId: 'm1', meetingTitle: '34. Sitzung', canManage: true, closedAt: today(9) });
    const foreign = item('p4', { kind: 'poll', status: 'open', question: 'Umfrage D', canManage: false });
    const ids = (cmp: VotingComponent, v: VoteListItem) => cmp.rowItems(v).map((i) => i.id);

    it('gives each row the entries of the detail menu, and no ⋮ without an entry', async () => {
      const { cmp } = await start('/voting', { pages: [page([openPoll, foreign, meetingVote])] });
      for (const v of [draftPoll, openPoll, closedPoll, meetingVote, foreign]) {
        expect(ids(cmp, v)).toEqual(voteActions(v, t).map((i) => i.id));
      }
      expect(ids(cmp, draftPoll)).toEqual(['start', 'delete']);
      expect(ids(cmp, openPoll)).toEqual(['close']);
      expect(ids(cmp, closedPoll)).toEqual(['delete']);
      expect(ids(cmp, meetingVote)).toEqual([]);
      expect(ids(cmp, foreign)).toEqual([]);
      expect(menuOf('Umfrage B')).not.toBeNull();
      expect(menuOf('Umfrage D')).toBeNull();
    });

    it('starts and ends a poll with the request of the detail and tells the panes', async () => {
      const view = await start('/voting', { pages: [page([draftPoll, openPoll])] });
      view.toast.mockImplementation(() => 0);
      const changes: unknown[] = [];
      view.pageService.changes$.subscribe((c) => changes.push(c));
      view.cmp.onRowMenu(draftPoll, { id: 'start', label: 'Starten' });
      expect(view.rowApi.openVote).toHaveBeenCalledWith('p1');
      expect(view.toast).toHaveBeenCalledWith('Umfrage gestartet', 'success');
      view.cmp.onRowMenu(openPoll, { id: 'close', label: 'Umfrage beenden' });
      expect(view.rowApi.closeVote).toHaveBeenCalledWith('p2');
      expect(changes).toEqual([
        { id: 'p1', kind: 'updated', fromRow: true },
        { id: 'p2', kind: 'updated', fromRow: true },
      ]);
      view.cmp.onRowMenu(openPoll, { id: 'other', label: 'x' });
      expect(view.rowApi.openVote).toHaveBeenCalledTimes(1);
    });

    it('says why a poll action was refused', async () => {
      const view = await start('/voting', {
        pages: [page([draftPoll])],
        rowApi: { openVote: jest.fn(() => throwError(() => ({ status: 409, error: { code: 'x' } }))) },
      });
      view.toast.mockImplementation(() => 0);
      view.cmp.onRowMenu(draftPoll, { id: 'start', label: 'Starten' });
      expect(view.toast).toHaveBeenCalledWith(expect.any(String), 'error');
      expect(view.cmp.rowBusy()).toBe(false);
    });

    it('asks with the delete dialog, deletes, and closes the open detail of the vote', async () => {
      const view = await start('/voting', { pages: [page([closedPoll])] });
      view.toast.mockImplementation(() => 0);
      fireEvent.click(menuOf('Umfrage C')!);
      view.harness.detectChanges();
      await view.settle();
      await userEvent.click(screen.getByRole('menuitem', { name: 'Abstimmung löschen' }));
      await view.settle();
      expect(view.cmp.deleting()?.id).toBe('p3');
      expect(screen.getByRole('dialog')).toBeInTheDocument();
      await view.harness.navigateByUrl('/voting/p3');
      view.cmp.confirmDelete();
      await view.settle();
      expect(view.rowApi.deleteVote).toHaveBeenCalledWith('p3');
      expect(view.cmp.deleting()).toBeNull();
      expect(view.router.url).toBe('/voting');
      expect(view.cmp.items().map((i) => i.id)).toEqual([]);
      view.cmp.confirmDelete();
      expect(view.rowApi.deleteVote).toHaveBeenCalledTimes(1);
    });

    it('runs one poll action at a time and keeps the route after a delete without an open detail', async () => {
      const view = await start('/voting', {
        pages: [page([draftPoll, closedPoll])],
        rowApi: { openVote: jest.fn(() => NEVER) },
      });
      view.toast.mockImplementation(() => 0);
      view.cmp.onRowMenu(draftPoll, { id: 'start', label: 'Starten' });
      view.cmp.onRowMenu(draftPoll, { id: 'start', label: 'Starten' });
      expect(view.rowApi.openVote).toHaveBeenCalledTimes(1);
      view.cmp.deleting.set(closedPoll);
      view.cmp.confirmDelete();
      await view.settle();
      expect(view.router.url).toBe('/voting');
      expect(view.cmp.items().map((i) => i.id)).toEqual(['p1']);
    });

    it('reports a refused delete and reads the list again', async () => {
      const view = await start('/voting', {
        pages: [page([closedPoll])],
        rowApi: { deleteVote: jest.fn(() => throwError(() => ({ status: 403 }))) },
      });
      view.toast.mockImplementation(() => 0);
      const calls = view.listVotes.mock.calls.length;
      view.cmp.deleting.set(closedPoll);
      view.cmp.confirmDelete();
      await view.settle();
      expect(view.toast).toHaveBeenCalledWith(expect.any(String), 'error');
      expect(view.cmp.deleting()).toBeNull();
      expect(view.listVotes.mock.calls.length).toBeGreaterThan(calls);
    });
  });

  describe('rows', () => {
    it('shows the question, the status, the meeting with the agenda item and the own ballot', async () => {
      await start('/voting', {
        pages: [
          page([
            item('v1', {
              meetingId: 'm1',
              meetingTitle: '34. Sitzung',
              agendaPosition: 3,
              openedAt: today(9, 5),
            }),
          ]),
        ],
      });
      const link = screen.getByRole('link', { name: 'Frage v1?' });
      expect(link).toHaveAttribute('href', '/voting/v1');
      expect(document.querySelector('.vl__sub app-status-text')).toHaveTextContent('Offen');
      expect(screen.getByText('TOP 3 · 34. Sitzung')).toBeInTheDocument();
      expect(screen.getByText('Stimme offen')).toBeInTheDocument();
      const since = screen.getByText('seit 09:05');
      expect(since.getAttribute('title')).toMatch(/2026/);
      expect(screen.queryByText('1 offen')).toBeNull();
    });

    /** An empty question falls back, and there is no ballot state without a voting right. */
    it('names the meeting without a number, else the gremium; a cast ballot reads "Abgestimmt"', async () => {
      await start('/voting', {
        pages: [
          page([
            item('v1', { meetingTitle: 'Sitzung ohne TOP', myBallot: { cast: true, choice: 'yes' } }),
            item('v2', { canCast: false, question: '  ', gremiumName: null }),
            item('v3', { closesAt: '2026-10-07T20:00:00Z' }),
          ]),
        ],
      });
      expect(screen.getByText('Sitzung ohne TOP')).toBeInTheDocument();
      expect(screen.getByText('Abgestimmt')).toBeInTheDocument();
      expect(screen.getByRole('link', { name: 'Beschlussfrage' })).toBeInTheDocument();
      expect(screen.getAllByText('Stimme offen')).toHaveLength(1);
      expect(screen.getByText('bis 07.10.2026')).toBeInTheDocument();
    });

    /** A tie is a rejection. */
    it('groups the open votes, the drafts and the ended votes by month', async () => {
      await start('/voting', {
        manager: true,
        pages: [
          page([
            item('o1'),
            item('d1', { status: 'draft', openedAt: null, createdAt: '2026-09-20T08:00:00Z' }),
            item('c1', {
              status: 'closed',
              result: 'passed',
              closedAt: '2026-09-12T16:00:00Z',
              myBallot: { cast: true, choice: null },
            }),
            item('c2', { status: 'closed', result: 'tie', closedAt: '2026-09-02T16:00:00Z' }),
            item('x1', { status: 'cancelled', closedAt: null, openedAt: '2026-08-02T16:00:00Z' }),
          ]),
        ],
      });
      const groups = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent?.trim());
      expect(groups).toEqual(['Offen', 'Entwürfe', 'September 2026', 'August 2026']);
      expect(screen.getByText('Entwurf')).toBeInTheDocument();
      expect(screen.getByText('Angenommen')).toBeInTheDocument();
      expect(screen.getByText('Abgelehnt')).toBeInTheDocument();
      expect(screen.getByText('Abgebrochen')).toBeInTheDocument();
      expect(screen.getByText('12.09.2026')).toBeInTheDocument();
      expect(screen.getByText('20.09.2026')).toBeInTheDocument();
    });

    it('shows the result of a closed election, not a rejection', async () => {
      await start('/voting', {
        pages: [page([item('e1', { status: 'closed', kind: 'election', result: 'elected' })])],
      });
      expect(screen.getByText('Gewählt')).toBeInTheDocument();
      expect(screen.queryByText('Abgelehnt')).not.toBeInTheDocument();
    });

    it('leaves out a time it cannot read', async () => {
      await start('/voting', {
        pages: [
          page([
            item('v1', { openedAt: null }),
            item('v2', { status: 'closed', closedAt: 'kaputt', result: 'rejected' }),
          ]),
        ],
      });
      expect(document.querySelectorAll('.vl__when')).toHaveLength(0);
    });
  });

  describe('polls', () => {
    /**
     * The poll is no decision, so its empty result reads no "Abgelehnt". The end is in the line
     * below the title, so the time is the start.
     */
    it('reads "Umfrage offen" and "Umfrage beendet"; a Gremium poll names its Gremium and its end', async () => {
      await start('/voting', {
        pages: [
          page([
            item('p1', {
              kind: 'poll',
              applicationId: null,
              gremiumName: 'STUPA',
              closesAt: '2026-10-30T11:00:00Z',
              openedAt: today(9, 5),
            }),
            item('p2', {
              kind: 'poll',
              status: 'closed',
              result: null,
              meetingId: 'm1',
              meetingTitle: '34. Sitzung',
              agendaPosition: 2,
              closedAt: '2026-09-12T16:00:00Z',
            }),
          ]),
        ],
      });
      expect(screen.getByText('Umfrage offen')).toBeInTheDocument();
      expect(screen.getByText('Umfrage beendet')).toBeInTheDocument();
      expect(screen.queryByText('Abgelehnt')).not.toBeInTheDocument();
      expect(screen.getByText(/^STUPA · bis Fr, 30\.10\., \d\d:00$/)).toBeInTheDocument();
      expect(screen.getByText('seit 09:05')).toBeInTheDocument();
      expect(screen.getByText('TOP 2 · 34. Sitzung')).toBeInTheDocument();
      expect(screen.getByText('Stimme offen')).toBeInTheDocument();
    });

    it('an Umlaufverfahren names its Gremium and its end (spec 000914)', async () => {
      await start('/voting', {
        pages: [
          page([
            item('c1', {
              kind: 'circular',
              applicationId: null,
              gremiumName: 'AStA',
              closesAt: '2026-10-30T11:00:00Z',
              openedAt: today(9, 5),
            }),
          ]),
        ],
      });
      expect(screen.getAllByText('Offen').length).toBeGreaterThan(0);
      expect(screen.getByText(/^AStA · bis Fr, 30\.10\., \d\d:00$/)).toBeInTheDocument();
    });

    it('an ended Gremium poll names only its Gremium', async () => {
      await start('/voting', {
        pages: [
          page([
            item('p1', {
              kind: 'poll',
              status: 'closed',
              gremiumName: 'STUPA',
              closesAt: '2026-09-30T11:00:00Z',
              closedAt: '2026-09-30T11:00:00Z',
            }),
          ]),
        ],
      });
      expect(screen.getByText('STUPA')).toBeInTheDocument();
    });

    it('filters by kind through the URL ("Art")', async () => {
      const { cmp, listVotes, router } = await start('/voting?kind=poll');
      expect(cmp.kindFilter()).toBe('poll');
      expect(listVotes).toHaveBeenCalledWith(expect.objectContaining({ kind: 'poll' }));
      expect(cmp.activeFilterCount()).toBe(1);
      expect(cmp.kindChipLabel()).toBe('Art: Umfrage');
      expect(cmp.kindOptions().map((o) => o.label)).toEqual([
        'Alle',
        'Beschluss',
        'Wahl',
        'Umfrage',
        'Umlaufverfahren',
      ]);
      const navigate = jest.spyOn(router, 'navigate');
      cmp.setKind('election');
      expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { kind: 'election' } }));
      cmp.setKind('');
      expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { kind: null } }));
    });

    it('ignores an unknown kind and labels the empty chip "Art"', async () => {
      const { cmp, listVotes } = await start('/voting?kind=lottery');
      expect(cmp.kindFilter()).toBe('');
      expect(cmp.kindChipLabel()).toBe('Art');
      expect(listVotes).toHaveBeenCalledWith(expect.objectContaining({ kind: undefined }));
    });

    it('offers "Neue Umfrage" only with vote.manage and opens the new poll', async () => {
      const member = await start('/voting');
      expect(member.cmp.canCreatePoll()).toBe(false);
      expect(screen.queryByRole('button', { name: 'Abstimmung anlegen' })).toBeNull();
      TestBed.resetTestingModule();
      const manager = await start('/voting', { manager: true });
      expect(screen.getByRole('button', { name: 'Abstimmung anlegen' })).toBeInTheDocument();
      const navigate = jest.spyOn(manager.router, 'navigate');
      manager.listVotes.mockClear();
      manager.cmp.pollDialog.set(false);
      manager.cmp.onPollCreated({ id: 'p9' } as never);
      expect(manager.cmp.pollDialog()).toBe(false);
      expect(manager.listVotes).toHaveBeenCalled();
      expect(navigate).toHaveBeenCalledWith(['/voting', 'p9'], expect.anything());
    });
  });

  describe('states', () => {
    /** (spec github.com/STUPA-MAKERS/ui-kit:000576): a toast and the empty placeholder, no rows. */
    it('shows an error toast and the face with the error text when the request fails', async () => {
      await start('/voting', { listError: true });
      expect(loadErrorToast()).toContain('Die Abstimmungen konnten nicht geladen werden.');
      expect(document.querySelector('app-empty-state')?.textContent).toContain(
        'Die Abstimmungen konnten nicht geladen werden.',
      );
      expect(screen.queryByRole('heading', { name: 'Keine Abstimmungen' })).toBeNull();
      expect(screen.queryByText(/offen$/)).not.toBeInTheDocument();
    });

    it('shows the empty state without votes', async () => {
      await start('/voting');
      expect(screen.getByRole('heading', { name: 'Keine Abstimmungen' })).toBeInTheDocument();
    });

    it('says that no vote matches while a filter is set', async () => {
      await start('/voting?q=xyz');
      expect(screen.getByText('Keine Abstimmung passt zu den Filtern.')).toBeInTheDocument();
    });

    it('counts and loads more pages', async () => {
      const { listVotes, settle } = await start('/voting', {
        pages: [page([item('v1')], 2), page([item('v2')], 2, 1)],
      });
      expect(screen.queryByText(/von 2 Abstimmungen/)).toBeNull();
      await userEvent.click(screen.getByRole('button', { name: 'Mehr laden' }));
      await settle();
      expect(listVotes).toHaveBeenLastCalledWith(expect.objectContaining({ offset: 1, limit: 30 }));
      expect(screen.queryByRole('button', { name: 'Mehr laden' })).not.toBeInTheDocument();
    });

    it('ignores a second load-more while one runs, and one without more rows', async () => {
      const { cmp, listVotes } = await start('/voting', { pages: [page([item('v1')], 1)] });
      listVotes.mockClear();
      cmp.loadMore();
      expect(listVotes).not.toHaveBeenCalled();
      cmp.total.set(5);
      cmp.loadingMore.set(true);
      cmp.loadMore();
      expect(listVotes).not.toHaveBeenCalled();
    });

    it('keeps the rows when a refresh fails', async () => {
      const { cmp, listVotes } = await start('/voting', { pages: [page([item('v1')])] });
      listVotes.mockReturnValue(throwError(() => new Error('boom')));
      cmp.refresh();
      expect(cmp.items()).toHaveLength(1);
      expect(cmp.error()).toBe(false);
    });

    it('keeps the old rows dimmed and inert while a filter loads, with a bar under the chips', async () => {
      const { cmp, listVotes, router, settle, harness } = await start('/voting', { pages: [page([item('v1')])] });
      const pending = new (await import('rxjs')).Subject<Page<VoteListItem>>();
      listVotes.mockReturnValueOnce(pending);
      await router.navigateByUrl('/voting?status=ended');
      await settle();
      const el = harness.routeNativeElement as HTMLElement;
      expect(cmp.reloading()).toBe(true);
      expect(cmp.loading()).toBe(false);
      expect(el.querySelector('.vl__groups')).toHaveClass('skel-stale');
      expect(el.querySelector('.vl__groups')).toHaveAttribute('inert');
      expect(el.querySelector('.skel-progress')).not.toBeNull();
      expect(el.querySelector('app-skeleton')).toBeNull();
      pending.next(page([item('v2')]));
      harness.detectChanges();
      expect(cmp.reloading()).toBe(false);
      expect(el.querySelector('.vl__groups')).not.toHaveClass('skel-stale');
      expect(el.querySelector('.skel-progress')).toBeNull();
    });

    it('drops the late answer of an older request', async () => {
      const { cmp, listVotes, router, settle } = await start('/voting', { pages: [page([item('v1')])] });
      const late = new (await import('rxjs')).Subject<Page<VoteListItem>>();
      listVotes.mockReturnValueOnce(late);
      cmp.refresh();
      await router.navigateByUrl('/voting?status=open');
      await settle();
      late.next(page([item('late')]));
      expect(cmp.items().map((i) => i.id)).toEqual(['v1']);
    });
  });

  describe('filters', () => {
    /** A gremium that the person is not in shows its id until a row names it. */
    it('reads the filters from the URL and sends them', async () => {
      const { listVotes, cmp } = await start('/voting?status=ended&committee=g2&q=Haushalt');
      expect(listVotes).toHaveBeenCalledWith({
        status: ['closed', 'cancelled'],
        gremiumId: 'g2',
        q: 'Haushalt',
        cancelledReason: 'objection',
        limit: 30,
        offset: 0,
      });
      expect(cmp.activeFilterCount()).toBe(3);
      expect(cmp.gremiumChipLabel()).toBe('Gremium: g2');
    });

    it('ignores an unknown status and asks for the objections among the cancelled votes', async () => {
      const { listVotes, cmp } = await start('/voting?status=running');
      expect(cmp.statusFilter()).toBe('');
      expect(listVotes).toHaveBeenCalledWith(
        expect.objectContaining({
          status: ['open', 'closed', 'cancelled'],
          cancelledReason: 'objection',
        }),
      );
    });

    /** An emptied field shows the whole list at once. */
    it('searches by itself after a short pause', async () => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { cmp, router } = await start('/voting');
        const navigate = jest.spyOn(router, 'navigate');
        cmp.search.set('Haus');
        cmp.search.set('Haushalt ');
        jest.advanceTimersByTime(LIVE_SEARCH_DEBOUNCE_MS);
        expect(navigate).toHaveBeenCalledTimes(1);
        expect(navigate).toHaveBeenCalledWith([], expect.objectContaining({ queryParams: { q: 'Haushalt' } }));
        cmp.search.set('  ');
        expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { q: null } }));
      } finally {
        jest.useRealTimers();
      }
    });

    it('sets the status and the gremium through the URL and resets them', async () => {
      const { cmp, router } = await start('/voting', {
        gremien: [
          { id: 'g2', name: 'Haushaltsausschuss' },
          { id: 'g1', name: 'Studierendenparlament' },
        ],
      });
      const navigate = jest.spyOn(router, 'navigate');
      cmp.setStatus('open');
      expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { status: 'open' } }));
      cmp.setStatus('');
      expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { status: null } }));
      cmp.setGremium('g2');
      expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { committee: 'g2' } }));
      cmp.setGremium('');
      expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { committee: null } }));
      cmp.search.set('xy');
      cmp.reset();
      expect(navigate).toHaveBeenLastCalledWith(
        [],
        expect.objectContaining({ queryParams: { q: null, status: null, committee: null, kind: null } }),
      );
      expect(cmp.search.text()).toBe('');
    });

    it('offers the gremien of the person and of the rows, by name', async () => {
      const { cmp } = await start('/voting', {
        pages: [page([item('v1', { gremiumId: 'g3', gremiumName: 'Fachschaft' }), item('v2')])],
      });
      expect(cmp.gremiumOptions().map((o) => o.label)).toEqual([
        'Alle',
        'Fachschaft',
        'Studierendenparlament',
      ]);
      expect(cmp.showGremiumChip()).toBe(true);
      expect(screen.getByRole('button', { name: /Gremium/ })).toBeInTheDocument();
    });

    it('hides the gremium chip without a choice', async () => {
      const { cmp } = await start('/voting', { pages: [page([item('v1')])] });
      expect(cmp.showGremiumChip()).toBe(false);
    });

    it('offers the drafts only to a manager', async () => {
      const member = await start('/voting');
      expect(member.cmp.statusOptions().map((o) => o.value)).toEqual(['', 'open', 'ended']);
      TestBed.resetTestingModule();
      const manager = await start('/voting?status=draft', { manager: true });
      expect(manager.cmp.statusOptions().map((o) => o.value)).toEqual(['', 'open', 'ended', 'draft']);
      expect(manager.cmp.statusChipLabel()).toBe('Status: Entwürfe');
      expect(manager.listVotes).toHaveBeenCalledWith(expect.objectContaining({ status: ['draft'] }));
    });

    it('drops a draft filter of the URL for a member', async () => {
      const { cmp, listVotes } = await start('/voting?status=draft');
      expect(cmp.statusFilter()).toBe('');
      expect(cmp.statusChipLabel()).toBe('Status');
      expect(listVotes).toHaveBeenCalledWith(
        expect.objectContaining({
          status: ['open', 'closed', 'cancelled'],
          cancelledReason: 'objection',
        }),
      );
    });

    /** A member has no draft option, so the chip shows the raw value. */
    it('labels the status chip by its value', async () => {
      const { cmp } = await start('/voting?status=open');
      expect(cmp.statusChipLabel()).toBe('Status: Offen');
      cmp.statusFilter.set('draft');
      expect(cmp.statusChipLabel()).toBe('Status: draft');
      cmp.statusFilter.set('');
      expect(cmp.statusChipLabel()).toBe('Status');
      cmp.gremiumId.set('');
      expect(cmp.gremiumChipLabel()).toBe('Gremium');
    });
  });

  describe('selection', () => {
    it('opens a deep link /voting/:id in the detail pane and marks the row', async () => {
      const { cmp } = await start('/voting/v1', { pages: [page([item('v1'), item('v2')])] });
      expect(cmp.selectedId()).toBe('v1');
      expect(screen.getByText('detail')).toBeInTheDocument();
      const link = (name: string) => screen.getByRole('link', { name, hidden: true });
      expect(link('Frage v1?')).toHaveAttribute('aria-current', 'true');
    });

    it('"Zur Liste" goes back to /voting and keeps the filters', async () => {
      const { router, settle } = await start('/voting/v1?status=open', {
        pages: [page([item('v1')])],
      });
      await userEvent.click(screen.getByRole('button', { name: 'Zur Liste' }));
      await settle();
      expect(router.url).toBe('/voting?status=open');
    });

    it('the none pane asks to open a vote while votes exist, else shows the empty state', async () => {
      await start('/voting', { pages: [page([item('v1')])] });
      expect(screen.getByRole('heading', { name: 'Keine Abstimmung geöffnet', hidden: true })).toBeInTheDocument();
    });

    it('reloads the list after a cast and removes a deleted vote', async () => {
      const { pageService, listVotes, cmp } = await start('/voting', {
        pages: [page([item('v1'), item('v2')])],
      });
      listVotes.mockClear();
      pageService.notify({ id: 'v1', kind: 'cast' });
      expect(listVotes).toHaveBeenCalledWith(expect.objectContaining({ offset: 0, limit: 30 }));
      listVotes.mockClear();
      pageService.notify({ id: 'v2', kind: 'deleted' });
      expect(listVotes).not.toHaveBeenCalled();
      expect(cmp.items().map((i) => i.id)).toEqual(['v1']);
      expect(cmp.total()).toBe(1);
      pageService.notify({ id: 'gone', kind: 'deleted' });
      expect(cmp.total()).toBe(1);
    });

    it('asks for at most the server limit on a refresh', async () => {
      const many = Array.from({ length: VOTE_MAX_LIMIT + 30 }, (_, i) => item(`v${i}`));
      const { cmp, listVotes } = await start('/voting', { pages: [page(many, 400)] });
      listVotes.mockClear();
      cmp.refresh();
      expect(listVotes).toHaveBeenCalledWith(
        expect.objectContaining({ offset: 0, limit: VOTE_MAX_LIMIT }),
      );
    });

    it('reloads from the start when a refresh comes before any row', async () => {
      const { cmp, listVotes } = await start('/voting');
      listVotes.mockClear();
      cmp.refresh();
      expect(listVotes).toHaveBeenCalledWith(expect.objectContaining({ offset: 0, limit: 30 }));
    });

    /** (spec github.com/STUPA-MAKERS/ui-kit:000674): the vote detail has the detail bar of the layout like every other detail. */
    it('phone: the layout shows its detail bar with "Zur Liste"', async () => {
      const restore = matchMediaQueries(MEDIA.phone);
      try {
        await start('/voting/v1', { pages: [page([item('v1')])] });
        expect(screen.getByRole('button', { name: 'Zur Liste' })).toBeInTheDocument();
      } finally {
        restore();
      }
    });
  });

  describe('side by side', () => {
    let restore: () => void;
    beforeEach(() => (restore = matchMediaQueries(MEDIA.wide)));
    afterEach(() => restore());

    it('is a pane page and opens no vote by itself on the load (spec github.com/STUPA-MAKERS/ui-kit:000664)', async () => {
      const { cmp, router, settle, harness, pageService } = await start('/voting', {
        pages: [page([item('v1'), item('v2')])],
      });
      await settle();
      expect(cmp.split()).toBe(true);
      expect(pageService.split()).toBe(true);
      expect(harness.routeNativeElement?.parentElement?.querySelector('app-voting')).toHaveClass('pane-page');
      expect(router.url).toBe('/voting');
      expect(screen.getByRole('heading', { name: 'Keine Abstimmung geöffnet' })).toBeInTheDocument();
    });

    it('opens nothing when the list changes after the load', async () => {
      const { router, settle, cmp } = await start('/voting', {
        pages: [page([item('c1', { status: 'closed', result: 'passed' })])],
      });
      await settle();
      expect(router.url).toBe('/voting');
      cmp.items.set([item('v9')]);
      await settle();
      expect(router.url).toBe('/voting');
    });

    it('shows the short empty text in the list and the empty state in the detail', async () => {
      await start('/voting');
      expect(screen.getAllByText('Keine Abstimmungen').length).toBeGreaterThan(0);
      expect(screen.getByRole('heading', { name: 'Keine Abstimmungen' })).toBeInTheDocument();
    });
  });

  describe('live', () => {
    it('follows the running meetings and the meetings of the open votes', async () => {
      const { live, listMeetingsTimeline } = await start('/voting', {
        live: [
          { id: 'm1', status: 'live' },
          { id: 'm2', status: 'planned' },
        ],
        pages: [
          page([
            item('v1', { meetingId: 'm3' }),
            item('c1', { status: 'closed', meetingId: 'm4', result: 'passed' }),
          ]),
        ],
      });
      expect(listMeetingsTimeline).toHaveBeenCalledWith(
        expect.objectContaining({ direction: 'upcoming', cursor: null }),
      );
      expect(live.open.mock.calls.map((c) => c[0]).sort()).toEqual(['m1', 'm3']);
    });

    it('keeps the page when the timeline fails', async () => {
      const { live } = await start('/voting', { timelineError: true });
      expect(live.open).not.toHaveBeenCalled();
    });

    /** The same state again (a replay of the same vote) is no event. */
    it('reloads on a vote that opens, closes or is cancelled, once per burst', async () => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, listVotes, harness } = await start('/voting', { live: [{ id: 'm1', status: 'live' }] });
        const s = sessions.get('m1')!;
        listVotes.mockClear();
        s.openVote.set(opened('v7'));
        harness.detectChanges();
        s.result.set({ type: 'vote_closed', voteId: 'v7', result: 'passed', counts: {} });
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(listVotes).toHaveBeenCalledTimes(1);
        listVotes.mockClear();
        s.result.set({ type: 'vote_closed', voteId: 'v7', result: 'passed', counts: {} });
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(listVotes).not.toHaveBeenCalled();
      } finally {
        jest.useRealTimers();
      }
    });

    it('side by side with no vote open, opens the vote that just opened', async () => {
      const restore = matchMediaQueries(MEDIA.wide);
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness, router } = await start('/voting', {
          live: [{ id: 'm1', status: 'live' }],
        });
        const navigate = jest.spyOn(router, 'navigate');
        sessions.get('m1')!.openVote.set(opened('v7'));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(navigate).toHaveBeenCalledWith(['/voting', 'v7'], {
          queryParamsHandling: 'preserve',
          replaceUrl: false,
        });
      } finally {
        jest.useRealTimers();
        restore();
      }
    });

    it('one pane at a time, opens the vote that just opened from the list', async () => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness, router, cmp } = await start('/voting', {
          live: [{ id: 'm1', status: 'live' }],
        });
        expect(cmp.split()).toBe(false);
        const navigate = jest.spyOn(router, 'navigate');
        sessions.get('m1')!.openVote.set(opened('v7'));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(navigate).toHaveBeenCalledWith(['/voting', 'v7'], {
          queryParamsHandling: 'preserve',
          replaceUrl: false,
        });
      } finally {
        jest.useRealTimers();
      }
    });

    /** Spec 000518: the list reads out a vote that opened, with its TOP from the row. */
    it.each([
      ['with the TOP of its row', [item('v7', { meetingTitle: '34. Sitzung', agendaPosition: 2 })], { question: 'Haushalt' }, /^Abstimmung geöffnet: Haushalt – 34\. Sitzung.*2/],
      ['with the meeting of its row', [item('v7', { meetingTitle: '34. Sitzung' })], { question: 'Haushalt' }, /^Abstimmung geöffnet: Haushalt – 34\. Sitzung$/],
      ['without a row or a question', [], {}, /^Abstimmung geöffnet: Abstimmung$/],
    ])('announces a vote that opened %s', async (_name, items, fresh, text) => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness } = await start('/voting', {
          live: [{ id: 'm1', status: 'live' }],
          pages: [page(items)],
          fresh: { canCast: false, ...fresh },
        });
        const say = jest.spyOn(TestBed.inject(Announcer), 'announce');
        sessions.get('m1')!.openVote.set(opened('v7'));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(say).toHaveBeenCalledWith(expect.stringMatching(text));
      } finally {
        jest.useRealTimers();
      }
    });

    it('leaves the vote in the detail to the detail', async () => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness } = await start('/voting/v7', {
          live: [{ id: 'm1', status: 'live' }],
          pages: [page([item('v7')])],
          fresh: { canCast: false },
        });
        const say = jest.spyOn(TestBed.inject(Announcer), 'announce');
        sessions.get('m1')!.openVote.set(opened('v7'));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(say).not.toHaveBeenCalled();
      } finally {
        jest.useRealTimers();
      }
    });

    describe('with an ended vote of the meeting in the detail', () => {
      const closedA = item('a', { status: 'closed', result: 'passed', meetingId: 'm1' });

      async function openB(
        url: string,
        items: VoteListItem[],
        before?: (s: FakeSession, pageService: VotingPageService) => void,
      ) {
        const ctx = await start(url, { live: [{ id: 'm1', status: 'live' }], pages: [page(items)] });
        const navigate = jest.spyOn(ctx.router, 'navigate');
        const s = ctx.sessions.get('m1')!;
        before?.(s, ctx.pageService);
        s.openVote.set(opened('b'));
        ctx.harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        return { ...ctx, navigate };
      }
      const toB = ['/voting', 'b'];
      const replace = { queryParamsHandling: 'preserve', replaceUrl: true };

      beforeEach(() => jest.useFakeTimers({ doNotFake: ['Date'] }));
      afterEach(() => jest.useRealTimers());

      it('replaces the ended vote with the vote that just opened', async () => {
        const { navigate } = await openB('/voting/a', [closedA]);
        expect(navigate).toHaveBeenCalledWith(toB, replace);
      });

      it('reads the shown vote of the detail when the list does not hold it', async () => {
        const unknown = await openB('/voting/a', []);
        expect(unknown.navigate).not.toHaveBeenCalled();
        TestBed.resetTestingModule();
        const { navigate } = await openB('/voting/a', [], (_s, pageService) =>
          pageService.shown.set({ id: 'a', meetingId: 'm1', status: 'cancelled' }),
        );
        expect(navigate).toHaveBeenCalledWith(toB, replace);
      });

      it('follows a close and an open in one burst', async () => {
        const openA = item('a', { meetingId: 'm1' });
        const { navigate } = await openB('/voting/a', [openA], (s) =>
          s.result.set({ type: 'vote_closed', voteId: 'a', result: 'passed', counts: {} }),
        );
        expect(navigate).toHaveBeenCalledWith(toB, replace);
      });

      it('keeps an open vote, a draft, a vote of another meeting and the new vote itself', async () => {
        const cases: [string, VoteListItem[]][] = [
          ['/voting/a', [item('a', { meetingId: 'm1' })]],
          ['/voting/a', [item('a', { status: 'draft', meetingId: 'm1' })]],
          ['/voting/a', [item('a', { status: 'closed', result: 'passed', meetingId: 'm2' })]],
          ['/voting/b', [closedA]],
        ];
        for (const [url, items] of cases) {
          TestBed.resetTestingModule();
          const { navigate } = await openB(url, items);
          expect(navigate).not.toHaveBeenCalled();
        }
      });
    });

    /**
     * The first row is closed, so the first load opens nothing by itself. The list still loads
     * again; only the detail stays. A reconnect replays the same vote, which is no event at all.
     */
    it('does not open the vote that a connect replays, but a vote that opens after it', async () => {
      const restore = matchMediaQueries(MEDIA.wide);
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness, router, listVotes } = await start('/voting', {
          live: [{ id: 'm1', status: 'live' }],
          pages: [page([item('c1', { status: 'closed', result: 'passed' })])],
        });
        const navigate = jest.spyOn(router, 'navigate');
        const s = sessions.get('m1')!;
        listVotes.mockClear();
        s.openVote.set(opened('v7', true));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(listVotes).toHaveBeenCalledTimes(1);
        expect(navigate).not.toHaveBeenCalled();
        s.openVote.set(opened('v7', true));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(navigate).not.toHaveBeenCalled();
        s.openVote.set(opened('v8'));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(navigate).toHaveBeenCalledWith(['/voting', 'v8'], {
          queryParamsHandling: 'preserve',
          replaceUrl: false,
        });
      } finally {
        jest.useRealTimers();
        restore();
      }
    });

    /**
     * The setup is the one-pane layout, the ended votes only, and a live meeting with an open vote
     * that the filter hides. A vote that opens now still opens, with the filters kept.
     */
    it('keeps a filtered list when a connect replays a vote that the filter hides', async () => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        for (const url of ['/voting?status=ended', '/voting?committee=g2', '/voting?q=Mensa']) {
          TestBed.resetTestingModule();
          const { sessions, harness, router } = await start(url, {
            live: [{ id: 'm1', status: 'live' }],
            pages: [page([item('c1', { status: 'closed', result: 'passed' })])],
          });
          const navigate = jest.spyOn(router, 'navigate');
          const s = sessions.get('m1')!;
          s.openVote.set(opened('v7', true));
          harness.detectChanges();
          jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
          expect(navigate).not.toHaveBeenCalled();
          s.openVote.set(opened('v8'));
          harness.detectChanges();
          jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
          expect(navigate).toHaveBeenCalledWith(['/voting', 'v8'], {
            queryParamsHandling: 'preserve',
            replaceUrl: false,
          });
        }
      } finally {
        jest.useRealTimers();
      }
    });

    it('opens nothing that opened while the first rows were on their way', async () => {
      const restore = matchMediaQueries(MEDIA.wide);
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness, router, cmp } = await start('/voting', {
          live: [{ id: 'm1', status: 'live' }],
          pages: [page([item('c1', { status: 'closed', result: 'passed' })])],
        });
        const navigate = jest.spyOn(router, 'navigate');
        cmp.loading.set(true);
        sessions.get('m1')!.openVote.set(opened('v7'));
        harness.detectChanges();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(navigate).not.toHaveBeenCalled();
      } finally {
        jest.useRealTimers();
        restore();
      }
    });

    describe('opens a new vote by itself only with a ballot to cast', () => {
      const back = () => document.dispatchEvent(new Event('visibilitychange'));
      const closed = item('c1', { status: 'closed', result: 'passed' });
      const at = (id: string) => [['/voting', id], { queryParamsHandling: 'preserve', replaceUrl: false }];

      it.each([
        ['without a voting right', { canCast: false }],
        ['after an own ballot', { myBallot: { cast: true, choice: null } }],
        ['when the vote cannot be read', 'error' as const],
      ])('keeps the list %s (channel)', async (_name, fresh) => {
        jest.useFakeTimers({ doNotFake: ['Date'] });
        try {
          const { sessions, harness, router, getVote } = await start('/voting', {
            live: [{ id: 'm1', status: 'live' }],
            fresh,
          });
          const navigate = jest.spyOn(router, 'navigate');
          sessions.get('m1')!.openVote.set(opened('v7'));
          harness.detectChanges();
          jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
          expect(getVote).toHaveBeenCalledWith('v7', { quiet: true });
          expect(navigate).not.toHaveBeenCalled();
        } finally {
          jest.useRealTimers();
        }
      });

      it('opens a poll of a Gremium that a refresh finds, once', async () => {
        const poll = item('p1', { kind: 'poll', applicationId: null });
        const { router, listVotes } = await start('/voting', {
          pages: [page([closed]), page([poll, closed])],
        });
        const navigate = jest.spyOn(router, 'navigate');
        back();
        expect(navigate).toHaveBeenCalledWith(...at('p1'));
        expect(listVotes).toHaveBeenCalledTimes(2);
        navigate.mockClear();
        back();
        expect(navigate).not.toHaveBeenCalled();
      });

      it.each([
        ['without a voting right', { canCast: false }],
        ['after an own ballot', { myBallot: { cast: true, choice: null } }],
      ])('keeps the list %s (refresh)', async (_name, over) => {
        const { router } = await start('/voting', {
          pages: [page([closed]), page([item('p1', over), closed])],
        });
        const navigate = jest.spyOn(router, 'navigate');
        back();
        expect(navigate).not.toHaveBeenCalled();
      });

      it('takes a filter change as a new start, not as new votes', async () => {
        const { router, settle } = await start('/voting?status=ended', {
          pages: [page([closed]), page([item('o1'), closed])],
        });
        const navigate = jest.spyOn(router, 'navigate');
        await router.navigateByUrl('/voting');
        await settle();
        expect(navigate).not.toHaveBeenCalledWith(...at('o1'));
      });

      it('opens a vote that both the channel and the refresh report only once', async () => {
        jest.useFakeTimers({ doNotFake: ['Date'] });
        try {
          const { sessions, harness, router } = await start('/voting', {
            live: [{ id: 'm1', status: 'live' }],
            pages: [page([closed]), page([item('v7', { meetingId: 'm1' }), closed])],
          });
          const navigate = jest.spyOn(router, 'navigate').mockResolvedValue(true);
          sessions.get('m1')!.openVote.set(opened('v7'));
          harness.detectChanges();
          jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
          expect(navigate).toHaveBeenCalledTimes(1);
          expect(navigate).toHaveBeenCalledWith(...at('v7'));
        } finally {
          jest.useRealTimers();
        }
      });

      it('keeps an ended vote in the detail for a new vote without a meeting', async () => {
        const { router } = await start('/voting/c1', {
          pages: [page([closed]), page([item('p1', { kind: 'poll' }), closed])],
        });
        const navigate = jest.spyOn(router, 'navigate');
        back();
        expect(navigate).not.toHaveBeenCalled();
      });
    });

    describe('self-update', () => {
      const back = () => document.dispatchEvent(new Event('visibilitychange'));
      afterEach(() =>
        Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true }),
      );

      it('reads the rows again and follows a meeting that started since, when the tab comes back', async () => {
        const { listVotes, listMeetingsTimeline, live } = await start('/voting', {
          pages: [page([item('v1')])],
        });
        expect(live.open).not.toHaveBeenCalled();
        listVotes.mockClear();
        listMeetingsTimeline.mockReturnValue(
          of({ items: [{ id: 'm9', status: 'live' }] as Meeting[], nextCursor: null }),
        );
        back();
        expect(listVotes).toHaveBeenCalledWith(expect.objectContaining({ offset: 0, limit: 30 }));
        expect(live.open).toHaveBeenCalledWith('m9');
      });

      it('reads every VOTE_POLL_MS while the tab is visible', async () => {
        jest.useFakeTimers({ doNotFake: ['Date'] });
        try {
          const { listVotes } = await start('/voting', { pages: [page([item('v1')])] });
          listVotes.mockClear();
          jest.advanceTimersByTime(VOTE_POLL_MS);
          expect(listVotes).toHaveBeenCalledTimes(1);
        } finally {
          jest.useRealTimers();
        }
      });

      it('reads nothing while the tab is hidden', async () => {
        const { listVotes } = await start('/voting', { pages: [page([item('v1')])] });
        listVotes.mockClear();
        Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true });
        back();
        expect(listVotes).not.toHaveBeenCalled();
      });

      it('does not interrupt a load that runs', async () => {
        const { cmp, listVotes } = await start('/voting', { pages: [page([item('v1')], 5)] });
        listVotes.mockReturnValue(NEVER);
        cmp.loadMore();
        listVotes.mockClear();
        back();
        expect(listVotes).not.toHaveBeenCalled();
        cmp.loadingMore.set(false);
        cmp.reloading.set(true);
        back();
        expect(listVotes).not.toHaveBeenCalled();
        cmp.reloading.set(false);
        cmp.loading.set(true);
        back();
        expect(listVotes).not.toHaveBeenCalled();
      });
    });

    it('clears its timers when the page goes away', async () => {
      jest.useFakeTimers({ doNotFake: ['Date'] });
      try {
        const { sessions, harness, cmp, listVotes } = await start('/voting', {
          live: [{ id: 'm1', status: 'live' }],
        });
        sessions.get('m1')!.openVote.set(opened('v7'));
        harness.detectChanges();
        listVotes.mockClear();
        cmp.ngOnDestroy();
        jest.advanceTimersByTime(VOTE_LIVE_DEBOUNCE);
        expect(listVotes).not.toHaveBeenCalled();
      } finally {
        jest.useRealTimers();
      }
    });
  });

  it('searches at once on Enter and clears with ×', async () => {
    const { cmp, router } = await start('/voting');
    const navigate = jest.spyOn(router, 'navigate');
    const field = screen.getByRole('searchbox');
    await userEvent.type(field, 'Haus{Enter}');
    expect(navigate).toHaveBeenLastCalledWith([], expect.objectContaining({ queryParams: { q: 'Haus' } }));
    expect(cmp.search.text()).toBe('Haus');
  });

  it('resets without a pending search', async () => {
    const { cmp, router } = await start('/voting?status=open');
    const navigate = jest.spyOn(router, 'navigate');
    cmp.reset();
    expect(navigate).toHaveBeenCalledWith([], expect.objectContaining({
      queryParams: { q: null, status: null, committee: null, kind: null },
    }));
  });

  it('drops the late failure of an older request', async () => {
    const { Subject } = await import('rxjs');
    const { cmp, listVotes } = await start('/voting', { pages: [page([item('v1')])] });
    const late = new Subject<Page<VoteListItem>>();
    listVotes.mockReturnValueOnce(late);
    cmp.refresh();
    cmp.refresh();
    late.error(new Error('boom'));
    expect(cmp.error()).toBe(false);
    expect(cmp.items().map((i) => i.id)).toEqual(['v1']);
  });

  /** Without child routes the filters navigate relative to the page itself. */
  it('reads the next page of the timeline to find the live meetings', async () => {
    const listMeetingsTimeline = jest
      .fn()
      .mockReturnValueOnce(of({ items: [{ id: 'm1', status: 'planned' }], nextCursor: 'c2' }))
      .mockReturnValueOnce(of({ items: [{ id: 'm2', status: 'live' }], nextCursor: null }));
    const live = { open: jest.fn(() => fakeSession()) };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'voting', component: VotingComponent }]),
        { provide: ApiClient, useValue: { listVotes: () => of(page([])), listMeetingsTimeline } },
        {
          provide: AuthService,
          useValue: { gremien: signal([]), isAdmin: signal(false), canInAnyGremium: () => false },
        },
        { provide: LiveVoteService, useValue: live },
      ],
    });
    const harness = await RouterTestingHarness.create();
    const cmp = await harness.navigateByUrl('/voting', VotingComponent);
    expect(listMeetingsTimeline).toHaveBeenLastCalledWith(expect.objectContaining({ cursor: 'c2' }));
    expect(live.open).toHaveBeenCalledWith('m2');
    cmp.setStatus('open');
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/voting?status=open');
  });

  it('closes the live channels with the page', async () => {
    const { sessions, harness } = await start('/voting', { live: [{ id: 'm1', status: 'live' }] });
    harness.fixture.destroy();
    expect(sessions.get('m1')!.close).toHaveBeenCalled();
  });

  it('marks the rows of a list one pane at a time as a row group', async () => {
    await start('/voting', { pages: [page([item('v1')])] });
    const list = screen.getByRole('list');
    expect(list).toHaveClass('rowgroup');
    expect(within(list).getAllByRole('listitem')).toHaveLength(1);
  });
});
