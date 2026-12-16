import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  linkedSignal,
  signal,
  untracked,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { TeamTabsApiService, type GremiumInfo } from '@core/api/team-tabs.service';
import type { Uuid } from '@core/api/models';
import { teamActionRoute, teamActions, type TeamActionFacts } from '../team-actions.util';
import { type Team, type TeamFeature, type TeamMeetingSettings, TeamsApiService } from '@core/api/teams.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ButtonGroupComponent,
  EmptyStateComponent,
  IconComponent,
  MEDIA,
  mediaQuery,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  SheetBarComponent,
  SheetBarTitleDirective,
  SkeletonComponent,
  type TabItem,
  TabPageDirective,
  TabPagerComponent,
  TabsComponent,
} from '@stupa-makers/ui-kit';
import { PageFrameService } from '../../../layout/page-frame.service';
import { CalendarSubscribeComponent } from '../../meetings/calendar-subscribe/calendar-subscribe.component';
import { CreateMeetingDialogComponent } from '../../meetings/create-meeting-dialog/create-meeting-dialog.component';
import { GremienComponent } from '../gremien-page/gremien.component';
import { GremienStore } from '../gremien.store';
import { infoTabShown, localized } from '../gremien.util';
import { GremiumAttendanceComponent } from '../gremium-attendance/gremium-attendance.component';
import { FeatureService } from '@core/features/feature.service';
import { GremiumDecisionsComponent } from '../gremium-decisions/gremium-decisions.component';
import { GremiumInfoComponent } from '../gremium-info/gremium-info.component';
import { GremiumLogoComponent } from '../gremium-logo/gremium-logo.component';
import { GremiumMeetingsComponent } from '../gremium-meetings/gremium-meetings.component';
import { GremiumMembersComponent } from '../gremium-members/gremium-members.component';
import { GremiumNotifyDialogComponent } from '../gremium-notify-dialog/gremium-notify-dialog.component';
import { GremiumTodosComponent } from '../gremium-todos/gremium-todos.component';
import { TeamSubTeamsComponent } from '../team-sub-teams/team-sub-teams.component';

/** The sub-tabs of a team, as they stand in `?tab=`. */
export const GREMIUM_TABS = [
  'info',
  'meetings',
  'members',
  'attendance',
  'decisions',
  'todos',
  'subTeams',
] as const;
export type GremiumTab = (typeof GREMIUM_TABS)[number];
/** The sub-tabs of a team without a Gremium (spec 003072), in their order. */

/**
 * One team (`/teams/:id`, spec 003072): the detail sheet beside the list. The page of an
 * inherent team is the page of its Gremium with the tab Sub-Teams; the page of another team
 * has the tabs To-Dos (its board), Mitglieder and Sub-Teams, and its ⋮ menu renames or
 * deletes it for a manager.
 *
 * The header holds the kicker "Gremium · Deine Rolle: X", the calendar subscription, "In
 * der Verwaltung öffnen" (only with `admin.teams`) and the ⋮ menu; then the logo, the
 * name and the facts that are true ("N Mitglieder · Quorum X % · Protokolle öffentlich ·
 * Vertretung erlaubt"). "Sitzung planen" (only with `session.manage` in the gremium) opens
 * the create dialog of the meetings with the gremium chosen; "Nächste Sitzung öffnen"
 * opens the live or the next meeting.
 *
 * The sub-tabs follow, kept in `?tab=` so a link opens one of them: Info (first, spec
 * 001010), Sitzungen, Mitglieder, Anwesenheit, Beschlüsse, To-Dos. A tab loads its data
 * when it opens first and keeps it while the gremium stays open; only the Info loads with
 * the gremium, because an empty Info hides its tab from a reader (spec 001015).
 *
 * On a phone the header holds the title and one action; the rest moves into the ⋮ menu.
 * The ⋮ menu holds "Mitglieder benachrichtigen" for a holder of `members.notify` from the
 * own gremium role (spec 001850); the admin role does not pass, like on the server.
 */
@Component({
  selector: 'app-gremium-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.gd-host--split]': 'split()' },
  imports: [
    GremiumTodosComponent,
    NgTemplateOutlet,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    TabPageDirective,
    TabPagerComponent,
    TabsComponent,
    EmptyStateComponent,
    RowMenuComponent,
    SheetBarComponent,
    SheetBarTitleDirective,
    SkeletonComponent,
    CalendarSubscribeComponent,
    CreateMeetingDialogComponent,
    GremiumLogoComponent,
    GremiumMeetingsComponent,
    GremiumMembersComponent,
    GremiumAttendanceComponent,
    GremiumDecisionsComponent,
    GremiumInfoComponent,
    GremiumNotifyDialogComponent,
    TeamSubTeamsComponent,
  ],
  templateUrl: './gremium-detail.component.html',
  styleUrl: './gremium-detail.component.scss',
})
export class GremiumDetailComponent {
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly page = inject(GremienComponent, { optional: true });
  protected readonly store = inject(GremienStore);
  private readonly features = inject(FeatureService);
  private readonly gremienApi = inject(TeamTabsApiService);
  private readonly teamsApi = inject(TeamsApiService);

  readonly phone = mediaQuery(MEDIA.phone);
  /** The list sits beside the sheet: the sheet fills the pane and scrolls inside. */
  readonly split = computed(() => this.page?.split() ?? false);

  /** The team of the route `/teams/:id`. */
  readonly teamId = toSignal(this.route.paramMap.pipe(map((p) => p.get('id'))), {
    initialValue: this.route.snapshot.paramMap.get('id'),
  });
  readonly team = computed<Team | null>(() => this.store.team(this.teamId()));
  /** The id of the loaded team, else null while the list loads. */
  readonly id = computed<Uuid | null>(() => this.team()?.id ?? null);
  /** The name and the image of the header. */
  readonly head = computed(() => {
    const t = this.team();
    return t ? { name: t.name, logoUrl: t.logoUrl } : null;
  });
  /** The team switches the feature on. */
  private has(feature: TeamFeature): boolean {
    return this.team()?.features.includes(feature) ?? false;
  }
  private readonly tabParam = toSignal(this.route.queryParamMap.pipe(map((q) => q.get('tab'))), {
    initialValue: this.route.snapshot.queryParamMap.get('tab'),
  });

  /**
   * The board of the team when the person reads it: the field `boardId` of the list (spec
   * 000551, 003418), `undefined` while the list loads.
   */
  readonly boardId = computed<Uuid | null | undefined>(() => {
    const t = this.team();
    if (!this.features.isOn('todos')) return null;
    return t ? t.boardId : undefined;
  });
  /** The team whose Info the tab reads: a team with the feature `info` (spec 003077). */
  private readonly infoTeamId = computed<Uuid | null>(() => (this.has('info') ? this.id() : null));
  /** The meeting settings of a team with meetings: quorum, public protocols, delegation. */
  readonly settings = toSignal(
    toObservable(computed(() => (this.has('meetings') ? this.id() : null))).pipe(
      switchMap((id) =>
        id ? this.teamsApi.meetingSettings(id).pipe(catchError(() => of(null))) : of(null),
      ),
    ),
    { initialValue: null as TeamMeetingSettings | null },
  );
  /** A new read of the Info: after a load error and after a 409 of the editor. */
  private readonly infoReads = signal(0);
  /** The Info as loaded: `undefined` while it loads, `null` after a load error. */
  private readonly loadedInfo = toSignal(
    toObservable(
      computed(() => ({ team: this.infoTeamId(), read: this.infoReads() })),
    ).pipe(
      switchMap(({ team }) =>
        team
          ? this.gremienApi.info(team).pipe(catchError(() => of(null)), startWith(undefined))
          : of(null),
      ),
    ),
    { initialValue: undefined },
  );
  /** The Info of the gremium; a save sets it at once (`onInfoChanged`). */
  readonly info = linkedSignal<GremiumInfo | null | undefined>(() => this.loadedInfo());

  onInfoChanged(info: GremiumInfo): void {
    this.info.set(info);
  }

  reloadInfo(): void {
    this.infoReads.update((n) => n + 1);
  }

  /**
   * The sub-tabs that this platform and the team have (spec 000758): "Sitzungen" and
   * "Anwesenheit" need `Sitzungen` and the feature `meetings` of the team, "Beschlüsse" needs
   * `Abstimmungen` too, "To-Dos" needs `Boards` and the feature `board`, "Info" the feature `info`.
   */
  /** The widths of the tab labels in the skeleton: Info, Sitzungen, Mitglieder, Anwesenheit, Beschlüsse. */
  protected readonly skelTabs = ['2rem', '4rem', '4.5rem', '5.5rem', '4.5rem'] as const;
  readonly shownTabs = computed<readonly GremiumTab[]>(() => {
    const meetings = this.has('meetings') && this.features.isOn('meetings');
    const on: Record<GremiumTab, boolean> = {
      info: this.infoTeamId() !== null && infoTabShown(this.info()),
      meetings,
      members: true,
      attendance: meetings,
      decisions: meetings && this.features.isOn('voting'),
      todos: this.has('board') && this.features.isOn('todos'),
      subTeams: true,
    };
    return GREMIUM_TABS.filter((t) => on[t]);
  });
  /** The tab that opens without `?tab=`: the first one that shows. */
  readonly firstTab = computed<GremiumTab>(() => this.shownTabs()[0] ?? 'members');
  readonly tab = computed<GremiumTab>(() => {
    const t = this.tabParam();
    if (t === 'todos' && this.boardId() === null) return this.firstTab();
    return (this.shownTabs() as readonly string[]).includes(t ?? '')
      ? (t as GremiumTab)
      : this.firstTab();
  });
  /** The tabs that were open once for this gremium: their panels stay rendered. */
  readonly visited = signal<ReadonlySet<string>>(new Set());

  readonly createOpen = signal(false);
  /** The gremium whose tabs `visited` holds: a new one starts the set again. */
  private shownId: string | null = null;

  readonly roleLabel = computed(() => {
    const t = this.team();
    return t?.isMember ? localized(t.roleName, this.i18n.uiLocale(), t.roleKey ?? '') : '';
  });

  /** The facts that are true, in display order. */
  readonly facts = computed<string[]>(() => {
    const t = this.team();
    if (!t) return [];
    const s = this.settings();
    const role = this.roleLabel();
    const i18n = this.i18n;
    return [
      ...(role ? [`${i18n.translate('gremien.detail.yourRole')} ${role}`] : []),
      t.memberCount === 1
        ? i18n.translate('gremien.list.member1')
        : i18n.translate('gremien.list.members', { n: t.memberCount }),
      ...(t.parentName ? [i18n.translate('teams.subTeamOf', { name: t.parentName })] : []),
      ...(s && s.quorumPercent !== null
        ? [i18n.translate('gremien.detail.quorum', { n: s.quorumPercent })]
        : []),
      ...(s?.protocolsPublic ? [i18n.translate('gremien.detail.protocolsPublic')] : []),
      ...(s?.allowVoteDelegation ? [i18n.translate('gremien.detail.delegation')] : []),
    ];
  });

  /** "Sitzung planen": `session.manage` in this gremium (the admin passes). */
  readonly canPlan = computed(() => {
    const id = this.id();
    return !!id && this.has('meetings') && this.features.isOn('meetings') && this.auth.canInGremium(id, 'session.manage');
  });
  readonly canAdmin = computed(() => this.auth.can('admin.teams'));
  /** "Mitglieder benachrichtigen": `members.notify` from the own gremium role, no bypass. */
  readonly canNotify = computed(() => {
    const id = this.id();
    return !!id && (this.auth.gremiumPermissions()[id] ?? []).includes('members.notify');
  });
  readonly notifyOpen = signal(false);
  /** The phone shows one main action: "Sitzung planen", else "Nächste Sitzung öffnen". */
  readonly showNext = computed(
    () =>
      this.features.isOn('meetings') &&
      !!this.team()?.nextMeeting &&
      (!this.phone() || !this.canPlan()),
  );

  /** The tabs, by their labels alone: a tab shows no count (spec github.com/STUPA-MAKERS/ui-kit:000560). */
  readonly tabs = computed<TabItem[]>(() =>
    this.shownTabs()
      .filter((id) => id !== 'todos' || !!this.boardId())
      .map((id) => ({ id, label: this.i18n.translate(`gremien.tab.${id}`) })),
  );
  /** The calendar subscription needs `Kalender`. */
  readonly canSubscribe = computed(() => this.features.isOn('calendar'));

  /** What the actions of the team depend on (spec 003418). */
  private readonly actionFacts = computed<TeamActionFacts>(() => ({
    teamId: this.id() ?? '',
    canNotify: this.canNotify(),
    boardId: this.boardId(),
    meetingsOn: this.has('meetings') && this.features.isOn('meetings'),
    votingOn: this.has('meetings') && this.features.isOn('voting'),
  }));

  readonly menu = computed<RowMenuSection[]>(() => {
    const t = (k: TranslationKey) => this.i18n.translate(k);
    const phoneItems = this.phone() ? this.phoneMenu(this.team(), t) : [];
    return [{ items: [...phoneItems, ...teamActions(this.actionFacts(), t)] }];
  });

  /** The menu items only the phone shows: calendar, the next meeting and the admin page. */
  private phoneMenu(
    g: Team | null,
    t: (k: TranslationKey) => string,
  ): readonly RowMenuItem[] {
    const next: readonly RowMenuItem[] =
      g?.nextMeeting && !this.showNext() && this.features.isOn('meetings')
        ? [
            {
              id: 'next',
              label: t(g.live ? 'gremien.detail.live' : 'gremien.detail.next'),
              icon: 'arrow',
            },
          ]
        : [];
    const admin: readonly RowMenuItem[] = this.canAdmin()
      ? [{ id: 'admin', label: t('gremien.detail.admin'), icon: 'shield' }]
      : [];
    const calendar: readonly RowMenuItem[] = this.canSubscribe()
      ? [{ id: 'calendar', label: t('gremien.detail.subscribe'), icon: 'cal' }]
      : [];
    return [...calendar, ...next, ...admin];
  }

  /**
   * On a phone the tabs beside the active one render too, because a swipe shows them before they
   * are active.
   */
  constructor() {
    effect(() => {
      const id = this.teamId();
      const tab = this.tab();
      const shown = this.shownTabs();
      const i = shown.indexOf(tab);
      const open = this.phone() ? shown.filter((_, j) => Math.abs(j - i) <= 1) : [tab];
      if (id !== this.shownId) {
        this.shownId = id;
        this.visited.set(new Set(open));
        return;
      }
      const seen = untracked(this.visited);
      if (open.some((t) => !seen.has(t))) this.visited.set(new Set([...seen, ...open]));
    });

    const frame = inject(PageFrameService);
    effect(() => {
      const t = this.team();
      frame.crumbLabel.set(t ? { url: `/teams/${t.id}`, label: t.name } : null);
    });
    inject(DestroyRef).onDestroy(() => frame.crumbLabel.set(null));
  }

  selectTab(id: string | null): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab: id === this.firstTab() ? null : id },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  /** "Nächste Sitzung öffnen": the live meeting, else the next planned one. */
  openNext(): void {
    const next = this.team()?.nextMeeting;
    if (next) void this.router.navigate(['/meetings', next.id]);
  }

  /** "Team verwalten": the page of the team in the Verwaltung (spec 002600). */
  openAdmin(): void {
    const id = this.id();
    if (id) void this.router.navigate(['/admin/teams', id]);
  }

  onMenu(item: RowMenuItem, abo: CalendarSubscribeComponent): void {
    switch (item.id) {
      case 'calendar':
        abo.open();
        break;
      case 'next':
        this.openNext();
        break;
      case 'admin':
        this.openAdmin();
        break;
      case 'notify':
        this.notifyOpen.set(true);
        break;
      default: {
        const route = teamActionRoute(item.id, this.actionFacts());
        if (route) void this.router.navigate([...route.commands], { queryParams: route.query });
      }
    }
  }
}
