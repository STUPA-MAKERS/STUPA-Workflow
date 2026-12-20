import { ChangeDetectionStrategy, Component, computed, effect, inject, untracked } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { StaffAccessService } from '@core/staff/staff-access.service';
import {
  type Action,
  ButtonComponent,
  ButtonGroupComponent,
  EmptyStateComponent,
  FactsComponent,
  ListItemComponent,
  type LoadState,
  type ScreenHead,
  SectionComponent,
  StatusTextComponent,
  openHref,
} from '@stupa-makers/ui-kit';
import {
  RecordSectionComponent,
  ScreenListFootDirective,
  ScreenRecordDirective,
} from '@stupa-makers/ui-kit/screens';
import {
  type CalendarEntry,
  type CalendarLevel,
  type CalendarRow,
  CalendarScreenComponent,
  type CalendarScope,
  type DaySummary,
  type LegendItem,
  type RowsColumn,
  ScreenBelowDirective,
  ScreenPanelDirective,
  daysBetween,
} from '@stupa-makers/ui-kit/views/calendar';
import { NotFoundComponent } from '../not-found.component';
import { StaffDayPanel } from './staff-day-panel';
import { StaffDialogs } from './staff-dialogs.service';
import { StaffFormDialogComponent } from './staff-form-dialog.component';
import { StaffMonthsTableComponent } from './staff-months-table.component';
import { StaffMarksComponent } from './staff-marks.component';
import { StaffQueue } from './staff-queue';
import { StaffStore } from './staff-store';
import { StaffUiService } from './staff-ui.service';
import { StaffYearPanel } from './staff-year-panel';
import {
  ALL,
  YEAR_COLUMNS,
  absenceIdOf,
  bandsOf,
  blocksOf,
  dayColumns,
  dayIn,
  employeeName,
  entryIdOf,
  legendOf,
  monthOfDay,
  monthOfKey,
  personRows,
  summaryOf,
  yearRows,
} from './staff.util';

/**
 * The page Personal (spec 003632): the calendar screen of the ui-kit with the levels `Woche`,
 * `Monat` and `Jahr`, the selection of the employees (spec 003643), the panel of the level and
 * the dialogs (spec 003645). The page builds no grid, no head and no panel frame of its own.
 */
@Component({
  selector: 'app-staff-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [StaffStore, StaffUiService, StaffDialogs, StaffDayPanel, StaffYearPanel, StaffQueue],
  imports: [
    RouterLink,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    CalendarScreenComponent,
    EmptyStateComponent,
    FactsComponent,
    ListItemComponent,
    NotFoundComponent,
    RecordSectionComponent,
    ScreenBelowDirective,
    ScreenListFootDirective,
    ScreenPanelDirective,
    ScreenRecordDirective,
    SectionComponent,
    StatusTextComponent,
    StaffFormDialogComponent,
    StaffMarksComponent,
    StaffMonthsTableComponent,
  ],
  templateUrl: './staff-page.component.html',
})
export class StaffPageComponent {
  protected readonly store = inject(StaffStore);
  protected readonly ui = inject(StaffUiService);
  private readonly dialogs = inject(StaffDialogs);
  /** The panels: the day and its month, the year, and the queue of all employees. */
  protected readonly day = inject(StaffDayPanel);
  protected readonly year = inject(StaffYearPanel);
  protected readonly queue = inject(StaffQueue);
  private readonly access = inject(StaffAccessService);
  private readonly api = inject(StaffApiService);
  private readonly i18n = inject(I18nService);
  private readonly router = inject(Router);
  private readonly t = this.i18n.translate.bind(this.i18n);

  /** The person has no view of the feature: the page for a missing element (spec 003601). */
  protected readonly outside = computed(() => this.store.loaded() && !this.access.hasPage());

  protected readonly head = computed<ScreenHead>(() => ({ title: this.t('nav.staff') }));

  /**
   * The levels. All employees are rows over the days of a week or a month, and on the level
   * `Jahr` the table of the months takes the place of the grid (spec 003644). An approver
   * without the staff data has no level `Woche` of one employee (spec 003643).
   */
  protected readonly levels = computed<readonly CalendarLevel[]>(() => {
    const all = this.store.all();
    const week: CalendarLevel = {
      key: 'week',
      label: this.t('staff.level.week'),
      grid: all ? 'rows' : 'week',
      step: 'week',
    };
    return [
      ...(all || this.store.seesEntries() ? [week] : []),
      { key: 'month', label: this.t('staff.level.month'), grid: all ? 'rows' : 'month', step: 'month' },
      { key: 'year', label: this.t('staff.level.year'), grid: all ? 'none' : 'rows', step: 'year' },
    ];
  });

  /** The selection of the employees, for a person who can choose (spec 003643). */
  protected readonly scope = computed<CalendarScope | null>(() => {
    if (!this.store.chooses()) return null;
    const own = this.store.me()?.employment ?? null;
    return {
      label: this.t('staff.scope.label'),
      value: this.store.person(),
      options: [
        ...(own ? [{ value: own.id, label: this.t('staff.scope.own') }] : []),
        { value: ALL, label: this.t('staff.scope.all') },
        ...this.store
          .employments()
          .filter((e) => e.id !== own?.id)
          .map((e) => ({ value: e.id, label: employeeName(e, this.t) })),
      ],
    };
  });

  private readonly bands = computed(() =>
    bandsOf(this.store.personData()?.absences ?? [], this.store.kinds(), this.t),
  );

  private readonly monthDays = computed(() =>
    (this.store.personData()?.months ?? []).flatMap((m) => m.days),
  );

  /** The bands of the absences, and on the level `Woche` the blocks of the time entries. */
  protected readonly entries = computed<LoadState<readonly CalendarEntry[]>>(() => {
    const blocks =
      this.store.view() === 'week' && this.store.seesEntries()
        ? blocksOf(this.monthDays(), this.store.now(), this.t)
        : [];
    const data = this.store.all() ? [] : [...this.bands(), ...blocks];
    if (this.store.failed()) {
      return {
        state: 'error',
        message: this.t('staff.error.load'),
        retry: () => this.store.reload(),
      };
    }
    return this.store.loading() ? { state: 'loading', previous: data } : { state: 'ready', data };
  });

  protected readonly summaries = computed<readonly DaySummary[]>(() => {
    if (this.store.all() || this.store.view() === 'year') return [];
    const today = this.store.today();
    const sums = this.store.seesEntries();
    const locale = this.i18n.formatLocale();
    return this.monthDays().map((d) => summaryOf(d, today, sums, this.store.hints(), locale, this.t));
  });

  private readonly shownDays = computed(() => {
    const range = this.store.range();
    return range ? daysBetween(range.from, range.to) : [];
  });

  protected readonly rows = computed<readonly CalendarRow[]>(() => {
    if (this.store.all()) {
      return this.store.view() === 'year'
        ? []
        : personRows({
            employees: this.store.allData()?.employees ?? [],
            days: this.shownDays(),
            kinds: this.store.kinds(),
            now: this.store.now(),
            t: this.t,
          });
    }
    if (this.store.view() !== 'year') return [];
    const rights = this.store.rights();
    return yearRows({
      year: monthOfDay(this.store.day()).year,
      months: this.store.personData()?.months ?? [],
      bands: this.bands(),
      now: this.store.now(),
      closes: rights.own || rights.manages,
      hints: this.store.hints(),
      locale: this.i18n.formatLocale(),
      t: this.t,
    });
  });

  protected readonly columns = computed<readonly RowsColumn[] | null>(() => {
    if (this.store.all()) return dayColumns(this.shownDays(), this.i18n.formatLocale());
    return this.store.view() === 'year' ? YEAR_COLUMNS : null;
  });

  /** The legend below the grid (spec 003637); a level without a grid has none. */
  protected readonly legend = computed<readonly LegendItem[]>(() => {
    const range = this.store.range();
    const all = this.store.all();
    if (!range || (all && this.store.view() === 'year')) return [];
    const absences = all
      ? (this.store.allData()?.employees ?? []).flatMap((e) => e.absences)
      : (this.store.personData()?.absences ?? []);
    return legendOf(absences, this.store.kinds(), range.from, range.to, this.t);
  });

  /**
   * The actions of the head (spec 003645, 003639, 003644). Only the last action of the group
   * has an icon, so each action shows its text.
   */
  protected readonly actions = computed<readonly Action[]>(() => {
    const writes = this.store.writes();
    const year = this.store.view() === 'year';
    const makes = this.store.all() && this.store.rights().manages;
    return [
      ...(writes && year
        ? [{ key: 'export', label: this.t('staff.export.year'), priority: 'menu' as const }]
        : []),
      ...(writes ? [{ key: 'absence', label: this.t('staff.action.absence') }] : []),
      ...(writes
        ? [{ key: 'entry', label: this.t('staff.entry.add'), icon: 'plus' as const, priority: 'fab' as const }]
        : []),
      ...(makes
        ? [{ key: 'employment', label: this.t('staff.employee.add'), icon: 'plus' as const }]
        : []),
    ];
  });

  constructor() {
    // Each write of a dialog reads the data again.
    effect(() => {
      const version = this.ui.version();
      if (version > 0) untracked(() => this.store.reload());
    });
  }

  protected pick(person: string): void {
    const own = this.store.me()?.employment?.id;
    this.store.go({ person: person === own ? '' : person });
  }

  /** A press on a band or a block: the dialog of the absence or of the time entry. */
  protected openEntry(id: string): void {
    const absenceId = absenceIdOf(id);
    const absence = this.store.personData()?.absences.find((a) => a.id === absenceId);
    if (absence) {
      this.dialogs.absence(this.store.scope(), absence);
      return;
    }
    const entry = this.monthDays()
      .flatMap((d) => d.entries)
      .find((e) => e.id === entryIdOf(id));
    if (entry && this.store.writes()) {
      this.dialogs.entry(this.store.scope(), entry, entry.day, this.store.locked(entry.day));
    }
  }

  /**
   * A press on the name of a row. A month of the year opens the level `Monat`; an employee
   * opens the sub page for a holder of the staff data, else the calendar (spec 003639, 003644).
   */
  protected openRow(row: CalendarRow): void {
    if (!this.store.all()) {
      this.store.go({ view: 'month', day: dayIn(monthOfKey(row.key), this.store.day()) });
      return;
    }
    if (this.store.rights().manages) {
      void this.router.navigate(['/staff/employees', row.key], { queryParams: this.store.params() });
      return;
    }
    this.store.go({ person: row.key });
  }

  /** A press on a day of a row opens the level `Monat` with that day (spec 003639, 003644). */
  protected openDay(event: { readonly row: CalendarRow; readonly day: string }): void {
    this.store.go({
      view: 'month',
      day: event.day,
      ...(this.store.all() ? { person: event.row.key } : {}),
    });
  }

  /** The close at the end of the row of a month (spec 003642). */
  protected rowAction(event: { readonly row: CalendarRow; readonly key: string }): void {
    this.dialogs.close(this.store.person(), monthOfKey(event.row.key));
  }

  protected act(key: string): void {
    switch (key) {
      case 'entry':
        this.dialogs.entry(
          this.store.scope(),
          null,
          this.store.day(),
          this.store.locked(this.store.day()),
        );
        break;
      case 'absence':
        this.dialogs.absence(this.store.scope(), null);
        break;
      case 'export':
        openHref(
          this.api.exportUrl(
            this.store.person(),
            monthOfDay(this.store.day()).year,
            this.i18n.locale(),
          ),
        );
        break;
      default:
        this.dialogs.employment();
    }
  }
}
