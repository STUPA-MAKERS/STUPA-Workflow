import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { type Observable, catchError, distinctUntilChanged, map, of, switchMap } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import {
  type EventDetail,
  type EventOption,
  EventsApiService,
} from '@core/api/events.service';
import { type PretixDateOption, type PretixEventOption, SalesApiService } from '@core/api/sales.service';
import { StatusCatalog } from '@core/api/statuses.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { dayMonthYear } from '@shared/date-format';
import { type FormDef, ToastService } from '@stupa-makers/ui-kit';
import { FormScreenComponent, FormSlotDirective, type FormValue } from '@stupa-makers/ui-kit/screens';
import { BudgetTreeApi, type BudgetTreeNode } from '../budget/budget-tree.api';
import { CostCentreSelectComponent } from '../budget/cost-centre-select/cost-centre-select.component';
import { storedCostCentres } from '../budget/stored-cost-centre/stored-cost-centres';
import {
  NO_PRETIX,
  type PretixChoice,
  pretixChoice,
  pretixDateOptions,
  pretixOptions,
  pretixSteps,
  pretixValue,
} from './event-pretix-link';
import { NEW_SERIES, eventBody, eventFormValue, followUpValue } from './events.util';
import { EventsRefresh } from './events-refresh';

/** The refusals of the server that belong to one field of the form. */
const FIELD_ERROR: Readonly<Record<string, readonly [string, TranslationKey]>> = {
  event_url_invalid: ['shopUrl', 'events.error.url'],
  event_dates_invalid: ['endsOn', 'events.error.dates'],
  event_time_without_date: ['startTime', 'events.error.timeWithoutDate'],
  event_team_forbidden: ['teamId', 'events.error.team'],
  series_exists: ['seriesName', 'events.error.seriesExists'],
};

/**
 * "Veranstaltung anlegen" and "Veranstaltung bearbeiten" in the pane of the page
 * "Veranstaltungen" (spec 003023, 003027).
 *
 * The fields are the team of the person, the name, the status of the list `event`, the
 * description, the start and the end with their times, the place, the participants, the
 * series and the shop. The choice "Neue Reihe …" shows the field of its name, and the
 * save creates the series first. `?from=<id>` fills a new Event from another one
 * (`Folgeveranstaltung anlegen`, 003030): the name, the description, the place, the shop,
 * the team and the series, and no dates and no status.
 *
 * While the pretix events can be read, which needs `org.integration.pretix.use` and a connection (spec 003083), the
 * form has the picker "Pretix-Veranstaltung"; a picked series adds the picker "Pretix-Termin" with
 * "Ganze Reihe" and each of its dates. With a picked event and `org.finance.booking.manage` it has the
 * field "Einnahmen-Kostenstelle" (spec 003086), the shared cost centre picker (spec 000138) in
 * a slot field of the form (spec github.com/STUPA-MAKERS/ui-kit:002255). The save of the Event sets them after it.
 */
@Component({
  selector: 'app-event-form',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, FormScreenComponent, FormSlotDirective, CostCentreSelectComponent],
  templateUrl: './event-form.component.html',
})
export class EventFormComponent {
  private readonly api = inject(EventsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly refresh = inject(EventsRefresh);
  private readonly catalog = inject(StatusCatalog);
  private readonly statuses = this.catalog.list('event');
  private readonly sales = inject(SalesApiService);
  private readonly budgets = inject(BudgetTreeApi);
  private readonly auth = inject(AuthService);

  /** The events of the organizer, or null while the picker is off for the person. */
  private readonly pretixEvents = signal<readonly PretixEventOption[] | null>(null);
  protected readonly tree = signal<readonly BudgetTreeNode[]>([]);
  /** How the income cost centre applies in the fiscal year of today (spec 003287). */
  protected readonly stored = storedCostCentres(() =>
    this.mayBook() && this.pretixEvents() !== null ? [String(this.value()['incomeBudgetId'] ?? '')] : null,
  );
  /** The link as it is saved. */
  private readonly pretix = signal<PretixChoice>(NO_PRETIX);
  /** The picked pretix event, when it is a series. */
  private readonly pickedSeries = computed(() => {
    const slug = String(this.value()['pretixSlug'] ?? '');
    return this.pretixEvents()?.find((e) => e.slug === slug && e.series)?.slug ?? '';
  });
  /** The dates of the picked series, for the picker "Pretix-Termin". */
  private readonly pretixDates = signal<readonly PretixDateOption[]>([]);

  /** The Event to change, or null for a new one. */
  protected readonly event = signal<EventDetail | null>(null);
  private readonly teams = signal<readonly EventOption[]>([]);
  private readonly series = signal<readonly EventOption[]>([]);
  protected readonly value = signal<FormValue>(eventFormValue(null));
  protected readonly saving = signal(false);
  protected readonly errors = signal<Readonly<Record<string, string>>>({});

  protected readonly editing = computed(() => this.event() !== null);
  protected readonly title = computed(() =>
    this.t(this.editing() ? 'events.dialog.edit' : 'events.dialog.create'),
  );

  protected readonly form = computed<FormDef>(() => {
    const t = this.t.bind(this);
    const newSeries = this.value()['seriesId'] === NEW_SERIES;
    const current = this.event();
    const teams =
      current && !this.teams().some((team) => team.id === current.teamId)
        ? [{ value: current.teamId, label: current.teamName ?? '' }]
        : [];
    return {
      sections: [
        {
          key: 'event',
          fields: [
            {
              key: 'teamId',
              kind: 'select',
              label: t('events.field.team'),
              required: true,
              options: [...teams, ...this.teams().map((team) => ({ value: team.id, label: team.name }))],
            },
            { key: 'title', kind: 'text', label: t('events.field.title'), required: true, maxLength: 300 },
            {
              key: 'status',
              kind: 'select',
              label: t('events.field.status'),
              required: true,
              options: this.statuses().map((s) => ({ value: s.key, label: this.catalog.name(s) })),
            },
            { key: 'startsOn', kind: 'date', label: t('events.field.startsOn'), width: 'half' },
            { key: 'startTime', kind: 'time', label: t('events.field.startTime'), width: 'half' },
            { key: 'endsOn', kind: 'date', label: t('events.field.endsOn'), width: 'half' },
            { key: 'endTime', kind: 'time', label: t('events.field.endTime'), width: 'half' },
            { key: 'place', kind: 'text', label: t('events.field.place'), maxLength: 300, width: 'half' },
            {
              key: 'participants',
              kind: 'number',
              label: t('events.field.participants'),
              min: 0,
              step: 1,
              width: 'half',
            },
            {
              key: 'seriesId',
              kind: 'select',
              label: t('events.field.series'),
              options: [
                { value: '', label: t('events.series.none') },
                ...this.series().map((s) => ({ value: s.id, label: s.name })),
                { value: NEW_SERIES, label: t('events.series.new') },
              ],
            },
            {
              key: 'seriesName',
              kind: 'text',
              label: t('events.field.seriesName'),
              required: newSeries,
              maxLength: 200,
              visible: newSeries,
            },
            { key: 'shopUrl', kind: 'url', label: t('events.field.shop'), maxLength: 2000 },
            {
              key: 'pretixSlug',
              kind: 'select',
              label: t('sales.field.pretixEvent'),
              search: true,
              visible: this.pretixEvents() !== null,
              options: pretixOptions(this.pretixEvents() ?? [], this.pretix().slug, t('sales.field.none'), (d) =>
                dayMonthYear(d, this.i18n.formatLocale()),
              ),
            },
            {
              key: 'pretixDate',
              kind: 'select',
              label: t('sales.field.pretixDate'),
              search: true,
              visible: !!this.pickedSeries(),
              options: pretixDateOptions(this.pretixDates(), this.pretix().subeventId, t('sales.field.wholeSeries'), (d) =>
                dayMonthYear(d, this.i18n.formatLocale()),
              ),
            },
            {
              key: 'incomeBudgetId',
              kind: 'slot',
              label: t('sales.field.incomeBudget'),
              visible: this.mayBook() && this.pretixEvents() !== null && !!this.value()['pretixSlug'],
            },
            { key: 'descriptionMd', kind: 'markdown', label: t('events.field.description') },
          ],
        },
      ],
    };
  });

  constructor() {
    this.api.teams().subscribe({
      next: (list) => {
        this.teams.set(list);
        const only = list.length === 1 && !this.event() && !this.value()['teamId'];
        if (only) this.value.update((v) => ({ ...v, teamId: list[0].id }));
      },
      error: () => undefined,
    });
    this.api.series().subscribe({ next: (list) => this.series.set(list), error: () => undefined });
    this.sales.pretixEvents().subscribe({ next: (list) => this.pretixEvents.set(list), error: () => undefined });
    this.budgets.tree().subscribe({ next: (tree) => this.tree.set(tree), error: () => undefined });
    toObservable(this.pickedSeries)
      .pipe(
        distinctUntilChanged(),
        switchMap((slug) => (slug ? this.sales.pretixDates(slug).pipe(catchError(() => of([]))) : of([]))),
        takeUntilDestroyed(),
      )
      .subscribe((dates) => this.pretixDates.set(dates));
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      const id = params.get('id');
      const from = this.route.snapshot.queryParamMap.get('from');
      this.event.set(null);
      this.errors.set({});
      this.value.set(this.emptyValue());
      this.pretix.set(NO_PRETIX);
      if (id) {
        this.loadEvent(id, (event) => {
          this.event.set(event);
          this.value.set({ ...eventFormValue(event), ...pretixValue(this.pretix()) });
        });
        this.loadLink(id);
      } else if (from) {
        this.loadEvent(from, (event) => this.value.set({ ...followUpValue(event), status: this.startStatus() }));
      }
    });
  }

  /** The empty form: the one team of the person and the start status are set. */
  private emptyValue(): FormValue {
    const teams = this.teams();
    return {
      ...eventFormValue(null),
      teamId: teams.length === 1 ? teams[0].id : '',
      status: this.startStatus(),
    };
  }

  /** The saved link of the Event fills the two pretix fields. */
  private loadLink(id: string): void {
    this.sales.eventSales(id).subscribe({
      next: (sales) => {
        const link = sales.link;
        const choice: PretixChoice = {
          slug: link?.slug ?? '',
          subeventId: link?.subeventId ? String(link.subeventId) : '',
          incomeBudgetId: link?.incomeBudgetId ?? '',
        };
        this.pretix.set(choice);
        this.value.update((v) => ({ ...v, ...pretixValue(choice) }));
      },
      error: () => undefined,
    });
  }

  private mayBook(): boolean {
    return this.auth.can('org.finance.booking.manage');
  }

  private startStatus(): string {
    return this.statuses()[0]?.key ?? '';
  }

  private loadEvent(id: string, done: (event: EventDetail) => void): void {
    this.api.get(id).subscribe({
      next: done,
      error: () => {
        this.toast.show(this.t('events.error.load'), 'error');
        this.close();
      },
    });
  }

  /** A new pretix event clears the picked date. */
  protected onValue(next: FormValue): void {
    this.errors.set({});
    const moved = next['pretixSlug'] !== this.value()['pretixSlug'];
    this.value.set(moved ? { ...next, pretixDate: '' } : next);
  }

  protected save(value: FormValue): void {
    if (this.saving()) return;
    const event = this.event();
    const picked = String(value['seriesId'] ?? '');
    const name = String(value['seriesName'] ?? '').trim();
    if (picked === NEW_SERIES && !name) return;
    this.saving.set(true);
    const series: Observable<string | null> =
      picked === NEW_SERIES ? this.api.createSeries(name).pipe(
            map((made) => {
              this.series.update((list) => [...list, made]);
              return made.id;
            }),
          ) : of(picked || null);
    series
      .pipe(
        switchMap((seriesId) => {
          if (picked === NEW_SERIES && seriesId) this.value.update((v) => ({ ...v, seriesId, seriesName: '' }));
          const body = eventBody(value, seriesId);
          if (!event) return this.api.create(body);
          const { status, ...fields } = body;
          return this.api
            .update(event.id, event.version, fields)
            .pipe(
              switchMap((saved) =>
                status && status !== saved.status ? this.api.setStatus(saved.id, status, saved.version) : of(saved),
              ),
            );
        }),
        switchMap((saved) => this.savePretix(saved.id, value).pipe(map(() => saved))),
      )
      .subscribe({
        next: (saved) => {
          this.saving.set(false);
          this.refresh.touch();
          void this.router.navigate(['/events', saved.id], { queryParams: { from: null }, queryParamsHandling: 'merge' });
        },
        error: (err: { error?: { code?: string } | null }) => {
          this.saving.set(false);
          this.refused(err.error?.code ?? '');
        },
      });
  }

  /**
   * Sets the link after the save of the Event; without the picker nothing changes. A refusal
   * shows as a toast and the save goes on to the Event, because the Event is saved already.
   */
  private savePretix(id: string, value: FormValue): Observable<unknown> {
    if (this.pretixEvents() === null) return of(null);
    const picked = pretixChoice(value);
    const series = this.pretixEvents()?.some((e) => e.slug === picked.slug && e.series) ?? false;
    const after = series ? picked : { ...picked, subeventId: '' };
    return pretixSteps(this.sales, id, this.pretix(), after, this.mayBook()).pipe(
      catchError((err: { error?: { code?: string } | null }) => {
        const taken = err.error?.code === 'pretix_event_taken';
        this.toast.show(this.t(taken ? 'sales.error.taken' : 'sales.error.link'), 'error');
        return of(null);
      }),
    );
  }

  /** "Abbrechen": back to the Event, or to the list from a new one. */
  protected close(): void {
    const event = this.event();
    void this.router.navigate(event ? ['/events', event.id] : ['/events'], {
      queryParams: { from: null },
      queryParamsHandling: 'merge',
    });
  }

  private refused(code: string): void {
    const field = FIELD_ERROR[code];
    if (field) {
      this.errors.set({ [field[0]]: this.t(field[1]) });
      return;
    }
    this.toast.show(this.t(code === 'event_version_conflict' ? 'events.error.version' : 'events.error.save'), 'error');
    if (code === 'event_version_conflict') this.close();
  }

  private t(key: TranslationKey): string {
    return this.i18n.translate(key);
  }
}
