import {
  DestroyRef,
  Injectable,
  type OnDestroy,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { HttpErrorResponse } from '@angular/common/http';
import type { Observable } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { USE_MOCK_API } from '@core/api/api.config';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import type {
  AgendaItem,
  Attendance,
  AttendanceStatus,
  Meeting,
  MeetingPatchBody,
  MeetingVote,
  Protocol,
  SelfAttendanceStatus,
  Uuid,
} from '@core/api/models';
import { WsService, type MeetingChannel } from '@core/ws/ws.service';
import { PageResumeService } from '@core/browser/page-resume.service';
import type { BodyDraftMsg, LiveViewer, ServerMessage } from '@core/ws/ws-messages';
import { ToastService } from '@stupa-makers/ui-kit';
import { MeetingAgendaService } from './meeting-agenda.service';
import { MeetingGuestsService } from './meeting-guests.service';
import { openWindowState } from './open-window.util';
import {
  assembleProtocolMarkdown,
  canReportOwn,
  liveOpenedVote,
} from './meetings-display.util';
import { problemCode, problemDetail } from '@core/api/problem';
import { deleteConflictKey } from '../voting/delete-vote-dialog/delete-vote-dialog.component';
import type { TranslationKey } from '@core/i18n/translations';
import { withEntry } from '@shared/util/immutable';

/** The shortest time between two live drafts of the protokollant. */
const DRAFT_INTERVAL_MS = 300;

/**
 * State and actions of the loaded meeting (detail route): meeting control,
 * live votes over WebSocket, protocol lifecycle and attendance.
 * RBAC here gates the UI only. The server authorizes every action.
 * Provided by MeetingsComponent.
 */
/** The refusals of the draft mail and of the approval mark, with their text. */
const PROTOCOL_REFUSALS: Readonly<Record<string, TranslationKey>> = {
  meeting_live: 'meetings.toast.draftLive',
  protocol_not_final: 'meetings.toast.protocolNotFinal',
  invalid_approval_meeting: 'meetings.toast.approvalMeetingInvalid',
  protocol_approved: 'meetings.toast.protocolApprovedLocked',
  protocol_no_recipients: 'meetings.toast.protocolNoRecipient',
  protocol_pdf_missing: 'meetings.toast.protocolPdfMissing',
};

@Injectable()
export class MeetingSessionService implements OnDestroy {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly ws = inject(WsService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly useMock = inject(USE_MOCK_API);
  private readonly pageResume = inject(PageResumeService);
  private readonly agendaSvc = inject(MeetingAgendaService);
  /** The join requests and the guests; provided beside this service. */
  private readonly guests = inject(MeetingGuestsService, { optional: true });

  constructor() {
    effect(() => {
      const m = this.meeting();
      untracked(() => this.guests?.sync(m));
    });
    this.pageResume.resume$
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.onResume());
  }

  readonly loading = signal(false);
  readonly error = signal(false);
  readonly meeting = signal<Meeting | null>(null);
  readonly protocol = signal<Protocol | null>(null);

  readonly attendance = signal<Attendance[]>([]);
  /** Live viewers of the meeting page (WS `viewers`). */
  readonly viewers = signal<readonly LiveViewer[]>([]);
  readonly savingAttendance = signal(false);
  /**
   * The member whose "present" the server refused with 409 `delegation_active`. The
   * attendance sheet marks the row and offers the revoke of the delegation.
   */
  readonly attendanceConflict = signal<Uuid | null>(null);

  /** Date/time editor of an already created, planned meeting. */
  readonly planDate = signal('');
  readonly planTime = signal('');
  readonly savingDate = signal(false);

  readonly finalizing = signal(false);
  /** Poll fallback while the worker renders the protocol. */
  private renderPollTimer: ReturnType<typeof setTimeout> | null = null;

  /** The vote with a cast in flight, and the vote with a delete in flight. */
  readonly casting = signal<Uuid | null>(null);
  readonly deletingVote = signal<Uuid | null>(null);
  /** Own choice per vote (local, highlights the picked option). */
  readonly myChoices = signal<Record<string, string>>({});

  private channel: MeetingChannel | null = null;
  /** Failed reconnects in a row without a frame of the server (spec 001738). */
  private liveAttempts = 0;
  private liveTimer: ReturnType<typeof setTimeout> | null = null;
  private destroyed = false;
  /** Counts the vote events of the live channel, so a slower read cannot undo one. */
  private voteEvents = 0;
  /**
   * The sequence number of the next live draft. It starts at the clock time of the
   * editor session and rises per frame, so the drafts of a reloaded page stay above the
   * drafts of the page before it.
   */
  private draftSeq = Date.now();
  /** The time of the last sent draft, and the draft that waits for the throttle. */
  private draftSentAt = 0;
  private draftTimer: ReturnType<typeof setTimeout> | null = null;
  private draftPending: { itemId: Uuid; body: string } | null = null;
  /** The highest draft sequence number seen per agenda item (viewer side). */
  private draftSeen: ReadonlyMap<Uuid, number> = new Map();

  /** `team.meeting.run` from a role of the root team manages the meetings of every team
   *  (spec 003538). Everybody else manages per team, which the server reports as `canManage`. */
  readonly canManageAny = computed(() => this.auth.can('team.meeting.run'));
  readonly canManage = computed(() => this.meeting()?.canManage ?? this.canManageAny());
  readonly canWrite = computed(() => this.meeting()?.canWrite ?? false);
  readonly canManageVotes = computed(() => this.meeting()?.canManageVotes ?? false);
  readonly canVote = computed(() => this.meeting()?.canVote ?? false);
  /** Global read of every meeting: `team.meeting.view`, or `team.meeting.edit`, which reads
   *  every meeting it edits (spec 003576). */
  readonly canViewAll = computed(
    () => this.auth.can('team.meeting.view') || this.auth.can('team.meeting.edit'),
  );
  /** The server resolves this. The FE only knows `principal.sub`, not the principal id. */
  readonly isProtokollant = computed(() => this.meeting()?.isProtokollant ?? false);
  /**
   * Write the minutes. Two people must not type into one protocol, so in a live
   * meeting with a named protokollant only that person edits it. Everybody else with
   * `canWrite` reads the pane. The server grants `canWrite` to the protokollant,
   * the manager and any `team.protocol.edit` role alike, so this last step is the
   * frontend's alone.
   *
   * Before the start and after the close there is no live keeper to protect. Every
   * writer prepares the text of a planned meeting, and every writer edits the draft of
   * a closed one: the session lead, the finalizer and an earlier keeper, not only
   * the last one. A final protocol stays locked through `Protocol.isLocked`.
   */
  readonly canEditProtocol = computed(() => {
    const m = this.meeting();
    // `team.meeting.edit` writes the agenda item texts too (spec 003576).
    if (!m || (!m.canWrite && !this.auth.can('team.meeting.edit'))) return false;
    if (m.status !== 'live') return true;
    return !m.protokollantId || this.isProtokollant();
  });

  /** Votes of one TOP, grouped by agendaItemId. */
  votesForTop(topId: Uuid): MeetingVote[] {
    return (this.meeting()?.votes ?? []).filter((v) => v.agendaItemId === topId);
  }
  /** Meeting votes without a TOP binding. The control card lists them. */
  readonly looseVotes = computed<MeetingVote[]>(() =>
    (this.meeting()?.votes ?? []).filter((v) => !v.agendaItemId),
  );

  ngOnDestroy(): void {
    this.destroyed = true;
    this.clearDraft();
    if (this.liveTimer !== null) clearTimeout(this.liveTimer);
    this.channel?.close();
    if (this.renderPollTimer !== null) clearTimeout(this.renderPollTimer);
  }

  loadMeeting(id: Uuid): void {
    this.loading.set(true);
    this.error.set(false);
    this.api.getMeeting(id).subscribe({
      next: (m) => {
        this.loading.set(false);
        this.adoptMeeting(m);
      },
      error: () => {
        this.loading.set(false);
        this.error.set(true);
      },
    });
  }

  /** An existing protocol is read with GET, which keeps the write rate limit intact. */
  private adoptMeeting(m: Meeting): void {
    this.meeting.set(m);
    this.attendanceConflict.set(null);
    this.planDate.set(m.date ?? '');
    this.planTime.set(m.startTime ?? '');
    this.connectLive(m.id);
    if (m.protocolId && (this.canWrite() || this.canViewAll())) this.refreshProtocol();
    this.loadAttendance(m.id);
    this.agendaSvc.load(m.id, m.currentAgendaItemId);
  }

  /**
   * Tell the room which agenda item runs now.
   *
   * Only the protokollant moves the room: the open item follows the minutes. The
   * session lead and everybody else keep a local selection, so a look at another
   * item does not move the beamer and the followers. Only a live meeting
   * has a "now": the server refuses it for a closed meeting, and a planned meeting
   * must not start with an item that a click during the preparation set.
   *
   * "Nächster TOP" names the item that the room leaves (`completeItemId`): the server
   * ticks it in the same request. The agenda shows the tick at once, before the answer,
   * and a refused request takes it back. A click on an item ticks nothing.
   */
  setCurrentTop(itemId: Uuid, completeItemId: Uuid | null = null): void {
    const m = this.meeting();
    if (!m || !m.isProtokollant || m.status !== 'live' || m.currentAgendaItemId === itemId) return;
    const body: MeetingPatchBody = completeItemId
      ? { currentAgendaItemId: itemId, completeAgendaItemId: completeItemId }
      : { currentAgendaItemId: itemId };
    if (completeItemId) this.agendaSvc.markDoneNow(completeItemId);
    this.api.patchMeeting(m.id, body).subscribe({
      next: (updated) => {
        this.meeting.set(updated);
        if (completeItemId) {
          this.agendaSvc.settleDone(completeItemId, true);
          this.agendaSvc.load(m.id, updated.currentAgendaItemId);
        }
      },
      error: () => {
        if (completeItemId) this.agendaSvc.settleDone(completeItemId, false);
        this.toast.show(this.i18n.translate('meetings.toast.actionFailed'), 'error');
      },
    });
  }

  /**
   * Start a planned meeting (planned → live). The server creates the protocol on
   * the start. Only a planned meeting starts, and it needs a minute-taker: the page
   * says so at once instead of showing the server 409 after the click.
   *
   * The open window: before `opensAt` the page refuses at once (the button is off anyway) and reads
   * the meeting again, because the window may have moved. The server 409 `meeting_too_early` (the
   * clocks differ) does the same. From `opensAt` on the open needs nothing more.
   *
   * The close is a dialog of its own (`CloseMeetingDialogComponent`), and a planned
   * meeting that does not take place is deleted, not closed.
   *
   * The window may have moved (settings, a date change in another tab), so the start reads it
   * again.
   */
  startMeeting(): void {
    const m = this.meeting();
    if (!m || m.status !== 'planned') return;
    if (!m.protokollantId) {
      this.toast.show(this.i18n.translate('meetings.toast.protokollantRequired'), 'error');
      return;
    }
    if (openWindowState(m, Date.now()) === 'tooEarly') {
      this.tooEarly();
      return;
    }
    this.api.patchMeeting(m.id, { status: 'live' }).subscribe({
      next: (updated) => {
        this.meeting.set(updated);
        if (updated.status === 'live' && updated.protocolId && this.canWrite()) {
          this.refreshProtocol();
        }
      },
      error: (err: unknown) => {
        if (problemCode(err) === 'meeting_too_early') {
          this.tooEarly();
          return;
        }
        this.statusChangeFailed(err);
      },
    });
  }

  /**
   * Show why the server refused a status change, then reload the meeting. The
   * meeting may have changed in another tab.
   */
  private statusChangeFailed(err: unknown): void {
    if (problemCode(err) === 'quorum_not_met') {
      this.toast.show(this.i18n.translate('meetings.toast.quorumNotMet'), 'error');
    } else {
      const detail = problemDetail(err);
      const base = this.i18n.translate('meetings.toast.actionFailed');
      this.toast.show(detail ? `${base}: ${detail}` : base, 'error');
    }
    this.reloadQuietly();
  }

  /** Read the meeting again without a loading state: the server state wins. */
  private reloadQuietly(): void {
    const m = this.meeting();
    if (m) {
      this.api.getMeeting(m.id, { quiet: true }).subscribe({
        next: (updated) => this.meeting.set(updated),
        error: () => {},
      });
    }
  }

  /** The open is too early: say so and read the meeting again for a fresh window. */
  private tooEarly(): void {
    this.toast.show(this.i18n.translate('meetings.toast.tooEarly'), 'error');
    this.reloadMeeting();
  }

  /** Read the meeting again (quiet): the lot of an election or its runoff. */
  reloadMeeting(): void {
    const m = this.meeting();
    if (!m) return;
    this.api.getMeeting(m.id, { quiet: true }).subscribe({
      next: (updated) => {
        if (this.meeting()?.id === updated.id) this.meeting.set(updated);
      },
      error: () => {},
    });
  }

  savePlannedDate(): void {
    const m = this.meeting();
    const date = this.planDate().trim();
    if (!m || !date || this.savingDate()) return;
    this.savingDate.set(true);
    this.api.patchMeeting(m.id, { date, startTime: this.planTime().trim() || null }).subscribe({
      next: (updated) => {
        this.savingDate.set(false);
        this.meeting.set(updated);
        this.toast.show(this.i18n.translate('meetings.toast.dateSaved'), 'success');
      },
      error: () => {
        this.savingDate.set(false);
        this.toast.show(this.i18n.translate('meetings.toast.actionFailed'), 'error');
      },
    });
  }

  setActive(applicationId: Uuid): void {
    const m = this.meeting();
    if (!m) return;
    this.api.patchMeeting(m.id, { activeApplicationId: applicationId }).subscribe({
      next: (updated) => this.meeting.set(updated),
      error: () => this.toast.show(this.i18n.translate('meetings.toast.actionFailed'), 'error'),
    });
  }

  /**
   * Open a prepared vote of the meeting. The meeting route checks the draft again and
   * counts the voters from the current roster, so the answer carries the new meeting.
   */
  openVote(voteId: Uuid): void {
    const m = this.meeting();
    if (!m) return;
    this.api.openPreparedMeetingVote(m.id, voteId).subscribe({
      next: (updated) => {
        if (this.meeting()?.id === updated.id) this.meeting.set(updated);
      },
      error: (err: unknown) => this.voteActionFailed(err),
    });
  }

  /** Close a vote. The close always ends the vote. When the pass or fail
   *  transition of the application is blocked (`branchFired: false`), a warning
   *  tells the manager to move the application by hand.
   *
   * A generic motion has no application and fires no branch on purpose.
   */
  closeVote(voteId: Uuid): void {
    this.api.closeVote(voteId).subscribe({
      next: (closed) => {
        this.patchVote(voteId, { status: 'closed', closedAt: nowIso() });
        if (closed.applicationId && !closed.branchFired) {
          this.toast.show(this.i18n.translate('meetings.toast.voteBranchBlocked'), 'warning');
        }
      },
      error: (err: unknown) => this.voteActionFailed(err),
    });
  }

  /** Cancel a vote: open → cancelled, with no result and no branch. This is the
   *  way out when the quorum is not reached, because a close is blocked then. */
  cancelVote(voteId: Uuid): void {
    this.api.cancelVote(voteId).subscribe({
      next: () => this.patchVote(voteId, { status: 'cancelled', closedAt: nowIso() }),
      error: (err: unknown) => this.voteActionFailed(err),
    });
  }

  /** Show the server reason (for example 409) and reload the meeting. The vote
   *  may have changed on the server, for example to cancelled. */
  private voteActionFailed(err: unknown): void {
    if (problemCode(err) === 'quorum_not_met') {
      this.toast.show(this.i18n.translate('meetings.toast.quorumNotMet'), 'error');
    } else {
      const detail = problemDetail(err);
      const base = this.i18n.translate('meetings.toast.actionFailed');
      this.toast.show(detail ? `${base}: ${detail}` : base, 'error');
    }
    this.reloadQuietly();
  }

  /** Cast a ballot (protokollant/member with `team.vote.cast`). */
  cast(voteId: Uuid, choice: string): void {
    if (this.casting()) return;
    this.casting.set(voteId);
    this.api.castBallot(voteId, choice).subscribe({
      next: () => {
        this.casting.set(null);
        this.myChoices.update((m) => ({ ...m, [voteId]: choice }));
        this.toast.show(this.i18n.translate('meetings.toast.voteCast'), 'success');
      },
      error: (err: unknown) => {
        this.casting.set(null);
        this.voteActionFailed(err);
      },
    });
  }

  /** Delete a vote and its ballots, after the dialog of the page. Vote managers only. */
  deleteVote(voteId: Uuid): void {
    const m = this.meeting();
    if (!m || this.deletingVote()) return;
    this.deletingVote.set(voteId);
    this.api.deleteMeetingVote(m.id, voteId).subscribe({
      next: (updated) => {
        this.deletingVote.set(null);
        this.meeting.set(updated);
        this.toast.show(this.i18n.translate('meetings.toast.voteDeleted'), 'success');
      },
      error: (err: unknown) => {
        this.deletingVote.set(null);
        this.voteDeleteFailed(err);
      },
    });
  }

  /** A refused delete names its reason (spec 003140), else the general toast. */
  private voteDeleteFailed(err: unknown): void {
    const code = problemCode(err);
    if (deleteConflictKey(code) === 'voting.delete.conflict.other') {
      this.voteActionFailed(err);
      return;
    }
    this.toast.show(this.i18n.translate(deleteConflictKey(code)), 'error');
    this.reloadQuietly();
  }

  /**
   * An application TOP and a plan TOP hold exactly one vote, a draft plan for a reading none. A
   * cancelled vote does not count, as on the server. A freetext TOP holds any number.
   */
  canAddVote(item: AgendaItem): boolean {
    if (item.planReading) return false;
    return (
      !(item.applicationId || item.planVersionId) ||
      this.votesForTop(item.id).every((v) => v.status === 'cancelled')
    );
  }

  /** Re-read an existing protocol with GET, which keeps the write rate limit intact. */
  refreshProtocol(): void {
    const m = this.meeting();
    if (!m) return;
    this.api.getProtocol(m.id, { quiet: true }).subscribe({
      next: (proto) => {
        this.protocol.set(proto);
        this.watchRendering(proto);
      },
      error: () => {},
    });
  }

  /** Apply the status change after a background render and show the toast.
   *  `rendering → draft` means the worker gave up and rolled back. */
  private applyProtocolUpdate(updated: Protocol): void {
    const prev = this.protocol();
    this.protocol.set(updated);
    if (prev?.status === 'rendering') {
      if (updated.isFinal) {
        this.toast.show(this.i18n.translate('meetings.toast.finalized'), 'success');
      } else if (updated.status === 'draft') {
        this.toast.show(this.i18n.translate('meetings.toast.finalizeFailed'), 'error');
      }
    }
    this.watchRendering(updated);
  }

  /** While the status is `rendering`, poll the protocol. This is the fallback if
   *  the `meeting_state` broadcast of the worker is lost. GET keeps the write
   *  rate limit intact. */
  private watchRendering(proto: Protocol): void {
    if (this.renderPollTimer !== null) clearTimeout(this.renderPollTimer);
    if (proto.status !== 'rendering' || (!this.canWrite() && !this.canViewAll())) return;
    this.renderPollTimer = setTimeout(() => {
      this.renderPollTimer = null;
      const m = this.meeting();
      if (!m) return;
      this.api.getProtocol(m.id, { quiet: true }).subscribe({
        next: (updated) => this.applyProtocolUpdate(updated),
        error: () => this.watchRendering(proto),
      });
    }, 4000);
  }

  /**
   * Finalize the protocol. `publicWithheld` keeps the protocol of a public team off
   * the public protocol page (the finalize dialog asks for it).
   *
   * `isLocked` also covers `rendering`, so there is no second start and no 409 on PATCH. The
   * protocol is finalized only after the close, as a step of its own. The text typed within the
   * last autosave delay is sent first, because the server renders the PDF from the item texts it
   * holds.
   */
  finalize(opts: { publicWithheld?: boolean } = {}): void {
    const proto = this.protocol();
    if (!proto || proto.isLocked || this.finalizing()) return;
    if (this.meeting()?.status !== 'closed') return;
    const meetingId = this.meeting()?.id;
    if (!meetingId) return;
    this.finalizing.set(true);
    this.agendaSvc.persistBody(meetingId).subscribe((held) => {
      if (!held) {
        this.finalizing.set(false);
        this.toast.show(this.i18n.translate('meetings.toast.saveFailed'), 'error');
        return;
      }
      this.api
        .updateProtocol(proto.id, assembleProtocolMarkdown(this.agendaSvc.agenda()))
        .subscribe({
          next: (saved) => {
            this.protocol.set(saved);
            this.doFinalize(saved.id, opts);
          },
          error: () => {
            this.finalizing.set(false);
            this.toast.show(this.i18n.translate('meetings.toast.saveFailed'), 'error');
          },
        });
    });
  }

  /** A change of the publication of a final protocol runs. */
  readonly publicationSaving = signal(false);

  /**
   * Hold the protocol back from the public protocol page, or publish it again. The
   * server checks the right to finalize in the team.
   */
  setPublicWithheld(withheld: boolean): void {
    const proto = this.protocol();
    if (!proto || this.publicationSaving()) return;
    this.publicationSaving.set(true);
    this.api.setProtocolWithheld(proto.id, withheld).subscribe({
      next: (updated) => {
        this.publicationSaving.set(false);
        this.protocol.set(updated);
        this.toast.show(
          this.i18n.translate(
            withheld ? 'meetings.toast.protocolWithheld' : 'meetings.toast.protocolPublished',
          ),
          'success',
        );
      },
      error: (err: unknown) => {
        this.publicationSaving.set(false);
        const detail = problemDetail(err);
        const base = this.i18n.translate('meetings.toast.actionFailed');
        this.toast.show(detail ? `${base}: ${detail}` : base, 'error');
      },
    });
  }

  /** The draft mail is on its way to the server. */
  readonly draftSending = signal(false);
  /** The mark "genehmigt" is being saved. */
  readonly approvalSaving = signal(false);

  /** "Entwurf senden": the PDF of the draft goes to the members (spec 000925). */
  sendProtocolDraft(): void {
    const proto = this.protocol();
    if (!proto || this.draftSending()) return;
    this.draftSending.set(true);
    this.api.sendProtocolDraft(proto.id).subscribe({
      next: ({ recipients, draftSentAt }) => {
        this.draftSending.set(false);
        if (draftSentAt) this.protocol.update((p) => (p?.id === proto.id ? { ...p, draftSentAt } : p));
        if (recipients === 0) {
          this.toast.show(this.i18n.translate('meetings.toast.draftNoRecipient'), 'warning');
          return;
        }
        this.toast.show(
          this.i18n.translate(
            recipients === 1 ? 'meetings.toast.draftSent1' : 'meetings.toast.draftSent',
            { n: recipients },
          ),
          'success',
        );
      },
      error: (err: unknown) => {
        this.draftSending.set(false);
        this.protocolRefused(err);
      },
    });
  }

  /** Mark the final protocol as approved by a meeting; `null` removes the mark (spec 000924). */
  setProtocolApproval(meetingId: Uuid | null): void {
    const proto = this.protocol();
    if (!proto || this.approvalSaving()) return;
    this.approvalSaving.set(true);
    this.api.setProtocolApproval(proto.id, meetingId).subscribe({
      next: (updated) => {
        this.approvalSaving.set(false);
        this.protocol.set(updated);
        this.toast.show(
          this.i18n.translate(
            meetingId ? 'meetings.toast.protocolApproved' : 'meetings.toast.approvalRemoved',
          ),
          'success',
        );
      },
      error: (err: unknown) => {
        this.approvalSaving.set(false);
        this.protocolRefused(err);
      },
    });
  }

  /** The send of the final protocol is on its way to the server. */
  readonly finalSending = signal(false);

  /** "Protokoll senden": the PDF of the final protocol goes to the mailing list (spec 003019). */
  sendProtocol(): void {
    const proto = this.protocol();
    if (!proto || this.finalSending()) return;
    this.finalSending.set(true);
    this.api.sendProtocol(proto.id).subscribe({
      next: ({ recipients, protocol }) => {
        this.finalSending.set(false);
        this.protocol.set(protocol);
        this.toast.show(
          this.i18n.translate(
            recipients === 1 ? 'meetings.toast.protocolSent1' : 'meetings.toast.protocolSent',
            { n: recipients },
          ),
          'success',
        );
      },
      error: (err: unknown) => {
        this.finalSending.set(false);
        this.protocolRefused(err);
      },
    });
  }

  readonly reopenSaving = signal(false);

  /** Set the final protocol back to draft, until it has an approval mark (spec 000983). */
  reopenProtocol(): void {
    const proto = this.protocol();
    if (!proto || this.reopenSaving()) return;
    this.reopenSaving.set(true);
    this.api.reopenProtocol(proto.id).subscribe({
      next: (updated) => {
        this.reopenSaving.set(false);
        this.protocol.set(updated);
        this.toast.show(this.i18n.translate('meetings.toast.protocolReopened'), 'success');
      },
      error: (err: unknown) => {
        this.reopenSaving.set(false);
        this.protocolRefused(err);
      },
    });
  }

  /**
   * A refused draft mail or approval mark: the toast says the cause in the language of
   * the page, and the bar reads the protocol again, because a 409 means that its state
   * moved.
   */
  private protocolRefused(err: unknown): void {
    const known = PROTOCOL_REFUSALS[problemCode(err) ?? ''];
    if (!known) return this.actionFailed(err);
    this.toast.show(this.i18n.translate(known), 'error');
    this.refreshProtocol();
  }

  private actionFailed(err: unknown): void {
    const detail = problemDetail(err);
    const base = this.i18n.translate('meetings.toast.actionFailed');
    this.toast.show(detail ? `${base}: ${detail}` : base, 'error');
  }

  private doFinalize(protocolId: Uuid, opts: { publicWithheld?: boolean } = {}): void {
    this.api.finalizeProtocol(protocolId, opts).subscribe({
      next: (updated) => {
        this.finalizing.set(false);
        this.protocol.set(updated);
        if (updated.isFinal) {
          this.toast.show(this.i18n.translate('meetings.toast.finalized'), 'success');
        } else {
          this.toast.show(this.i18n.translate('meetings.toast.renderQueued'), 'success');
          this.watchRendering(updated);
        }
      },
      error: (err: unknown) => {
        this.finalizing.set(false);
        if (problemCode(err) === 'blackout_unclosed') {
          this.toast.show(
            this.i18n.translate('meetings.toast.blackoutOpen', {
              where: blackoutWhere(err, this.i18n),
            }),
            'error',
          );
          return;
        }
        const detail = problemDetail(err);
        this.toast.show({
          text: detail
            ? `${this.i18n.translate('meetings.toast.finalizeFailed')}: ${detail}`
            : this.i18n.translate('meetings.toast.finalizeFailed'),
          kind: 'error',
        });
      },
    });
  }

  private loadAttendance(meetingId: Uuid): void {
    this.api.listAttendance(meetingId).subscribe({
      next: (rows) => this.attendance.set(rows),
      error: () => this.attendance.set([]),
    });
  }

  /**
   * Change an attendance record. The meeting lead (`canControl`) sets any status of any
   * member through the lead endpoint. A member reports only the own record, only as
   * present or excused, and only while the lead did not set it. `note` is
   * the reason of an excuse: leave it out to keep the stored reason.
   */
  setAttendance(member: Attendance, status: AttendanceStatus, note?: string | null): void {
    const m = this.meeting();
    if (!m || this.savingAttendance()) return;
    if (member.status === status && (note === undefined || note === member.note)) return;
    const asLead = m.canControl;
    if (!asLead && !canReportOwn(member, status)) return;
    this.savingAttendance.set(true);
    const req = asLead
      ? this.api.setMemberAttendance(m.id, member.principalId, status, note)
      : this.api.setOwnAttendance(m.id, status as SelfAttendanceStatus, note);
    this.saveAttendance(m.id, member.principalId, req, asLead);
  }

  /** The delegation of the member was revoked, so the refusal no longer applies. */
  clearAttendanceConflict(principalId: Uuid): void {
    if (this.attendanceConflict() === principalId) this.attendanceConflict.set(null);
  }

  /** Reset a member to "open" (meeting lead only). The member can then report again. */
  resetAttendance(member: Attendance): void {
    const m = this.meeting();
    if (!m || !m.canControl || this.savingAttendance() || member.status === null) return;
    this.savingAttendance.set(true);
    this.saveAttendance(
      m.id,
      member.principalId,
      this.api.resetMemberAttendance(m.id, member.principalId),
    );
  }

  private saveAttendance(
    meetingId: Uuid,
    principalId: Uuid,
    req: Observable<Attendance[]>,
    asLead = true,
  ): void {
    req.subscribe({
      next: (rows) => {
        this.savingAttendance.set(false);
        this.attendance.set(rows);
        if (this.attendanceConflict() === principalId) this.attendanceConflict.set(null);
        // A correction after the close counts the meeting again (spec 000951).
        if (this.meeting()?.status === 'closed') this.reloadMeeting();
      },
      error: (err: unknown) => {
        this.savingAttendance.set(false);
        this.attendanceFailed(meetingId, principalId, err, asLead);
      },
    });
  }

  /**
   * Explain a refused attendance change. A member with a delegation cannot be set or
   * report present; for the lead the attendance sheet marks the row and offers the
   * revoke. The lead set the record of the member. Both reload the roster, because
   * it changed in another tab or by the lead.
   */
  private attendanceFailed(
    meetingId: Uuid,
    principalId: Uuid,
    err: unknown,
    asLead: boolean,
  ): void {
    const code = problemCode(err);
    if (code === 'delegation_active') {
      if (asLead) {
        this.attendanceConflict.set(principalId);
      } else {
        this.toast.show(this.i18n.translate('meetings.toast.ownDelegationActive'), 'error');
      }
    } else if (code === 'attendance_set_by_lead') {
      this.toast.show(this.i18n.translate('meetings.toast.attendanceSetByLead'), 'error');
    } else {
      const detail = problemDetail(err);
      const base = this.i18n.translate('meetings.toast.actionFailed');
      this.toast.show(detail ? `${base}: ${detail}` : base, 'error');
      return;
    }
    this.loadAttendance(meetingId);
  }

  /**
   * Send the text of the open item to the viewers while the protokollant types.
   *
   * Only the protokollant of a live meeting sends. At most one frame goes out per
   * `DRAFT_INTERVAL_MS`: a change inside the interval waits, and the last text always
   * goes out at the end of the interval. The autosave stays the only save; the server
   * passes the draft on without a write.
   *
   * A wait for another item goes out first, so the last text of each item goes out.
   */
  sendBodyDraft(itemId: Uuid, body: string): void {
    const m = this.meeting();
    if (!m || m.status !== 'live' || !m.isProtokollant || !this.channel) return;
    if (this.draftPending && this.draftPending.itemId !== itemId) this.flushDraft();
    this.draftPending = { itemId, body };
    if (this.draftTimer !== null) return;
    const wait = this.draftSentAt + DRAFT_INTERVAL_MS - Date.now();
    if (wait <= 0) {
      this.flushDraft();
      return;
    }
    this.draftTimer = setTimeout(() => this.flushDraft(), wait);
  }

  /** Send the waiting draft now. */
  private flushDraft(): void {
    if (this.draftTimer !== null) clearTimeout(this.draftTimer);
    this.draftTimer = null;
    const draft = this.draftPending;
    this.draftPending = null;
    if (!draft) return;
    this.draftSentAt = Date.now();
    this.channel?.send({
      type: 'body_draft',
      agendaItemId: draft.itemId,
      body: draft.body,
      seq: this.takeDraftSeq(),
    });
  }

  /** The sequence number of the next draft frame. Only a frame that goes out takes one. */
  private takeDraftSeq(): number {
    const seq = this.draftSeq;
    this.draftSeq = seq + 1;
    return seq;
  }

  /** Drop the waiting draft, for example when the channel goes away. */
  private clearDraft(): void {
    if (this.draftTimer !== null) clearTimeout(this.draftTimer);
    this.draftTimer = null;
    this.draftPending = null;
  }

  /**
   * Show a live draft of the protokollant (viewer side).
   *
   * The own client of the protokollant and an editable editor never take a draft. A
   * frame with a lower sequence number than the last one of its item is old and goes
   * away.
   */
  private applyBodyDraft(m: Meeting, msg: BodyDraftMsg): void {
    if (m.isProtokollant || this.canEditProtocol()) return;
    const last = this.draftSeen.get(msg.agendaItemId);
    if (last !== undefined && msg.seq < last) return;
    this.draftSeen = withEntry(this.draftSeen, msg.agendaItemId, msg.seq);
    this.agendaSvc.applyDraft(msg.agendaItemId, msg.body);
  }

  /** Mock mode has no WS server, so the live channel is skipped. */
  private connectLive(meetingId: Uuid): void {
    this.viewers.set([]);
    this.clearDraft();
    this.draftSeen = new Map();
    if (this.useMock) return;
    this.liveAttempts = 0;
    this.openChannel(meetingId);
  }

  /** Open the live channel of the meeting in place of the old one. */
  private openChannel(meetingId: Uuid): void {
    if (this.liveTimer !== null) clearTimeout(this.liveTimer);
    this.liveTimer = null;
    const old = this.channel;
    this.channel = null;
    old?.close();
    const ch = this.ws.connectMeeting(meetingId);
    this.channel = ch;
    ch.messages$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (msg) => {
        if (ch !== this.channel) return;
        this.liveAttempts = 0;
        this.onLive(msg);
      },
      complete: () => this.onLiveClosed(ch, meetingId),
      error: () => this.onLiveClosed(ch, meetingId),
    });
  }

  /**
   * The socket ended without a close of the page: open it again with a growing wait and read the
   * state again, because the events of the gap are lost (spec 001738). After
   * `LIVE_MAX_ATTEMPTS` failed tries in a row the page waits for its next return.
   */
  private onLiveClosed(ch: MeetingChannel, meetingId: Uuid): void {
    if (ch !== this.channel || this.destroyed) return;
    this.channel = null;
    this.liveAttempts += 1;
    if (this.liveAttempts > LIVE_MAX_ATTEMPTS) return;
    const wait = Math.min(LIVE_RECONNECT_MS * this.liveAttempts, LIVE_RECONNECT_MAX_MS);
    this.liveTimer = setTimeout(() => {
      this.liveTimer = null;
      if (this.destroyed || this.meeting()?.id !== meetingId) return;
      this.openChannel(meetingId);
      this.resync(meetingId);
    }, wait);
  }

  /**
   * The page is back from the background (spec 001739). iOS drops the socket of a
   * frozen PWA, often without a `close` event, so the page opens a new socket at once and reads
   * the state again.
   */
  private onResume(): void {
    const m = this.meeting();
    if (!m || this.useMock || this.destroyed) return;
    this.liveAttempts = 0;
    this.openChannel(m.id);
    this.resync(m.id);
  }

  /** Read the meeting, the agenda, the roster and the open protocol again (quiet GETs). */
  private resync(meetingId: Uuid): void {
    const m = this.meeting();
    if (m?.id !== meetingId) return;
    this.reloadAfterState(meetingId);
    this.agendaSvc.load(meetingId, m.currentAgendaItemId);
    this.loadAttendance(meetingId);
    const proto = this.protocol();
    if ((this.canWrite() || this.canViewAll()) && proto && !proto.isFinal) {
      this.api.getProtocol(meetingId, { quiet: true }).subscribe({
        next: (p) => this.applyProtocolUpdate(p),
        error: () => {},
      });
    }
  }

  /**
   * TOP bodies can change without a vote, so a live event reloads the agenda. The event carries no
   * rights, so a handover reads the meeting again. Reads after a live event use GET, so broadcast
   * bursts do not burn the write rate limit.
   */
  private onLive(msg: ServerMessage): void {
    const m = this.meeting();
    if (!m) return;
    switch (msg.type) {
      case 'meeting_state': {
        const currentAgendaItemId =
          msg.currentAgendaItemId === undefined ? m.currentAgendaItemId : msg.currentAgendaItemId;
        this.meeting.set({
          ...m,
          status: (msg.status as Meeting['status']) ?? m.status,
          activeApplicationId: msg.activeApplicationId,
          currentAgendaItemId,
        });
        this.draftSeen = new Map();
        this.agendaSvc.load(m.id, currentAgendaItemId);
        if (currentAgendaItemId && currentAgendaItemId !== m.currentAgendaItemId && !m.isProtokollant) {
          this.agendaSvc.selectTop(m.id, currentAgendaItemId);
        }
        this.reloadAfterState(m.id);
        if (
          (this.canWrite() || this.canViewAll()) &&
          this.protocol() &&
          !this.protocol()!.isFinal
        ) {
          this.api.getProtocol(m.id, { quiet: true }).subscribe({
            next: (proto) => this.applyProtocolUpdate(proto),
            error: () => {},
          });
        }
        break;
      }
      case 'vote_opened': {
        this.voteEvents += 1;
        const known = m.votes.find((v) => v.id === msg.voteId);
        if (known) {
          this.patchVote(msg.voteId, {
            status: 'open',
            closesAt: msg.closesAt,
            openedAt: known.openedAt ?? nowIso(),
            secret: msg.secret ?? known.secret,
            ...(msg.kind === 'election'
              ? { kind: msg.kind, election: msg.election ?? known.election, round: msg.round ?? 1 }
              : {}),
            ...(msg.kind === 'poll' ? { kind: msg.kind, poll: msg.poll ?? known.poll } : {}),
          });
        } else {
          this.meeting.set({ ...m, votes: [...m.votes, liveOpenedVote(msg)] });
        }
        break;
      }
      case 'vote_tally':
        this.voteEvents += 1;
        this.patchVote(msg.voteId, {
          counts: msg.counts,
          leading: msg.leading,
          voted: msg.cast ?? 0,
          present: msg.present ?? 0,
          revealed: msg.revealed ?? true,
          ...(msg.presentMembers !== undefined ? { presentMembers: msg.presentMembers } : {}),
          ...(msg.presentGuests !== undefined ? { presentGuests: msg.presentGuests } : {}),
        });
        break;
      case 'guest_requested':
      case 'guest_updated':
        this.guests?.apply(msg.guest);
        break;
      case 'guest_counts':
        this.meeting.set({
          ...m,
          publicJoin: msg.publicJoin ?? m.publicJoin,
          guestsMode: msg.guestsMode ?? m.guestsMode,
          joinCode: msg.joinCode !== undefined ? msg.joinCode : m.joinCode,
          admittedGuests: msg.admittedGuests,
          pendingGuests: msg.pendingGuests ?? m.pendingGuests,
        });
        break;
      case 'vote_closed':
        this.voteEvents += 1;
        this.patchVote(msg.voteId, {
          status: 'closed',
          result: msg.result,
          counts: msg.counts,
          failedReason: msg.failedReason ?? null,
          closedAt: closedAtOf(m, msg.voteId),
          ...(msg.electionResult ? { electionResult: msg.electionResult } : {}),
          ...(msg.pollResult ? { pollResult: msg.pollResult } : {}),
        });
        break;
      case 'vote_lot_drawn':
        this.voteEvents += 1;
        this.patchVote(msg.voteId, { result: msg.result, electionResult: msg.electionResult });
        break;
      case 'vote_cancelled':
        this.voteEvents += 1;
        this.patchVote(msg.voteId, {
          status: 'cancelled',
          closedAt: closedAtOf(m, msg.voteId),
        });
        break;
      case 'viewers':
        this.viewers.set(msg.viewers);
        break;
      case 'body_draft':
        this.applyBodyDraft(m, msg);
        break;
      case 'agenda_changed':
        this.agendaSvc.refreshSoon(m.id);
        break;
      default:
        break;
    }
  }

  /**
   * Read the meeting again after a `meeting_state` event (quiet GET).
   *
   * The GET gives the rights of this viewer after a handover: the new keeper
   * gets the editor and the vote controls, the old keeper loses the controls.
   * When the viewer can write now but has no protocol loaded yet, the method
   * loads it.
   *
   * A vote event that arrives while the read runs triggers one more read, because the read may
   * predate it and would undo it.
   */
  private reloadAfterState(meetingId: Uuid, attempt = 0): void {
    const events = this.voteEvents;
    this.api.getMeeting(meetingId, { quiet: true }).subscribe({
      next: (read) => {
        const current = this.meeting();
        if (current?.id !== read.id) return;
        const stale = this.voteEvents !== events;
        if (stale && attempt < 2) {
          this.reloadAfterState(meetingId, attempt + 1);
          return;
        }
        const updated = stale ? { ...read, votes: current.votes } : read;
        this.meeting.set(updated);
        if (updated.protocolId && !this.protocol() && (this.canWrite() || this.canViewAll())) {
          this.refreshProtocol();
        }
      },
      error: () => {},
    });
  }

  /** Immutably patch a single vote in the meeting state. */
  private patchVote(voteId: Uuid, patch: Partial<MeetingVote>): void {
    const m = this.meeting();
    if (!m) return;
    this.meeting.set({
      ...m,
      votes: m.votes.map((v) => (v.id === voteId ? { ...v, ...patch } : v)),
    });
  }
}

/** The wait before the first reconnect of the live channel; each further try waits longer. */
const LIVE_RECONNECT_MS = 1000;
const LIVE_RECONNECT_MAX_MS = 15_000;
/** Failed reconnects in a row before the page waits for its next return. */
const LIVE_MAX_ATTEMPTS = 8;

/** The current time as an ISO timestamp, for a vote that changed here or by a live event. */
function nowIso(): string {
  return new Date().toISOString();
}

/** The end time of a vote: the known one (an own close or a read), else now. */
function closedAtOf(m: Meeting, voteId: Uuid): string {
  return m.votes.find((v) => v.id === voteId)?.closedAt ?? nowIso();
}

/** Where the open blackout marker is: "TOP n" from the field `top.n`, or the free text. */
function blackoutWhere(err: unknown, i18n: I18nService): string {
  const body = err instanceof HttpErrorResponse ? (err.error as { errors?: readonly { field?: string }[] } | null) : null;
  const top = /^top\.(\d+)$/.exec(body?.errors?.[0]?.field ?? '')?.[1];
  return top ? `TOP ${top}` : i18n.translate('meetings.toast.blackoutOpenFree');
}
