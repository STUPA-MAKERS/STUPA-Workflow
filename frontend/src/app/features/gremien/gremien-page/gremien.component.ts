import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { Router, RouterOutlet } from '@angular/router';
import type { Team } from '@core/api/teams.service';
import { FeatureService } from '@core/features/feature.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { searchPlaceholder } from '@shared/util/search-placeholder';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  EmptyStateComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  IconComponent,
  ListDetailLayoutComponent,
  ListGroupComponent,
  ListItemComponent,
  MEDIA,
  mediaQuery,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  SearchPillComponent,
  SkeletonComponent,
  StickyBarComponent,
  PageHeaderComponent,
} from '@stupa-makers/ui-kit';
import { injectListDetailPage } from '@stupa-makers/ui-kit/shell';
import { CalendarSubscribeComponent } from '../../meetings/calendar-subscribe/calendar-subscribe.component';
import { TeamTabsApiService } from '@core/api/team-tabs.service';
import { prefetchDetails } from '@core/cache/detail-prefetch';
import { GremienStore } from '../gremien.store';
import { teamTree } from '../gremien.util';
import { GremiumLogoComponent } from '../gremium-logo/gremium-logo.component';
import { GremiumNotifyDialogComponent } from '../gremium-notify-dialog/gremium-notify-dialog.component';
import { teamActionRoute, teamActions, type TeamActionFacts } from '../team-actions.util';
import { RowChevronComponent } from '@shared/ui/row-chevron/row-chevron.component';
import { PullRefreshDirective } from '@shared/ui/pull-refresh/pull-refresh.directive';
import { isRefreshItem, refreshMenuSection, reloadLikePull } from '@shared/ui/pull-refresh/refresh-menu';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';
import { IMAGE_PRELOADER } from '@shared/util/preload-images';

/** The permission that shows every gremium, also without a membership. */
export const GREMIUM_VIEW_ALL = 'team.view';

/** The chip "Anzeigen": the own gremien, or every visible gremium. */
export type GremienScope = 'mine' | 'all';

/** One row of the list, ready for the template. */
export interface GremiumRow {
  readonly team: Team;
  /** The level under the shown parent team (spec 003072). */
  readonly depth: number;
  readonly sub: string;
  /** A meeting of the team runs now ("Läuft"). */
  readonly live: boolean;
}

/**
 * The tab "Teams" (`/teams`, spec 003072): a list/detail pane page like the votes.
 *
 * - Left: the title with the calendar subscription, the
 *   search and, with `team.view`, the chip "Anzeigen: Meine Teams | Alle Teams". Then
 *   the groups "Meine Teams" and "Weitere Teams", each sub-team right under its parent,
 *   without a step in (spec github.com/STUPA-MAKERS/ui-kit:003075). Each row shows the logo of the team,
 *   the number of members and "Läuft" while a meeting runs. No row shows a role. A team is
 *   created, renamed, archived and deleted only in the administration (specs 003527, 003565).
 * - Right: the child route `/teams/:id` with the open team (`GremiumDetailComponent`).
 *   The page opens no gremium by itself (spec github.com/STUPA-MAKERS/ui-kit:000664).
 * - One pane at a time (narrow, phone): the list, then the gremium with a way back.
 *
 * The search filters the loaded list in the browser: the list is short and complete.
 *
 * Side by side it is a pane page (`styles.scss`): the panes fill the free height.
 */
@Component({
  selector: 'app-gremien',
  host: { '[class.pane-page]': 'split()' },
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    PullRefreshDirective,
    RowChevronComponent,
    LoadErrorComponent,
    NgTemplateOutlet,
    RouterOutlet,
    TranslatePipe,
    ButtonComponent,
    IconComponent,
    EmptyStateComponent,
    FilterSelectComponent,
    ListDetailLayoutComponent,
    ListGroupComponent,
    ListItemComponent,
    PageHeaderComponent,
    RowMenuComponent,
    SearchPillComponent,
    SkeletonComponent,
    StickyBarComponent,
    CalendarSubscribeComponent,
    GremiumLogoComponent,
    GremiumNotifyDialogComponent,
  ],
  providers: [GremienStore],
  templateUrl: './gremien.component.html',
  styleUrl: './gremien.component.scss',
})
export class GremienComponent {
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  protected readonly store = inject(GremienStore);
  private readonly preload = inject(IMAGE_PRELOADER);
  private readonly features = inject(FeatureService);

  /** The Gremium whose members a row writes to (spec 003418). */
  readonly notifyFor = signal<Team | null>(null);

  /**
   * The logos of the first answer are still loading (spec 001280): the skeleton stays until
   * each logo has loaded or failed, at most `IMAGE_PRELOAD_LIMIT_MS`. A refresh does not wait.
   */
  private readonly logosPending = signal(true);
  private logosStarted = false;

  /** The skeleton shows: the list or the logos of its first answer are still loading. */
  readonly showSkeleton = computed(() => this.store.loading() || this.logosPending());

  readonly phone = mediaQuery(MEDIA.phone);

  private readonly layout = viewChild(ListDetailLayoutComponent);
  private readonly listDetail = injectListDetailPage(this.layout);
  /** The list and the detail sit side by side. */
  readonly split = this.listDetail.split;

  /** The gremium of the child route `:id`. */
  readonly selectedId = this.listDetail.selectedId;

  readonly query = signal('');
  /** The chip "Anzeigen" shows only with `team.view`. */
  readonly viewAll = computed(() => this.auth.can(GREMIUM_VIEW_ALL));
  readonly scope = signal<GremienScope>('all');

  readonly scopeOptions = computed<FilterSelectOption[]>(() => [
    { value: 'mine', label: this.i18n.translate('gremien.list.showMine') },
    { value: 'all', label: this.i18n.translate('gremien.list.showAll') },
  ]);

  /** A team that the list shows besides the own ones: with view_all and the chip "Alle". */
  private readonly showsOthers = computed(() => this.viewAll() && this.scope() === 'all');

  /** The teams that match the search, in the order of the server (by name). */
  private readonly matching = computed(() => {
    const locale = this.i18n.locale();
    const q = this.query().trim().toLocaleLowerCase(locale);
    const teams = this.store.teams();
    if (!q) return teams;
    return teams.filter((t) => t.name.toLocaleLowerCase(locale).includes(q));
  });

  readonly mine = computed(() =>
    teamTree(this.matching().filter((t) => t.isMember)).map((n) => this.toRow(n.team, n.depth)),
  );
  readonly others = computed(() =>
    this.showsOthers()
      ? teamTree(this.matching().filter((t) => !t.isMember)).map((n) =>
          this.toRow(n.team, n.depth),
        )
      : [],
  );
  /** The teams that the chip shows, before the search. */
  readonly visibleCount = computed(
    () => this.store.teams().filter((t) => t.isMember || this.showsOthers()).length,
  );

  readonly searchPlaceholder = computed(() =>
    searchPlaceholder(
      this.i18n,
      { plain: 'gremien.list.searchLabel', one: 'gremien.list.searchOne', many: 'gremien.list.search' },
      this.visibleCount(),
      this.showSkeleton(),
    ),
  );

  /** The ⋮ menu of the phone header: the calendar subscription. */
  readonly phoneMenu = computed<RowMenuSection[]>(() => [
    {
      items: [{ id: 'calendar', label: this.i18n.translate('gremien.list.subscribe'), icon: 'cal' }],
    },
    refreshMenuSection((key) => this.i18n.translate(key)),
  ]);

  constructor() {
    prefetchDetails({
      items: computed(() => [...this.mine(), ...this.others()]),
      key: (r) => r.team.id,
      reads: (r) => (r.team.features.includes('meetings') ? [inject(TeamTabsApiService).meetings(r.team.id)] : []),
    });
    this.store.load();
    effect(() => {
      if (this.store.loading() || this.logosStarted) return;
      this.logosStarted = true;
      const urls = untracked(() => this.store.teams())
        .map((g) => g.logoUrl)
        .filter((u): u is string => !!u);
      if (!urls.length) {
        this.logosPending.set(false);
        return;
      }
      void this.preload(urls).then(() => this.logosPending.set(false));
    });
  }

  /** "Zur Liste": close the gremium, keep the tab. */
  closeDetail(): void {
    void this.router.navigate(['/teams'], { queryParamsHandling: 'preserve' });
  }

  setScope(value: string): void {
    this.scope.set(value === 'mine' ? 'mine' : 'all');
  }

  /** The ⋮ menu of the phone header: "Kalender abonnieren" opens the bottom sheet. */
  onPhoneMenu(item: RowMenuItem, abo: CalendarSubscribeComponent): void {
    if (isRefreshItem(item)) return reloadLikePull(() => this.store.refresh());
    if (item.id === 'calendar') abo.open();
  }

  /** What the actions of a row depend on: the same facts as in the detail (spec 003418). */
  private facts(row: GremiumRow): TeamActionFacts {
    const t = row.team;
    const meetings = t.features.includes('meetings');
    return {
      teamId: t.id,
      canNotify: (this.auth.gremiumPermissions()[t.id] ?? []).includes('members.notify'),
      boardId: this.features.isOn('todos') ? t.boardId : null,
      meetingsOn: meetings && this.features.isOn('meetings'),
      votingOn: meetings && this.features.isOn('voting'),
    };
  }

  /** The entries of the ⋮ of a row (spec 003418). */
  rowItems(row: GremiumRow): readonly RowMenuItem[] {
    return teamActions(this.facts(row), (key) => this.i18n.translate(key));
  }

  onRowMenu(row: GremiumRow, item: RowMenuItem): void {
    if (item.id === 'notify') return this.notifyFor.set(row.team);
    const route = teamActionRoute(item.id, this.facts(row));
    if (route) void this.router.navigate([...route.commands], { queryParams: route.query });
  }

  private toRow(team: Team, depth: number): GremiumRow {
    const count = team.memberCount;
    const sub =
      count === 1
          ? this.i18n.translate('gremien.list.member1')
          : this.i18n.translate('gremien.list.members', { n: count });
    return { team, depth, sub, live: team.live };
  }
}
