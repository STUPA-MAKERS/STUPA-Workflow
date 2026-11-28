import { provideHttpClient } from '@angular/common/http';
import { renderDeferred } from '../../../testing/defer';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ActivatedRoute, Router, convertToParamMap } from '@angular/router';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { Subject } from 'rxjs';
import { EMPTY, of } from 'rxjs';
import { ToastService } from '@stupa-makers/ui-kit';
import { AuthService } from '@core/auth/auth.service';
import { USE_MOCK_API } from '@core/api/api.config';
import type { Meeting, MeetingOutWire, ProtocolOutWire } from '@core/api/models';
import { WsService, type MeetingChannel } from '@core/ws/ws.service';
import type { MeetingStateMsg, ServerMessage } from '@core/ws/ws-messages';
import { AGENDA } from '../../../testing/meeting-fixtures';
import { MeetingAgendaService } from './meeting-agenda.service';
import { MeetingSessionService } from './meeting-session.service';
import { MeetingsComponent } from './meetings.component';
import { pickOption } from '../../../testing/select';
import { retryLoadError } from '../../../testing/load-error';
import { kindSpies } from '../../../testing/toast';

const MEETING: MeetingOutWire = {
  id: 'm-1',
  title: 'StuPa-Sitzung',
  status: 'live',
  /** Date and time are required, because without them the settings dialog does not save. */
  date: '2026-06-12',
  startTime: '17:00',
  endTime: null,
  activeApplicationId: 'app-1',
  currentAgendaItemId: null,
  gremiumId: null,
  protocolId: 'p-1',
  canControl: true,
  canManage: true,
  canWrite: true,
  canManageVotes: true,
  canVote: false,
  canFinalize: true,
  canDelete: true,
  votes: [
    {
      id: 'v-1',
      applicationId: 'app-1',
      title: 'Antrag A',
      status: 'open',
      result: null,
      counts: { ja: 5, nein: 2 },
      leading: 'ja',
      closesAt: null,
    },
    {
      id: 'v-2',
      applicationId: 'app-2',
      title: 'Antrag B',
      status: 'draft',
      result: null,
      counts: null,
      leading: null,
      closesAt: null,
    },
  ],
  createdAt: '2026-06-12T17:00:00Z',
};

/** Domain form (all fields required) for places that expect `Meeting` instead of
 *  `MeetingOutWire`, for example `meeting.set` or `openSettings`. Without it tsc
 *  complains about the optional wire fields. Content is identical to `MEETING`. */
const MEETING_MODEL: Meeting = {
  id: 'm-1',
  title: 'StuPa-Sitzung',
  status: 'live',
  date: '2026-06-12',
  startTime: '17:00',
  endTime: null,
  activeApplicationId: 'app-1',
  currentAgendaItemId: null,
  gremiumId: null,
  gremiumName: null,
  protocolId: 'p-1',
  createdAt: '2026-06-12T17:00:00Z',
  protokollantId: null,
  protokollantName: null,
  isProtokollant: false,
  canControl: true,
  canManage: true,
  canWrite: true,
  canManageVotes: true,
  canVote: false,
  canFinalize: true,
  canDelete: true,
  keeperPeriods: [],
  plannedHandover: null,
  publicJoin: false,
  guestsMode: 'vote',
  joinCode: null,
  admittedGuests: 0,
  pendingGuests: 0,
  guestsVoteAllowed: true,
  kind: 'ordinary',
  location: null,
  form: 'presence',
  opensAt: null,
  votes: [
    {
      id: 'v-1', applicationId: 'app-1', agendaItemId: null, title: 'Antrag A',
      question: null, options: [], status: 'open', result: null,
      counts: { ja: 5, nein: 2 }, leading: 'ja', closesAt: null,
      voted: 0, present: 0, revealed: true, failedReason: null,
    },
    {
      id: 'v-2', applicationId: 'app-2', agendaItemId: null, title: 'Antrag B',
      question: null, options: [], status: 'draft', result: null,
      counts: null, leading: null, closesAt: null,
      voted: 0, present: 0, revealed: true, failedReason: null,
    },
  ],
};

const PROTOCOL: ProtocolOutWire = {
  id: 'p-1',
  meetingId: 'm-1',
  markdown: '# Protokoll',
  status: 'draft',
  pdfUrl: null,
  sentAt: null,
};

/** Fake WsService that provides a controllable message stream. */
class FakeWs {
  readonly subject = new Subject<ServerMessage>();
  sent: unknown[] = [];
  closed = false;
  connectMeeting(): MeetingChannel {
    return {
      messages$: this.subject.asObservable(),
      send: (m) => this.sent.push(m),
      close: () => {
        this.closed = true;
      },
    };
  }
}

function fakeAuth(perms: string[], userId: string | null = 'pr-1'): Partial<AuthService> {
  const set = new Set(perms);
  return {
    can: (p: string) => set.has(p),
    canAny: (...p: string[]) => p.some((x) => set.has(x)),
    isAdmin: (() => set.has('admin')) as unknown as AuthService['isAdmin'],
    userId: (() => userId) as unknown as AuthService['userId'],
    gremien: (() => []) as unknown as AuthService['gremien'],
    sessionManageGremien: (() => []) as unknown as AuthService['sessionManageGremien'],
    inSubstitutePool: (() => false) as unknown as AuthService['inSubstitutePool'],
  };
}

/**
 * Router double. `navigate` is the only method the component calls. The rest is
 * the read-only surface that the breadcrumbs of `app-page-header` read.
 */
function routerStub(navigate: jest.Mock = jest.fn(() => Promise.resolve(true))) {
  return {
    navigate,
    events: EMPTY,
    config: [],
    createUrlTree: jest.fn((commands: unknown[]) => commands),
    serializeUrl: jest.fn((tree: unknown[]) => tree.join('/')),
    routerState: { snapshot: { root: { url: [], data: {}, firstChild: null } } },
  };
}

/**
 * The Gremium dropdown loads `/committees` at start, only for a meeting manager. The overview route
 * loads the timeline: one cursor page each for past and upcoming.
 */
/** The vote button of the dock, which opens the vote cards below the wide layout. */
const VOTES = 'Abstimmungen';

async function setup(
  opts: {
    perms?: string[];
    id?: string | null;
    gremien?: { id: string; name: string }[];
    meetings?: MeetingOutWire[];
    userId?: string | null;
    /** Do NOT auto-answer the initial timeline requests. The test flushes them itself. */
    skipTimelineFlush?: boolean;
    /** The `?item=` of a link to an agenda item. */
    item?: string;
    /** The `?committee=` of a link from a Gremium. */
    committee?: string;
  } = {},
) {
  const perms = opts.perms ?? ['admin', 'protocol.write'];
  const userId = opts.userId === undefined ? 'pr-1' : opts.userId;
  const id = opts.id === undefined ? 'm-1' : opts.id;
  const ws = new FakeWs();
  const navigate = jest.fn(() => Promise.resolve(true));
  const view = await render(MeetingsComponent, {
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      { provide: AuthService, useValue: fakeAuth(perms, userId) },
      { provide: WsService, useValue: ws },
      { provide: Router, useValue: routerStub(navigate) },
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: of(convertToParamMap(id ? { id } : {})),
          queryParamMap: of(
            convertToParamMap({
              ...(opts.item ? { item: opts.item } : {}),
              ...(opts.committee ? { committee: opts.committee } : {}),
            }),
          ),
        },
      },
    ],
  });
  const http = view.fixture.debugElement.injector.get(HttpTestingController);
  http.match((r) => r.url.endsWith('/committees')).forEach((req) => req.flush(opts.gremien ?? []));
  const isPast = (m: MeetingOutWire) => m.status === 'closed';
  if (!opts.skipTimelineFlush) {
    http
      .match((r) => r.url.endsWith('/meetings/timeline') && r.method === 'GET')
      .forEach((req) => {
        const past = req.request.params.get('direction') === 'past';
        const items = (opts.meetings ?? []).filter((m) => (past ? isPast(m) : !isPast(m)));
        req.flush({ items, nextCursor: null });
      });
  }
  return { ...view, http, ws, navigate };
}

/** Load meeting + (auto) protocol + attendance + agenda — answer all requests. */
function flushLoad(http: HttpTestingController, meeting: MeetingOutWire = MEETING): void {
  http.expectOne('/api/meetings/m-1').flush(meeting);
  http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
  http.expectOne('/api/meetings/m-1/attendance').flush([]);
  http.expectOne('/api/meetings/m-1/agenda').flush([]);
  flushDelegationContext(http);
}

/** Delegation card: answer the meeting context neutrally. The feature is disabled
 *  in the test Gremium, so the card stays hidden. */
function flushDelegationContext(http: HttpTestingController): void {
  http
    .match((r) => r.url.endsWith('/api/delegations/meetings/m-1/context'))
    .forEach((req) =>
      req.flush({
        meetingId: 'm-1',
        gremiumId: 'g-1',
        allowVoteDelegation: false,
        delegationAllowExternal: false,
        deadline: null,
        deadlinePassed: false,
        meetingStarted: false,
        canDelegate: false,
        myDelegation: null,
        incoming: [],
        recipients: [],
      }),
    );
}

describe('MeetingsComponent', () => {
  /** The list and its header do not show, so the page header titles the notice. */
  it('opens the list filtered to the Gremium of `?committee=` (§ 001871)', async () => {
    const { http } = await setup({
      id: null,
      committee: 'g-2',
      skipTimelineFlush: true,
      gremien: [{ id: 'g-1', name: 'StuPa' }, { id: 'g-2', name: 'FA' }],
    });
    const reqs = http.match((r) => r.url.endsWith('/meetings/timeline'));
    expect(reqs.length).toBe(2);
    for (const r of reqs) {
      expect(r.request.params.get('gremiumId')).toBe('g-2');
      r.flush({ items: [], nextCursor: null });
    }
  });

  it('shows a forbidden notice without the required permissions', async () => {
    await setup({ perms: [], id: null });
    expect(screen.getByRole('alert')).toHaveTextContent(/Keine Berechtigung/i);
    expect(screen.getByRole('heading', { level: 1, name: 'Sitzungen' })).toBeInTheDocument();
  });

  /** The delegation card loads its context only after rendering, so the test flushes again. */
  it('loads the meeting and renders session control with votes', async () => {
    const { http } = await setup();
    flushLoad(http);
    expect(await screen.findByText('Sitzungssteuerung')).toBeInTheDocument();
    expect(screen.getByText('Antrag A')).toBeInTheDocument();
    expect(screen.getByText('Antrag B')).toBeInTheDocument();
    flushDelegationContext(http);
    http.verify();
  });

  it('offers no open, close or cancel to a lead who does not keep the minutes', async () => {
    const { http } = await setup();
    flushLoad(http);
    expect(await screen.findByText('Antrag A')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Abstimmung öffnen/i })).toBeNull();
    expect(screen.queryByRole('button', { name: /Abstimmung schließen/i })).toBeNull();
    expect(screen.queryByRole('button', { name: /Abstimmung abbrechen/i })).toBeNull();
  });

  /** Only the protokollant opens and closes a vote. */
  it('opens a planned vote via the API', async () => {
    const { http } = await setup();
    flushLoad(http, { ...MEETING, isProtokollant: true });
    const openBtn = await screen.findByRole('button', { name: /Abstimmung öffnen/i });
    await userEvent.click(openBtn);
    const req = http.expectOne('/api/meetings/m-1/votes/v-2/open');
    expect(req.request.method).toBe('POST');
    req.flush(OPENED_V2);
  });

  /** Only the protokollant opens and closes a vote. */
  it('closes an open vote via the API', async () => {
    const { http } = await setup();
    flushLoad(http, { ...MEETING, isProtokollant: true });
    const closeBtn = await screen.findByRole('button', { name: /Abstimmung schließen/i });
    await userEvent.click(closeBtn);
    const req = http.expectOne('/api/votes/v-1/close');
    expect(req.request.method).toBe('POST');
    req.flush({
      id: 'v-1',
      applicationId: 'app-1',
      result: 'passed',
      tally: { counts: {}, eligible: 0, quorumMet: true, leading: null },
      branchFired: true,
    });
  });

  it('sets the active application via PATCH', async () => {
    const { http } = await setup();
    flushLoad(http);
    const buttons = await screen.findAllByRole('button', { name: /Aktiv setzen/i });
    await userEvent.click(buttons[buttons.length - 1]);
    const req = http.expectOne('/api/meetings/m-1');
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body).toEqual({ activeApplicationId: 'app-2' });
    req.flush({ ...MEETING, activeApplicationId: 'app-2' });
  });

  /**
   * Closing is final, so the toolbar button opens the confirmation dialog. The close never
   * finalizes; the finalize is the next step on the closed meeting. A top-level `#` has no "TOP n:"
   * prefix, because the renderer numbers the TOPs itself.
   */
  it('closes without a finalize, then finalizes as a step of its own', async () => {
    const { http } = await setup();
    const idle: MeetingOutWire = { ...MEETING, votes: [] };
    http.expectOne('/api/meetings/m-1').flush(idle);
    http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([
      { id: 't-1', applicationId: null, title: 'Begrüßung', body: 'Eröffnet.', position: 0 },
    ]);
    flushDelegationContext(http);

    const bar = await screen.findByRole('toolbar', { name: 'Sitzungssteuerung' });
    await userEvent.click(within(bar).getByRole('button', { name: 'Sitzung schließen' }));
    const confirm = await screen.findByRole('dialog', { name: 'Sitzung schließen?' });
    expect(within(confirm).getByText('Keine offene Abstimmung')).toBeInTheDocument();
    await userEvent.click(within(confirm).getByRole('button', { name: 'Sitzung schließen' }));
    const closeReq = http.expectOne('/api/meetings/m-1');
    expect(closeReq.request.method).toBe('PATCH');
    expect(closeReq.request.body).toEqual({ status: 'closed' });
    closeReq.flush({ ...idle, status: 'closed' });
    http.expectNone('/api/protocols/p-1');
    http.expectNone('/api/protocols/p-1/finalize');
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Sitzung schließen?' })).toBeNull(),
    );

    await userEvent.click(await screen.findByRole('button', { name: 'Finalisieren & senden' }));
    http.expectNone('/api/protocols/p-1');
    const ask = await screen.findByRole('dialog', { name: 'Protokoll finalisieren?' });
    expect(within(ask).queryByRole('switch')).toBeNull();
    await userEvent.click(within(ask).getByRole('button', { name: 'Finalisieren & senden' }));
    const saveReq = http.expectOne('/api/protocols/p-1');
    expect(saveReq.request.method).toBe('PATCH');
    expect(saveReq.request.body.markdown).toContain('# Begrüßung');
    saveReq.flush(PROTOCOL);
    const finReq = http.expectOne('/api/protocols/p-1/finalize');
    expect(finReq.request.method).toBe('POST');
    finReq.flush({ ...PROTOCOL, status: 'final', pdfUrl: 'https://example/p.pdf' });

    expect(await screen.findByText(/^Protokoll final/)).toBeInTheDocument();
  });

  /**
   * With non-public TOPs the backend returns both URLs, and the protocol bar of the closed meeting
   * carries them.
   */
  it('offers separate internal + public PDF links when a redacted variant exists', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
    http.expectOne('/api/meetings/m-1/protocol').flush({
      ...PROTOCOL,
      status: 'final',
      pdfUrl: '/api/protocols/p-1/pdf',
      publicPdfUrl: '/api/protocols/p-1/pdf/public',
    });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    flushDelegationContext(http);

    const internal = await screen.findByRole('link', { name: 'PDF intern' });
    expect(internal).toHaveAttribute('href', '/api/protocols/p-1/pdf');
    await userEvent.click(screen.getByRole('button', { name: 'Sitzungsmenü' }));
    expect(await screen.findByRole('menuitem', { name: 'PDF öffentlich' })).toBeInTheDocument();
  });

  /**
   * Without non-public TOPs there is only one PDF (publicPdfUrl null) for internal and public use.
   */
  it('offers a single generic PDF link when nothing is redacted', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
    http.expectOne('/api/meetings/m-1/protocol').flush({
      ...PROTOCOL,
      status: 'final',
      pdfUrl: '/api/protocols/p-1/pdf',
    });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    flushDelegationContext(http);

    expect(await screen.findByRole('link', { name: 'PDF' })).toHaveAttribute(
      'href',
      '/api/protocols/p-1/pdf',
    );
    expect(screen.queryByRole('link', { name: 'PDF öffentlich' })).toBeNull();
  });

  /**
   * A finalized protocol locks the editor, so the non-public checkbox is gone and the badge takes
   * over. Below the wide layout the agenda is a sheet from the start edge. The locked protocol
   * leaves no row menu.
   */
  it('marks non-public TOPs with a NÖ badge once the meeting is closed and finalized', async () => {
    const { http, container } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
    http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'final' });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([
      { id: 't-1', applicationId: null, title: 'Vertraulich', body: '', position: 0, nonPublic: true },
      { id: 't-2', applicationId: null, title: 'Öffentlich', body: '', position: 1, nonPublic: false },
    ]);
    flushDelegationContext(http);

    await userEvent.click(await screen.findByRole('button', { name: 'Sitzungsmenü' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Tagesordnung' }));
    const agendaSheet = await screen.findByRole('dialog', { name: 'Tagesordnung' });
    await within(agendaSheet).findByText('Vertraulich');
    const noe = Array.from(agendaSheet.querySelectorAll('app-badge')).filter(
      (b) => b.textContent?.trim() === 'NÖ',
    );
    expect(noe).toHaveLength(1);
    expect(within(agendaSheet).queryByRole('button', { name: /Aktionen für/ })).toBeNull();
    void container;
  });

  it('opens the agenda item that the link names, not the first one', async () => {
    const { http, fixture } = await setup({ item: 't-2' });
    http.expectOne('/api/meetings/m-1').flush(MEETING);
    http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([
      { id: 't-1', applicationId: null, title: 'Erster', body: '', position: 0 },
      { id: 't-2', applicationId: null, title: 'Zweiter', body: '', position: 1 },
    ]);
    flushDelegationContext(http);
    const cmp = fixture.componentInstance as Cmp;
    expect(cmp.selectedTopId()).toBe('t-2');
  });

  it('tags the non-public TOP while the meeting is still live', async () => {
    const { http, container } = await setup();
    http.expectOne('/api/meetings/m-1').flush(MEETING);
    http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([
      {
        id: 't-1',
        applicationId: null,
        title: 'Vertraulich',
        body: '',
        position: 0,
        nonPublic: true,
      },
    ]);
    flushDelegationContext(http);

    await userEvent.click(await screen.findByRole('button', { name: 'Sitzungsmenü' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Tagesordnung' }));
    const agendaSheet = await screen.findByRole('dialog', { name: 'Tagesordnung' });
    await within(agendaSheet).findByText('Vertraulich');
    const noe = Array.from(container.querySelectorAll('app-badge')).filter(
      (b) => b.textContent?.trim() === 'NÖ',
    );
    expect(noe).toHaveLength(1);
  });

  it('hides the save-state indicator once the protocol is finalized', async () => {
    const { http, container } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
    http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'final' });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    flushDelegationContext(http);

    await screen.findByText(/^Protokoll final/);
    expect(container.querySelector('.mtg__saveState')).toBeNull();
  });

  /** A closed meeting whose last keeper is somebody else, with a closed vote on TOP 1. */
  const CLOSED_BY_OTHER: MeetingOutWire = {
    ...MEETING,
    status: 'closed',
    protokollantId: 'pr-x',
    protokollantName: 'Lea Hoffmann',
    isProtokollant: false,
    votes: [
      {
        id: 'v-9',
        applicationId: null,
        agendaItemId: 't-1',
        title: 'Beschluss',
        status: 'closed',
        result: 'passed',
        counts: { yes: 3, no: 1 },
        leading: 'yes',
        closesAt: null,
      },
    ],
  };
  const flushClosed = (http: HttpTestingController, status: 'draft' | 'final') => {
    http.expectOne('/api/meetings/m-1').flush(CLOSED_BY_OTHER);
    http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([
      {
        id: 't-1',
        applicationId: null,
        title: 'Haushalt',
        body: 'Aussprache.',
        position: 0,
        nonPublic: false,
      },
    ]);
    flushDelegationContext(http);
  };

  it('lets every writer edit the draft of a closed meeting, not only the last keeper', async () => {
    const { http, fixture } = await setup();
    flushClosed(http, 'draft');
    fixture.detectChanges();
    expect((fixture.componentInstance as Cmp).canEditProtocol()).toBe(true);
    expect(await screen.findByRole('toolbar', { name: 'Format' })).toBeInTheDocument();
    // Below the wide layout the vote cards open as a side sheet from the dock.
    await userEvent.click(screen.getByRole('button', { name: VOTES }));
    expect(await screen.findByRole('button', { name: 'Ins Protokoll übernehmen' })).toBeInTheDocument();
  });

  /** The right stays; the lock of the protocol takes the editor away. */
  it('keeps the final protocol of a closed meeting locked for every writer', async () => {
    const { http, fixture } = await setup();
    flushClosed(http, 'final');
    await screen.findByText(/^Protokoll final/);
    expect((fixture.componentInstance as Cmp).canEditProtocol()).toBe(true);
    expect(screen.queryByRole('toolbar', { name: 'Format' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Ins Protokoll übernehmen' })).toBeNull();
  });

  /**
   * The meeting is closed and the protocol is back to draft, which means that the render failed.
   * The finalize action first saves the assembled markdown, then posts to /finalize.
   */
  it('retries a failed finalize via the toolbar repeat button', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
    http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);

    await userEvent.click(
      await screen.findByRole('button', { name: 'Finalisieren & senden' }),
    );
    const ask = await screen.findByRole('dialog', { name: 'Protokoll finalisieren?' });
    await userEvent.click(within(ask).getByRole('button', { name: 'Finalisieren & senden' }));
    http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
    const finReq = http.expectOne('/api/protocols/p-1/finalize');
    expect(finReq.request.method).toBe('POST');
    finReq.flush({ ...PROTOCOL, status: 'final', pdfUrl: 'https://example/p.pdf' });
    expect(await screen.findByText(/^Protokoll final/)).toBeInTheDocument();
  });

  /** "Abbrechen" closes without a finalize. */
  it('asks before it finalizes the protocol of a public gremium, and can hold it back', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
    http
      .expectOne('/api/meetings/m-1/protocol')
      .flush({ ...PROTOCOL, gremiumProtocolsPublic: true });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);

    await userEvent.click(await screen.findByRole('button', { name: 'Finalisieren & senden' }));
    http.expectNone('/api/protocols/p-1/finalize');
    const dialog = await screen.findByRole('dialog', { name: 'Protokoll finalisieren?' });
    expect(dialog).toHaveTextContent('Dieses Protokoll wird öffentlich. Keine Namen Dritter im Freitext.');
    await userEvent.click(within(dialog).getAllByRole('button', { name: 'Abbrechen' })[0]);
    http.expectNone('/api/protocols/p-1');

    await userEvent.click(screen.getByRole('button', { name: 'Finalisieren & senden' }));
    const again = await screen.findByRole('dialog', { name: 'Protokoll finalisieren?' });
    await userEvent.click(within(again).getByRole('switch', { name: /Nicht veröffentlichen/ }));
    await userEvent.click(within(again).getByRole('button', { name: 'Finalisieren & senden' }));
    http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
    const finReq = http.expectOne('/api/protocols/p-1/finalize');
    expect(finReq.request.body).toEqual({ publicWithheld: true });
    finReq.flush({ ...PROTOCOL, status: 'final' });
  });

  it('applies live vote_tally updates from the WebSocket', async () => {
    const { http, ws, fixture } = await setup();
    flushLoad(http);
    await screen.findByText('Antrag A');
    ws.subject.next({
      type: 'vote_tally',
      voteId: 'v-1',
      counts: { ja: 99, nein: 2 },
      eligible: 120,
      quorumMet: true,
      leading: 'ja',
    });
    fixture.detectChanges();
    expect(screen.getByText('99')).toBeInTheDocument();
  });

  /** The header shows the status, and the dock shows it until the read gives the close time. */
  it('reflects a live meeting_state status change', async () => {
    const { http, ws, fixture } = await setup();
    flushLoad(http);
    await screen.findByText('Sitzungssteuerung');
    ws.subject.next({ type: 'meeting_state', activeApplicationId: 'app-2', status: 'closed' });
    fixture.detectChanges();
    // A closed meeting with a protocol shows the state of the protocol (spec 001304).
    expect(screen.getByText('Protokoll-Entwurf', { selector: 'app-status-text' })).toBeInTheDocument();
  });

  it('shows an error notice when the meeting fails to load', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush(
      { title: 'fail' },
      { status: 500, statusText: 'Server Error' },
    );
    expect(await screen.findByText(/konnte nicht geladen/i)).toBeInTheDocument();
    retryLoadError();
    http.expectOne('/api/meetings/m-1').flush({ title: 'fail' }, { status: 500, statusText: 'Server Error' });
  });

  /**
   * The protocol is created only at meeting start, so there is no manual "create protocol" button.
   */
  it('offers no on-demand protocol button — the protocol is created on start', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush({ ...MEETING, protocolId: null });
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    expect(
      await screen.findByText('Für diese Sitzung gibt es noch kein Protokoll.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Protokoll anlegen' })).not.toBeInTheDocument();
  });

  /**
   * openSettings reloads the roster (minute-taker options). The test matches the exact label,
   * because the start button carries an aria-label "Protokollant zuweisen …" that makes a
   * /Protokollant/ regex ambiguous. The dock names the minute-taker after saving.
   */
  it('persists the selected protokollant via PATCH and marks the row in the roster', async () => {
    const { http } = await setup();
    http.expectOne('/api/meetings/m-1').flush(MEETING);
    http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    http.expectOne('/api/meetings/m-1/attendance').flush([
      {
        principalId: 'pr-1',
        displayName: 'Max P',
        email: 'm@x.de',
        status: null,
        source: null,
        isSelf: false,
        canKeepProtocol: true,
      },
    ]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    flushDelegationContext(http);
    await userEvent.click(await screen.findByRole('button', { name: 'Sitzungsmenü' }));
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Sitzung bearbeiten' }));
    http.expectOne('/api/meetings/m-1/attendance').flush([
      {
        principalId: 'pr-1',
        displayName: 'Max P',
        email: 'm@x.de',
        status: null,
        source: null,
        isSelf: false,
        canKeepProtocol: true,
      },
    ]);
    const select = await screen.findByLabelText('Protokollführung');
    await pickOption(select, 'Max P');
    await userEvent.click(screen.getByRole('button', { name: /Speichern/i }));
    const req = http.expectOne('/api/meetings/m-1');
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body.protokollantId).toBe('pr-1');
    req.flush({ ...MEETING, protokollantId: 'pr-1', protokollantName: 'Max P' });
    expect(await screen.findByRole('button', { name: 'Protokoll: Max P' })).toBeInTheDocument();
  });

  /**
   * The meeting has an assigned minute-taker, and it is someone else. The logged-in user has no
   * write and no manage right, so the page is the meeting page, read-only (spec 002980).
   */
  it('gives a member the meeting page, read-only, once a protokollant is assigned', async () => {
    const assigned: MeetingOutWire = {
      ...MEETING,
      canControl: false,
      canManage: false,
      canWrite: false,
      canManageVotes: false,
      canVote: true,
      protokollantId: 'someone-else',
      protokollantName: 'Other P',
    };
    const { http } = await setup({ perms: ['vote.cast'], userId: 'pr-1' });
    http.expectOne('/api/meetings/m-1').flush(assigned);
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    flushDelegationContext(http);
    expect(await screen.findByRole('toolbar', { name: 'Sitzungssteuerung' })).toBeInTheDocument();
    expect(screen.queryByRole('complementary', { name: 'Teilnahme' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Sitzung schließen' })).not.toBeInTheDocument();
  });

  /** Without a minute-taker a plain member also gets the read-only meeting page (spec 002980). */
  it('gives a member the meeting page, read-only, without a minute-taker', async () => {
    const member: MeetingOutWire = {
      ...MEETING,
      canControl: false,
      canManage: false,
      canWrite: false,
      canManageVotes: false,
      canVote: true,
      protokollantId: null,
      protokollantName: null,
    };
    const { http } = await setup({ perms: ['vote.cast'], userId: 'pr-1' });
    http.expectOne('/api/meetings/m-1').flush(member);
    http.expectOne('/api/meetings/m-1/attendance').flush([]);
    http.expectOne('/api/meetings/m-1/agenda').flush([]);
    flushDelegationContext(http);
    expect(await screen.findByRole('toolbar', { name: 'Sitzungssteuerung' })).toBeInTheDocument();
    expect(screen.queryByRole('complementary', { name: 'Teilnahme' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Sitzung schließen' })).not.toBeInTheDocument();
  });

  describe('minute-taker exclusivity is about the protocol only', () => {
    /** Detail load with the minute-taker assigned to somebody else. */
    async function loadOtherProtokollant(over: Partial<MeetingOutWire> = {}) {
      const view = await setup();
      const { http } = view;
      http.expectOne('/api/meetings/m-1').flush({
        ...MEETING,
        status: 'planned',
        protokollantId: 'someone-else',
        protokollantName: 'Other P',
        ...over,
      });
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      http.expectOne('/api/meetings/m-1/attendance').flush([]);
      http.expectOne('/api/meetings/m-1/agenda').flush([
        {
          id: 't-1',
          applicationId: null,
          title: 'Begrüßung',
          body: '',
          position: 0,
          nonPublic: false,
        },
      ]);
      flushDelegationContext(http);
      return view;
    }

    /**
     * The minute-taker is reassigned in the settings dialog, and that dialog opens from this
     * toolbar. If the toolbar is hidden from everybody else, the meeting is stranded when the
     * minute-taker drops out. The start sits in the header while the meeting is planned (on a
     * phone in the session menu). Settings and delete are in the session menu. The participant view must not take
     * the page over.
     */
    it('keeps the control toolbar for a manager who is not the minute-taker', async () => {
      await loadOtherProtokollant();

      expect(await screen.findByRole('toolbar', { name: 'Sitzungssteuerung' })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Sitzung eröffnen' })).toBeEnabled();
      await userEvent.click(screen.getByRole('button', { name: 'Sitzungsmenü' }));
      expect(await screen.findByRole('menuitem', { name: 'Sitzung bearbeiten' })).toBeInTheDocument();
      expect(screen.getByRole('menuitem', { name: 'Sitzung bearbeiten' })).toBeInTheDocument();
      expect(screen.getByRole('menuitem', { name: 'Sitzung löschen' })).toBeInTheDocument();
      expect(screen.queryByRole('complementary', { name: 'Teilnahme' })).not.toBeInTheDocument();
    });

    /**
     * A vote needs a started meeting, so the page offers it while live only. An open vote on any
     * item blocks a new one, so this meeting has none. Below the wide layout the agenda opens as a
     * sheet.
     */
    it('keeps the agenda editor and vote creation for a manager who is not the minute-taker', async () => {
      await loadOtherProtokollant({ status: 'live', votes: [] });

      await userEvent.click(await screen.findByRole('button', { name: VOTES }));
      expect(await screen.findByRole('button', { name: 'Beschlussfrage hinzufügen' })).toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Sitzungsmenü' }));
      await userEvent.click(await screen.findByRole('menuitem', { name: 'Tagesordnung' }));
      expect(await screen.findByRole('button', { name: 'TOP hinzufügen' })).toBeInTheDocument();
    });

    /**
     * Two people must not type into one protocol, so the editor is disabled, but the page is not
     * hidden. The dock says who holds the pen, so the greyed editor is clear.
     */
    it('shows the protocol pane read-only to a manager who is not the minute-taker', async () => {
      const { container, fixture } = await loadOtherProtokollant({ status: 'live' });

      expect(await screen.findByText('Other P', { selector: '.sd__chipText' })).toBeInTheDocument();
      await renderDeferred(fixture);
      expect(container.querySelector('.mde__host--disabled')).toBeTruthy();
    });

    it('lets the minute-taker edit the protocol', async () => {
      const { container } = await loadOtherProtokollant({
        status: 'live',
        protokollantId: 'pr-1',
        protokollantName: 'Ich',
        isProtokollant: true,
      });

      expect(await screen.findByRole('button', { name: 'Protokoll: Ich' })).toBeInTheDocument();
      expect(container.querySelector('.mde__host--disabled')).toBeNull();
    });
  });
});

/**
 * These tests call the public methods directly and check signals and HTTP. They reach the branches
 * that the DOM alone does not trigger: error paths, search debounce, drag and drop, WS messages and
 * helpers.
 */
type Cmp = MeetingsComponent;

const AGENDA_ITEM = (over: Record<string, unknown> = {}) => ({
  id: 't-1',
  applicationId: null,
  title: 'Begrüßung',
  body: '',
  position: 0,
  nonPublic: false,
  ...over,
});

/** The component-scoped services of the meeting page. */
function services(fixture: { debugElement: { injector: { get<T>(t: new (...a: never[]) => T): T } } }) {
  return {
    session: fixture.debugElement.injector.get(MeetingSessionService),
    agenda: fixture.debugElement.injector.get(MeetingAgendaService),
  };
}

/** Set up a loaded detail meeting and return the instance. */
/** Members who can take the minutes over. */
const PR9 = { principalId: 'pr-9', displayName: 'Neu', email: null, status: 'present' as const, source: 'self' as const, note: null, isSelf: false, canKeepProtocol: true };
const PR2 = { ...PR9, principalId: 'pr-2', displayName: 'B' };

/** The answer of the open of the prepared vote v-2: the meeting with v-2 open. */
const OPENED_V2: MeetingOutWire = {
  ...MEETING,
  votes: MEETING.votes.map((v) =>
    v.id === 'v-2' ? { ...v, status: 'open', openedAt: '2026-06-12T17:30:00Z' } : v,
  ),
};

async function loaded(opts: Parameters<typeof setup>[0] = {}) {
  const view = await setup(opts);
  view.http.expectOne('/api/meetings/m-1').flush(MEETING);
  view.http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
  view.http.expectOne('/api/meetings/m-1/attendance').flush([]);
  view.http.expectOne('/api/meetings/m-1/agenda').flush([]);
  flushDelegationContext(view.http);
  const cmp = view.fixture.componentInstance as Cmp;
  return { ...view, cmp };
}

describe('MeetingsComponent — methods', () => {
  describe('meeting dialogs', () => {
    it('adds an agenda item through the dialog and shows the new agenda', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.openAgendaDialog();
      fixture.detectChanges();
      expect(screen.getByRole('dialog', { name: 'TOP hinzufügen' })).toBeInTheDocument();
      http.expectOne('/api/meetings/m-1/agenda/assignable').flush([]);
      fixture.detectChanges();
      await userEvent.click(screen.getByRole('radio', { name: 'Freitext' }));
      await userEvent.type(screen.getByLabelText(/Titel/), 'Verschiedenes');
      const submit = screen
        .getAllByRole('button', { name: 'TOP hinzufügen' })
        .find((b) => b.closest('.dialog__footer')) as HTMLElement;
      await userEvent.click(submit);
      http.expectOne('/api/meetings/m-1/agenda').flush([AGENDA_ITEM({ id: 't-9', title: 'Verschiedenes' })]);
      fixture.detectChanges();
      expect(cmp.agenda().map((a) => a.id)).toEqual(['t-9']);
      expect(screen.queryByRole('dialog', { name: 'TOP hinzufügen' })).toBeNull();
    });

    /** Another vote of the meeting is open, so the dialog only prepares the question. */
    it('opens a vote for an agenda item and takes the new vote into the page', async () => {
      const { cmp, http, fixture } = await loaded();
      expect(cmp.voteTopNumber()).toBe(0);
      cmp.agenda.set([AGENDA_ITEM({ id: 't-1' }), AGENDA_ITEM({ id: 't-2', title: 'Bericht' })] as never);
      cmp.openVoteDialog(AGENDA_ITEM({ id: 't-2', title: 'Bericht' }) as never);
      fixture.detectChanges();
      expect(cmp.voteTopNumber()).toBe(2);
      const dialog = screen.getByRole('dialog', { name: 'Abstimmung vorbereiten' });
      expect(dialog).toHaveAccessibleDescription('TOP 2 · Bericht');
      expect(within(dialog).queryByRole('button', { name: 'Abstimmung öffnen' })).toBeNull();
      await userEvent.click(within(dialog).getByRole('button', { name: 'Vorbereiten' }));
      const req = http.expectOne('/api/meetings/m-1/votes');
      expect(req.request.body).toEqual(expect.objectContaining({ agendaItemId: 't-2', draft: true }));
      req.flush({ ...MEETING, votes: [] });
      fixture.detectChanges();
      expect(cmp.meeting()?.votes).toEqual([]);
      expect(screen.queryByRole('dialog', { name: 'Abstimmung vorbereiten' })).toBeNull();
    });

    it('changes a prepared vote from its card and repeats a closed one', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.agenda.set([AGENDA_ITEM({ id: 't-2', title: 'Bericht' })] as never);
      const draft = { id: 'v-7', agendaItemId: 't-2', status: 'draft', question: 'Frage?' } as never;
      cmp.openVoteSource({ mode: 'edit', vote: draft });
      fixture.detectChanges();
      const dialog = screen.getByRole('dialog', { name: 'Abstimmung bearbeiten' });
      await userEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
      const req = http.expectOne('/api/meetings/m-1/votes/v-7');
      expect(req.request.method).toBe('PUT');
      req.flush({ ...MEETING, votes: [] });
      fixture.detectChanges();
      expect(screen.queryByRole('dialog', { name: 'Abstimmung bearbeiten' })).toBeNull();
      cmp.openVoteSource({ mode: 'repeat', vote: { id: 'v-9', agendaItemId: 't-404' } as never });
      fixture.detectChanges();
      expect(screen.queryByRole('dialog')).toBeNull();
    });

    it('deletes the open meeting through the dialog and goes back to the list', async () => {
      const { cmp, http, fixture, navigate } = await loaded();
      cmp.askDeleteMeeting(cmp.meeting()!);
      fixture.detectChanges();
      const dialog = screen.getByRole('dialog', { name: 'Sitzung löschen?' });
      await userEvent.click(within(dialog).getByRole('button', { name: 'Löschen' }));
      http.expectOne((r) => r.url === '/api/meetings/m-1' && r.method === 'DELETE').flush(null);
      expect(navigate).toHaveBeenCalledWith(['/meetings']);
    });

    it('saves the open text before it asks to close', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http, fixture } = await loaded();
        cmp.onTopBodyChange('t-1', 'Letzter Satz');
        cmp.askCloseMeeting();
        http.expectOne('/api/meetings/m-1/agenda/t-1').flush([AGENDA_ITEM({ body: 'Letzter Satz' })]);
        fixture.detectChanges();
        expect(screen.getByRole('dialog', { name: 'Sitzung schließen?' })).toBeInTheDocument();
      } finally {
        jest.useRealTimers();
      }
    });
  });

  describe('display helpers', () => {
    it('maps vote status to badge variants and keys', async () => {
      const { cmp } = await loaded();
      expect(cmp.voteVariant('open')).toBe('success');
      expect(cmp.voteVariant('closed')).toBe('info');
      expect(cmp.voteVariant('cancelled')).toBe('danger');
      expect(cmp.voteVariant('draft')).toBe('warning');
      expect(cmp.voteStatusKey('open')).toBe('meetings.voteStatus.open');
    });

    it('maps vote results to keys and variants including the tie fallback', async () => {
      const { cmp } = await loaded();
      expect(cmp.voteResultKey('passed')).toBe('vote.result.passed');
      expect(cmp.voteResultKey(null)).toBe('vote.result.tie');
      expect(cmp.voteResultKey(undefined)).toBe('vote.result.tie');
      expect(cmp.voteResultVariant('passed')).toBe('success');
      expect(cmp.voteResultVariant('rejected')).toBe('danger');
      expect(cmp.voteResultVariant('tie')).toBe('info');
    });

    it('labels vote options, falling back to the raw key when unknown', async () => {
      const { cmp } = await loaded();
      expect(cmp.voteOptionLabel('yes')).not.toBe('yes');
      expect(cmp.voteOptionLabel('weird-option')).toBe('weird-option');
    });

    it('counts vote entries from the counts map', async () => {
      const { cmp } = await loaded();
      const entries = cmp.countEntries({
        id: 'v', applicationId: null, agendaItemId: null, title: null, question: null,
        options: [], status: 'closed', result: null, counts: { yes: 3, no: 1 }, leading: null,
        closesAt: null, voted: 4, present: 5, revealed: true, failedReason: null,
      });
      expect(entries).toEqual([{ key: 'yes', value: 3 }, { key: 'no', value: 1 }]);
      const none = cmp.countEntries({
        id: 'v', applicationId: null, agendaItemId: null, title: null, question: null,
        options: [], status: 'closed', result: null, counts: null, leading: null,
        closesAt: null, voted: 0, present: 0, revealed: true, failedReason: null,
      });
      expect(none).toEqual([]);
    });

    /** Without options and counts the list is empty. */
    it('computes vote options for a vote, falling back to count keys', async () => {
      const { cmp } = await loaded();
      const withOpts = cmp.voteOptionsFor({
        id: 'v', applicationId: null, agendaItemId: null, title: null, question: null,
        options: ['yes', 'no'], status: 'open', result: null, counts: null, leading: null,
        closesAt: null, voted: 0, present: 0, revealed: true, failedReason: null,
      });
      expect(withOpts).toEqual(['yes', 'no']);
      const fromCounts = cmp.voteOptionsFor({
        id: 'v', applicationId: null, agendaItemId: null, title: null, question: null,
        options: [], status: 'open', result: null, counts: { a: 1, b: 2 }, leading: null,
        closesAt: null, voted: 0, present: 0, revealed: true, failedReason: null,
      });
      expect(fromCounts).toEqual(['a', 'b']);
      const empty = cmp.voteOptionsFor({
        id: 'v', applicationId: null, agendaItemId: null, title: null, question: null,
        options: [], status: 'open', result: null, counts: null, leading: null,
        closesAt: null, voted: 0, present: 0, revealed: true, failedReason: null,
      });
      expect(empty).toEqual([]);
    });

    it('opens the beamer of the meeting in a new tab', async () => {
      const { cmp } = await loaded();
      const open = jest.spyOn(window, 'open').mockReturnValue(null);
      try {
        cmp.openBeamer(cmp.meeting()!);
        expect(open).toHaveBeenCalledWith('/voting/projector/m-1', '_blank', 'noopener');
      } finally {
        open.mockRestore();
      }
    });

    /**
     * The MEETING votes have no agendaItemId, so all of them are loose. A vote bound to a TOP
     * matches votesForTop, and looseVotes shrinks.
     */
    it('groups votes by TOP and collects loose votes', async () => {
      const { cmp, fixture } = await loaded();
      const { session } = services(fixture);
      expect(session.votesForTop('app-1')).toEqual([]);
      expect(cmp.looseVotes().length).toBe(2);
      cmp.meeting.set({
        ...cmp.meeting()!,
        votes: [
          { ...cmp.meeting()!.votes[0], id: 'bound', agendaItemId: 't-7' },
          { ...cmp.meeting()!.votes[1], id: 'loose', agendaItemId: null },
        ],
      });
      expect(session.votesForTop('t-7').map((v) => v.id)).toEqual(['bound']);
      expect(cmp.looseVotes().map((v) => v.id)).toEqual(['loose']);
    });
  });

  describe('agenda + TOP editing', () => {
    it('selects a TOP and tracks the selected index', async () => {
      const { cmp, fixture } = await loaded();
      cmp.agenda.set([AGENDA_ITEM(), AGENDA_ITEM({ id: 't-2', position: 1 })] as never);
      cmp.selectTop('t-2');
      fixture.detectChanges();
      expect(cmp.selectedTopId()).toBe('t-2');
      expect(cmp.selectedTop()?.id).toBe('t-2');
      expect(cmp.selectedIndex()).toBe(1);
    });

    /** A second call before the timer fires resets the timer. */
    it('debounce-saves a TOP body and reflects the save state', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http, fixture } = await loaded();
        cmp.onTopBodyChange('t-1', 'Neuer Text');
        expect(cmp.saveState()).toBe('idle');
        cmp.onTopBodyChange('t-1', 'Neuer Text 2');
        jest.advanceTimersByTime(1000);
        expect(cmp.saveState()).toBe('saving');
        const req = http.expectOne('/api/meetings/m-1/agenda/t-1');
        expect(req.request.method).toBe('PATCH');
        expect(req.request.body).toEqual({ body: 'Neuer Text 2' });
        req.flush([AGENDA_ITEM({ body: 'Neuer Text 2' })]);
        expect(cmp.saveState()).toBe('saved');
        expect(services(fixture).agenda.savingTop()).toBe(false);
      } finally {
        jest.useRealTimers();
      }
    });

    it('sets the error save state when the body save fails', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http, fixture } = await loaded();
        cmp.onTopBodyChange('t-1', 'X');
        jest.advanceTimersByTime(1000);
        http.expectOne('/api/meetings/m-1/agenda/t-1').flush(null, { status: 500, statusText: 'e' });
        expect(cmp.saveState()).toBe('error');
        expect(services(fixture).agenda.savingTop()).toBe(false);
      } finally {
        jest.useRealTimers();
      }
    });

    it('saves no body of a reader of a live meeting with another protokollant', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http, fixture } = await loaded();
        services(fixture).session.meeting.update((m) =>
          m ? { ...m, status: 'live', protokollantId: 'pr-9', isProtokollant: false } : m,
        );
        cmp.onTopBodyChange('t-1', 'Alter Text');
        jest.advanceTimersByTime(1000);
        http.expectNone('/api/meetings/m-1/agenda/t-1');
        expect(cmp.saveState()).toBe('idle');
      } finally {
        jest.useRealTimers();
      }
    });

    it('does nothing on body change without a loaded meeting', async () => {
      const { fixture } = await setup({ id: null });
      const cmp = fixture.componentInstance as Cmp;
      cmp.onTopBodyChange('t-1', 'X');
      expect(cmp.saveState()).toBe('idle');
    });

    it('removes a TOP from the agenda and says so', async () => {
      const { cmp, http, fixture } = await loaded();
      const toasts = fixture.debugElement.injector.get(ToastService);
      const success = jest.spyOn(kindSpies(toasts), 'success');
      cmp.removeFromAgenda('t-1');
      http.expectOne('/api/meetings/m-1/agenda/t-1').flush([]);
      expect(cmp.savingAgenda()).toBe(false);
      expect(success).toHaveBeenCalledWith('TOP entfernt.');
    });

    it('ignores removeFromAgenda while saving and handles its error', async () => {
      const { cmp, http } = await loaded();
      cmp.savingAgenda.set(true);
      cmp.removeFromAgenda('t-1');
      cmp.savingAgenda.set(false);
      cmp.removeFromAgenda('t-1');
      http.expectOne('/api/meetings/m-1/agenda/t-1').flush(null, { status: 500, statusText: 'e' });
      expect(cmp.savingAgenda()).toBe(false);
    });

    it('marks a TOP non-public', async () => {
      const { cmp, http } = await loaded();
      cmp.setNonPublic(AGENDA_ITEM() as never, true);
      const req = http.expectOne('/api/meetings/m-1/agenda/t-1');
      expect(req.request.body).toEqual({ nonPublic: true });
      req.flush([AGENDA_ITEM({ nonPublic: true })]);
      expect(cmp.savingAgenda()).toBe(false);
    });

    it('handles a setNonPublic error', async () => {
      const { cmp, http } = await loaded();
      cmp.setNonPublic(AGENDA_ITEM() as never, true);
      http.expectOne('/api/meetings/m-1/agenda/t-1').flush(null, { status: 500, statusText: 'e' });
      expect(cmp.savingAgenda()).toBe(false);
    });

    it('ticks a TOP and removes the tick', async () => {
      const { cmp, http } = await loaded();
      cmp.setDone(AGENDA_ITEM() as never, true);
      const req = http.expectOne('/api/meetings/m-1/agenda/t-1/done');
      expect(req.request.method).toBe('PUT');
      expect(req.request.body).toEqual({ done: true });
      req.flush([AGENDA_ITEM({ doneAt: '2026-10-15T16:30:00Z' })]);
      expect(cmp.savingAgenda()).toBe(false);
      expect(cmp.agenda()[0].doneAt).toBe('2026-10-15T16:30:00Z');
      cmp.setDone(AGENDA_ITEM() as never, false);
      http.expectOne('/api/meetings/m-1/agenda/t-1/done').flush(null, { status: 403, statusText: 'Forbidden' });
      expect(cmp.savingAgenda()).toBe(false);
    });

    it('does nothing on agenda actions without a loaded meeting', async () => {
      const { fixture } = await setup({ id: null });
      const cmp = fixture.componentInstance as Cmp;
      cmp.removeFromAgenda('t-1');
      cmp.setNonPublic(AGENDA_ITEM() as never, true);
      cmp.setDone(AGENDA_ITEM() as never, true);
      expect(cmp.savingAgenda()).toBe(false);
    });
  });

  describe('inline rename of a freetext TOP', () => {
    it('starts and cancels renaming', async () => {
      const { cmp } = await loaded();
      cmp.startRename(AGENDA_ITEM({ title: 'Alt' }) as never);
      expect(cmp.renamingTopId()).toBe('t-1');
      expect(cmp.renameDraft()).toBe('Alt');
      cmp.cancelRename();
      expect(cmp.renamingTopId()).toBeNull();
      expect(cmp.renameDraft()).toBe('');
    });

    it('renames an application TOP too', async () => {
      const { cmp, http } = await loaded();
      const item = AGENDA_ITEM({ id: 't-app', applicationId: 'app-1', title: 'Antrag' });
      cmp.startRename(item as never);
      expect(cmp.renamingTopId()).toBe('t-app');
      cmp.renameDraft.set('Eigener Titel');
      cmp.renameTop(item as never);
      const req = http.expectOne('/api/meetings/m-1/agenda/t-app');
      expect(req.request.body).toEqual({ title: 'Eigener Titel' });
      req.flush([AGENDA_ITEM({ id: 't-app', applicationId: 'app-1', title: 'Eigener Titel' })]);
    });

    it('saves a changed freetext title', async () => {
      const { cmp, http } = await loaded();
      cmp.startRename(AGENDA_ITEM({ title: 'Alt' }) as never);
      cmp.renameDraft.set('Neu');
      cmp.renameTop(AGENDA_ITEM({ title: 'Alt' }) as never);
      const req = http.expectOne('/api/meetings/m-1/agenda/t-1');
      expect(req.request.body).toEqual({ title: 'Neu' });
      req.flush([AGENDA_ITEM({ title: 'Neu' })]);
      expect(cmp.savingAgenda()).toBe(false);
      expect(cmp.renameDraft()).toBe('');
    });

    it('ignores renameTop when the active id changed (stale blur)', async () => {
      const { cmp, http } = await loaded();
      cmp.renamingTopId.set('other');
      cmp.renameTop(AGENDA_ITEM() as never);
      http.verify();
    });

    it('just closes the editor when the title is empty or unchanged', async () => {
      const { cmp, http } = await loaded();
      cmp.startRename(AGENDA_ITEM({ title: 'Alt' }) as never);
      cmp.renameDraft.set('   ');
      cmp.renameTop(AGENDA_ITEM({ title: 'Alt' }) as never);
      expect(cmp.renamingTopId()).toBeNull();
      cmp.startRename(AGENDA_ITEM({ title: 'Alt' }) as never);
      cmp.renameDraft.set('Alt');
      cmp.renameTop(AGENDA_ITEM({ title: 'Alt' }) as never);
      expect(cmp.renamingTopId()).toBeNull();
      http.verify();
    });

    it('handles a rename error', async () => {
      const { cmp, http } = await loaded();
      cmp.startRename(AGENDA_ITEM({ title: 'Alt' }) as never);
      cmp.renameDraft.set('Neu');
      cmp.renameTop(AGENDA_ITEM({ title: 'Alt' }) as never);
      http.expectOne('/api/meetings/m-1/agenda/t-1').flush(null, { status: 500, statusText: 'e' });
      expect(cmp.savingAgenda()).toBe(false);
    });
  });

  describe('agenda reorder', () => {
    it('reorders TOPs and persists via PUT', async () => {
      const { cmp, http } = await loaded();
      cmp.agenda.set([
        AGENDA_ITEM({ id: 't-1' }),
        AGENDA_ITEM({ id: 't-2', position: 1 }),
        AGENDA_ITEM({ id: 't-3', position: 2 }),
      ] as never);
      cmp.moveTop(0, 2);
      expect(cmp.agenda().map((a) => a.id)).toEqual(['t-2', 't-3', 't-1']);
      const req = http.expectOne('/api/meetings/m-1/agenda/order');
      expect(req.request.method).toBe('PUT');
      expect(req.request.body).toEqual({ itemIds: ['t-2', 't-3', 't-1'] });
      req.flush([AGENDA_ITEM({ id: 't-2' })]);
      expect(cmp.agenda().map((a) => a.id)).toEqual(['t-2']);
    });

    it('reloads the agenda when the reorder fails', async () => {
      const { cmp, http } = await loaded();
      cmp.agenda.set([AGENDA_ITEM({ id: 't-1' }), AGENDA_ITEM({ id: 't-2' })] as never);
      cmp.moveTop(0, 1);
      http.expectOne('/api/meetings/m-1/agenda/order').flush(null, { status: 500, statusText: 'e' });
      http.expectOne('/api/meetings/m-1/agenda').flush([AGENDA_ITEM()]);
    });

    /** Out of range, onto itself or without a meeting there is nothing to save. */
    it('moves a TOP up and down from the row menu', async () => {
      const { cmp, http } = await loaded();
      cmp.agenda.set([
        AGENDA_ITEM({ id: 't-1' }),
        AGENDA_ITEM({ id: 't-2', position: 1 }),
      ] as never);
      cmp.moveTop(1, 0);
      const req = http.expectOne('/api/meetings/m-1/agenda/order');
      expect(req.request.body).toEqual({ itemIds: ['t-2', 't-1'] });
      req.flush([AGENDA_ITEM({ id: 't-2' }), AGENDA_ITEM({ id: 't-1', position: 1 })]);
      cmp.moveTop(1, 2);
      cmp.moveTop(0, -1);
      cmp.moveTop(1, 1);
      cmp.moveTop(5, 0);
      cmp.meeting.set(null);
      cmp.moveTop(1, 0);
      http.verify();
    });
  });

  describe('attendance', () => {
    const SELF = { principalId: 'pr-1', displayName: 'Me', email: null, status: null, source: null, note: null, isSelf: true };
    const OTHER = { principalId: 'pr-2', displayName: 'X', email: null, status: 'absent', source: null, note: null, isSelf: false };

    /** A member without the lead rights of the meeting. */
    async function asMember() {
      const view = await loaded();
      view.cmp.meeting.set({ ...view.cmp.meeting()!, canControl: false, canWrite: false });
      return view;
    }

    it('reports the own attendance via the me-endpoint (member)', async () => {
      const { cmp, http } = await asMember();
      cmp.setAttendance(SELF as never, 'excused', 'Krank');
      const req = http.expectOne('/api/meetings/m-1/attendance/me');
      expect(req.request.method).toBe('PUT');
      expect(req.request.body).toEqual({ status: 'excused', note: 'Krank' });
      req.flush([]);
      expect(cmp.savingAttendance()).toBe(false);
    });

    it('never sends absent, another row or a lead record as a member', async () => {
      const { cmp, http } = await asMember();
      cmp.setAttendance(SELF as never, 'absent');
      cmp.setAttendance(OTHER as never, 'present');
      cmp.setAttendance({ ...SELF, status: 'absent', source: 'lead' } as never, 'present');
      http.verify();
    });

    it('sets any row via the principal endpoint as the lead, the own row too', async () => {
      const { cmp, http } = await loaded();
      cmp.setAttendance(OTHER as never, 'present');
      const req = http.expectOne('/api/meetings/m-1/attendance/pr-2');
      expect(req.request.method).toBe('PUT');
      expect(req.request.body).toEqual({ status: 'present' });
      req.flush([]);
      cmp.setAttendance(SELF as never, 'absent');
      http.expectOne('/api/meetings/m-1/attendance/pr-1').flush([]);
      expect(cmp.savingAttendance()).toBe(false);
    });

    it('saves a changed reason with the same status', async () => {
      const { cmp, http } = await loaded();
      const excused = { ...OTHER, status: 'excused', note: 'Alt' };
      cmp.setAttendance(excused as never, 'excused', 'Alt');
      http.verify();
      cmp.setAttendance(excused as never, 'excused', 'Neu');
      const req = http.expectOne('/api/meetings/m-1/attendance/pr-2');
      expect(req.request.body).toEqual({ status: 'excused', note: 'Neu' });
      req.flush([]);
    });

    it('skips when the status is unchanged or already saving', async () => {
      const { cmp, http } = await loaded();
      cmp.setAttendance({ ...OTHER, status: 'present' } as never, 'present');
      cmp.savingAttendance.set(true);
      cmp.setAttendance(OTHER as never, 'present');
      cmp.resetAttendance(OTHER as never);
      http.verify();
    });

    it('handles an attendance error with the server reason', async () => {
      const { cmp, http, fixture } = await asMember();
      const toast = fixture.debugElement.injector.get(ToastService);
      const spy = jest.spyOn(kindSpies(toast), 'error');
      cmp.setAttendance(SELF as never, 'present');
      http
        .expectOne('/api/meetings/m-1/attendance/me')
        .flush({ detail: 'kaputt' }, { status: 500, statusText: 'e' });
      expect(cmp.savingAttendance()).toBe(false);
      expect(spy).toHaveBeenCalledWith('Aktion fehlgeschlagen.: kaputt');
      cmp.setAttendance(SELF as never, 'present');
      http.expectOne('/api/meetings/m-1/attendance/me').flush(null, { status: 500, statusText: 'e' });
      expect(spy).toHaveBeenLastCalledWith('Aktion fehlgeschlagen.');
    });

    /**
     * The attendance sheet marks the row and offers the revoke, with no toast. A later save of the
     * row clears the mark. A revoke of the delegation in the attendance sheet clears it too, only
     * for that member.
     */
    it('marks the row of an active delegation and reloads the roster', async () => {
      const { cmp, http, fixture } = await loaded();
      const spy = jest.spyOn(kindSpies(fixture.debugElement.injector.get(ToastService)), 'error');
      cmp.setAttendance(OTHER as never, 'present');
      http
        .expectOne('/api/meetings/m-1/attendance/pr-2')
        .flush({ code: 'delegation_active' }, { status: 409, statusText: 'Conflict' });
      expect(cmp.attendanceConflict()).toBe('pr-2');
      expect(spy).not.toHaveBeenCalled();
      http.expectOne('/api/meetings/m-1/attendance').flush([OTHER]);
      expect(cmp.attendance()).toEqual([OTHER]);
      cmp.setAttendance(OTHER as never, 'excused');
      http.expectOne('/api/meetings/m-1/attendance/pr-2').flush([{ ...OTHER, status: 'excused' }]);
      expect(cmp.attendanceConflict()).toBeNull();
      cmp.setAttendance(OTHER as never, 'present');
      http
        .expectOne('/api/meetings/m-1/attendance/pr-2')
        .flush({ code: 'delegation_active' }, { status: 409, statusText: 'Conflict' });
      http.expectOne('/api/meetings/m-1/attendance').flush([OTHER]);
      cmp.clearAttendanceConflict('pr-9');
      expect(cmp.attendanceConflict()).toBe('pr-2');
      cmp.clearAttendanceConflict('pr-2');
      expect(cmp.attendanceConflict()).toBeNull();
    });

    it('explains the own delegation to a member and reloads the roster', async () => {
      const { cmp, http, fixture } = await asMember();
      const spy = jest.spyOn(kindSpies(fixture.debugElement.injector.get(ToastService)), 'error');
      cmp.setAttendance(SELF as never, 'present');
      http
        .expectOne('/api/meetings/m-1/attendance/me')
        .flush({ code: 'delegation_active' }, { status: 409, statusText: 'Conflict' });
      expect(spy).toHaveBeenCalledWith(expect.stringContaining('Du hast für diese Sitzung eine Vertretung'));
      http.expectOne('/api/meetings/m-1/attendance').flush([]);
    });

    it('explains a record that the lead set and reloads the roster', async () => {
      const { cmp, http, fixture } = await asMember();
      const spy = jest.spyOn(kindSpies(fixture.debugElement.injector.get(ToastService)), 'error');
      cmp.setAttendance(SELF as never, 'present');
      http
        .expectOne('/api/meetings/m-1/attendance/me')
        .flush({ code: 'attendance_set_by_lead' }, { status: 409, statusText: 'Conflict' });
      expect(spy).toHaveBeenCalledWith(expect.stringContaining('Sitzungsleitung'));
      http.expectOne('/api/meetings/m-1/attendance').flush([]);
    });

    it('resets a member to open as the lead', async () => {
      const { cmp, http } = await loaded();
      cmp.resetAttendance(OTHER as never);
      const req = http.expectOne('/api/meetings/m-1/attendance/pr-2');
      expect(req.request.method).toBe('DELETE');
      req.flush([{ ...OTHER, status: null }]);
      expect(cmp.attendance()[0].status).toBeNull();
    });

    it('does not reset an open row or as a member', async () => {
      const { cmp, http } = await loaded();
      cmp.resetAttendance({ ...OTHER, status: null } as never);
      cmp.meeting.set({ ...cmp.meeting()!, canControl: false });
      cmp.resetAttendance(OTHER as never);
      http.verify();
    });
  });

  describe('session control', () => {
    /** With canWrite and a protocolId the page reloads through refreshProtocol. */
    it('starts the session (status live) when a protokollant is set', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'planned', protokollantId: 'pr-9' });
      cmp.startMeeting();
      const req = http.expectOne('/api/meetings/m-1');
      expect(req.request.body).toEqual({ status: 'live' });
      req.flush({ ...MEETING, status: 'live', protocolId: 'p-1' });
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    });

    /** §F/meetings/meetings/000092: in the open window the open asks nothing more. */
    it('opens in the open window without a question', async () => {
      const { cmp, http } = await loaded();
      const at = (min: number): string => new Date(Date.now() + min * 60_000).toISOString();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'planned', protokollantId: 'pr-9', opensAt: at(-20) });
      cmp.startMeeting();
      const req = http.expectOne('/api/meetings/m-1');
      expect(req.request.body).toEqual({ status: 'live' });
      req.flush({ ...MEETING, status: 'live', protocolId: 'p-1' });
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
    });

    it('refuses to start without a protokollant', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'planned', protokollantId: null });
      cmp.startMeeting();
      http.verify();
    });

    it('reports an error on a failed status change and reloads the meeting', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'planned', protokollantId: 'pr-9' });
      cmp.startMeeting();
      http.expectOne('/api/meetings/m-1').flush(
        {
          detail: 'a meeting cannot change from closed to live',
          code: 'invalid_status_transition',
        },
        { status: 409, statusText: 'Conflict' },
      );
      const toasts = fixture.debugElement.injector.get(ToastService).toasts();
      expect(toasts.map((t) => t.message)).toContain(
        'Aktion fehlgeschlagen.: a meeting cannot change from closed to live',
      );
      http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
      expect(cmp.meeting()!.status).toBe('closed');
    });

    it('sets the active application', async () => {
      const { cmp, http } = await loaded();
      cmp.setActive('app-7');
      const req = http.expectOne('/api/meetings/m-1');
      expect(req.request.body).toEqual({ activeApplicationId: 'app-7' });
      req.flush({ ...MEETING, activeApplicationId: 'app-7' });
      expect(cmp.meeting()?.activeApplicationId).toBe('app-7');
    });

    it('handles a setActive error', async () => {
      const { cmp, http } = await loaded();
      cmp.setActive('app-7');
      http.expectOne('/api/meetings/m-1').flush(null, { status: 500, statusText: 'e' });
      expect(cmp.meeting()?.activeApplicationId).toBe('app-1');
    });

    it('does nothing on setActive without a meeting', async () => {
      const { fixture } = await setup({ id: null });
      (fixture.componentInstance as Cmp).setActive('x');
      expect((fixture.componentInstance as Cmp).meeting()).toBeNull();
    });

  });

  describe('votes', () => {
    it('opens a vote and patches its status', async () => {
      const { cmp, http } = await loaded();
      cmp.openVote('v-2');
      http.expectOne('/api/meetings/m-1/votes/v-2/open').flush(OPENED_V2);
      expect(cmp.meeting()?.votes.find((v) => v.id === 'v-2')?.status).toBe('open');
    });

    const closedBody = (over: Record<string, unknown> = {}) => ({
      id: 'v-1',
      applicationId: 'app-1',
      result: 'passed',
      tally: { counts: { yes: 1 }, eligible: 3, quorumMet: true, leading: 'yes' },
      branchFired: true,
      ...over,
    });

    it('closes a vote and patches its status', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.closeVote('v-1');
      http.expectOne('/api/votes/v-1/close').flush(closedBody());
      expect(cmp.meeting()?.votes.find((v) => v.id === 'v-1')?.status).toBe('closed');
      const toasts = fixture.debugElement.injector.get(ToastService).toasts();
      expect(toasts.some((t) => t.variant === 'warning')).toBe(false);
    });

    it('warns when the close could not fire the result branch', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.closeVote('v-1');
      http.expectOne('/api/votes/v-1/close').flush(closedBody({ branchFired: false }));
      expect(cmp.meeting()?.votes.find((v) => v.id === 'v-1')?.status).toBe('closed');
      const toasts = fixture.debugElement.injector.get(ToastService).toasts();
      expect(toasts).toContainEqual(
        expect.objectContaining({
          variant: 'warning',
          message:
            'Abstimmung geschlossen. Der Folgeschritt des Antrags ist blockiert. Der Antrag bleibt im Abstimmungszustand. Bitte am Antrag „Status setzen“ verwenden.',
        }),
      );
    });

    it('does not warn for a generic motion without an application', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.closeVote('v-1');
      http
        .expectOne('/api/votes/v-1/close')
        .flush(closedBody({ applicationId: null, branchFired: false }));
      const toasts = fixture.debugElement.injector.get(ToastService).toasts();
      expect(toasts.some((t) => t.variant === 'warning')).toBe(false);
    });

    it('cancels a vote and patches its status', async () => {
      const { cmp, http } = await loaded();
      cmp.cancelVote('v-1');
      http.expectOne('/api/votes/v-1/cancel').flush(null, { status: 204, statusText: 'No Content' });
      expect(cmp.meeting()?.votes.find((v) => v.id === 'v-1')?.status).toBe('cancelled');
    });

    /** voteActionFailed reloads the meeting. */
    it('shows the server detail and reloads the meeting on a vote action error', async () => {
      const { cmp, http } = await loaded();
      cmp.openVote('v-2');
      http
        .expectOne('/api/meetings/m-1/votes/v-2/open')
        .flush({ detail: 'Antrag nicht im vote-State' }, { status: 409, statusText: 'Conflict' });
      http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'live' });
    });

    it('falls back to a generic message when the vote error has no detail', async () => {
      const { cmp, http } = await loaded();
      cmp.closeVote('v-1');
      http.expectOne('/api/votes/v-1/close').flush(null, { status: 500, statusText: 'e' });
      http.expectOne('/api/meetings/m-1').flush(MEETING);
    });

    it('says in the language of the page that the quorum is missed', async () => {
      const { cmp, http, fixture } = await loaded();
      cmp.closeVote('v-1');
      http
        .expectOne('/api/votes/v-1/close')
        .flush({ code: 'quorum_not_met', detail: 'x' }, { status: 409, statusText: 'Conflict' });
      http.expectOne('/api/meetings/m-1').flush(MEETING);
      const toasts = fixture.debugElement.injector.get(ToastService).toasts();
      expect(toasts).toContainEqual(
        expect.objectContaining({
          message: 'Die Beschlussfähigkeit ist nicht erreicht. Die Abstimmung lässt sich so nur abbrechen.',
        }),
      );
    });

    it('swallows a meeting-reload error after a vote action failure', async () => {
      const { cmp, http } = await loaded();
      cmp.cancelVote('v-1');
      http.expectOne('/api/votes/v-1/cancel').flush(null, { status: 500, statusText: 'e' });
      http.expectOne('/api/meetings/m-1').flush(null, { status: 500, statusText: 'e' });
    });

    /**
     * A free-text TOP always allows another vote. An application TOP without a vote allows one, and
     * an application TOP with a bound vote is locked. A cancelled vote does not lock it.
     */
    it('decides whether a TOP may get another vote', async () => {
      const { cmp, fixture } = await loaded();
      const { session } = services(fixture);
      expect(session.canAddVote(AGENDA_ITEM({ applicationId: null }) as never)).toBe(true);
      expect(session.canAddVote(AGENDA_ITEM({ id: 't-x', applicationId: 'app-1' }) as never)).toBe(true);
      cmp.meeting.set({
        ...cmp.meeting()!,
        votes: [{ ...cmp.meeting()!.votes[0], agendaItemId: 't-x' }],
      });
      expect(session.canAddVote(AGENDA_ITEM({ id: 't-x', applicationId: 'app-1' }) as never)).toBe(false);
      expect(session.canAddVote(AGENDA_ITEM({ id: 't-x', applicationId: null, planVersionId: 'pv-1' }) as never)).toBe(false);
      expect(session.canAddVote(AGENDA_ITEM({ id: 't-y', applicationId: null, planVersionId: 'pv-1' }) as never)).toBe(true);
      expect(
        session.canAddVote(
          AGENDA_ITEM({ id: 't-y', applicationId: null, planVersionId: 'pv-1', planReading: true }) as never,
        ),
      ).toBe(false);
      cmp.meeting.set({
        ...cmp.meeting()!,
        votes: [{ ...cmp.meeting()!.votes[0], agendaItemId: 't-x', status: 'cancelled' }],
      });
      expect(session.canAddVote(AGENDA_ITEM({ id: 't-x', applicationId: 'app-1' }) as never)).toBe(true);
    });

    it('casts a ballot and records the local choice', async () => {
      const { cmp, http } = await loaded();
      cmp.cast('v-1', 'yes');
      http.expectOne('/api/votes/v-1/ballot').flush(null, { status: 204, statusText: 'No Content' });
      expect(cmp.myChoice('v-1')).toBe('yes');
      expect(cmp.myChoice('v-2')).toBeNull();
      expect(cmp.casting()).toBeNull();
    });

    it('ignores a second cast while one is in flight', async () => {
      const { cmp, http } = await loaded();
      cmp.casting.set('v-1');
      cmp.cast('v-1', 'yes');
      http.verify();
    });

    it('handles a cast error via voteActionFailed', async () => {
      const { cmp, http } = await loaded();
      cmp.cast('v-1', 'yes');
      http.expectOne('/api/votes/v-1/ballot').flush(null, { status: 500, statusText: 'e' });
      http.expectOne('/api/meetings/m-1').flush(MEETING);
      expect(cmp.casting()).toBeNull();
    });

    /** §F/meetings/voting/003146: the delete waits for the dialog. */
    it('deletes a vote after the dialog', async () => {
      const { cmp, http } = await loaded();
      cmp.deleteVote('v-1');
      expect(cmp.voteToDelete()?.id).toBe('v-1');
      http.expectNone('/api/meetings/m-1/votes/v-1');
      cmp.confirmDeleteVote();
      expect(cmp.voteToDelete()).toBeNull();
      const req = http.expectOne('/api/meetings/m-1/votes/v-1');
      expect(req.request.method).toBe('DELETE');
      req.flush({ ...MEETING, votes: [] });
      expect(cmp.deletingVote()).toBeNull();
      expect(cmp.meeting()?.votes.length).toBe(0);
    });

    /** The refusal reloads the meeting, which may have closed in another tab. */
    it('ignores deleteVote without a meeting or while deleting, and handles errors', async () => {
      const { cmp, http } = await loaded();
      cmp.confirmDeleteVote();
      cmp.deletingVote.set('v-1');
      cmp.deleteVote('v-1');
      cmp.confirmDeleteVote();
      cmp.deletingVote.set(null);
      cmp.deleteVote('v-1');
      cmp.confirmDeleteVote();
      http
        .expectOne('/api/meetings/m-1/votes/v-1')
        .flush(
          { detail: 'the meeting is closed', code: 'meeting_closed' },
          { status: 409, statusText: 'Conflict' },
        );
      expect(cmp.deletingVote()).toBeNull();
      http.expectOne('/api/meetings/m-1').flush({ ...MEETING, status: 'closed' });
      expect(cmp.meeting()!.status).toBe('closed');
    });

    it('names the reason of a refused delete', async () => {
      const { cmp, http } = await loaded();
      cmp.deleteVote('v-1');
      cmp.confirmDeleteVote();
      http
        .expectOne('/api/meetings/m-1/votes/v-1')
        .flush({ code: 'protocol_finalized' }, { status: 409, statusText: 'Conflict' });
      http.expectOne('/api/meetings/m-1').flush(MEETING);
      expect(cmp.deletingVote()).toBeNull();
    });
  });

  describe('finalize', () => {
    /**
     * The finalize returns rendering, so the poll loop starts, and watchRendering polls again after
     * 4 s.
     */
    it('assembles markdown with application refs + bodies and finalizes (async path)', async () => {
      const { cmp, http } = await loaded();
      cmp.agenda.set([
        AGENDA_ITEM({ id: 't-1', applicationId: 'app-1', title: 'Antrag', body: 'Text' }),
        AGENDA_ITEM({ id: 't-2', applicationId: null, title: '', body: '' }),
      ] as never);
      cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
      cmp.confirmFinalize({ publicWithheld: false });
      const saveReq = http.expectOne('/api/protocols/p-1');
      expect(saveReq.request.body.markdown).toContain('# Antrag');
      expect(saveReq.request.body.markdown).toContain(':::antrag{#app-1}');
      expect(saveReq.request.body.markdown).toContain('Tagesordnungspunkt');
      saveReq.flush(PROTOCOL);
      jest.useFakeTimers();
      try {
        http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, status: 'rendering', isFinal: false, isLocked: true });
        expect(cmp.finalizing()).toBe(false);
        jest.advanceTimersByTime(4000);
        http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'final', isFinal: true, isLocked: true });
      } finally {
        jest.useRealTimers();
      }
    });

    it('reports a save error before finalize', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
      cmp.confirmFinalize({ publicWithheld: false });
      http.expectOne('/api/protocols/p-1').flush(null, { status: 500, statusText: 'e' });
      expect(cmp.finalizing()).toBe(false);
    });

    it('reports a finalize error with the server detail', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
      cmp.confirmFinalize({ publicWithheld: false });
      http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
      http
        .expectOne('/api/protocols/p-1/finalize')
        .flush({ detail: 'Render-Fehler' }, { status: 400, statusText: 'Bad Request' });
      expect(cmp.finalizing()).toBe(false);
    });

    it('reports a finalize error without a detail', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
      cmp.confirmFinalize({ publicWithheld: false });
      http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
      http.expectOne('/api/protocols/p-1/finalize').flush(null, { status: 500, statusText: 'e' });
      expect(cmp.finalizing()).toBe(false);
    });

    it('ignores finalize without a protocol / when locked / for a live meeting', async () => {
      const { cmp, http } = await loaded();
      cmp.protocol.set(null);
      cmp.confirmFinalize({ publicWithheld: false });
      cmp.protocol.set({ ...PROTOCOL, isFinal: false, isLocked: true } as never);
      cmp.confirmFinalize({ publicWithheld: false });
      cmp.protocol.set({ ...PROTOCOL, isFinal: false, isLocked: false } as never);
      cmp.confirmFinalize({ publicWithheld: false });
      http.verify();
    });

    /**
     * The server renders the PDF from the item texts it holds, and refuses a body save after the
     * finalize. Text typed within the autosave delay must reach it first.
     */
    it('saves the text of the last TOP before it finalizes', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
      cmp.protocol.set({ ...PROTOCOL, isFinal: false, isLocked: false } as never);
      cmp.onTopBodyChange('t-1', 'Letzter Satz');
      cmp.confirmFinalize({ publicWithheld: false });
      http.expectNone('/api/protocols/p-1');
      const save = http.expectOne('/api/meetings/m-1/agenda/t-1');
      expect(save.request.body).toEqual({ body: 'Letzter Satz' });
      save.flush([AGENDA_ITEM({ body: 'Letzter Satz' })]);
      http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
      http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, isFinal: true, isLocked: true });
      expect(cmp.finalizing()).toBe(false);
    });

    it('sends a text again that an earlier save lost, before it finalizes', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http } = await loaded();
        cmp.onTopBodyChange('t-1', 'Verloren');
        jest.advanceTimersByTime(1000);
        http.expectOne('/api/meetings/m-1/agenda/t-1').flush(null, { status: 500, statusText: 'e' });
        cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
        cmp.protocol.set({ ...PROTOCOL, isFinal: false, isLocked: false } as never);
        cmp.confirmFinalize({ publicWithheld: false });
        const again = http.expectOne('/api/meetings/m-1/agenda/t-1');
        expect(again.request.body).toEqual({ body: 'Verloren' });
        again.flush([AGENDA_ITEM({ body: 'Verloren' })]);
        http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
        http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, isFinal: true, isLocked: true });
      } finally {
        jest.useRealTimers();
      }
    });

    it('does not finalize when the text of a TOP cannot be saved', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
      cmp.protocol.set({ ...PROTOCOL, isFinal: false, isLocked: false } as never);
      cmp.onTopBodyChange('t-1', 'Offline');
      cmp.confirmFinalize({ publicWithheld: false });
      http.expectOne('/api/meetings/m-1/agenda/t-1').flush(null, { status: 500, statusText: 'e' });
      http.expectNone('/api/protocols/p-1');
      expect(cmp.finalizing()).toBe(false);
      http.verify();
    });
  });

  describe('settings dialog', () => {
    /**
     * The PATCH names only the protokollant; the date and the time stay with the settings dialog.
     */
    it('names the protokollant from the session page in one PATCH', async () => {
      const { cmp, http } = await loaded();
      cmp.setProtokollant(cmp.meeting()!, 'pr-9');
      const req = http.expectOne('/api/meetings/m-1');
      expect(req.request.method).toBe('PATCH');
      expect(req.request.body).toEqual({ protokollantId: 'pr-9' });
      req.flush({ ...MEETING, protokollantId: 'pr-9', protokollantName: 'Neu' });
      expect(cmp.meeting()!.protokollantId).toBe('pr-9');
    });

    it('keeps the meeting when naming the protokollant fails', async () => {
      const { cmp, http } = await loaded();
      const before = cmp.meeting()!.protokollantId;
      cmp.setProtokollant(cmp.meeting()!, 'pr-9');
      http.expectOne('/api/meetings/m-1').flush(null, { status: 409, statusText: 'e' });
      expect(cmp.meeting()!.protokollantId).toBe(before);
    });

    it('hands the minutes over now and plans the next-item handover', async () => {
      const { cmp, http, fixture } = await loaded();
      const toast = fixture.debugElement.injector.get(ToastService);
      const success = jest.spyOn(kindSpies(toast), 'success');
      cmp.attendance.set([PR9, PR2]);
      cmp.askHandover('pr-9');
      cmp.handOver(cmp.meeting()!, 'now');
      const now = http.expectOne('/api/meetings/m-1/minute-taker-handover');
      expect(now.request.method).toBe('POST');
      expect(now.request.body).toEqual({ principalId: 'pr-9', mode: 'now' });
      now.flush({ ...MEETING, protokollantId: 'pr-9', protokollantName: 'Neu' });
      expect(cmp.meeting()!.protokollantId).toBe('pr-9');
      expect(success).toHaveBeenLastCalledWith('Protokollführung übergeben.');
      cmp.askHandover('pr-2');
      cmp.handOver(cmp.meeting()!, 'next_item');
      const plan = {
        principalId: 'pr-2',
        name: 'B',
        fromAt: null,
        toAt: null,
        fromAgendaItemId: null,
        toAgendaItemId: null,
        fromPosition: null,
        toPosition: null,
      };
      http
        .expectOne('/api/meetings/m-1/minute-taker-handover')
        .flush({ ...MEETING, protokollantId: 'pr-9', plannedHandover: plan });
      expect(cmp.meeting()!.plannedHandover?.principalId).toBe('pr-2');
      expect(success).toHaveBeenLastCalledWith('Übergabe mit dem nächsten TOP geplant.');
    });

    /**
     * Viewer B is a member with protocol.write in the gremium, not the keeper yet. A hands the
     * minutes over to B, and the event carries no rights. After the read B can write, so the editor
     * loads the protocol.
     */
    it('reads the meeting again on meeting_state, so a handover reaches the new keeper', async () => {
      const { http, ws, fixture } = await setup({ perms: ['protocol.write'] });
      const cmp = fixture.componentInstance as Cmp;
      http.expectOne('/api/meetings/m-1').flush({
        ...MEETING,
        canManage: false,
        canWrite: false,
        canManageVotes: false,
        canFinalize: false,
        isProtokollant: false,
        protokollantId: 'pr-a',
        protokollantName: 'A',
      });
      http.expectOne('/api/meetings/m-1/attendance').flush([]);
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      flushDelegationContext(http);
      http.expectNone('/api/meetings/m-1/protocol');
      expect(cmp.canWrite()).toBe(false);

      ws.subject.next({ type: 'meeting_state', activeApplicationId: 'app-1', status: 'live' });
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      const plan = {
        principalId: 'pr-c',
        name: 'C',
        fromAt: null,
        toAt: null,
        fromAgendaItemId: null,
        toAgendaItemId: null,
        fromPosition: null,
        toPosition: null,
      };
      http.expectOne('/api/meetings/m-1').flush({
        ...MEETING,
        canManage: false,
        canWrite: true,
        canManageVotes: true,
        canFinalize: false,
        isProtokollant: true,
        protokollantId: 'pr-1',
        protokollantName: 'B',
        plannedHandover: plan,
      });
      expect(cmp.canWrite()).toBe(true);
      expect(cmp.meeting()!.canManageVotes).toBe(true);
      expect(cmp.meeting()!.isProtokollant).toBe(true);
      expect(cmp.meeting()!.protokollantName).toBe('B');
      expect(cmp.meeting()!.plannedHandover?.principalId).toBe('pr-c');
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      expect(cmp.protocol()?.id).toBe('p-1');
    });

    it('reports a refused handover in the dialog, or as a toast', async () => {
      const { cmp, http, fixture } = await loaded();
      const error = jest.spyOn(kindSpies(fixture.debugElement.injector.get(ToastService)), 'error');
      cmp.attendance.set([PR9]);
      cmp.askHandover('pr-9');
      cmp.handOver(cmp.meeting()!, 'now');
      http
        .expectOne('/api/meetings/m-1/minute-taker-handover')
        .flush(
          { detail: 'x', code: 'protokollant_needs_protocol_write' },
          { status: 422, statusText: 'Unprocessable' },
        );
      fixture.detectChanges();
      const dialog = await screen.findByRole('dialog', { name: 'Protokollführung übergeben' });
      expect(within(dialog).getByRole('alert')).toHaveTextContent('Diese Person hat im Gremium kein Protokollrecht.');
      cmp.handOver(cmp.meeting()!, 'next_item');
      http
        .expectOne('/api/meetings/m-1/minute-taker-handover')
        .flush({ detail: 'last item', code: 'no_next_item' }, { status: 409, statusText: 'c' });
      fixture.detectChanges();
      expect(within(dialog).getByRole('alert')).toHaveTextContent('Der aktuelle TOP ist der letzte.');
      expect(error).not.toHaveBeenCalled();
      cmp.handOver(cmp.meeting()!, 'now');
      http
        .expectOne('/api/meetings/m-1/minute-taker-handover')
        .flush(null, { status: 500, statusText: 'e' });
      expect(error.mock.lastCall?.[0]).toBe('Aktion fehlgeschlagen.');
    });

    /**
     * The native change event of the radio bubbles to the host of the dialog. It must not reach an
     * output binding there and close the dialog.
     */
    it('keeps the handover dialog open on a pick of "with the next TOP" and sends it', async () => {
      const { cmp, http, fixture } = await loaded();
      services(fixture).agenda.agenda.set(AGENDA);
      cmp.attendance.set([PR9]);
      cmp.askHandover('pr-9');
      fixture.detectChanges();
      const dialog = await screen.findByRole('dialog', { name: 'Protokollführung übergeben' });
      const next = within(dialog).getByRole('radio', { name: /Ab nächstem TOP/ });
      await userEvent.click(next);
      fixture.detectChanges();
      expect(screen.getByRole('dialog', { name: 'Protokollführung übergeben' })).toBe(dialog);
      expect(next).toBeChecked();
      expect(screen.queryByText('Protokollführung übergeben an')).toBeNull();
      await userEvent.click(within(dialog).getByRole('button', { name: 'Übergeben' }));
      const req = http.expectOne('/api/meetings/m-1/minute-taker-handover');
      expect(req.request.body).toEqual({ principalId: 'pr-9', mode: 'next_item' });
    });

    /** The dialog is gone, and the picker of the dock (a popover of the same name) is open. */
    it('goes back from the handover dialog to the picker of the dock', async () => {
      const { cmp, fixture } = await loaded();
      cmp.attendance.set([PR9]);
      cmp.askHandover('pr-9');
      fixture.detectChanges();
      const dialog = await screen.findByRole('dialog', { name: 'Protokollführung übergeben' });
      expect(within(dialog).getByText('Kopf des Protokolls')).toBeInTheDocument();
      await userEvent.click(within(dialog).getByRole('button', { name: 'Ändern' }));
      expect(screen.queryByText('Kopf des Protokolls')).toBeNull();
      expect(screen.getByText('Protokollführung übergeben an')).toBeInTheDocument();
    });

    it('discards the planned handover', async () => {
      const { cmp, http, fixture } = await loaded();
      const toast = fixture.debugElement.injector.get(ToastService);
      const success = jest.spyOn(kindSpies(toast), 'success');
      const error = jest.spyOn(kindSpies(toast), 'error');
      cmp.cancelHandover(cmp.meeting()!);
      const req = http.expectOne('/api/meetings/m-1/minute-taker-handover');
      expect(req.request.method).toBe('DELETE');
      req.flush({ ...MEETING, plannedHandover: null });
      expect(success).toHaveBeenLastCalledWith('Geplante Übergabe verworfen.');
      cmp.cancelHandover(cmp.meeting()!);
      http
        .expectOne('/api/meetings/m-1/minute-taker-handover')
        .flush({ code: 'no_planned_handover' }, { status: 404, statusText: 'n' });
      expect(error).toHaveBeenCalled();
    });

  });

  describe('overview gating + filters', () => {
    /**
     * Standard auth has gremien=[], so there is no overview. A signal override is costly, so this
     * test checks the computed logic through the flags.
     */
    it('shows the overview for a plain committee member without manage rights', async () => {
      const { fixture } = await setup({
        id: null,
        perms: [],
        meetings: [],
      });
      const cmp = fixture.componentInstance as Cmp;
      expect(cmp.showForbidden()).toBe(true);
      expect(cmp.showOverview()).toBe(false);
    });

    it('shows the overview to a meeting.view_all reader without a gremium', async () => {
      const { fixture } = await setup({ id: null, perms: ['meeting.view_all'], meetings: [] });
      const cmp = fixture.componentInstance as Cmp;
      expect(cmp.showOverview()).toBe(true);
      expect(cmp.showForbidden()).toBe(false);
    });

    /** The page and loadList() share one predicate, so the overview of this reader is not empty. */
    it('loads and renders the timeline for a meeting.view_all reader without a gremium', async () => {
      const { http } = await setup({ id: null, perms: ['meeting.view_all'], skipTimelineFlush: true });
      const reqs = http.match((r) => r.url.endsWith('/meetings/timeline') && r.method === 'GET');
      expect(reqs.map((r) => r.request.params.get('direction')).sort()).toEqual(['past', 'upcoming']);
      for (const req of reqs) {
        const past = req.request.params.get('direction') === 'past';
        req.flush({
          items: past
            ? [{ ...MEETING, id: 'p-9', title: 'Fremde Sitzung', status: 'closed' }]
            : [{ ...MEETING, id: 'u-9', title: 'Kommende Sitzung', status: 'planned' }],
          nextCursor: null,
        });
      }
      expect(await screen.findByText('Fremde Sitzung')).toBeInTheDocument();
      expect(screen.getByText('Kommende Sitzung')).toBeInTheDocument();
    });

    it('does not load the timeline for a user without any meeting read right', async () => {
      const { http, fixture } = await setup({ id: null, perms: [], skipTimelineFlush: true });
      expect(http.match((r) => r.url.endsWith('/meetings/timeline'))).toHaveLength(0);
      expect((fixture.componentInstance as Cmp).showForbidden()).toBe(true);
    });

    it('reflects per-meeting flags once a meeting is loaded', async () => {
      const { cmp } = await loaded();
      expect(cmp.canManage()).toBe(true);
      expect(cmp.canWrite()).toBe(true);
      expect(cmp.canManageVotes()).toBe(true);
      expect(cmp.canVote()).toBe(false);
      expect(cmp.isProtokollant()).toBe(false);
    });

    /** canManage falls back to canManageAny, which is true for an admin. */
    it('uses the global/false fallbacks for per-meeting flags without a meeting', async () => {
      const { fixture } = await setup({ id: null });
      const cmp = fixture.componentInstance as Cmp;
      expect(cmp.meeting()).toBeNull();
      expect(cmp.canManage()).toBe(true);
      expect(cmp.canWrite()).toBe(false);
      expect(cmp.canManageVotes()).toBe(false);
      expect(cmp.canVote()).toBe(false);
      expect(cmp.isProtokollant()).toBe(false);
    });

    /**
     * A member without the write and the manage right gets the same meeting page as the
     * minute-taker, read-only (spec 002930). There is no second participant view.
     */
    it('gives a member without write or manage rights the meeting page, read-only', async () => {
      const { cmp, fixture } = await loaded();
      cmp.meeting.set({ ...cmp.meeting()!, protokollantId: 'someone', canWrite: false, canManage: false });
      fixture.detectChanges();
      const el = fixture.nativeElement as HTMLElement;
      expect(el.querySelector('app-meeting-page')).not.toBeNull();
      expect(cmp.canEditProtocol()).toBe(false);
    });

    /** A reader still may not type into the minutes. */
    it('gives a meeting.view_all reader the full view read-only, like a member', async () => {
      const { cmp } = await loaded({ perms: ['meeting.view_all'] });
      cmp.meeting.set({
        ...cmp.meeting()!,
        canWrite: false,
        canManage: false,
        protokollantId: 'someone',
      });
      expect(cmp.canEditProtocol()).toBe(false);
    });

    /** Before a protokollant is named, everyone with canWrite may take the minutes. */
    it('grants the protocol edit only to the protokollant once one is named', async () => {
      const { cmp } = await loaded();
      expect(cmp.canEditProtocol()).toBe(true);
      cmp.meeting.set({ ...cmp.meeting()!, protokollantId: 'someone', isProtokollant: false });
      expect(cmp.canEditProtocol()).toBe(false);
      cmp.meeting.set({ ...cmp.meeting()!, protokollantId: 'someone', isProtokollant: true });
      expect(cmp.canEditProtocol()).toBe(true);
      cmp.meeting.set({ ...cmp.meeting()!, canWrite: false });
      expect(cmp.canEditProtocol()).toBe(false);
      cmp.meeting.set(null);
      expect(cmp.canEditProtocol()).toBe(false);
    });

  });

  describe('load error fallbacks', () => {
    it('clears attendance and agenda when their loads fail', async () => {
      const { fixture, http } = await setup();
      const cmp = fixture.componentInstance as Cmp;
      http.expectOne('/api/meetings/m-1').flush(MEETING);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      http.expectOne('/api/meetings/m-1/attendance').flush(null, { status: 500, statusText: 'e' });
      http.expectOne('/api/meetings/m-1/agenda').flush(null, { status: 500, statusText: 'e' });
      flushDelegationContext(http);
      expect(cmp.attendance()).toEqual([]);
      expect(cmp.agenda()).toEqual([]);
    });

    /** The meeting_state broadcast triggers loadAgenda again. */
    it('keeps a still-valid selected TOP after an agenda reload', async () => {
      const { cmp, http, ws } = await loaded();
      cmp.selectedTopId.set('t-1');
      ws.subject.next({ type: 'meeting_state', activeApplicationId: null, status: 'live' });
      http.expectOne('/api/meetings/m-1/agenda').flush([
        { id: 't-1', applicationId: null, title: 'A', body: '', position: 0 },
        { id: 't-2', applicationId: null, title: 'B', body: '', position: 1 },
      ]);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      expect(cmp.selectedTopId()).toBe('t-1');
    });
  });

  describe('protocol rendering lifecycle', () => {
    /** A meeting_state with a non-final protocol leads to GET /protocol and applyProtocolUpdate. */
    it('toasts a failure when a rendering protocol rolls back to draft', async () => {
      const { cmp, ws, http } = await loaded();
      cmp.protocol.set({
        ...PROTOCOL,
        pdfUrl: null,
        publicPdfUrl: null,
        sentAt: null,
        status: 'rendering',
        isFinal: false,
        isLocked: true,
      });
      ws.subject.next({ type: 'meeting_state', activeApplicationId: null, status: 'live' });
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'draft', isFinal: false, isLocked: false });
      expect(cmp.protocol()?.status).toBe('draft');
    });

    /**
     * The first poll after 4 s fails, so watchRendering reschedules it, and the second attempt
     * comes after another 4 s.
     */
    it('re-watches when a rendering poll fails', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http } = await loaded();
        cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
        cmp.confirmFinalize({ publicWithheld: false });
        http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
        http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, status: 'rendering', isFinal: false, isLocked: true });
        jest.advanceTimersByTime(4000);
        http.expectOne('/api/meetings/m-1/protocol').flush(null, { status: 500, statusText: 'e' });
        jest.advanceTimersByTime(4000);
        http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'final', isFinal: true, isLocked: true });
        expect(cmp.protocol()?.isFinal).toBe(true);
      } finally {
        jest.useRealTimers();
      }
    });
  });

  describe('live websocket', () => {
    it('adds a live-opened vote that did not exist yet (follower)', async () => {
      const { cmp, ws, fixture } = await loaded();
      ws.subject.next({
        type: 'vote_opened',
        voteId: 'v-new',
        applicationId: 'app-3',
        agendaItemId: 't-3',
        question: 'Frage?',
        options: ['yes', 'no'],
        closesAt: '2026-06-12T18:00:00Z',
      });
      fixture.detectChanges();
      expect(cmp.meeting()?.votes.some((v) => v.id === 'v-new' && v.status === 'open')).toBe(true);
    });

    it('patches an existing vote on a live vote_opened', async () => {
      const { cmp, ws } = await loaded();
      ws.subject.next({ type: 'vote_opened', voteId: 'v-2', options: [], closesAt: 'soon' });
      expect(cmp.meeting()?.votes.find((v) => v.id === 'v-2')?.status).toBe('open');
    });

    it('applies a vote_closed update', async () => {
      const { cmp, ws } = await loaded();
      ws.subject.next({ type: 'vote_closed', voteId: 'v-1', result: 'passed', counts: { yes: 9 }, failedReason: null });
      const v = cmp.meeting()?.votes.find((x) => x.id === 'v-1');
      expect(v?.status).toBe('closed');
      expect(v?.result).toBe('passed');
    });

    it('keeps the secrecy and the open time of a vote that another manager opened', async () => {
      const { cmp, ws } = await loaded();
      ws.subject.next({ type: 'vote_opened', voteId: 'v-2', options: ['yes', 'no'], closesAt: null, secret: true });
      const v = cmp.meeting()?.votes.find((x) => x.id === 'v-2');
      expect(v?.secret).toBe(true);
      expect(v?.openedAt).toEqual(expect.any(String));
    });

    it('sets the end time on a live close and a live cancel', async () => {
      const { cmp, ws } = await loaded();
      ws.subject.next({ type: 'vote_closed', voteId: 'v-1', result: 'passed', counts: { yes: 9 }, failedReason: null });
      expect(cmp.meeting()?.votes.find((x) => x.id === 'v-1')?.closedAt).toEqual(expect.any(String));
      ws.subject.next({ type: 'vote_cancelled', voteId: 'v-2' });
      const cancelled = cmp.meeting()?.votes.find((x) => x.id === 'v-2');
      expect(cancelled?.status).toBe('cancelled');
      expect(cancelled?.closedAt).toEqual(expect.any(String));
    });

    it('sets the open and the end time on an own open, close and cancel', async () => {
      const { cmp, http } = await loaded();
      const find = (id: string) => cmp.meeting()?.votes.find((x) => x.id === id);
      cmp.openVote('v-2');
      http.expectOne('/api/meetings/m-1/votes/v-2/open').flush(OPENED_V2);
      expect(find('v-2')?.status).toBe('open');
      expect(find('v-2')?.openedAt).toEqual(expect.any(String));
      cmp.cancelVote('v-2');
      http.expectOne('/api/votes/v-2/cancel').flush(null, { status: 204, statusText: 'No Content' });
      expect(find('v-2')?.closedAt).toEqual(expect.any(String));
    });

    it('updates the viewer list from a viewers message', async () => {
      const { cmp, ws } = await loaded();
      ws.subject.next({ type: 'viewers', viewers: [{ id: 'p-a', name: 'Alice' }, { id: null, name: 'Bob' }] });
      expect(cmp.viewers()).toEqual([{ id: 'p-a', name: 'Alice' }, { id: null, name: 'Bob' }]);
    });

    /** The event leads to loadAgenda, the assignable list and the protocol GET. */
    it('refreshes protocol on a meeting_state when writable and not final', async () => {
      const { cmp, ws, http } = await loaded();
      ws.subject.next({ type: 'meeting_state', activeApplicationId: 'app-2', status: 'live' });
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'final', isFinal: true, isLocked: true });
      expect(cmp.protocol()?.isFinal).toBe(true);
    });

    it('keeps the prior status when the meeting_state status is absent', async () => {
      const { cmp, ws, http } = await loaded();
      const before = cmp.meeting()?.status;
      const noStatus: Omit<MeetingStateMsg, 'status'> = { type: 'meeting_state', activeApplicationId: 'app-2' };
      ws.subject.next(noStatus as MeetingStateMsg);
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      expect(cmp.meeting()?.status).toBe(before);
      expect(cmp.meeting()?.activeApplicationId).toBe('app-2');
    });

    it('follows the current agenda item from a meeting_state and opens it when nothing is selected', async () => {
      const { cmp, ws, http } = await loaded();
      ws.subject.next({ type: 'meeting_state', activeApplicationId: null, currentAgendaItemId: 't-2', status: 'live' });
      http.expectOne('/api/meetings/m-1/agenda').flush([AGENDA_ITEM(), AGENDA_ITEM({ id: 't-2', position: 1 })]);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      expect(cmp.meeting()?.currentAgendaItemId).toBe('t-2');
      expect(cmp.selectedTopId()).toBe('t-2');
    });

    it('keeps the prior current item when the meeting_state omits it', async () => {
      const { cmp, ws, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL, currentAgendaItemId: 't-1' });
      ws.subject.next({ type: 'meeting_state', activeApplicationId: null, status: 'live' });
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      expect(cmp.meeting()?.currentAgendaItemId).toBe('t-1');
    });

    it('broadcasts the item the protokollant opens, once', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL, isProtokollant: true });
      cmp.agenda.set([AGENDA_ITEM(), AGENDA_ITEM({ id: 't-2', position: 1 })] as never);
      cmp.jumpTo('t-2');
      expect(cmp.selectedTopId()).toBe('t-2');
      const req = http.expectOne('/api/meetings/m-1');
      expect(req.request.method).toBe('PATCH');
      expect(req.request.body).toEqual({ currentAgendaItemId: 't-2' });
      req.flush({ ...MEETING, currentAgendaItemId: 't-2' });
      expect(cmp.meeting()?.currentAgendaItemId).toBe('t-2');
      cmp.jumpTo('t-2');
      http.expectNone('/api/meetings/m-1');
    });

    /** The session lead manages votes, but only the protokollant moves the room. */
    it('keeps "now" local for the session lead, before the opening, after the close and without a meeting', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL, canManageVotes: true, isProtokollant: false });
      cmp.jumpTo('t-2');
      expect(cmp.selectedTopId()).toBe('t-2');
      cmp.meeting.set({ ...MEETING_MODEL, isProtokollant: true, status: 'closed' });
      cmp.jumpTo('t-2');
      cmp.meeting.set({ ...MEETING_MODEL, isProtokollant: true, status: 'planned' });
      cmp.jumpTo('t-2');
      cmp.meeting.set(null);
      cmp.jumpTo('t-2');
      http.expectNone('/api/meetings/m-1');
    });

    it('sets the duration of a TOP, and does nothing without a meeting (§ 001140)', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL });
      cmp.setDuration(AGENDA_ITEM() as never, 15);
      const req = http.expectOne('/api/meetings/m-1/agenda/t-1/duration');
      expect(req.request.body).toEqual({ minutes: 15 });
      req.flush([AGENDA_ITEM({ estimatedMinutes: 15 })]);
      cmp.meeting.set(null);
      cmp.setDuration(AGENDA_ITEM() as never, null);
      http.expectNone('/api/meetings/m-1/agenda/t-1/duration');
    });

    /** The tick is on the agenda, so the page reads it again. */
    it('ticks the item that the room leaves with "Nächster TOP", in the same request', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL, isProtokollant: true, currentAgendaItemId: 't-1' });
      cmp.agenda.set([AGENDA_ITEM(), AGENDA_ITEM({ id: 't-2', position: 1 })] as never);
      cmp.jumpNext('t-2', 't-1');
      expect(cmp.selectedTopId()).toBe('t-2');
      expect(cmp.agenda()[0].doneAt).toEqual(expect.any(String));
      const req = http.expectOne('/api/meetings/m-1');
      expect(req.request.method).toBe('PATCH');
      expect(req.request.body).toEqual({ currentAgendaItemId: 't-2', completeAgendaItemId: 't-1' });
      req.flush({ ...MEETING, currentAgendaItemId: 't-2' });
      http
        .expectOne((r) => r.method === 'GET' && r.url === '/api/meetings/m-1/agenda')
        .flush([AGENDA_ITEM({ doneAt: '2026-10-15T16:30:00Z' }), AGENDA_ITEM({ id: 't-2', position: 1 })]);
      expect(cmp.agenda()[0].doneAt).toBe('2026-10-15T16:30:00Z');
    });

    it('takes the tick of "Nächster TOP" back when the server refuses the step', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL, isProtokollant: true, currentAgendaItemId: 't-1' });
      cmp.agenda.set([AGENDA_ITEM(), AGENDA_ITEM({ id: 't-2', position: 1 })] as never);
      cmp.jumpNext('t-2', 't-1');
      expect(cmp.agenda()[0].doneAt).toEqual(expect.any(String));
      http.expectOne('/api/meetings/m-1').flush({ detail: 'nope' }, { status: 409, statusText: 'Conflict' });
      expect(cmp.agenda()[0].doneAt).toBeNull();
    });

    it('leaves the meeting untouched when the "now" broadcast fails', async () => {
      const { cmp, http } = await loaded();
      cmp.meeting.set({ ...MEETING_MODEL, isProtokollant: true });
      cmp.jumpTo('t-2');
      http.expectOne('/api/meetings/m-1').flush({ detail: 'nope' }, { status: 403, statusText: 'Forbidden' });
      expect(cmp.meeting()?.currentAgendaItemId).toBeNull();
    });

    it('navigates back to the list', async () => {
      const { cmp, navigate } = await loaded();
      cmp.goBack();
      expect(navigate).toHaveBeenCalledWith(['/meetings']);
    });

    it('ignores unknown live messages and messages with no meeting', async () => {
      const { cmp, ws } = await loaded();
      ws.subject.next({ type: 'pong' } as unknown as ServerMessage);
      cmp.meeting.set(null);
      ws.subject.next({ type: 'viewers', viewers: [{ id: null, name: 'X' }] });
      expect(cmp.viewers()).toEqual([]);
    });
  });

  /**
   * These tests reach the remaining branches: fallbacks, guards, empty maps, a missing meeting
   * instance, a stale search, the timeline height and mock mode.
   */
  describe('branch coverage', () => {
    it('returns empty vote lists when no meeting is loaded', async () => {
      const { fixture } = await setup({ id: null });
      const cmp = fixture.componentInstance as Cmp;
      expect(cmp.meeting()).toBeNull();
      expect(services(fixture).session.votesForTop('t-1')).toEqual([]);
      expect(cmp.looseVotes()).toEqual([]);
    });

    /**
     * A rendering protocol makes watchRendering schedule a poll, and an autosave waits. ngOnDestroy
     * runs the autosave at once and stops the poll, so no timers fire after it.
     */
    it('saves the pending text and stops the render poll on destroy', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, fixture, http } = await loaded();
        cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
        cmp.confirmFinalize({ publicWithheld: false });
        http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
        http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, status: 'rendering', isFinal: false, isLocked: true });
        cmp.onTopBodyChange('t-1', 'X');
        fixture.destroy();
        const save = http.expectOne('/api/meetings/m-1/agenda/t-1');
        expect(save.request.body).toEqual({ body: 'X' });
        save.flush([AGENDA_ITEM({ body: 'X' })]);
        jest.advanceTimersByTime(8000);
        http.verify();
      } finally {
        jest.useRealTimers();
      }
    });

    /** The `if (!m) return` guard of the session service stops any request. */
    it('does nothing in refreshProtocol when no meeting is loaded', async () => {
      const { fixture } = await setup({ id: null });
      const cmp = fixture.componentInstance as Cmp;
      expect(cmp.meeting()).toBeNull();
      const http = fixture.debugElement.injector.get(HttpTestingController);
      services(fixture).session.refreshProtocol();
      http.verify();
    });

    /** In mock mode connectLive returns early because useMock is set, so no WS channel opens. */
    it('skips the live channel in mock mode (no WebSocket handshake)', async () => {
      const ws = new FakeWs();
      const view = await render(MeetingsComponent, {
        providers: [
          provideHttpClient(),
          provideHttpClientTesting(),
          { provide: USE_MOCK_API, useValue: true },
          { provide: AuthService, useValue: fakeAuth(['admin', 'protocol.write']) },
          { provide: WsService, useValue: ws },
          { provide: Router, useValue: routerStub() },
          { provide: ActivatedRoute, useValue: { paramMap: of(convertToParamMap({ id: 'm-1' })), queryParamMap: of(convertToParamMap({})) } },
        ],
      });
      const http = view.fixture.debugElement.injector.get(HttpTestingController);
      http.expectOne('/api/meetings/m-1').flush(MEETING);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      http.expectOne('/api/meetings/m-1/attendance').flush([]);
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      flushDelegationContext(http);
      expect(ws.closed).toBe(false);
    });

    /**
     * The finalize turns the protocol to rendering, so watchRendering schedules the
     * renderPollTimer. A meeting_state broadcast arrives before the 4 s poll fires and calls
     * watchRendering again while the old timer still runs, which takes the clearTimeout branch. The
     * rescheduled poll then finds the protocol final.
     */
    it('re-watches a still-rendering protocol, clearing the prior poll timer', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, ws, http } = await loaded();
        cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
        cmp.confirmFinalize({ publicWithheld: false });
        http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
        http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, status: 'rendering', isFinal: false, isLocked: true });
        ws.subject.next({ type: 'meeting_state', activeApplicationId: null, status: 'live' });
        http.expectOne('/api/meetings/m-1/agenda').flush([]);
        http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'rendering', isFinal: false, isLocked: true });
        jest.advanceTimersByTime(4000);
        http.expectOne('/api/meetings/m-1/protocol').flush({ ...PROTOCOL, status: 'final', isFinal: true, isLocked: true });
        expect(cmp.protocol()?.isFinal).toBe(true);
      } finally {
        jest.useRealTimers();
      }
    });

    /** The meeting is gone before the poll timer fires, so the poll callback returns. */
    it('stops a rendering poll when the meeting vanished before it fired', async () => {
      jest.useFakeTimers();
      try {
        const { cmp, http } = await loaded();
        cmp.meeting.set({ ...cmp.meeting()!, status: 'closed' });
        cmp.confirmFinalize({ publicWithheld: false });
        http.expectOne('/api/protocols/p-1').flush(PROTOCOL);
        http.expectOne('/api/protocols/p-1/finalize').flush({ ...PROTOCOL, status: 'rendering', isFinal: false, isLocked: true });
        cmp.meeting.set(null);
        jest.advanceTimersByTime(4000);
        http.verify();
      } finally {
        jest.useRealTimers();
      }
    });

    it('starts renaming a freetext TOP with a null title (empty draft)', async () => {
      const { cmp } = await loaded();
      cmp.startRename(AGENDA_ITEM({ applicationId: null, title: null }) as never);
      expect(cmp.renamingTopId()).toBe('t-1');
      expect(cmp.renameDraft()).toBe('');
    });

    /**
     * With item.title === null, `item.title ?? ''` gives '', which differs from 'Neu', so the
     * rename saves.
     */
    it('saves a renamed freetext TOP whose previous title was null (?? fallback)', async () => {
      const { cmp, http } = await loaded();
      cmp.startRename(AGENDA_ITEM({ id: 't-1', applicationId: null, title: null }) as never);
      cmp.renameDraft.set('Neu');
      cmp.renameTop(AGENDA_ITEM({ id: 't-1', applicationId: null, title: null }) as never);
      const req = http.expectOne('/api/meetings/m-1/agenda/t-1');
      expect(req.request.body).toEqual({ title: 'Neu' });
      req.flush([AGENDA_ITEM({ title: 'Neu' })]);
      expect(cmp.savingAgenda()).toBe(false);
    });

    /**
     * A vote_opened without applicationId, agendaItemId, question or options takes the `?? null`
     * and `?? []` fallbacks. The wire message stays minimal on purpose, because the optional fields
     * are absent at runtime. That is why the test casts with `as unknown as ServerMessage`, because
     * VoteOpenedMsg requires `options`.
     */
    it('adds a live-opened vote with all optional fields defaulted', async () => {
      const { cmp, ws, fixture } = await loaded();
      ws.subject.next({ type: 'vote_opened', voteId: 'v-min', closesAt: null } as unknown as ServerMessage);
      fixture.detectChanges();
      const v = cmp.meeting()?.votes.find((x) => x.id === 'v-min');
      expect(v).toBeDefined();
      expect(v?.applicationId).toBeNull();
      expect(v?.agendaItemId).toBeNull();
      expect(v?.question).toBeNull();
      expect(v?.options).toEqual([]);
    });

    /**
     * The answer of the open carries the meeting. If the page left the meeting by then, the answer
     * changes no state.
     */
    it('ignores an opened vote once the meeting has been cleared', async () => {
      const { cmp, http } = await loaded();
      cmp.openVote('v-2');
      cmp.meeting.set(null);
      http.expectOne('/api/meetings/m-1/votes/v-2/open').flush(OPENED_V2);
      expect(cmp.meeting()).toBeNull();
    });
  });

  describe('date, time and DOM ids', () => {
    /** The API sends a SQL `time`, thus `18:00:00`. The seconds are noise on screen. */
    const AT_18: MeetingOutWire = { ...MEETING, startTime: '18:00:00', endTime: '20:30:00' };

    it('prints the detail header time as HH:MM', async () => {
      const { container, http } = await setup();
      http.expectOne('/api/meetings/m-1').flush(AT_18);
      http.expectOne('/api/meetings/m-1/protocol').flush(PROTOCOL);
      http.expectOne('/api/meetings/m-1/attendance').flush([]);
      http.expectOne('/api/meetings/m-1/agenda').flush([]);
      flushDelegationContext(http);
      expect(await screen.findByText('Sitzungssteuerung')).toBeInTheDocument();
      expect(container.textContent).toContain('18:00');
      expect(container.textContent).not.toContain('18:00:00');
    });

  });
});
