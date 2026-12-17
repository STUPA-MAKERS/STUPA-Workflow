import { Injectable, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { forkJoin, type Observable } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { Meeting, MeetingPage, Uuid } from '@core/api/models';
import type { SelectOption } from '@stupa-makers/ui-kit';
import { filterChipText, liveSearch } from '@stupa-makers/ui-kit';

/** A change of one meeting, see `MeetingsTimelineService.lastChange`. */
export type MeetingChange =
  | { readonly kind: 'updated'; readonly meeting: Meeting }
  | { readonly kind: 'removed'; readonly id: Uuid };

/** Page size of a "load more" step (both directions and the search). */
export const TIMELINE_PAGE = 15;
/**
 * Past meetings that the first load shows above the "now" marker. The list opens on
 * the present: the most recent meetings give the context, "Frühere Sitzungen laden"
 * reaches the older ones.
 */
export const PAST_PREVIEW = 3;

/**
 * Overview timeline state with server-side keyset paging in both directions.
 * Past meetings sit above a "now" marker, upcoming ones below it. Each direction
 * loads more on a button, not on scroll. The search mode collapses both into one
 * relevance-sorted list with offset paging. Provided by MeetingsComponent.
 */
@Injectable()
export class MeetingsTimelineService {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);

  /**
   * The user may read the overview timeline. The server filters the result: admins and
   * `team.meeting.view` readers get every Team, members and substitute-pool entries get
   * their own. The page and `loadList()` use this one predicate, so a user who sees the
   * overview always gets its data.
   */
  readonly canReadTimeline = computed(
    () =>
      this.auth.isAdmin() ||
      this.auth.can('team.meeting.view') ||
      this.auth.can('team.meeting.edit') ||
      this.auth.teams().length > 0 ||
      this.auth.inSubstitutePool(),
  );

  /** The first load runs and nothing shows yet: the list draws its skeleton. */
  readonly loadingList = signal(false);
  /**
   * The list loads again (the Team filter changed) while the old meetings show. They
   * stay, dimmed and inert, until the new ones arrive.
   */
  readonly reloadingList = signal(false);
  private listSeq = 0;

  /** Upcoming meetings, chronologically forward (earliest on top). */
  readonly upcomingItems = signal<readonly Meeting[]>([]);
  /** Past meetings, chronological (oldest on top, newest next to "now"). */
  readonly pastItems = signal<readonly Meeting[]>([]);
  private upcomingCursor: string | null = null;
  private pastCursor: string | null = null;
  readonly upcomingHasMore = signal(false);
  readonly pastHasMore = signal(false);
  readonly loadingUpcoming = signal(false);
  readonly loadingPast = signal(false);

  /**
   * Team filter of the overview ('' = all). `?team=<id>` sets it when the list
   * opens, and the list writes it back into the URL (spec 001871). An id that is not among
   * `filterTeams` drops, because no chip could show it.
   */
  readonly teamFilter = signal<string>('');
  /** Teams with at least one readable meeting. The backend provides the list. */
  readonly filterTeams = signal<{ id: string; name: string }[]>([]);
  private readonly filterTeamsLoaded = signal(false);
  /**
   * The filter Teams have not arrived yet, and the person probably gets the chip (more
   * than one Team, or every meeting). The list then holds the place of the chip row, so
   * the rows do not move down when the answer comes.
   */
  readonly filterPending = computed(
    () =>
      !this.filterTeamsLoaded() &&
      (this.auth.isAdmin() ||
        this.auth.can('team.meeting.view') ||
        this.auth.can('team.meeting.edit') ||
        this.auth.teams().length > 1),
  );
  readonly filterTeamOptions = computed<SelectOption[]>(() => [
    { value: '', label: this.i18n.translate('meetings.list.allTeams') },
    ...this.filterTeams().map((g) => ({ value: g.id, label: g.name })),
  ]);
  /** The Team chip shows only when there is more than one Team to pick. */
  readonly showTeamFilter = computed(() => this.filterTeams().length > 1);
  /**
   * The text of the Team chip (spec github.com/STUPA-MAKERS/ui-kit:000663): "Team" without a choice, "Team: Name" with
   * one. An unknown value (a Team that left the list) reads as no choice.
   */
  readonly teamFilterLabel = computed(() => {
    const value = this.teamFilter();
    const hit = value ? this.filterTeamOptions().find((o) => o.value === value) : undefined;
    return filterChipText(this.i18n.translate('meetings.list.teamFilter'), hit?.label);
  });

  /** Active search query (empty = normal past/upcoming timeline). */
  readonly searchQuery = signal('');
  readonly searchActive = computed(() => this.searchQuery().trim().length > 0);
  readonly searchItems = signal<readonly Meeting[]>([]);
  private searchCursor: string | null = null;
  readonly searchHasMore = signal(false);
  readonly loadingSearch = signal(false);
  /** Sequence counter that lets the service discard late "load more" answers of stale queries. */
  private searchSeq = 0;
  /** Header search from the first character: debounce, and a new query cancels the old request. */
  private readonly search = liveSearch<MeetingPage>({
    minLength: 1,
    run: (q) => this.startSearch(q),
    result: (page) => this.applySearchPage(page, true),
    error: () => this.loadingSearch.set(false),
  });

  readonly hasMorePast = computed(() => this.pastHasMore());
  readonly timelineEmpty = computed(
    () => !this.upcomingItems().length && !this.pastItems().length,
  );
  readonly searchEmpty = computed(
    () => this.searchActive() && !this.loadingSearch() && !this.searchItems().length,
  );

  /** This load has no permission gate, because every reader may filter. */
  constructor() {
    this.api
      .listMeetingFilterTeams()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (gs) => {
          this.filterTeams.set(gs);
          this.filterTeamsLoaded.set(true);
          const id = this.teamFilter();
          if (id && !gs.some((g) => g.id === id)) this.selectTeamFilter('');
        },
        error: () => {
          this.filterTeams.set([]);
          this.filterTeamsLoaded.set(true);
        },
      });
  }

  /** Debounced (~250 ms) header search. An empty query returns to the timeline. */
  onSearch(value: string): void {
    this.searchQuery.set(value);
    this.search.set(value);
  }

  private startSearch(q: string): Observable<MeetingPage> | void {
    this.searchSeq += 1;
    this.searchCursor = null;
    this.searchItems.set([]);
    this.searchHasMore.set(false);
    if (!q) {
      this.loadingSearch.set(false);
      this.loadList();
      return;
    }
    this.loadingSearch.set(true);
    return this.searchPage(q);
  }

  loadMoreSearch(): void {
    if (this.loadingSearch() || !this.searchHasMore() || this.searchCursor === null) return;
    this.loadingSearch.set(true);
    this.searchSeq += 1;
    const seq = this.searchSeq;
    this.searchPage(this.searchQuery().trim()).subscribe({
      next: (page) => {
        if (seq === this.searchSeq) this.applySearchPage(page, false);
      },
      error: () => {
        if (seq === this.searchSeq) this.loadingSearch.set(false);
      },
    });
  }

  private searchPage(q: string): Observable<MeetingPage> {
    return this.api.listMeetingsTimeline({
      direction: 'upcoming',
      cursor: this.searchCursor,
      limit: TIMELINE_PAGE,
      teamId: this.teamFilter() || undefined,
      q,
    });
  }

  private applySearchPage(page: MeetingPage, initial: boolean): void {
    this.searchItems.update((cur) => (initial ? page.items : [...cur, ...page.items]));
    this.searchCursor = page.nextCursor;
    this.searchHasMore.set(page.nextCursor !== null);
    this.loadingSearch.set(false);
  }

  /** The list or the search loads: a pull to refresh waits for it. */
  readonly listBusy = computed(() => this.loadingList() || this.reloadingList() || this.loadingSearch());

  /** Pull to refresh: the timeline loads again, or the search while one is active. */
  refreshList(): void {
    if (this.searchActive()) {
      this.search.refresh();
      return;
    }
    this.loadList();
  }

  /** Switch the Team filter and reload the timeline or the search. */
  selectTeamFilter(id: string): void {
    this.teamFilter.set(id);
    if (this.searchActive()) {
      this.search.refresh();
      return;
    }
    this.loadList();
  }

  /**
   * Load the next past page. The older meetings go on top, right below the button
   * that asked for them.
   */
  loadMorePast(): void {
    if (this.loadingPast() || !this.pastHasMore() || this.pastCursor === null) return;
    this.loadingPast.set(true);
    this.api
      .listMeetingsTimeline({
        direction: 'past',
        cursor: this.pastCursor,
        limit: TIMELINE_PAGE,
        teamId: this.teamFilter() || undefined,
      })
      .subscribe({
        next: (page) => {
          this.loadingPast.set(false);
          this.pastItems.update((cur) => [...[...page.items].reverse(), ...cur]);
          this.pastCursor = page.nextCursor;
          this.pastHasMore.set(page.nextCursor !== null);
        },
        error: () => this.loadingPast.set(false),
      });
  }

  loadMoreUpcoming(): void {
    if (this.loadingUpcoming() || !this.upcomingHasMore() || this.upcomingCursor === null)
      return;
    this.loadingUpcoming.set(true);
    this.api
      .listMeetingsTimeline({
        direction: 'upcoming',
        cursor: this.upcomingCursor,
        limit: TIMELINE_PAGE,
        teamId: this.teamFilter() || undefined,
      })
      .subscribe({
        next: (page) => {
          this.loadingUpcoming.set(false);
          this.upcomingItems.update((cur) => [...cur, ...page.items]);
          this.upcomingCursor = page.nextCursor;
          this.upcomingHasMore.set(page.nextCursor !== null);
        },
        error: () => this.loadingUpcoming.set(false),
      });
  }

  /**
   * The last change that a dialog made to a meeting. The calendar view keeps its own
   * month of meetings and applies the change to it; the list view drops the selection
   * of a deleted meeting.
   */
  readonly lastChange = signal<MeetingChange | null>(null);

  /** Replace an updated meeting in both directions and in the search hits. */
  replaceInTimeline(updated: Meeting): void {
    const repl = (list: readonly Meeting[]): readonly Meeting[] =>
      list.map((x) => (x.id === updated.id ? updated : x));
    this.upcomingItems.update(repl);
    this.pastItems.update(repl);
    this.searchItems.update(repl);
    this.lastChange.set({ kind: 'updated', meeting: updated });
  }

  /** Remove a deleted meeting from both directions and from the search hits. */
  removeFromTimeline(id: Uuid): void {
    const rm = (list: readonly Meeting[]): readonly Meeting[] => list.filter((x) => x.id !== id);
    this.upcomingItems.update(rm);
    this.pastItems.update(rm);
    this.searchItems.update(rm);
    this.lastChange.set({ kind: 'removed', id });
  }

  /**
   * Initial load: the first upcoming page and the past preview in parallel. Loaded
   * meetings stay until the answer replaces them; only a late answer of an older load is
   * dropped.
   */
  loadList(): void {
    if (!this.canReadTimeline()) return;
    this.listSeq += 1;
    const seq = this.listSeq;
    const shown = this.upcomingItems().length + this.pastItems().length > 0;
    this.upcomingCursor = null;
    this.pastCursor = null;
    this.upcomingHasMore.set(false);
    this.pastHasMore.set(false);
    this.loadingList.set(!shown);
    this.reloadingList.set(shown);
    forkJoin({
      upcoming: this.api.listMeetingsTimeline({
        direction: 'upcoming',
        limit: TIMELINE_PAGE,
        teamId: this.teamFilter() || undefined,
      }),
      past: this.api.listMeetingsTimeline({
        direction: 'past',
        limit: PAST_PREVIEW,
        teamId: this.teamFilter() || undefined,
      }),
    }).subscribe({
      next: ({ upcoming, past }) => {
        if (seq !== this.listSeq) return;
        this.loadingList.set(false);
        this.reloadingList.set(false);
        this.upcomingItems.set(upcoming.items);
        this.upcomingCursor = upcoming.nextCursor;
        this.upcomingHasMore.set(upcoming.nextCursor !== null);
        this.pastItems.set([...past.items].reverse());
        this.pastCursor = past.nextCursor;
        this.pastHasMore.set(past.nextCursor !== null);
      },
      error: () => {
        if (seq !== this.listSeq) return;
        this.loadingList.set(false);
        this.reloadingList.set(false);
        this.upcomingItems.set([]);
        this.pastItems.set([]);
      },
    });
  }
}
