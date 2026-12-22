import { FeatureService } from '@core/features/feature.service';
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
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { forkJoin } from 'rxjs';
import { map } from 'rxjs/operators';
import { ApiClient } from '@core/api/api-client.service';
import {
  type Appointment,
  CalendarApiService,
  type CalendarEntry as AppCalendarEntry,
  type CalendarTeam,
  type ExternalEntry,
  PublicCalendarApiService,
} from '@core/api/calendar.service';
import { I18nService } from '@core/i18n/i18n.service';
import { isoDay } from '@shared/date-format';
import { REFRESH_MENU_ID, refreshMenuSection, reloadLikePull } from '@shared/ui/pull-refresh/refresh-menu';
import { type Action, type FilterDef, type ListQuery, liveSearch, type LoadState, MEDIA, mediaQuery, type ScreenHead, ToastService } from '@stupa-makers/ui-kit';
import { useNoindex } from '../public-protocols/public-protocols.util';
import { CalendarSubscribeComponent } from '../meetings/calendar-subscribe/calendar-subscribe.component';
import { AppointmentDetailComponent } from './appointment-detail/appointment-detail.component';
import { AppointmentDialogComponent } from './appointment-dialog/appointment-dialog.component';
import { CALENDAR_NOW } from './calendar-grid.util';
import {
  CalendarScreenComponent,
  ExternalEntryViewComponent,
  PublicEntryViewComponent,
  storedCalendarLevel,
  type CalendarEntry,
  type CalendarLevel,
  type CalendarScreenAction,
  type PublicEntry,
} from '@stupa-makers/ui-kit/views/calendar';
import { kitPublicMeeting, toKit } from '@core/kit/kit-names';
import {
  type DayRange,
  FILTER_KINDS,
  entryLink,
  entryOf,
  mergeEntries,
  rangeChunks,
  readStoredView,
  visibleEntries,
} from './calendar.util';

/**
 * The Kalender (`/calendar`, (spec 000710, 000711, 000712, 000713, 000714, 000727) and of the ui-kit (spec github.com/STUPA-MAKERS/ui-kit:000726, github.com/STUPA-MAKERS/ui-kit:000728)): the meetings, the
 * due cards, the Events and the Termine that the person reads, in one page.
 *
 * The page is the calendar screen of the kit (`app-calendar-screen`, ui-kit 002248): the
 * head, the grids, the panel and the list of days are there, and this page gives the data
 * and opens the entries.
 *
 * A desktop shows the month grid or the week view (`Woche | Monat`, kept per browser)
 * and beside it the entries of the picked day as pressable cards. A phone shows the days
 * with entries as a list from today on and loads earlier and later days on demand. A
 * meeting and a card open their own page, a Termin opens in a dialog.
 *
 * The filters by kind and by Team work in the browser on the loaded entries; "Nur
 * meine" asks the server, because the rule of "mine" is a rule of each module. The
 * search asks the server and finds entries of every month: a hit shows its month and
 * picks its day (on a phone it opens the entry). `?appointment=<id>` opens a Termin,
 * so the link of a mail lands on it.
 *
 * The route `/public-calendar` (route data `public`, (spec 000731, 000732, 000733)) shows the same
 * views without a sign-in. It reads the public API, which gives only the public Termine
 * and the meetings of the Teams with public protocols. It has the filter by Team
 * and no other filter, no button that creates a Termin, and an entry opens its public
 * fields in a dialog. "Kalender abonnieren" shows the address of the feed without a token.
 */
@Component({
  selector: 'app-calendar',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    AppointmentDetailComponent,
    AppointmentDialogComponent,
    CalendarScreenComponent,
    CalendarSubscribeComponent,
    ExternalEntryViewComponent,
    PublicEntryViewComponent,
  ],
  templateUrl: './calendar.component.html',
})
export class CalendarComponent {
  private readonly api = inject(CalendarApiService);
  private readonly features = inject(FeatureService);
  private readonly publicApi = inject(PublicCalendarApiService);
  private readonly client = inject(ApiClient);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly toast = inject(ToastService);
  private readonly now = inject(CALENDAR_NOW);
  private readonly abo = viewChild.required(CalendarSubscribeComponent);

  /** The public calendar: the page without a sign-in. */
  readonly isPublic = this.route.snapshot.data['public'] === true;
  /** The address of the public feed, which needs no token. */
  readonly publicFeed = this.isPublic ? this.publicApi.feedUrl() : null;

  private readonly phone = mediaQuery(MEDIA.phone);

  readonly head = computed<ScreenHead>(() => ({
    title: this.i18n.translate(this.isPublic ? 'calendar.public.title' : 'nav.calendar'),
  }));
  /** `Woche | Monat` (spec github.com/STUPA-MAKERS/ui-kit:000728). */
  readonly levels = computed<readonly CalendarLevel[]>(() => [
    { key: 'week', label: this.i18n.translate('calendar.view.week'), grid: 'week', step: 'week' },
    { key: 'month', label: this.i18n.translate('calendar.view.month'), grid: 'month', step: 'month' },
  ]);
  /** The level that this browser picked last; the screen stores each pick. */
  readonly view = signal(storedCalendarLevel(this.router.url, ['week', 'month'], readStoredView()));
  readonly selectedDay = signal<string>(isoDay(this.now()));

  /** The days to read: those that the screen shows. */
  private readonly range = signal<DayRange | null>(null);

  readonly kinds = signal<readonly string[]>([]);
  readonly team = signal('');
  readonly mine = signal('');
  private readonly teams = signal<readonly CalendarTeam[]>([]);
  /** The filter chips: the kind, the Team (with more than one) and "Nur meine". */
  readonly filters = computed<readonly FilterDef[]>(() => {
    const t = (key: Parameters<I18nService['translate']>[0]) => this.i18n.translate(key);
    const kind: FilterDef = {
      key: 'kind',
      label: t('calendar.filter.kind'),
      icon: 'funnel',
      kind: 'multi',
      options: FILTER_KINDS.filter(
        (k) => (k !== 'meeting' || this.features.isOn('meetings')) && (k !== 'card' || this.features.isOn('todos')),
      ).map((k) => ({ value: k, label: t(`calendar.kind.${k}`) })),
      value: this.kinds(),
    };
    const team: FilterDef = {
      key: 'team',
      label: t('calendar.filter.team'),
      icon: 'building',
      kind: 'single',
      options: [
        { value: '', label: t('calendar.filter.allTeams') },
        ...this.teams().map((g) => ({ value: g.id, label: g.name })),
      ],
      value: this.team(),
    };
    const mine: FilterDef = {
      key: 'mine',
      label: t('calendar.filter.assigned'),
      icon: 'user',
      kind: 'single',
      options: [
        { value: '', label: t('calendar.filter.all') },
        { value: 'mine', label: t('calendar.filter.mine') },
      ],
      value: this.mine(),
    };
    const teamChip = this.teams().length ? [team] : [];
    return this.isPublic ? teamChip : [kind, ...teamChip, mine];
  });

  /**
   * "Kalender-Abo" and "Termin anlegen"; the public calendar has only "Kalender abonnieren".
   * A phone has "Aktualisieren" in its menu (spec github.com/STUPA-MAKERS/ui-kit:000514).
   */
  readonly actions = computed<readonly Action[]>(() => {
    const refresh = refreshMenuSection((key) => this.i18n.translate(key)).items[0];
    const subscribe: Action = {
      key: 'subscribe',
      label: this.i18n.translate(this.isPublic ? 'calendar.public.subscribe' : 'meetings.overview.subscribe'),
      icon: 'cal',
    };
    const create: Action = { key: 'create', label: this.i18n.translate('fab.appointment'), icon: 'plus', priority: 'fab' };
    const reload: Action = { key: refresh.id, label: refresh.label, icon: refresh.icon, priority: 'menu', group: 'refresh' };
    return [subscribe, ...(this.isPublic ? [] : [create]), ...(this.phone() ? [reload] : [])];
  });
  /** The button of the Abo shows pressed while its popover is open. */
  readonly pressed = computed(() => (this.abo().isOpen() ? ['subscribe'] : []));

  readonly items = signal<readonly CalendarEntry[]>([]);
  readonly loading = signal(true);
  readonly error = signal(false);
  private seq = 0;

  readonly visible = computed(() => visibleEntries(this.items(), this.kinds(), this.team()));
  /** The entries as the screen reads them. A failed read shows the toast of the screen with "Erneut". */
  readonly entries = computed<LoadState<readonly CalendarEntry[]>>(() => {
    if (this.loading()) return { state: 'loading', previous: this.visible() };
    return this.error()
      ? { state: 'error', message: this.i18n.translate('calendar.error'), retry: () => this.reload() }
      : { state: 'ready', data: this.visible() };
  });

  readonly query = signal('');
  readonly hits = signal<readonly CalendarEntry[]>([]);
  /** The search answered for the text in the field, so "Keine Treffer" is true. */
  readonly searched = signal(false);
  /** The hits as the screen reads them: none below two characters. */
  readonly hitState = computed<LoadState<readonly CalendarEntry[]> | null>(() => {
    if (this.query().trim().length < 2) return null;
    return this.searched() ? { state: 'ready', data: this.hits() } : { state: 'loading', previous: this.hits() };
  });
  private readonly search = liveSearch<readonly CalendarEntry[]>({
    run: (q) =>
      (this.isPublic ? this.publicApi.search(q) : this.api.search(q)).pipe(
        map((rows) => toKit<readonly CalendarEntry[]>(rows)),
      ),
    result: (hits) => {
      this.hits.set(hits);
      this.searched.set(true);
    },
    reset: () => this.clearHits(),
    error: () => this.clearHits(),
  });

  /** The Termin of the detail dialog. */
  readonly detail = signal<Appointment | null>(null);
  readonly detailOpen = signal(false);
  /** The external entry of the read-only dialog. */
  readonly external = signal<ExternalEntry | null>(null);
  readonly externalOpen = signal(false);
  /** The entry of the dialog of the public calendar. */
  readonly publicEntry = signal<PublicEntry | null>(null);
  readonly publicOpen = signal(false);
  /** The Termin of the form dialog, or null for a new one. */
  readonly editing = signal<Appointment | null>(null);
  readonly formOpen = signal(false);

  private readonly linked = toSignal(this.route.queryParamMap.pipe(map((q) => q.get('appointment'))), {
    initialValue: null,
  });

  constructor() {
    if (this.isPublic) useNoindex();
    (this.isPublic ? this.publicApi.teams() : this.client.listMeetingFilterTeams()).subscribe({
      next: (list) => this.teams.set(list),
      error: () => this.teams.set([]),
    });

    effect(() => {
      const range = this.range();
      const mine = this.mine() === 'mine';
      if (range) untracked(() => this.load(range, mine));
    });
    effect(() => {
      const id = this.linked();
      if (id && !this.isPublic) untracked(() => this.openAppointment(id));
    });
  }

  /** The search or a filter chip changed. */
  onQuery(q: ListQuery): void {
    const filter = q.filters;
    this.kinds.set(Array.isArray(filter['kind']) ? (filter['kind'] as readonly string[]) : []);
    this.team.set(typeof filter['team'] === 'string' ? filter['team'] : '');
    this.mine.set(typeof filter['mine'] === 'string' ? filter['mine'] : '');
    if (q.search === this.query()) return;
    this.query.set(q.search);
    this.searched.set(false);
    this.search.set(q.search);
  }

  /** An action of the head, of the menu of the phone or the floating button. */
  onAction(action: CalendarScreenAction): void {
    switch (action.key) {
      case 'subscribe':
        return action.anchor ? this.abo().toggle(action.anchor) : this.abo().open();
      case 'create':
        return this.createAppointment();
      case REFRESH_MENU_ID:
        return reloadLikePull(() => this.reload());
      default:
        return;
    }
  }

  /** Open the public protocol of a meeting of the public calendar. */
  openProtocol(id: string): void {
    void this.router.navigate(['/protocols', id]);
  }

  /** The entry with this id of the shown days or of the hits of the search. */
  onEntryOpen(id: string): void {
    const entry = [...this.items(), ...this.hits()].find((e) => e.id === id);
    if (entry) this.openEntry(entry);
  }

  /** A meeting and a card open their own page, a Termin and an external entry a dialog. */
  openEntry(e: CalendarEntry): void {
    if (this.isPublic) return this.openPublic(e);
    const link = entryLink(e);
    if (link) void this.router.navigate([...link.commands], { queryParams: link.queryParams });
    else if (e.kind === 'external') this.openExternal(e.id);
    else this.openAppointment(e.id);
  }

  createAppointment(): void {
    this.editing.set(null);
    this.formOpen.set(true);
  }

  editAppointment(a: Appointment): void {
    this.detailOpen.set(false);
    this.editing.set(a);
    this.formOpen.set(true);
  }

  closeDetail(): void {
    this.detailOpen.set(false);
    if (this.linked()) {
      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: { appointment: null },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });
    }
  }

  /** A saved Termin shows at once on its day, then the page reads the entries again. */
  onSaved(a: Appointment): void {
    this.formOpen.set(false);
    this.items.update((list) => mergeEntries(list, [toKit<CalendarEntry>(entryOf(a, a.teams, a.myAnswer))]));
    if (!this.phone()) this.selectedDay.set(a.startsOn);
    this.reload();
  }

  onAnswered(a: Appointment): void {
    this.detail.set(a);
    this.items.update((list) =>
      list.map((e) => (e.kind === 'appointment' && e.id === a.id ? { ...e, myAnswer: a.myAnswer } : e)),
    );
  }

  onRemoved(a: Appointment): void {
    this.closeDetail();
    this.items.update((list) => list.filter((e) => !(e.kind === 'appointment' && e.id === a.id)));
  }

  /** Read the entries again, after a failed read or a change. */
  reload(): void {
    const range = this.range();
    if (range) this.load(range, this.mine() === 'mine');
  }

  private clearHits(): void {
    this.hits.set([]);
    this.searched.set(false);
  }

  private openExternal(id: string): void {
    this.api.externalEntry(id).subscribe({
      next: (entry) => {
        this.external.set(entry);
        this.externalOpen.set(true);
      },
      error: () => this.toast.show(this.i18n.translate('calendar.external.loadFailed'), 'error'),
    });
  }

  /** Read the public fields of a meeting or a Termin and show them. */
  private openPublic(e: CalendarEntry): void {
    const read =
      e.kind === 'meeting'
        ? this.publicApi.meeting(e.id).pipe(map((data): PublicEntry => ({ kind: 'meeting', data: kitPublicMeeting(data) })))
        : this.publicApi.appointment(e.id).pipe(map((data): PublicEntry => ({ kind: 'appointment', data })));
    read.subscribe({
      next: (entry) => {
        this.publicEntry.set(entry);
        this.publicOpen.set(true);
      },
      error: () => this.toast.show(this.i18n.translate('calendar.external.loadFailed'), 'error'),
    });
  }

  private openAppointment(id: string): void {
    this.api.appointment(id).subscribe({
      next: (a) => {
        this.detail.set(a);
        this.detailOpen.set(true);
      },
      error: () => this.toast.show(this.i18n.translate('calendar.toast.loadFailed'), 'error'),
    });
  }

  /** Read the days in parts of at most `LIST_CHUNK` days, as the list of days of a phone grows. */
  private load(range: DayRange, mine: boolean): void {
    this.seq += 1;
    const seq = this.seq;
    this.loading.set(true);
    const read = (r: DayRange) =>
      (this.isPublic ? this.publicApi.entries(r.from, r.to) : this.api.entries(r.from, r.to, mine)).pipe(
        map((rows: readonly AppCalendarEntry[]) => toKit<readonly CalendarEntry[]>(rows)),
      );
    forkJoin(rangeChunks(range).map(read)).subscribe({
      next: (parts) => {
        if (seq !== this.seq) return;
        this.items.set(parts.reduce<readonly CalendarEntry[]>(mergeEntries, []));
        this.error.set(false);
        this.loading.set(false);
      },
      error: () => {
        if (seq !== this.seq) return;
        this.items.set([]);
        this.error.set(true);
        this.loading.set(false);
      },
    });
  }
}
