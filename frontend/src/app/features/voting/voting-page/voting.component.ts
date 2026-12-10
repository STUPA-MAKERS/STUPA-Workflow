import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  type OnDestroy,
  computed,
  effect,
  inject,
  signal,
  untracked,
  NgZone,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterOutlet, type ParamMap } from '@angular/router';
import { EMPTY, type Observable, of } from 'rxjs';
import { catchError, expand, map, reduce } from 'rxjs/operators';
import { ApiClient } from '@core/api/api-client.service';
import { AuthService } from '@core/auth/auth.service';
import { DelegationsApiService } from '@core/api/delegations.service';
import { TodosApiService } from '@core/api/todos.service';
import { prefetchDetails } from '@core/cache/detail-prefetch';
import { I18nService } from '@core/i18n/i18n.service';
import { searchPlaceholder } from '@shared/util/search-placeholder';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import type { Meeting, Uuid, Vote, VoteKind, VoteListItem, VoteStatus } from '@core/api/models';
import {
  Announcer,
  ButtonComponent,
  ButtonGroupComponent,
  EmptyStateComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  filterChipText,
  IconComponent,
  ListDetailLayoutComponent,
  ListGroupComponent,
  ListItemComponent,
  liveSearch,
  MEDIA,
  mediaQuery,
  SearchPillComponent,
  SkeletonComponent,
  StatusTextComponent,
  StickyBarComponent,
  FabComponent,
  PageHeaderComponent,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  ToastService,
} from '@stupa-makers/ui-kit';
import { injectListDetailPage } from '@stupa-makers/ui-kit/shell';
import { meetingVoteStatus, type StatusView } from '@shared/status-kind.util';
import { VotingPageService, visibleTicks } from './voting-page.service';
import { closedStatus } from '../election.util';
import { voteSubject } from '../vote-announce.util';
import { pollStatus } from '../poll.util';
import { NewPollDialogComponent } from '../new-poll-dialog/new-poll-dialog.component';
import { RowChevronComponent } from '@shared/ui/row-chevron/row-chevron.component';
import { clock, dayMonthYear, weekdayDate } from '@shared/date-format';
import { formatMoment } from '@core/i18n/localized-date.pipe';
import { groupByMonth } from '@shared/group-by-month';
import { PullRefreshDirective } from '@shared/ui/pull-refresh/pull-refresh.directive';
import { withEntry } from '@shared/util/immutable';
import { isRefreshItem, refreshMenuSection, reloadLikePull } from '@shared/ui/pull-refresh/refresh-menu';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';
import { DeleteVoteDialogComponent } from '../delete-vote-dialog/delete-vote-dialog.component';
import { pollRefusalMessage } from '../poll-refusal';
import { pollToastKey, voteActions, voteDeleteErrorKey } from '../vote-actions.util';

/**
 * The status chip: every vote, the open votes, the ended votes, the drafts. A cancelled
 * vote does not show in the list; it stays reachable from its application or meeting. The
 * one exception is the circular vote that an objection ended (spec 000936):
 * it has no application and no meeting, so the list shows it among the ended votes.
 */
export type VoteStatusFilter = '' | 'open' | 'ended' | 'draft';

/** The kind chip: every kind, the motions, the elections, the polls, the Umlaufverfahren. */
export type VoteKindFilter = '' | VoteKind;
const KINDS: readonly VoteKind[] = ['motion', 'election', 'poll', 'circular'];

const STATUS_QUERY: Readonly<Record<VoteStatusFilter, readonly VoteStatus[]>> = {
  '': ['open', 'closed', 'cancelled'],
  open: ['open'],
  ended: ['closed', 'cancelled'],
  draft: ['draft'],
};

/** One page of the list. The open votes come first, so they fit on the first page. */
export const VOTE_PAGE = 30;

/** Live events in this window give one reload, not one each. */
export const VOTE_LIVE_DEBOUNCE = 300;

/** The largest page that `GET /votes` gives (`MAX_LIMIT`). A larger limit is a 422. */
export const VOTE_MAX_LIMIT = 200;

/** A vote that just opened: in a followed meeting, or a new open row of a refresh. */
interface FreshVote {
  readonly id: Uuid;
  readonly meetingId: Uuid | null;
}

/** One row as the template shows it. */
export interface VoteRow {
  readonly item: VoteListItem;
  /** The month key of `groupByMonth`: the end of an ended vote, else its start. */
  readonly createdAt: string;
  readonly title: string;
  readonly status: StatusView;
  /** "TOP 3 · 34. Sitzung …", else the gremium. */
  readonly where: string | null;
  /** "Abgestimmt", "Stimme offen" or nothing. */
  readonly ballot: 'cast' | 'pending' | null;
  /** "seit 18:48", "bis 07.10., 22:00", "12.06.2026". */
  readonly when: string | null;
  /** The exact moment, for the tooltip of `when`. */
  readonly whenTitle: string | null;
}

/** A group of rows: the open votes, the drafts, or one month of the ended votes. */
export interface VoteGroup {
  readonly key: string;
  readonly label: string;
  readonly rows: readonly VoteRow[];
}

/**
 * The time of a row as a translation key and a moment. Open: "bis <end>" when the vote
 * has a planned end, else "seit <start>". Ended: the day it ended. Draft: the day it was
 * made.
 */
function whenSource(
  item: VoteListItem,
  endInWhere: boolean,
): readonly [TranslationKey | null, string | null] {
  switch (item.status) {
    case 'open':
      return item.closesAt && !endInWhere
        ? ['voting.list.until', item.closesAt]
        : item.openedAt
          ? ['voting.list.since', item.openedAt]
          : [null, null];
    case 'draft':
      return [null, item.createdAt];
    case 'closed':
    case 'cancelled':
      return [null, item.closedAt ?? item.openedAt];
  }
}

/**
 * The upcoming timeline sorts by the planned date, not by the status, so a live meeting
 * that started early or has no date can sort after planned ones. The page reads up to
 * {@link LIVE_MAX_PAGES} pages of {@link LIVE_PAGE_LIMIT} to find every live meeting.
 */
const LIVE_PAGE_LIMIT = 50;
/** The most pages one search for live meetings reads; a guard against an endless cursor. */
const LIVE_MAX_PAGES = 4;

/**
 * "Abstimmungen" (`/voting`): the votes
 * of the person as a list beside the open vote, like the applications and the tasks.
 *
 * - Left: `GET /votes`, the open votes first ("Offen"), then the drafts ("Entwürfe", only
 *   with the status chip) and the ended votes by month. Cancelled votes stay out. A row
 *   shows the question, the status or the result, the meeting with the agenda item (else the gremium), the own
 *   ballot ("Abgestimmt" / "Stimme offen") and the time. The search and the chips
 *   (Status, Gremium) live in the query params, so a filtered list is a link.
 * - Right: the child route `/voting/:id` with the vote (`VoteCastComponent`): the
 *   two-step ballot, the proxy ballot, the turnout, the result and the manage actions.
 *   After a cast the detail stays on the vote and the row reads "Abgestimmt".
 * - Self-update: every `VOTE_POLL_MS` while the tab is visible and when the tab comes
 *   back, the list reads its rows again and follows the meetings that started since.
 * - Live: the page follows the running meetings over the WebSocket. A vote that opens,
 *   closes or is cancelled reloads the list. The page opens a vote that just opened and
 *   that the person can still cast a ballot in (also a new open row of a refresh) when
 *   no vote is open in the detail (also on a phone, from the list), or when the detail
 *   shows an ended vote of the same meeting. A vote that the channel replays on a
 *   connect was open before, so it does not open by itself. On the load the page opens
 *   no vote by itself (spec github.com/STUPA-MAKERS/ui-kit:000664): the detail pane says "Keine Abstimmung geöffnet".
 * - One pane at a time (narrow, phone): the list, then the vote with a way back.
 * - Side by side it is a pane page (`styles.scss`): the panes fill the free height and
 *   scroll by themselves.
 */

@Component({
  selector: 'app-voting',
  host: { '[class.pane-page]': 'split()' },
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RowMenuComponent,
    FabComponent,
    NewPollDialogComponent,
    DeleteVoteDialogComponent,
    PullRefreshDirective,
    RowChevronComponent,
    LoadErrorComponent,
    PageHeaderComponent,
    RouterOutlet,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    EmptyStateComponent,
    FilterSelectComponent,
    ListDetailLayoutComponent,
    ListGroupComponent,
    ListItemComponent,
    SearchPillComponent,
    SkeletonComponent,
    StickyBarComponent,
    StatusTextComponent,
  ],
  providers: [VotingPageService],
  templateUrl: './voting.component.html',
  styleUrl: './voting.component.scss',
})
export class VotingComponent implements OnDestroy {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  /** The ⋮ menu of the phone header: "Aktualisieren", the one-tap way to the pull (app spec 000514). */
  protected readonly phoneMenu = computed<RowMenuSection[]>(() => [
    refreshMenuSection((key) => this.i18n.translate(key)),
  ]);

  protected onPhoneMenu(item: RowMenuItem): void {
    if (isRefreshItem(item)) reloadLikePull(() => this.reload());
  }
  private readonly announcer = inject(Announcer);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly page = inject(VotingPageService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly toast = inject(ToastService);

  /** The vote of the delete dialog that a row opened. */
  readonly deleting = signal<VoteListItem | null>(null);
  readonly deleteBusy = signal(false);
  /** A poll action of a row runs. */
  readonly rowBusy = signal(false);

  /** The entries of the ⋮ of a row (spec 003430). */
  rowItems(item: VoteListItem): readonly RowMenuItem[] {
    return voteActions(item, (key) => this.i18n.translate(key));
  }

  onRowMenu(item: VoteListItem, entry: RowMenuItem): void {
    if (entry.id === 'delete') return this.deleting.set(item);
    if (entry.id === 'start' || entry.id === 'close') this.runPoll(item, entry.id);
  }

  /** "Starten" or "Umfrage beenden" from a row: the same request as the detail. */
  private runPoll(item: VoteListItem, action: 'start' | 'close'): void {
    if (this.rowBusy()) return;
    this.rowBusy.set(true);
    const call: Observable<unknown> = action === 'start' ? this.api.openVote(item.id) : this.api.closeVote(item.id);
    call.subscribe({
      next: () => {
        this.rowBusy.set(false);
        this.toast.show(this.i18n.translate(pollToastKey(action, item.kind)), 'success');
        this.page.notify({ id: item.id, kind: 'updated', fromRow: true });
      },
      error: (err: unknown) => {
        this.rowBusy.set(false);
        this.toast.show(pollRefusalMessage(err, (key, params) => this.i18n.translate(key, params)), 'error');
        this.page.notify({ id: item.id, kind: 'updated', fromRow: true });
      },
    });
  }

  /** The delete dialog of a row confirmed: the vote goes, an open detail of it closes. */
  confirmDelete(): void {
    const item = this.deleting();
    if (!item || this.deleteBusy()) return;
    this.deleteBusy.set(true);
    this.api.deleteVote(item.id).subscribe({
      next: () => {
        this.deleteBusy.set(false);
        this.deleting.set(null);
        this.toast.show(this.i18n.translate('voting.delete.done'), 'success');
        this.page.notify({ id: item.id, kind: 'deleted', fromRow: true });
        if (this.selectedId() === item.id) {
          void this.router.navigate(['/voting'], { queryParamsHandling: 'preserve' });
        }
      },
      error: (err: { status?: number; error?: { code?: string } | null }) => {
        this.deleteBusy.set(false);
        this.deleting.set(null);
        this.toast.show(this.i18n.translate(voteDeleteErrorKey(err)), 'error');
        this.refresh();
      },
    });
  }

  readonly phone = mediaQuery(MEDIA.phone);

  /** The list-detail layout, for its split state. */
  private readonly layout = viewChild(ListDetailLayoutComponent);
  private readonly listDetail = injectListDetailPage(this.layout);
  /** The list and the detail sit side by side. */
  readonly split = this.listDetail.split;

  /** The id of the vote in the detail pane, from the child route. */
  readonly selectedId = this.listDetail.selectedId;

  readonly loading = signal(true);
  readonly loadingMore = signal(false);
  /**
   * Page 0 loads again (a filter or the search changed) while the old rows show. They stay,
   * dimmed and inert, until the new ones arrive. `loading` means "nothing to show yet".
   */
  readonly reloading = signal(false);
  readonly error = signal(false);
  readonly items = signal<readonly VoteListItem[]>([]);
  readonly total = signal(0);
  /** Fetch sequence number. The handler drops a late answer of an older request. */
  private fetchSeq = 0;
  /**
   * The open votes the list has seen since its last load from the start, or `null` before
   * the first answer. An open vote that a refresh finds and that is not in here is new.
   */
  private seenOpen: ReadonlySet<Uuid> | null = null;
  /** The meetings whose reads the list read ahead already, once per meeting. */
  private prefetchedMeetings: ReadonlySet<Uuid> = new Set<Uuid>();
  /** The votes that opened by themselves. A vote opens by itself at most once. */
  private freshOpened: ReadonlySet<Uuid> = new Set<Uuid>();

  /** The search text of the filters, from the query params. */
  readonly q = signal('');
  /**
   * The search field: it searches while the user types (`liveSearch`, debounced, from
   * two characters), Enter searches at once, Escape and × clear it. A search writes `q`
   * into the URL; the list loads from there.
   */
  readonly search = liveSearch({
    run: (query) => {
      this.navigate({ q: query || null });
    },
  });
  readonly statusFilter = signal<VoteStatusFilter>('');
  readonly gremiumId = signal('');
  readonly kindFilter = signal<VoteKindFilter>('');
  readonly activeFilterCount = computed(
    () =>
      (this.q() ? 1 : 0) +
      (this.statusFilter() ? 1 : 0) +
      (this.gremiumId() ? 1 : 0) +
      (this.kindFilter() ? 1 : 0),
  );

  /** "Neue Umfrage": the person holds `vote.manage` in at least one Gremium. */
  readonly canCreatePoll = computed(() => this.auth.canInAnyGremium('vote.manage'));
  /** The dialog "Neue Umfrage" is open. */
  readonly pollDialog = signal(false);

  /** "Art": Alle, Beschluss, Wahl, Umfrage. */
  readonly kindOptions = computed<readonly FilterSelectOption[]>(() => [
    { value: '', label: this.i18n.translate('voting.list.filter.all') },
    ...KINDS.map((k) => ({ value: k, label: this.i18n.translate(`meetings.vote.kind.${k}`) })),
  ]);
  readonly kindChipLabel = computed(() => {
    const value = this.kindFilter();
    if (!value) return this.i18n.translate('voting.list.filter.kind');
    const kind = this.kindOptions().find((o) => o.value === value)?.label ?? value;
    return this.i18n.translate('voting.list.filter.kindValue', { kind });
  });

  /** A manager sees the drafts of the votes. */
  private readonly canManage = computed(
    () =>
      this.auth.isAdmin() ||
      this.auth.canInAnyGremium('vote.manage') ||
      this.auth.canInAnyGremium('session.manage'),
  );

  readonly statusOptions = computed<readonly FilterSelectOption[]>(() => [
    { value: '', label: this.i18n.translate('voting.list.filter.all') },
    { value: 'open', label: this.i18n.translate('voting.list.filter.open') },
    { value: 'ended', label: this.i18n.translate('voting.list.filter.ended') },
    ...(this.canManage()
      ? [{ value: 'draft', label: this.i18n.translate('voting.list.filter.draft') }]
      : []),
  ]);
  readonly statusChipLabel = computed(() => {
    const value = this.statusFilter();
    return filterChipText(
      this.i18n.translate('voting.list.filter.status'),
      value ? (this.statusOptions().find((o) => o.value === value)?.label ?? value) : null,
    );
  });

  /** The gremien of the person, plus the gremien of the loaded rows. */
  private readonly seenGremien = signal<ReadonlyMap<string, string>>(new Map());
  readonly gremiumOptions = computed<readonly FilterSelectOption[]>(() => {
    const own = new Map(this.auth.gremien().map((g) => [g.id, g.name] as const));
    const seen = [...this.seenGremien()].filter(([id]) => !own.has(id));
    const sorted = [...own, ...seen].sort((a, b) => a[1].localeCompare(b[1], this.i18n.locale()));
    return [
      { value: '', label: this.i18n.translate('voting.list.filter.all') },
      ...sorted.map(([value, label]) => ({ value, label })),
    ];
  });
  /** The chip shows only when there is a choice, or while it is set. */
  readonly showGremiumChip = computed(
    () => this.gremiumOptions().length > 2 || this.gremiumId() !== '',
  );
  readonly gremiumChipLabel = computed(() => {
    const id = this.gremiumId();
    return filterChipText(
      this.i18n.translate('voting.list.filter.gremium'),
      id ? (this.gremiumOptions().find((o) => o.value === id)?.label ?? id) : null,
    );
  });

  /** The search placeholder with the number of votes (spec github.com/STUPA-MAKERS/ui-kit:000661). */
  readonly searchPlaceholder = computed(() =>
    searchPlaceholder(
      this.i18n,
      { plain: 'voting.list.search', one: 'voting.list.searchCountOne', many: 'voting.list.searchCount' },
      this.total(),
      this.loading(),
    ),
  );
  readonly hasMore = computed(() => this.items().length < this.total());
  /** The open votes among the loaded rows. They come first, so the count is exact. */

  readonly rows = computed<readonly VoteRow[]>(() => this.items().map((item) => this.toRow(item)));

  /** "Offen", "Entwürfe", then the ended votes by month. */
  readonly groups = computed<readonly VoteGroup[]>(() => {
    const rows = this.rows();
    const open = rows.filter((r) => r.item.status === 'open');
    const drafts = rows.filter((r) => r.item.status === 'draft');
    const ended = rows.filter((r) => r.item.status === 'closed' || r.item.status === 'cancelled');
    const months = groupByMonth(ended, (r) => r.createdAt, this.i18n.formatLocale());
    return [
      ...(open.length
        ? [{ key: 'open', label: this.i18n.translate('voting.list.group.open'), rows: open }]
        : []),
      ...(drafts.length
        ? [{ key: 'draft', label: this.i18n.translate('voting.list.group.draft'), rows: drafts }]
        : []),
      ...months.map((g) => ({ key: `m-${g.key}`, label: g.label, rows: g.items })),
    ];
  });

  protected readonly emptyState = computed<'error' | 'noMatch' | 'split' | 'empty'>(() =>
    this.error()
      ? 'error'
      : this.activeFilterCount() > 0
      ? 'noMatch'
      : this.split()
      ? 'split'
      : 'empty',
  );

  constructor() {
    prefetchDetails({
      items: this.items,
      key: (v) => v.id,
      reads: (v) => {
        const base: readonly Observable<unknown>[] = [
          this.api.getVote(v.id, { detail: true }),
          inject(DelegationsApiService).voteStatus(v.id, { detail: true }),
          inject(TodosApiService).linked('vote', v.id),
        ];
        const meetingId = v.meetingId;
        if (!meetingId || this.prefetchedMeetings.has(meetingId)) return base;
        this.prefetchedMeetings = new Set([...this.prefetchedMeetings, meetingId]);
        return [
          ...base,
          this.api.getMeeting(meetingId, { quiet: true, detail: true }),
          ...(v.agendaItemId
            ? [this.api.listAgenda(meetingId, { quiet: true, detail: true })]
            : []),
        ];
      },
    });
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((pm) => {
      this.readFilters(pm);
      this.reload();
    });

    this.page.changes$.pipe(takeUntilDestroyed()).subscribe((change) => {
      if (change.kind === 'deleted') {
        const before = this.items().length;
        this.items.update((cur) => cur.filter((i) => i.id !== change.id));
        if (this.items().length < before) this.total.update((t) => Math.max(0, t - 1));
        return;
      }
      this.refresh();
    });

    effect(() => this.page.split.set(this.split()));

    this.followLive();

    visibleTicks(inject(NgZone))
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.poll());
  }

  ngOnDestroy(): void {
    if (this.liveTimer) clearTimeout(this.liveTimer);
  }

  /** "Zur Liste" and the back of the phone header: close the vote, keep the filters. */
  closeDetail(): void {
    void this.router.navigate(['/voting'], { queryParamsHandling: 'preserve' });
  }

  private openRow(id: Uuid, replace = false): void {
    void this.router.navigate(['/voting', id], {
      queryParamsHandling: 'preserve',
      replaceUrl: replace,
    });
  }

  setStatus(value: string): void {
    this.navigate({ status: value || null });
  }

  setGremium(value: string): void {
    this.navigate({ committee: value || null });
  }

  setKind(value: string): void {
    this.navigate({ kind: value || null });
  }

  reset(): void {
    this.search.sync('');
    this.navigate({ q: null, status: null, committee: null, kind: null });
  }

  /** The new poll exists: the list follows and the detail shows it. */
  onPollCreated(vote: Vote): void {
    this.pollDialog.set(false);
    this.refresh();
    this.openRow(vote.id);
  }

  private readFilters(pm: ParamMap): void {
    this.q.set((pm.get('q') ?? '').trim());
    this.search.sync(this.q());
    const status = pm.get('status') ?? '';
    const known = status !== '' && status in STATUS_QUERY && (status !== 'draft' || this.canManage());
    this.statusFilter.set(known ? (status as VoteStatusFilter) : '');
    this.gremiumId.set(pm.get('committee') ?? '');
    const kind = pm.get('kind') ?? '';
    this.kindFilter.set((KINDS as readonly string[]).includes(kind) ? (kind as VoteKind) : '');
  }

  private navigate(queryParams: Record<string, string | null>): void {
    void this.router.navigate([], {
      relativeTo: this.route.firstChild ?? this.route,
      queryParams,
      queryParamsHandling: 'merge',
    });
  }

  /** Load page 0 after a filter change. The rows stay until the new ones arrive. */
  protected reload(): void {
    this.loading.set(this.items().length === 0);
    this.reloading.set(this.items().length > 0);
    this.error.set(false);
    this.fetch('initial', 0, VOTE_PAGE);
  }

  /**
   * Load the loaded rows again (a ballot, a live event). A failure keeps the rows. The
   * server gives at most `VOTE_MAX_LIMIT` rows at a time, so after many "Mehr laden" the
   * list shrinks to that many rows.
   */
  refresh(): void {
    if (this.loading() || this.items().length === 0) {
      this.reload();
      return;
    }
    const limit = Math.min(VOTE_MAX_LIMIT, Math.max(VOTE_PAGE, this.items().length));
    this.fetch('refresh', 0, limit);
  }

  loadMore(): void {
    if (this.loadingMore() || !this.hasMore()) return;
    this.loadingMore.set(true);
    this.fetch('more', this.items().length, VOTE_PAGE);
  }

  private fetch(mode: 'initial' | 'refresh' | 'more', offset: number, limit: number): void {
    const seq = this.fetchSeq + 1;
    this.fetchSeq = seq;
    const status = this.statusFilter();
    this.api
      .listVotes({
        status: STATUS_QUERY[status],
        gremiumId: this.gremiumId() || undefined,
        q: this.q() || undefined,
        kind: this.kindFilter() || undefined,
        cancelledReason: 'objection',
        limit,
        offset,
      })
      .subscribe({
        next: (page) => {
          if (seq !== this.fetchSeq) return;
          this.total.set(page.total);
          this.items.update((cur) => (mode === 'more' ? [...cur, ...page.items] : page.items));
          this.collectGremien(page.items);
          this.followOpen(page.items);
          const fresh = this.trackOpen(mode, page.items);
          this.loading.set(false);
          this.reloading.set(false);
          this.loadingMore.set(false);
          if (fresh) this.openFresh({ id: fresh.id, meetingId: fresh.meetingId });
        },
        error: () => {
          if (seq !== this.fetchSeq) return;
          if (mode === 'initial') {
            this.items.set([]);
            this.total.set(0);
            this.error.set(true);
          }
          this.loading.set(false);
          this.reloading.set(false);
          this.loadingMore.set(false);
        },
      });
  }

  /**
   * Note the open votes of an answer and give the first new one the person can still
   * cast a ballot in. A load from the start (a filter changed) only notes them: a vote the
   * filter hid before is not new. This finds the votes no channel reports, a poll of a
   * Gremium or a vote of a meeting that started after the page loaded.
   */
  private trackOpen(
    mode: 'initial' | 'refresh' | 'more',
    items: readonly VoteListItem[],
  ): VoteListItem | null {
    const known = mode === 'initial' || !this.seenOpen ? null : this.seenOpen;
    const open = items.filter((i) => i.status === 'open');
    const fresh = known
      ? (open.find((i) => !known.has(i.id) && i.canCast && !i.myBallot.cast) ?? null)
      : null;
    this.seenOpen = new Set([...(known ?? []), ...open.map((i) => i.id)]);
    return mode === 'refresh' ? fresh : null;
  }

  private collectGremien(items: readonly VoteListItem[]): void {
    const seen = this.seenGremien();
    const next = items.reduce<ReadonlyMap<string, string>>(
      (names, item) =>
        item.gremiumId && item.gremiumName && !names.has(item.gremiumId)
          ? withEntry(names, item.gremiumId, item.gremiumName)
          : names,
      seen,
    );
    if (next !== seen) this.seenGremien.set(next);
  }

  private liveTimer: ReturnType<typeof setTimeout> | null = null;
  /** The open and the closed vote of each channel at the last live check, or `null` before it. */
  private liveSignature: string | null = null;

  /**
   * The page updates itself: every `VOTE_POLL_MS` while the tab is visible, and when the
   * tab comes back to the front, it reads the loaded rows again and follows the meetings
   * that started since. A load that runs already is not interrupted.
   */
  private poll(): void {
    if (this.loading() || this.reloading() || this.loadingMore()) return;
    this.refresh();
    this.followRunning();
  }

  /** Follow every live meeting of the upcoming timeline. */
  private followRunning(): void {
    const page = (cursor: string | null) =>
      this.api.listMeetingsTimeline({ direction: 'upcoming', limit: LIVE_PAGE_LIMIT, cursor });
    page(null)
      .pipe(
        expand((p, i) => (p.nextCursor && i + 1 < LIVE_MAX_PAGES ? page(p.nextCursor) : EMPTY)),
        map((p) => p.items.filter((m) => m.status === 'live')),
        reduce((all, items) => [...all, ...items], [] as Meeting[]),
        catchError(() => of([] as Meeting[])),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((running) => {
        for (const m of running) this.page.follow(m.id);
      });
  }

  /**
   * Follow the running meetings: the live meetings of the upcoming timeline (as the rail
   * finds them) and the meetings of the open votes in the list. A vote that opens,
   * closes or is cancelled in one of them reloads the list, and a vote that just opened
   * can open in the detail (`openFresh`).
   *
   * A channel replays the open vote on each connect and marks it as a replay. The flag comes from
   * the channel, not from the rows, so a filter that hides the vote does not make it new.
   */
  private followLive(): void {
    this.followRunning();

    effect(() => {
      const sessions = [...this.page.sessions()];
      const opened = sessions.map(([, s]) => s.openVote());
      const signature = sessions
        .map(([, s], i) => `${opened[i]?.voteId ?? '-'}:${s.result()?.voteId ?? '-'}`)
        .join('|');
      untracked(() => {
        const last = this.liveSignature;
        this.liveSignature = signature;
        if (last === null || signature === last) return;
        const known = new Set(last.split('|').map((part) => part.split(':')[0]));
        const at = this.loading()
          ? -1
          : opened.findIndex((msg) => !!msg && msg.replay !== true && !known.has(msg.voteId));
        this.onLive(at < 0 ? null : { id: opened[at]!.voteId, meetingId: sessions[at]![0] });
      });
    });
  }

  private onLive(fresh: FreshVote | null): void {
    if (this.liveTimer) clearTimeout(this.liveTimer);
    this.liveTimer = setTimeout(() => {
      this.liveTimer = null;
      this.refresh();
      if (fresh) this.openIfEligible(fresh);
    }, VOTE_LIVE_DEBOUNCE);
  }

  /**
   * A vote opened on a channel. The frame does not say whether the person may vote, so
   * the page reads the vote and opens it only with a ballot still to cast.
   */
  private openIfEligible(fresh: FreshVote): void {
    this.api
      .getVote(fresh.id, { quiet: true })
      .pipe(
        catchError(() => EMPTY),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((vote) => {
        this.announceFresh(vote);
        if (vote.canCast && !vote.myBallot?.cast) this.openFresh(fresh);
      });
  }

  /**
   * Read out that a vote opened (spec github.com/STUPA-MAKERS/ui-kit:000518), with its TOP from the list row. The detail
   * reads out a change of the vote that it shows, so a vote in the detail is left to it.
   */
  private announceFresh(vote: Vote): void {
    if (this.selectedId() === vote.id) return;
    const row = this.items().find((i) => i.id === vote.id);
    const t: Translate = (key, params) => this.i18n.translate(key, params);
    const subject = voteSubject(t, vote.question, row?.meetingTitle, row?.agendaPosition);
    this.announcer.announce(t('voting.live.opened', { subject }));
  }


  /**
   * A vote just opened that the person can cast a ballot in. It must show at once, as on
   * the former live page. A vote opens by itself at most once, so "Zur Liste" stays:
   *
   * - No vote in the detail (the list, also on a phone): open the new vote.
   * - The detail shows an ended vote of the same meeting (the vote before): replace it
   *   with the new vote, so the way back still goes to the list.
   * - Any other vote (an open vote, a draft, a vote of another meeting) stays.
   *
   * The close of the shown vote and the open of the next can come in one burst, and the detail may
   * not have read the result yet; the channel already has it.
   */
  private openFresh(fresh: FreshVote): void {
    if (this.freshOpened.has(fresh.id)) return;
    const selected = this.selectedId();
    if (!selected) {
      this.freshOpened = new Set([...this.freshOpened, fresh.id]);
      this.openRow(fresh.id);
      return;
    }
    if (selected === fresh.id) return;
    const shown = this.page.shown();
    const vote =
      shown?.id === selected ? shown : this.items().find((i) => i.id === selected);
    if (!vote || !fresh.meetingId || vote.meetingId !== fresh.meetingId) return;
    const closed = this.page.sessions().get(fresh.meetingId)?.result()?.voteId === selected;
    if (vote.status === 'closed' || vote.status === 'cancelled' || closed) {
      this.freshOpened = new Set([...this.freshOpened, fresh.id]);
      this.openRow(fresh.id, true);
    }
  }

  /** Follow the meeting of every open meeting vote of the list. */
  private followOpen(items: readonly VoteListItem[]): void {
    for (const item of items) {
      if (item.status === 'open' && item.meetingId) this.page.follow(item.meetingId);
    }
  }

  private toRow(item: VoteListItem): VoteRow {
    const ended = item.status === 'closed' || item.status === 'cancelled';
    const poll = item.kind === 'poll';
    const status =
      (poll ? pollStatus(item.status) : null) ??
      (item.status === 'closed' && item.result
        ? closedStatus(item.kind, item.result)
        : this.statusOf(item.status));
    const ofGremium = (poll || item.kind === 'circular') && !item.meetingId;
    const where =
      ofGremium && item.gremiumName
        ? this.gremiumWhere(item.gremiumName, ended ? null : item.closesAt)
        : this.meetingWhere(item);
    const ballot: VoteRow['ballot'] = item.myBallot.cast
      ? 'cast'
      : item.status === 'open' && item.canCast
        ? 'pending'
        : null;
    const [when, whenTitle] = this.whenOf(item, ofGremium);
    return {
      item,
      createdAt: (ended ? (item.closedAt ?? item.openedAt) : item.openedAt) ?? item.createdAt,
      title: item.question?.trim() || this.i18n.translate('meetings.vote.untitled'),
      status,
      where,
      ballot,
      when,
      whenTitle,
    };
  }

  /** "TOP 3 · 34. Sitzung …" or the meeting title, or `null` without a meeting. */
  private meetingWhere(item: VoteListItem): string | null {
    if (!item.meetingTitle) return null;
    return item.agendaPosition === null
      ? item.meetingTitle
      : this.i18n.translate('voting.panel.wherePhone', {
          meeting: item.meetingTitle,
          n: item.agendaPosition,
        });
  }

  /** "Vorstand · bis Fr, 30.10., 12:00": the gremium of a poll and its planned end. */
  private gremiumWhere(gremiumName: string, closesAt: string | null | undefined): string {
    const until = closesAt
      ? this.i18n.translate('voting.list.until', { time: this.endOf(closesAt) })
      : null;
    return until ? `${gremiumName} · ${until}` : gremiumName;
  }

  /** "Fr, 30.10., 12:00": the end of a poll of a Gremium. */
  private endOf(at: string): string {
    return weekdayDate(at, this.i18n.formatLocale(), { year: false, time: true });
  }

  private statusOf(status: VoteStatus): StatusView {
    return status === 'draft'
      ? { kind: 'neutral', key: 'voting.list.status.draft' }
      : meetingVoteStatus(status);
  }

  /**
   * The time of a row. Open: "bis <end>" when the vote has a planned end, else "seit
   * <start>". Ended: the day it ended. Draft: the day it was made. A time of today shows
   * only the clock.
   */
  private whenOf(item: VoteListItem, endInWhere = false): readonly [string | null, string | null] {
    const [key, at] = whenSource(item, endInWhere);
    if (!at) return [null, null];
    const date = new Date(at);
    if (Number.isNaN(date.getTime())) return [null, null];
    const locale = this.i18n.formatLocale();
    const today = new Date(Date.now()).toDateString() === date.toDateString();
    const text = today ? clock(date, locale) : dayMonthYear(date, locale);
    const exact = formatMoment(date, locale);
    return [key ? this.i18n.translate(key, { time: text }) : text, exact];
  }
}
