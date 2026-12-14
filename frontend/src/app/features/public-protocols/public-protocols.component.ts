import { ChangeDetectionStrategy, Component, computed, inject, viewChild } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { PublicScreenComponent, ScreenBodyDirective, type PublicCrumb } from '@stupa-makers/ui-kit/screens';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  DateBlockComponent,
  EmptyStateComponent,
  IconComponent,
  ListDetailLayoutComponent,
  ListGroupComponent,
  ListItemComponent,
  NoteComponent,
  SkeletonComponent,
  type Action,
  type LoadState,
  type ScreenHead,
} from '@stupa-makers/ui-kit';
import type { PublicProtocolSummary } from './public-protocols.models';
import { publicList, publicListDetail } from './public-list';
import { PublicListToolbarComponent } from './public-list-toolbar.component';
import { PublicProtocolsService } from './public-protocols.service';
import { useNoindex } from './public-protocols.util';
import { parseDay, weekdayDate } from '@shared/date-format';

/**
 * The public protocols of one Gremium (`/protocols/<slug>`, no login, spec 002400): its final
 * protocols in their public version, newest first and grouped by semester. The list stands
 * beside the open protocol, the child route `/protocols/<slug>/<id>` (spec 003502); side by
 * side the newest protocol opens at first.
 *
 * The search (meeting title and the text of the public agenda items) and the Semester chip
 * filter on the server. "Weitere Protokolle laden" appends the next page. The head links the
 * decisions of the same Gremium (spec 002402). A slug of no public Gremium shows the empty
 * state (spec 002403). The kit public screen (ui-kit 002245) draws the crumbs, the head and the
 * first load; the body keeps the list on the page while a search reads again, so the search
 * field keeps its focus. The page is `noindex`.
 */
@Component({
  selector: 'app-public-protocols',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    PublicListToolbarComponent,
    RouterOutlet,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    DateBlockComponent,
    EmptyStateComponent,
    ListDetailLayoutComponent,
    ListGroupComponent,
    ListItemComponent,
    NoteComponent,
    SkeletonComponent,
    PublicScreenComponent,
    ScreenBodyDirective,
  ],
  templateUrl: './public-protocols.component.html',
  styleUrl: './public-protocols.component.scss',
})
export class PublicProtocolsComponent {
  private readonly api = inject(PublicProtocolsService);
  private readonly i18n = inject(I18nService);

  /** The list logic that this page shares with "Beschlüsse". */
  protected readonly list = publicList<PublicProtocolSummary>({
    load: (query) => this.api.list(query),
    semesterQuery: (filters) => filters,
  });
  protected readonly appliedQuery = this.list.appliedQuery;
  protected readonly gremium = this.list.gremium;
  protected readonly unknown = this.list.unknown;
  protected readonly items = this.list.items;
  protected readonly total = this.list.total;
  protected readonly loading = this.list.loading;
  protected readonly loadingMore = this.list.loadingMore;
  protected readonly error = this.list.error;
  protected readonly hasFilters = this.list.hasFilters;
  protected readonly hasMore = this.list.hasMore;
  protected readonly groups = this.list.groups;

  private readonly loaded = this.list.loaded;

  private readonly layout = viewChild(ListDetailLayoutComponent);
  private readonly detail = publicListDetail({
    layout: this.layout,
    first: computed(() => this.items()[0]?.id ?? null),
  });
  protected readonly selectedId = this.detail.selectedId;
  protected readonly split = this.detail.split;
  /** One view at a time with a row open: the detail is a page of its own, without the lede. */
  protected readonly detailPage = computed(() => !this.split() && this.selectedId() !== null);

  protected readonly listState = computed<'loading' | 'error' | 'empty' | 'list'>(() =>
    this.loading()
      ? 'loading'
      : this.error() && this.items().length === 0
      ? 'error'
      : this.items().length === 0
      ? 'empty'
      : 'list',
  );

  constructor() {
    useNoindex();
  }

  protected readonly head = computed<ScreenHead>(() => ({
    title: this.gremium()?.name ?? this.i18n.translate('publicProtocols.title'),
    back: null,
  }));

  /** "Start › Öffentliche Protokolle › Studierendenparlament" (spec 002402). */
  protected readonly crumbs = computed<readonly PublicCrumb[]>(() => {
    const g = this.gremium();
    return [
      { label: this.i18n.translate('publicProtocols.crumbHome'), link: { commands: ['/'] } },
      { label: this.i18n.translate('publicProtocols.title'), link: { commands: ['/protocols'] } },
      ...(g ? [{ label: g.name }] : []),
    ];
  });

  /** The decisions of the same Gremium (spec 002402). */
  protected readonly actions = computed<readonly Action[]>(() => {
    const g = this.gremium();
    return g
      ? [
          {
            key: 'decisions',
            label: this.i18n.translate('publicDecisions.link'),
            icon: 'vote',
            route: { commands: ['/decisions', g.slug] },
          },
        ]
      : [];
  });

  /**
   * The state of the screen: the first load, an unknown slug (spec 002403), a Gremium without
   * protocols, a failed first read. After the first page the screen stays `ready`.
   */
  protected readonly state = computed<LoadState<unknown>>(() => {
    if (this.unknown()) {
      return { state: 'empty', heading: this.i18n.translate('publicProtocols.gremium.unknown'), icon: 'file' };
    }
    if (!this.loaded()) {
      return this.error()
        ? { state: 'error', message: this.i18n.translate('publicProtocols.error'), retry: () => this.list.retry() }
        : { state: 'loading' };
    }
    if (this.total() === 0 && !this.hasFilters() && !this.loading()) {
      return { state: 'empty', heading: this.i18n.translate('publicProtocols.empty.none'), icon: 'file' };
    }
    return { state: 'ready', data: null };
  });

  /** The button of the empty state: the list of Gremien, or the start page. */
  protected readonly emptyAction = computed<Action>(() =>
    this.unknown()
      ? {
          key: 'all',
          label: this.i18n.translate('publicProtocols.gremium.all'),
          icon: 'back',
          route: { commands: ['/protocols'] },
        }
      : {
          key: 'home',
          label: this.i18n.translate('publicProtocols.empty.home'),
          icon: 'back',
          route: { commands: ['/'] },
        },
  );

  protected readonly countText = computed(() =>
    this.i18n.translate(
      this.total() === 1
        ? this.appliedQuery()
          ? 'publicProtocols.list.hitsOne'
          : 'publicProtocols.list.countOne'
        : this.appliedQuery()
          ? 'publicProtocols.list.hits'
          : 'publicProtocols.list.count',
      { n: this.total() },
    ),
  );

  protected loadMore(): void {
    this.list.loadMore();
  }

  protected toList(): void {
    this.detail.toList();
  }

  protected dateOf(p: PublicProtocolSummary): Date | null {
    return parseDay(p.date);
  }

  /** "Di, 29.09.2026". */
  protected when(p: PublicProtocolSummary): string {
    return weekdayDate(p.date, this.i18n.formatLocale());
  }
}
