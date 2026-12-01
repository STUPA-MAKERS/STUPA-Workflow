import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import type { Subscription } from 'rxjs';
import {
  GremienApiService,
  type GremiumAttendance,
  type GremiumAttendanceRow,
} from '@core/api/gremien.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  AvatarComponent,
  ButtonComponent,
  ButtonGroupComponent,
  downloadBlob,
  EmptyStateComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  IconComponent,
  MEDIA,
  mediaQuery,
  SkeletonComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { AttendanceDetailComponent } from '../attendance-detail/attendance-detail.component';
import { GREMIEN_NOW } from '../gremien.store';
import {
  type AttendanceSort,
  type CellView,
  type MonthRange,
  type RangePreset,
  type RowTotals,
  cellStrength,
  cellView,
  fileSlug,
  groupInOrder,
  localized,
  monthAverages,
  oneDecimal,
  personName,
  presetRange,
  rangeDays,
  rangeLabel,
  rowTotals,
  semesterOf,
  shiftMonth,
  sortRows,
  toCsv,
} from '../gremien.util';
import { localToday, monthShort, monthYear } from '@shared/date-format';
import { assertNever } from '@shared/util/immutable';
import { RowChevronComponent } from '@shared/ui/row-chevron/row-chevron.component';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';

const PRESETS: readonly RangePreset[] = ['last6', 'last12', 'last24', 'semester', 'prevSemester'];
/** The choice of the current term in "Zeitraum"; a named term is `term:YYYY-MM-DD`. */
const CURRENT_TERM = 'term';
const TERM = /^term(:\d{4}-\d{2}-\d{2})?$/;

type AttendanceQuery = MonthRange | { readonly term: string };

function isTerm(preset: string): boolean {
  return TERM.test(preset);
}

/** The twelve months of the term that starts on `start` (`YYYY-MM-DD`). */
function termRange(start: string): MonthRange {
  const from = start.slice(0, 7);
  return { from, to: shiftMonth(from, 11) };
}
/** The choice of the chip "Rolle" that shows only the pool substitutes. */
export const POOL_ROLE = '__pool';
const SORTS: readonly AttendanceSort[] = ['quotaAsc', 'quotaDesc', 'name'];
const SORT_KEYS: Record<AttendanceSort, TranslationKey> = {
  quotaAsc: 'gremien.attendance.sortQuotaAsc',
  quotaDesc: 'gremien.attendance.sortQuotaDesc',
  name: 'gremien.attendance.sortName',
};

/** One head cell of a month. */
export interface MonthHead {
  readonly month: string;
  readonly short: string;
  readonly long: string;
  readonly meetings: string;
  /** No closed meeting in the month. */
  readonly empty: boolean;
}

/** One cell, ready for the template. */
export interface CellModel {
  readonly view: CellView;
  readonly month: string;
  readonly label: string;
  /** The accent share of the background, in percent. */
  readonly strength: number;
  /** No closed meeting in the month. */
  readonly empty: boolean;
}

/** One person, ready for the template. */
export interface RowModel {
  readonly row: GremiumAttendanceRow;
  readonly name: string;
  readonly role: string;
  readonly totals: RowTotals;
  readonly cells: readonly CellModel[];
  /** "2 von 3 unentschuldigt" for the current term, '' without an unexcused absence. */
  readonly unexcused: string;
  /** The next unexcused absence reaches the limit, or the limit is reached. */
  readonly nearLimit: boolean;
  /** The row of a pool substitute: the cells count pool seats, the total has no quota. */
  readonly pool: boolean;
  /** The key of the row in the template: a person can have a member row and a pool row. */
  readonly key: string;
  /** "2 von 3 anwesend", or for a pool row "1 von 2 Sitzungen vertreten". */
  readonly sumLabel: string;
}

/**
 * The sub-tab "Anwesenheit" of a gremium: one row per person, one column per month.
 *
 * - The matrix looks like the row group of the tab "Mitglieder" (spec github.com/STUPA-MAKERS/ui-kit:000609): a plain
 *   line of column titles, the persons as rows of a row group, the average as a plain line.
 * - A head cell holds the month and the number of closed meetings. A cell is a pill with
 *   "anwesend/Sitzungen", coloured by the share. Inside it, a warning badge "nE" counts
 *   the excused meetings and a grey badge "nV" the meetings with a transferred vote
 *   (spec github.com/STUPA-MAKERS/ui-kit:000611). A hatched cell is a month without a membership. A month without a
 *   meeting is a narrow column with "–" in every row (spec github.com/STUPA-MAKERS/ui-kit:000610).
 * - With "Hoher Kontrast" a cell is black on yellow and the legend shows no colour
 *   steps (spec github.com/STUPA-MAKERS/ui-kit:000612).
 * - The last column sums the months with a membership, with the quota; the foot gives
 *   "Ø anwesend je Sitzung". The head row and the first column stick while the matrix
 *   scrolls in both directions.
 * - A click on a cell opens the meetings of that month (`AttendanceDetailComponent`).
 * - The chips "Zeitraum" (each term of the Gremium, the current one at the start; last 6,
 *   12 or 24 months, this or the last semester; spec 000941), "Rolle"
 *   and "Sortierung" (quota ascending by default). "Als CSV exportieren" saves the
 *   matrix from the same answer, in the browser.
 * - Under the name of a person stands the number of unexcused absences of the chosen
 *   term (the current one with a range of months) with the limit ("2 von 3 unentschuldigt"), in the warning colour from the
 *   limit minus one on (spec 000920).
 * - "Anwesenheitsliste (XLSX)" shows with `session.manage` in the Gremium: the server
 *   builds the list of the chosen range for the Sitzungsgeld (spec 000923).
 * - A phone shows a card per person with a small cell per month; a tap opens the bottom
 *   sheet with every meeting of the range.
 * - A range without a meeting shows a grey skeleton of the matrix, not an error.
 * - The pool substitutes of the Gremium follow the members in an own row group
 *   "Pool-Vertretungen" (spec 001310): a cell counts the pool seats of a month
 *   ("1/2"), the total has no quota and no unexcused absences. The chip "Rolle" has the
 *   choice "Pool-Vertretung", the sort orders each group, and "Ø anwesend je Sitzung"
 *   counts the pool seats too, as the head of a meeting does (spec 000946).
 */
@Component({
  selector: 'app-gremium-attendance',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.gat-host--fill]': 'fill()' },
  imports: [
    NgTemplateOutlet,
    RowChevronComponent,
    LoadErrorComponent,
    EmptyStateComponent,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    AvatarComponent,
    FilterSelectComponent,
    SkeletonComponent,
    AttendanceDetailComponent,
  ],
  templateUrl: './gremium-attendance.component.html',
  styleUrl: './gremium-attendance.component.scss',
})
export class GremiumAttendanceComponent {
  private readonly api = inject(GremienApiService);
  private readonly i18n = inject(I18nService);
  private readonly auth = inject(AuthService);
  private readonly toast = inject(ToastService);
  private readonly now = inject(GREMIEN_NOW);

  readonly gremiumId = input.required<string>();
  readonly gremiumName = input('');
  /** The sheet is as high as the pane: the matrix takes the free height and scrolls. */
  readonly fill = input(false);

  readonly phone = mediaQuery(MEDIA.phone);
  private readonly detail = viewChild(AttendanceDetailComponent);

  /** A preset of months, or a term: `term` is the current one, `term:YYYY-MM-DD` a named one. */
  readonly preset = signal<string>(CURRENT_TERM);
  /** The first day of each term on offer, from the last answer. */
  private readonly terms = signal<readonly string[]>([]);
  readonly role = signal('');
  readonly sort = signal<AttendanceSort>('quotaAsc');
  readonly loading = signal(true);
  readonly error = signal(false);
  readonly data = signal<GremiumAttendance | null>(null);
  /** The server builds the XLSX list. */
  readonly exporting = signal(false);
  /** The person leads meetings of the Gremium (`session.manage`), or is an admin. */
  readonly canExportList = computed(() => this.auth.canInGremium(this.gremiumId(), 'session.manage'));
  private sub: Subscription | null = null;

  /** What the server gets: a day of the term, or the months of the preset. */
  private readonly query = computed<AttendanceQuery>(() => {
    const preset = this.preset();
    if (!isTerm(preset)) return presetRange(preset as RangePreset, this.now());
    return { term: preset.slice(CURRENT_TERM.length + 1) || localToday(this.now()) };
  });

  readonly range = computed<MonthRange>(() => {
    const preset = this.preset();
    if (!isTerm(preset)) return presetRange(preset as RangePreset, this.now());
    const start = preset.slice(CURRENT_TERM.length + 1) || this.terms()[0];
    return start ? termRange(start) : presetRange('last12', this.now());
  });

  readonly rangeOptions = computed<FilterSelectOption[]>(() => {
    const locale = this.i18n.locale();
    const term = (value: string, range: MonthRange): FilterSelectOption => ({
      value,
      label: this.i18n.translate('gremien.attendance.term', {
        range: rangeLabel(range.from, range.to, locale),
      }),
    });
    const [current, ...past] = this.terms();
    return [
      term(CURRENT_TERM, current ? termRange(current) : this.range()),
      ...past.map((start) => term(`${CURRENT_TERM}:${start}`, termRange(start))),
      ...PRESETS.map((p) => ({ value: p, label: this.presetLabel(p) })),
    ];
  });
  readonly rangeText = computed(() => {
    const r = this.range();
    return `${this.i18n.translate('gremien.attendance.range')}: ${rangeLabel(r.from, r.to, this.i18n.locale())}`;
  });

  readonly sortOptions = computed<FilterSelectOption[]>(() =>
    SORTS.map((s) => ({ value: s, label: this.i18n.translate(SORT_KEYS[s]) })),
  );
  readonly sortText = computed(
    () => `${this.i18n.translate('gremien.attendance.sort')}: ${this.i18n.translate(SORT_KEYS[this.sort()])}`,
  );

  readonly roleOptions = computed<FilterSelectOption[]>(() => {
    const locale = this.i18n.uiLocale();
    const withRole = (this.data()?.rows ?? []).flatMap((row) =>
      row.roleKey ? [{ key: row.roleKey, roleName: row.roleName }] : [],
    );
    const roles = groupInOrder(withRole, (r) => r.key);
    const pool = (this.data()?.rows ?? []).some((row) => row.pool)
      ? [{ value: POOL_ROLE, label: this.i18n.translate('gremien.attendance.poolRole') }]
      : [];
    return [
      { value: '', label: this.i18n.translate('gremien.members.roleAll') },
      ...roles.map(({ key, first }) => ({
        value: key,
        label: localized(first.roleName, locale, key),
      })),
      ...pool,
    ];
  });
  readonly roleText = computed(() => {
    const role = this.role();
    if (!role) return null;
    const label = this.roleOptions().find((o) => o.value === role)?.label ?? role;
    return `${this.i18n.translate('gremien.members.role')}: ${label}`;
  });

  readonly months = computed(() => this.data()?.months ?? []);

  readonly heads = computed<MonthHead[]>(() => {
    const locale = this.i18n.formatLocale();
    return this.months().map((m) => ({
      month: m.month,
      short: monthShort(m.month, locale),
      long: monthYear(m.month, locale),
      meetings: this.meetingsText(m.meetings),
      empty: m.meetings === 0,
    }));
  });
  readonly totalMeetings = computed(() => this.months().reduce((n, m) => n + m.meetings, 0));
  readonly totalText = computed(() => this.meetingsText(this.totalMeetings()));
  /** No closed meeting in the range: the grey skeleton shows. */
  readonly noMeetings = computed(() => !!this.data() && this.totalMeetings() === 0);

  readonly rows = computed<RowModel[]>(() => {
    const data = this.data();
    if (!data) return [];
    const locale = this.i18n.locale();
    const role = this.role();
    const shown = (r: GremiumAttendanceRow) =>
      !role || (role === POOL_ROLE ? !!r.pool : !r.pool && r.roleKey === role);
    const order = this.phone() ? 'name' : this.sort();
    const members = data.rows.filter((r) => !r.pool && shown(r));
    const pool = data.rows.filter((r) => !!r.pool && shown(r));
    const sorted = [
      ...sortRows(members, data.months, order, locale),
      ...sortRows(pool, data.months, order, locale),
    ];
    return sorted.map((row) => {
      const name = personName(row.displayName);
      const isPool = !!row.pool;
      const totals = rowTotals(row, data.months);
      return {
        row,
        name,
        pool: isPool,
        key: `${row.principalId}${isPool ? ':pool' : ''}`,
        sumLabel: isPool
          ? this.poolSummary(totals.present, totals.held)
          : this.i18n.translate('gremien.attendance.ofPresent', {
              present: totals.present,
              held: totals.held,
            }),
        role: isPool ? '' : localized(row.roleName, locale, row.roleKey ?? ''),
        totals,
        unexcused: row.unexcused
          ? this.i18n.translate('gremien.attendance.unexcused', { n: row.unexcused, limit: data.absenceLimit })
          : '',
        nearLimit: row.unexcused >= data.absenceLimit - 1,
        cells: row.cells.map((cell, i) => {
          const view = cellView(cell, data.months[i]?.meetings ?? 0);
          const empty = (data.months[i]?.meetings ?? 0) === 0;
          return {
            view,
            month: cell.month,
            label: this.cellLabel(name, cell.month, empty ? 'none' : view.kind, view, isPool),
            strength: cellStrength(view.share),
            empty,
          };
        }),
      };
    });
  });

  /** The member rows, in the chosen order. */
  readonly memberRows = computed(() => this.rows().filter((r) => !r.pool));
  /** The rows of the pool substitutes, after the members (spec 001310). */
  readonly poolRows = computed(() => this.rows().filter((r) => r.pool));

  readonly averages = computed(() => {
    const locale = this.i18n.locale();
    const avg = monthAverages(this.rows().map((r) => r.row), this.months());
    const fmt = (v: number | null) => (v === null ? '—' : oneDecimal(v, locale));
    return { months: avg.months.map(fmt), total: fmt(avg.total) };
  });

  protected readonly listState = computed<'loading' | 'error' | 'noMeetings' | 'empty' | 'phone' | 'table'>(() =>
    this.loading()
      ? 'loading'
      : this.error() && !this.rows().length
      ? 'error'
      : this.noMeetings()
      ? 'noMeetings'
      : !this.rows().length
      ? 'empty'
      : this.phone()
      ? 'phone'
      : 'table',
  );

  constructor() {
    effect(() => {
      const id = this.gremiumId();
      const query = this.query();
      untracked(() => this.load(id, query));
    });
  }

  load(id = this.gremiumId(), query = this.query()): void {
    this.sub?.unsubscribe();
    this.loading.set(true);
    this.error.set(false);
    this.sub = this.api.attendance(id, query).subscribe({
      next: (data) => {
        this.terms.set(data.terms);
        this.data.set(data);
        this.loading.set(false);
      },
      error: () => {
        this.data.set(null);
        this.error.set(true);
        this.loading.set(false);
      },
    });
  }

  setPreset(value: string): void {
    this.preset.set(isTerm(value) || (PRESETS as readonly string[]).includes(value) ? value : CURRENT_TERM);
  }

  setSort(value: string): void {
    this.sort.set((SORTS as readonly string[]).includes(value) ? (value as AttendanceSort) : 'quotaAsc');
  }

  /** "Gesamt" in the head: flip the quota order. */
  toggleQuotaSort(): void {
    this.sort.set(this.sort() === 'quotaAsc' ? 'quotaDesc' : 'quotaAsc');
  }

  /** A cell: the meetings of that month, in the popover. */
  openCell(model: RowModel, cell: CellModel, anchor: EventTarget | null): void {
    const v = cell.view;
    this.detail()?.open(
      {
        principalId: model.row.principalId,
        name: model.name,
        heading: `${model.name} · ${monthYear(cell.month, this.i18n.formatLocale())}`,
        summary: model.pool
          ? this.poolSummary(v.present, v.held)
          : this.summary(v.present, v.held, v.excused, v.delegated),
        months: [cell.month],
        pool: model.pool,
      },
      anchor,
    );
  }

  /** A card (phone): every month of the range with a meeting, in the bottom sheet. */
  openPerson(model: RowModel, anchor: EventTarget | null): void {
    const r = this.range();
    const months = this.months()
      .filter((m, i) => m.meetings > 0 && (model.row.cells[i]?.member ?? false))
      .map((m) => m.month)
      .reverse();
    const parts = [
      model.pool ? this.i18n.translate('gremien.attendance.poolRole') : model.role,
      model.pool
        ? this.poolSummary(model.totals.present, model.totals.held)
        : this.i18n.translate('gremien.attendance.ofPresent', {
            present: model.totals.present,
            held: model.totals.held,
          }),
      rangeLabel(r.from, r.to, this.i18n.locale()),
    ].filter(Boolean);
    this.detail()?.open(
      {
        principalId: model.row.principalId,
        name: model.name,
        heading: model.name,
        summary: parts.join(' · '),
        months,
        pool: model.pool,
      },
      anchor,
    );
  }

  /** "Als CSV exportieren": the matrix as it shows, from the same answer. */
  exportCsv(): void {
    const data = this.data();
    if (!data) return;
    const t = (k: TranslationKey) => this.i18n.translate(k);
    const locale = this.i18n.formatLocale();
    const monthHeads = data.months.flatMap((m) => {
      const label = monthYear(m.month, locale);
      return [
        `${label} ${t('gremien.attendance.csvMeetings')}`,
        `${label} ${t('gremien.attendance.csvPresent')}`,
        `${label} ${t('gremien.attendance.csvExcused')}`,
        `${label} ${t('gremien.attendance.csvDelegated')}`,
      ];
    });
    const head = [
      t('gremien.attendance.member'),
      t('gremien.members.role'),
      ...monthHeads,
      `${t('gremien.attendance.total')} ${t('gremien.attendance.csvPresent')}`,
      `${t('gremien.attendance.total')} ${t('gremien.attendance.csvMeetings')}`,
      `${t('gremien.attendance.total')} %`,
    ];
    const poolRole = t('gremien.attendance.poolRole');
    const body = this.rows().map((r): readonly (string | number | null)[] => [
      r.name,
      r.pool ? poolRole : r.role,
      ...r.cells.flatMap((c) =>
        c.view.kind === 'na'
          ? [null, null, null, null]
          : [c.view.held, c.view.present, c.view.excused, c.view.delegated],
      ),
      r.totals.present,
      r.totals.held,
      r.totals.pct,
    ]);
    const range = this.range();
    downloadBlob(
      new Blob([toCsv([head, ...body])], { type: 'text/csv;charset=utf-8' }),
      `${fileSlug(this.gremiumName())}-anwesenheit-${range.from}-${range.to}.csv`,
    );
  }

  /** "Anwesenheitsliste (XLSX)": the list of the chosen range, built by the server. */
  exportList(): void {
    if (this.exporting()) return;
    const days = rangeDays(this.range());
    this.exporting.set(true);
    this.api.attendanceExport(this.gremiumId(), days.from, days.to).subscribe({
      next: (blob) => {
        this.exporting.set(false);
        downloadBlob(blob, `${fileSlug(this.gremiumName())}-anwesenheitsliste-${days.from}-${days.to}.xlsx`);
      },
      error: () => {
        this.exporting.set(false);
        this.toast.show(this.i18n.translate('gremien.attendance.exportFailed'), 'error');
      },
    });
  }

  private presetLabel(preset: RangePreset): string {
    const semester = preset === 'semester' || preset === 'prevSemester' ? semesterOf(presetRange(preset, this.now())) : null;
    if (semester) {
      return semester.summer
        ? this.i18n.translate('gremien.attendance.summer', { year: semester.year })
        : this.i18n.translate('gremien.attendance.winter', {
            years: `${String(semester.year).slice(2)}/${String(semester.year + 1).slice(2)}`,
          });
    }
    const key: Record<string, TranslationKey> = {
      last12: 'gremien.attendance.last12',
      last24: 'gremien.attendance.last24',
    };
    return this.i18n.translate(key[preset] ?? 'gremien.attendance.last6');
  }

  private meetingsText(n: number): string {
    return n === 1
      ? this.i18n.translate('gremien.attendance.meetings1')
      : this.i18n.translate('gremien.attendance.meetings', { n });
  }

  /** "1 von 2 Sitzungen anwesend, 1 entschuldigt, 1 Stimme übertragen". */
  private summary(present: number, held: number, excused: number, delegated: number): string {
    const parts = [
      this.i18n.translate('gremien.attendance.summary', { present, held }),
      ...(excused ? [this.i18n.translate('gremien.attendance.cellExcused', { n: excused })] : []),
      ...(delegated
        ? [this.i18n.translate('gremien.attendance.cellDelegated', { n: delegated })]
        : []),
    ];
    return parts.join(', ');
  }

  /** "1 von 2 Sitzungen vertreten": the pool seats of a pool row. */
  private poolSummary(seats: number, held: number): string {
    return this.i18n.translate('gremien.attendance.poolSummary', { seats, held });
  }

  private cellLabel(
    name: string,
    month: string,
    kind: CellView['kind'],
    view: CellView,
    pool: boolean,
  ): string {
    const when = monthYear(month, this.i18n.formatLocale());
    switch (kind) {
      case 'na':
        return this.i18n.translate('gremien.attendance.cellNa', { name, month: when });
      case 'none':
        return this.i18n.translate('gremien.attendance.cellNone', { name, month: when });
      case 'count': {
        const summary = pool
          ? this.poolSummary(view.present, view.held)
          : this.summary(view.present, view.held, view.excused, view.delegated);
        return `${name}, ${when}: ${summary}`;
      }
      default:
        return assertNever(kind);
    }
  }
}
