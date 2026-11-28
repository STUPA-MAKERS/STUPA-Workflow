import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type {
  AgendaItem,
  Attendance,
  AttendanceStatus,
  HandoverMode,
  Meeting,
  MeetingVote,
  Uuid,
} from '@core/api/models';
import type { BadgeVariant } from '@stupa-makers/ui-kit';
import { BreadcrumbsComponent } from '../../layout/breadcrumbs.component';
import {
  BadgeComponent,
  ButtonComponent,
  ButtonGroupComponent,
  CardComponent,
  IconComponent,
  PageHeaderComponent,
} from '@stupa-makers/ui-kit';
import type { TranslationKey } from '@core/i18n/translations';
import { AgendaItemDialogComponent } from './agenda-item-dialog/agenda-item-dialog.component';
import { CloseMeetingDialogComponent } from './close-meeting-dialog/close-meeting-dialog.component';
import { FinalizeProtocolDialogComponent } from './finalize-protocol-dialog/finalize-protocol-dialog.component';
import { DeleteMeetingDialogComponent } from './delete-meeting-dialog/delete-meeting-dialog.component';
import { HandoverDialogComponent } from './handover-dialog/handover-dialog.component';
import { MeetingAgendaService } from './meeting-agenda.service';
import { MeetingDialogsService } from './meeting-dialogs.service';
import { MeetingPageComponent } from './meeting-page/meeting-page.component';
import { MeetingSessionService } from './meeting-session.service';
import { MeetingGuestsService } from './meeting-guests.service';
import { MeetingSettingsDialogComponent } from './meeting-settings-dialog/meeting-settings-dialog.component';
import { MeetingsOverviewComponent } from './meetings-overview/meetings-overview.component';
import { MeetingsTimelineService } from './meetings-timeline.service';
import {
  type VoteDialogSource,
  VoteOpenDialogComponent,
} from './vote-open-dialog/vote-open-dialog.component';
import {
  countEntries,
  voteOptionLabel,
  voteOptionsFor,
  voteResultKey,
  voteResultVariant,
  voteStatusKey,
  voteStatusVariant,
} from './meetings-display.util';
import { beamerUrl } from '../voting/beamer-link.util';
import { DeleteVoteDialogComponent } from '../voting/delete-vote-dialog/delete-vote-dialog.component';
import { MeetingPageSkeletonComponent } from './meeting-page-skeleton/meeting-page-skeleton.component';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';

/**
 * Meetings page: the overview (`/meetings`, `MeetingsOverviewComponent`: the list) and the meeting
 * page (`/meetings/:id`). The meeting page is the session page for the minute-taker
 * and the lead, and the participant view for a member. This component wires
 * the component-scoped services and the meeting dialogs; its public surface also
 * drives the specs.
 */
@Component({
  selector: 'app-meetings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [
    MeetingAgendaService,
    MeetingSessionService,
    MeetingGuestsService,
    MeetingsTimelineService,
    MeetingDialogsService,
  ],
  imports: [
    MeetingPageSkeletonComponent,
    LoadErrorComponent,
    TranslatePipe,
    BadgeComponent,
    ButtonComponent,
    ButtonGroupComponent,
    CardComponent,
    IconComponent,
    PageHeaderComponent,
    BreadcrumbsComponent,
    MeetingPageComponent,
    MeetingsOverviewComponent,
    MeetingSettingsDialogComponent,
    DeleteMeetingDialogComponent,
    CloseMeetingDialogComponent,
    FinalizeProtocolDialogComponent,
    VoteOpenDialogComponent,
    AgendaItemDialogComponent,
    HandoverDialogComponent,
    DeleteVoteDialogComponent,
  ],
  templateUrl: './meetings.component.html',
  styleUrl: './meetings.component.scss',
})
export class MeetingsComponent {
  private readonly i18n = inject(I18nService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly session = inject(MeetingSessionService);
  private readonly agendaSvc = inject(MeetingAgendaService);
  private readonly timeline = inject(MeetingsTimelineService);
  protected readonly dialogs = inject(MeetingDialogsService);
  /** The session page, for "Ändern" in the handover dialog (back to the dock picker). */
  private readonly page = viewChild(MeetingPageComponent);

  /** Detail route (`/meetings/:id`) vs. list (`/meetings`). */
  readonly detailMode = signal(false);

  readonly loading = this.session.loading;
  readonly error = this.session.error;
  readonly meeting = this.session.meeting;
  readonly protocol = this.session.protocol;
  readonly attendance = this.session.attendance;
  readonly viewers = this.session.viewers;
  readonly savingAttendance = this.session.savingAttendance;
  readonly finalizing = this.session.finalizing;
  /** The member whose "present" the server refused (409 `delegation_active`). */
  readonly attendanceConflict = this.session.attendanceConflict;
  readonly casting = this.session.casting;
  readonly deletingVote = this.session.deletingVote;
  protected readonly myChoices = this.session.myChoices;
  readonly looseVotes = this.session.looseVotes;

  readonly canManage = this.session.canManage;
  readonly canWrite = this.session.canWrite;
  readonly canManageVotes = this.session.canManageVotes;
  readonly canVote = this.session.canVote;
  readonly canViewAll = this.session.canViewAll;
  readonly isProtokollant = this.session.isProtokollant;
  readonly canEditProtocol = this.session.canEditProtocol;
  /** May see the (server-side filtered) list. Same predicate as `loadList()`. */
  readonly showOverview = this.timeline.canReadTimeline;
  readonly showForbidden = computed(() => !this.detailMode() && !this.showOverview());

  readonly agenda = this.agendaSvc.agenda;
  readonly savingAgenda = this.agendaSvc.savingAgenda;
  readonly renamingTopId = this.agendaSvc.renamingTopId;
  readonly renameDraft = this.agendaSvc.renameDraft;
  readonly selectedTopId = this.agendaSvc.selectedTopId;
  readonly saveState = this.agendaSvc.saveState;
  readonly selectedTop = this.agendaSvc.selectedTop;
  readonly selectedIndex = this.agendaSvc.selectedIndex;

  /** The 1-based agenda number of the item that gets the vote. */
  readonly voteTopNumber = computed(() => {
    const it = this.dialogs.voteItem();
    return it ? this.agenda().findIndex((a) => a.id === it.id) + 1 : 0;
  });

  /** The meeting id of the route, `null` on the list. */
  private routeId: string | null = null;
  /**
   * `?committee=<id>` of a link from a Gremium: the list opens filtered to it (§ 001871).
   * The query subscription runs first, so the list load reads it.
   */
  private committeeParam = '';

  protected readonly pageState = computed<'forbidden' | 'loading' | 'error' | 'ready' | 'list' | null>(() =>
    this.showForbidden()
      ? 'forbidden'
      : this.loading()
      ? 'loading'
      : this.error()
      ? 'error'
      : this.meeting()
      ? 'ready'
      : !this.detailMode()
      ? 'list'
      : null,
  );

  constructor() {
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((qp) => {
      this.agendaSvc.requestTop(qp.get('item'));
      this.committeeParam = qp.get('committee') ?? '';
    });
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((pm) => {
      const id = pm.get('id');
      this.routeId = id;
      this.detailMode.set(!!id);
      if (id) {
        this.session.loadMeeting(id);
      } else {
        this.meeting.set(null);
        this.timeline.gremiumFilter.set(this.committeeParam);
        this.timeline.loadList();
      }
    });
  }

  /** Back from the meeting page to the list. */
  goBack(): void {
    void this.router.navigate(['/meetings']);
  }

  /**
   * "Beamer-Ansicht": the screen for the projector, in a new tab, so the session page
   * stays open (`/voting/projector/:id`, no chrome).
   */
  openBeamer(m: Meeting): void {
    const url = this.router.serializeUrl(beamerUrl(this.router, m.id));
    window.open(url, '_blank', 'noopener');
  }

  openSettings(m: Meeting): void {
    this.dialogs.openSettings(m);
  }

  askDeleteMeeting(m: Meeting): void {
    this.dialogs.askDeleteMeeting(m);
  }

  /** Name the minute-taker straight from the page of a planned meeting. */
  setProtokollant(m: Meeting, principalId: Uuid): void {
    this.dialogs.setProtokollant(m, principalId);
  }

  /** A member was picked in the dock: the handover dialog asks when. */
  askHandover(principalId: Uuid): void {
    const member = this.attendance().find((a) => a.principalId === principalId);
    if (member) this.dialogs.askHandover(member);
  }

  /** "Ändern" in the handover dialog: back to the picker of the dock. */
  changeHandover(): void {
    this.dialogs.closeHandover();
    this.page()?.panel.set('protokollant');
  }

  /**
   * Hand the minutes of a live meeting over. The open text of the item is saved
   * first, because the write right can move with the handover. The handover request
   * starts only after the response of that save.
   */
  handOver(m: Meeting, mode: HandoverMode): void {
    const target = this.dialogs.handoverTarget();
    if (!target) return;
    this.dialogs.handoverSaving.set(true);
    this.agendaSvc
      .settlePendingBody(this.meeting()?.id ?? null)
      .subscribe(() => this.dialogs.handOver(m, target.principalId, mode));
  }

  /** Discard the planned handover. */
  cancelHandover(m: Meeting): void {
    this.dialogs.cancelHandover(m);
  }

  /** "Sitzung eröffnen". */
  startMeeting(): void {
    this.session.startMeeting();
  }

  /** "Sitzung schließen": save the open text first, then ask. */
  askCloseMeeting(): void {
    this.flushPendingBody();
    this.dialogs.closeOpen.set(true);
  }

  setActive(applicationId: Uuid): void {
    this.session.setActive(applicationId);
  }

  openVote(voteId: Uuid): void {
    this.session.openVote(voteId);
  }

  closeVote(voteId: Uuid): void {
    this.session.closeVote(voteId);
  }

  /** Load the meeting of the route again after a failed load. */
  retryMeeting(): void {
    if (this.routeId) this.session.loadMeeting(this.routeId);
  }

  /** The lot of an election was drawn, or its runoff opened. */
  reloadMeeting(): void {
    this.session.reloadMeeting();
  }

  cancelVote(voteId: Uuid): void {
    this.session.cancelVote(voteId);
  }

  cast(voteId: Uuid, choice: string): void {
    this.session.cast(voteId, choice);
  }

  /** The vote whose delete waits for the dialog (§F/meetings/voting/003146), or `null`. */
  readonly voteToDelete = signal<MeetingVote | null>(null);

  /** "Abstimmung löschen" of a vote card: ask first with its question and result. */
  deleteVote(voteId: Uuid): void {
    this.voteToDelete.set(this.meeting()?.votes.find((v) => v.id === voteId) ?? null);
  }

  confirmDeleteVote(): void {
    const vote = this.voteToDelete();
    this.voteToDelete.set(null);
    if (vote) this.session.deleteVote(vote.id);
  }

  myChoice(voteId: Uuid): string | null {
    return this.myChoices()[voteId] ?? null;
  }

  /** "Protokoll finalisieren?" is open. */
  readonly finalizeDialogOpen = signal(false);

  /**
   * Finalize the protocol. The page asks first, because a final protocol does not change
   * and the mail goes out at once (§ 000952). For a gremium that publishes its protocols
   * the dialog also reminds of the public page and can hold this protocol back.
   */
  finalize(): void {
    this.finalizeDialogOpen.set(true);
  }

  confirmFinalize(opts: { publicWithheld: boolean }): void {
    this.finalizeDialogOpen.set(false);
    this.session.finalize(this.protocol()?.gremiumProtocolsPublic ? opts : undefined);
  }

  setAttendance(member: Attendance, status: AttendanceStatus, note?: string | null): void {
    this.session.setAttendance(member, status, note);
  }

  resetAttendance(member: Attendance): void {
    this.session.resetAttendance(member);
  }

  /** The delegation in the way was revoked; the row of the member is no conflict. */
  clearAttendanceConflict(principalId: Uuid): void {
    this.session.clearAttendanceConflict(principalId);
  }

  /** "Abstimmung öffnen" for an agenda item. */
  openVoteDialog(item: AgendaItem): void {
    this.dialogs.voteSource.set(null);
    this.dialogs.voteItem.set(item);
  }

  /** "Bearbeiten" of a prepared vote or "Erneut abstimmen" of a closed one: the vote dialog
   *  starts from the vote, on its agenda item. */
  openVoteSource(source: VoteDialogSource): void {
    const item = this.agenda().find((a) => a.id === source.vote.agendaItemId);
    if (!item) return;
    this.dialogs.voteSource.set(source);
    this.dialogs.voteItem.set(item);
  }

  /** "TOP hinzufügen". */
  openAgendaDialog(): void {
    this.dialogs.agendaOpen.set(true);
  }

  /** The agenda dialog added an item: show the new agenda. */
  agendaAdded(rows: AgendaItem[]): void {
    this.agendaSvc.agenda.set(rows);
    this.dialogs.agendaOpen.set(false);
  }

  selectTop(id: Uuid): void {
    this.agendaSvc.selectTop(this.meeting()?.id ?? null, id);
  }

  /** Open a TOP and, for the room lead, make it the one the room handles now. */
  jumpTo(id: Uuid): void {
    this.selectTop(id);
    this.session.setCurrentTop(id);
  }

  /** "Nächster TOP": open the next TOP, move the room and tick the TOP it leaves. */
  jumpNext(id: Uuid, from: Uuid): void {
    this.selectTop(id);
    this.session.setCurrentTop(id, from);
  }

  /** Set or clear the estimated duration of a TOP (§ 001140). */
  setDuration(item: AgendaItem, minutes: number | null): void {
    const m = this.meeting();
    if (!m) return;
    this.agendaSvc.setDuration(m.id, item.id, minutes);
  }

  /** Set or remove the done mark of a TOP ("TOP abhaken"). */
  setDone(item: AgendaItem, done: boolean): void {
    const m = this.meeting();
    if (!m) return;
    this.agendaSvc.setDone(m.id, item.id, done);
  }

  /**
   * Save the text of an item and send it live to the viewers. Only a writer of the
   * minutes saves (`canEditProtocol`).
   */
  onTopBodyChange(itemId: Uuid, body: string): void {
    const m = this.meeting();
    if (!m || !this.canEditProtocol()) return;
    this.agendaSvc.onTopBodyChange(m.id, itemId, body);
    this.session.sendBodyDraft(itemId, body);
  }

  flushPendingBody(): void {
    this.agendaSvc.flushPendingBody(this.meeting()?.id ?? null);
  }

  /** "Nach oben" / "Nach unten" in the row menu, or a drop in the agenda. */
  moveTop(from: number, to: number): void {
    this.agendaSvc.moveTop(this.meeting()?.id ?? null, from, to);
  }

  removeFromAgenda(itemId: Uuid): void {
    const m = this.meeting();
    if (!m) return;
    this.agendaSvc.removeFromAgenda(m.id, itemId);
  }

  startRename(item: AgendaItem): void {
    this.agendaSvc.startRename(item);
  }

  cancelRename(): void {
    this.agendaSvc.cancelRename();
  }

  renameTop(item: AgendaItem): void {
    this.agendaSvc.renameTop(this.meeting()?.id ?? null, item);
  }

  setNonPublic(item: AgendaItem, nonPublic: boolean): void {
    const m = this.meeting();
    if (!m) return;
    this.agendaSvc.setNonPublic(m.id, item, nonPublic);
  }

  voteOptionLabel(opt: string): string {
    return voteOptionLabel(opt, (key) => this.i18n.translate(key));
  }

  voteVariant(status: MeetingVote['status']): BadgeVariant {
    return voteStatusVariant(status);
  }

  voteStatusKey(status: MeetingVote['status']): TranslationKey {
    return voteStatusKey(status);
  }

  voteResultKey(result: string | null | undefined): TranslationKey {
    return voteResultKey(result);
  }

  voteResultVariant(result: string | null | undefined): BadgeVariant {
    return voteResultVariant(result);
  }

  countEntries(vote: MeetingVote): readonly { readonly key: string; readonly value: number }[] {
    return countEntries(vote);
  }

  voteOptionsFor(vote: MeetingVote): readonly string[] {
    return voteOptionsFor(vote);
  }
}
