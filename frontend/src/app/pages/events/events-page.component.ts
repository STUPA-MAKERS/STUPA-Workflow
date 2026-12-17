import { ChangeDetectionStrategy, Component, computed, effect, inject, signal, untracked, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import {
  EVENT_PERIODS,
  type EventItem,
  type EventOption,
  type EventQuery,
  EventsApiService,
} from '@core/api/events.service';
import { StatusCatalog } from '@core/api/statuses.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  type Action,
  type FilterDef,
  type ListQuery,
  type ListRow,
  type LoadState,
  ConfirmDialogComponent,
  ToastService,
  downloadBlob,
} from '@stupa-makers/ui-kit';
import { ListDetailScreenComponent, type ScreenAction, type ScreenSelection } from '@stupa-makers/ui-kit/screens';
import { type BulkCalls, BulkActionsComponent, bulkActions } from '@shared/ui/bulk-actions/bulk-actions.component';
import { SalesSyncAction } from '@shared/sales-sync';
import { STATUS_CHIP, openKeys, pickedKeys, statusChip, wantedKeys } from '@shared/status-chip';
import { PERIOD_LABEL, eventQuery, eventRowActions, eventWhen } from './events.util';
import { EventsRefresh } from './events-refresh';

/** How many rows one read of the list brings. */
export const EVENTS_PAGE_SIZE = 50;

/**
 * The page "Veranstaltungen" (spec 003027): the Events of the teams of the person, as a
 * list with the detail beside it.
 *
 * The chip `Status` offers the statuses of the list "Veranstaltungszustände" and starts
 * with those of the kind `open` (spec 003440). The chip `Zeitraum` splits by the day
 * (spec 003442); the coming Events stand first. No chip shows a count. The chips `Team`
 * and `Reihe` and the search filter the list, and all of them live in the URL. A row shows the name, the
 * status, the dates and the place, and opens the Event in the pane. The action
 * "Veranstaltung anlegen" shows for a member of a team, the export (spec 003034) for a person
 * with `org.finance.export`. A member of a team selects several Events to set one status or to
 * delete them (spec 003284).
 */
@Component({
  selector: 'app-events-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, ListDetailScreenComponent, BulkActionsComponent, ConfirmDialogComponent],
  templateUrl: './events-page.component.html',
})
export class EventsPageComponent {
  private readonly api = inject(EventsApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly statuses = inject(StatusCatalog);
  private readonly sync = inject(SalesSyncAction);
  private readonly router = inject(Router);
  private readonly refresh = inject(EventsRefresh);

  private readonly teams = signal<readonly EventOption[]>([]);
  private readonly series = signal<readonly EventOption[]>([]);
  private readonly events = signal<readonly EventItem[]>([]);
  private readonly total = signal(0);
  private readonly phase = signal<'loading' | 'ready' | 'error'>('loading');
  private readonly statusList = this.statuses.list('event');
  /** The statuses picked in the chip; none means those of the kind `open`. */
  private readonly picked = signal<readonly string[]>([]);
  private readonly openStatuses = computed(() => openKeys(this.statusList()));
  /** The first query arrived; before it, a loaded status list starts no read. */
  private queried = false;
  private readonly filter = signal<EventQuery>({});
  /** Counts the reads, so an answer of an older filter is dropped. */
  private seq = 0;

  /** A member of a team creates an Event (spec 003026). */
  protected readonly canCreate = computed(() => this.teams().length > 0);
  protected readonly canExport = computed(() => this.auth.can('org.finance.export'));

  protected readonly filters = computed<readonly FilterDef[]>(() => {
    const t = this.i18n.translate.bind(this.i18n);
    const option = (o: EventOption): { value: string; label: string } => ({ value: o.id, label: o.name });
    return [
      statusChip(t('events.filter.status'), this.statusList(), (s) => this.statuses.name(s)),
      {
        key: 'period',
        label: t('events.filter.period'),
        kind: 'single',
        options: EVENT_PERIODS.map((value) => ({ value, label: t(PERIOD_LABEL[value]) })),
        value: null,
      },
      ...(this.teams().length > 1
        ? [{ key: 'team', label: t('events.filter.team'), kind: 'single', options: this.teams().map(option), value: null } as const]
        : []),
      ...(this.series().length
        ? [{ key: 'series', label: t('events.filter.series'), kind: 'single', options: this.series().map(option), value: null } as const]
        : []),
    ];
  });

  protected readonly actions = computed<readonly Action[]>(() => [
    ...(this.canCreate()
      ? [
          {
            key: 'new',
            label: this.i18n.translate('events.dialog.create'),
            icon: 'plus',
            priority: 'fab',
            route: { commands: ['/events', 'new'] },
          } as const,
        ]
      : []),
    ...(this.canExport()
      ? [
          {
            key: 'export',
            label: this.i18n.translate('events.page.export'),
            icon: 'download',
            priority: 'menu',
          } as const,
        ]
      : []),
    ...(this.canCreate() && this.sync.available()
      ? [
          {
            key: 'fetch',
            label: this.i18n.translate('sales.sync.action'),
            icon: 'reload',
            priority: 'menu',
            disabled: this.sync.running(),
          } as const,
        ]
      : []),
  ]);

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    const rows = this.events().map((e) => this.row(e));
    switch (this.phase()) {
      case 'loading':
        return rows.length ? { state: 'loading', previous: rows } : { state: 'loading' };
      case 'error':
        return {
          state: 'error',
          message: this.i18n.translate('events.page.error'),
          retry: () => this.load(),
        };
      case 'ready':
        return rows.length
          ? { state: 'ready', data: rows, more: rows.length < this.total() }
          : { state: 'empty', heading: this.i18n.translate('events.page.empty'), icon: 'mappin' };
    }
  });

  constructor() {
    this.refresh.changed
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.load());
    this.api.teams().subscribe({ next: (list) => this.teams.set(list), error: () => undefined });
    this.api.series().subscribe({ next: (list) => this.series.set(list), error: () => undefined });
    this.sync.load();
    effect(() => {
      const open = this.openStatuses();
      untracked(() => {
        if (this.queried && open.length && !this.picked().length) this.load();
      });
    });
  }

  protected onQuery(query: ListQuery): void {
    this.queried = true;
    this.picked.set(pickedKeys(query.filters[STATUS_CHIP]));
    this.filter.set(eventQuery(query));
    this.load();
  }

  /** The filter of the API with the statuses that the list reads (spec 003440). */
  private wanted(): EventQuery {
    return { ...this.filter(), status: wantedKeys(this.picked(), this.statusList()) };
  }

  /** The multiple selection for a member of a team (spec 003284). */
  protected readonly selection = computed<ScreenSelection | null>(() =>
    this.canCreate() ? { actions: bulkActions((key) => this.i18n.translate(key)) } : null,
  );
  private readonly bulk = viewChild.required(BulkActionsComponent);
  protected readonly bulkCalls: BulkCalls = {
    setStatus: (id, status) =>
      this.api.setStatus(id, status, this.events().find((e) => e.id === id)?.version ?? 1),
    remove: (id) => this.api.remove(id),
  };

  /** The Event whose row asks for its delete (spec 003407). */
  protected readonly removing = signal<EventItem | null>(null);
  protected readonly removeBusy = signal(false);

  protected onAction({ key, ids }: ScreenAction): void {
    if (key === 'delete') {
      this.removing.set(this.events().find((e) => e.id === ids?.[0]) ?? null);
      return;
    }
    if (this.bulk().open(key, ids, this.events().length)) return;
    switch (key) {
      case 'export':
        this.api.exportXlsx(this.wanted()).subscribe({
          next: (blob) => downloadBlob(blob, 'veranstaltungen.xlsx'),
          error: () => this.toast.show(this.i18n.translate('events.page.exportError'), 'error'),
        });
        return;
      case 'fetch':
        this.sync.run('events', () => this.load());
        return;
    }
  }

  /** Delete the Event of a row; an open detail of it closes (spec 003407). */
  protected remove(): void {
    const event = this.removing();
    if (!event || this.removeBusy()) return;
    this.removeBusy.set(true);
    this.api.remove(event.id).subscribe({
      next: () => {
        this.removeBusy.set(false);
        this.removing.set(null);
        if (this.router.url.split('?')[0].startsWith(`/events/${event.id}`)) {
          void this.router.navigate(['/events'], { queryParamsHandling: 'preserve' });
        }
        this.refresh.touch();
      },
      error: () => {
        this.removeBusy.set(false);
        this.removing.set(null);
        this.toast.show(this.i18n.translate('events.error.delete'), 'error');
      },
    });
  }

  /** Read the next rows of the list. */
  protected more(): void {
    this.load(this.events().length);
  }

  /** Read the list with the filter; `offset` above 0 adds the next rows. */
  protected load(offset = 0): void {
    this.seq += 1;
    const seq = this.seq;
    this.phase.set('loading');
    this.api
      .page({ ...this.wanted(), limit: EVENTS_PAGE_SIZE, offset })
      .subscribe({
        next: (page) => {
          if (seq !== this.seq) return;
          this.events.update((old) => (offset ? [...old, ...page.items] : page.items));
          this.total.set(page.total);
          this.phase.set('ready');
        },
        error: () => {
          if (seq === this.seq) this.phase.set('error');
        },
      });
  }

  private row(e: EventItem): ListRow {
    const when = eventWhen(e, this.i18n.formatLocale());
    return {
      id: e.id,
      title: e.title,
      meta: [when, e.place, e.teamName].filter((part): part is string => !!part),
      status: { label: this.statuses.label('event', e.status), kind: this.statuses.tone('event', e.status) },
      link: { commands: ['/events', e.id] },
      actions: eventRowActions(e.id, (key) => this.i18n.translate(key)),
    };
  }
}
