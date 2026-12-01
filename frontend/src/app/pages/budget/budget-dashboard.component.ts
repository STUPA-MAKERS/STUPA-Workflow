import { ChangeDetectionStrategy, Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, type ParamMap, Router, RouterLink } from '@angular/router';
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Subject, forkJoin, of } from 'rxjs';
import { catchError, map, switchMap } from 'rxjs/operators';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import type { Uuid } from '@core/api/models';
import {
  FabComponent,
  ButtonComponent,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  CurrencyInputComponent,
  DialogComponent,
  elementSize,
  EmptyStateComponent,
  FilterSelectComponent,
  IconComponent,
  MEDIA,
  mediaQuery,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  ScrollFadeDirective,
  SearchPillComponent,
  SegmentedComponent,
  type Seg,
  SegBarComponent,
  type SelectOption,
  SheetBarComponent,
  SheetBarTitleDirective,
  SideSheetComponent,
  SkeletonComponent,
  ToastService,
  PageHeaderComponent,
  SectionComponent,
  StatusTextComponent,
  DialogBodyDirective,
  SheetBodyDirective,
  TreeRowSkeletonComponent,
} from '@stupa-makers/ui-kit';
import { AuthService } from '@core/auth/auth.service';
import { exportDownload } from '@shared/download.util';
import { SimplifyPathPipe } from '@shared/budget-path';
import { BUDGET_PERMISSIONS } from '../../layout/nav.service';
import { figureColumns, figureMinRem } from './figure-grid.util';
import {
  BudgetTreeApi,
  type BudgetAllocationView,
  type BudgetApplication,
  type BudgetTreeNode,
  type Expense,
  type FiscalYear,
} from './budget-tree.api';
import { BudgetPieComponent, type PieSlice } from './budget-pie.component';
import { BudgetSunburstComponent, type SunburstMetric } from './budget-sunburst.component';
import { nodeColors, resolveNodeColors } from './budget-color.util';
import { defaultFiscalYearId } from './fiscal-year.util';
import { CostCentreCreateComponent, type CostCentreCreated } from './cost-centre/cost-centre-create.component';
import { CostCentreSettingsComponent } from './cost-centre/cost-centre-settings.component';
import { activeOnly, costCentreError, createKey, levelKey } from './cost-centre/cost-centre.util';
import { pageItemTitle } from '../../layout/page-title.service';
import { BudgetPlanApi, type BudgetPlan } from './plan/budget-plan.api';
import { amountProblem, inForce, memberIds, yearMembers } from './plan/budget-plan.util';
import { AdminApiService } from '../admin/admin-api.service';
import { problemCode } from '@core/api/problem';
import { toggled } from '@shared/util/immutable';
import { formatMoney } from '@shared/format-money';
import { BudgetItemListComponent } from './budget-items/budget-item-list.component';
import { type BudgetItem, mergeBudgetItems } from './budget-items/budget-items';
import { TodoLinkedListComponent } from '../../features/todos/linked-list/todo-linked-list.component';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';

/** The amounts of one cost centre in one fiscal year, as numbers. */
export interface Figures {
  readonly allocated: number;
  readonly requested: number;
  /** Accepted applications minus the bookings against them. */
  readonly bound: number;
  readonly expended: number;
  readonly income: number;
  /** bound + expended. */
  readonly committed: number;
  readonly available: number;
  /** Ist of the income side: income minus Rückzahlungen (spec 001261). */
  readonly incomeActual: number;
  /** Ansatz of the line in the plan in force, `null` without a line (spec 001260). */
  readonly planned: number | null;
}

/** A figure the sheet names. `committed` is only a sum for the bars. */
export type FigureKey = Exclude<keyof Figures, 'committed' | 'incomeActual' | 'planned'>;

/** One tile of the sheet. `main` is the tile in the accent colour. */
export interface FigureTile {
  readonly key: string;
  readonly label: string;
  readonly value: number;
  readonly main: boolean;
}

/** A figure that the "Verteilung" chart can show. */
export type DistributionMetric = 'allocated' | 'requested' | 'bound' | 'expended' | 'available';

/** One row of the cost-centre tree in the pane. */
interface TreeRow {
  readonly node: BudgetTreeNode;
  readonly depth: number;
  readonly hasChildren: boolean;
  readonly expanded: boolean;
  /** Display colour of the node (see `nodeColors`). */
  readonly color: string;
  /** The node has an own or inherited colour, so the row shows a swatch. */
  readonly swatch: boolean;
  readonly allocated: number;
  readonly segments: readonly Seg[];
  readonly total: number | null;
  readonly percent: number | null;
  /** The node is on the income side: the bar shows the reached part (spec 001263). */
  readonly income: boolean;
}

/** One row of "Auslastung" or of "Einnahmen". */
interface UsageRow {
  readonly node: BudgetTreeNode;
  /** The node is on the income side in the year (spec 001264). */
  readonly income: boolean;
  readonly color: string;
  readonly figures: Figures;
  readonly percent: number | null;
  readonly segments: readonly Seg[];
  readonly total: number | null;
}

/** An application on the selected cost centre, ready to show. */
const ZERO: Figures = {
  allocated: 0,
  requested: 0,
  bound: 0,
  expended: 0,
  income: 0,
  committed: 0,
  available: 0,
  incomeActual: 0,
  planned: null,
};

/** How many items the card lists before "Anträge ansehen" and "Buchungen ansehen". */
export const APPS_SHOWN = 5;

/**
 * Budget: the cost-centre tree beside a sheet with the figures of the selected cost centre.
 *
 * The pane holds the fiscal year, the overview (sunburst), a search and the tree. Each
 * tree node shows its allocation and a bar of its utilisation, in its own colour or the
 * colour it inherits. The sheet shows the path, the six figures (Zuteilung,
 * Beantragt, Gebunden, Ausgegeben, Einnahmen, Verfügbar; N28), the distribution over the
 * sub cost centres, the utilisation per sub cost centre and the applications on it.
 *
 * On the wide layout the page fills the height of the viewport and does not scroll: in
 * the pane only the tree scrolls, and the sheet scrolls inside itself. Below the wide
 * breakpoint the year and the overview chips sit beside a path chip on the page. The path
 * chip opens the search and the tree in the shared side sheet: from the start, or on a
 * phone from the bottom. The query params hold the
 * selection, so the view is shareable as a link. A reader with a
 * gremium scope (`viewGremiumId`) gets only the subtrees of the server response.
 *
 * The page never shows the empty state while it loads, because "there are no cost centres" is false
 * during every load. The content is not a `<main>`, because the shell already wraps the routed page
 * in one. Each bar has the colour of its cost centre, so a shared legend cannot match it; the bar
 * is only 6px high, so the whole row carries the tooltip.
 *
 * It is a pane page (`styles.scss`): the panes fill the free height and scroll by
 * themselves.
 */
@Component({
  selector: 'app-budget-dashboard',
  host: { '[class.pane-page]': 'wide()' },
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    TreeRowSkeletonComponent,
    SheetBodyDirective,
    DialogBodyDirective,
    TodoLinkedListComponent,
    FabComponent,
    StatusTextComponent,
    ConfirmDialogComponent,
    CostCentreCreateComponent,
    CostCentreSettingsComponent,
    CurrencyInputComponent,
    FormsModule,
    SectionComponent,
    LoadErrorComponent,
    PageHeaderComponent,
    SheetBarComponent,
    SheetBarTitleDirective,
    NgTemplateOutlet,
    RouterLink,
    TranslatePipe,
    SimplifyPathPipe,
    ButtonComponent,
    ButtonGroupComponent,
    DialogComponent,
    IconComponent,
    EmptyStateComponent,
    FilterSelectComponent,
    BudgetItemListComponent,
    RowMenuComponent,
    SearchPillComponent,
    SegmentedComponent,
    SegBarComponent,
    SideSheetComponent,
    SkeletonComponent,
    BudgetPieComponent,
    BudgetSunburstComponent,
    ScrollFadeDirective,
  ],
  templateUrl: './budget-dashboard.component.html',
  styleUrl: './budget-dashboard.component.scss',
})
export class BudgetDashboardComponent {
  private readonly api = inject(BudgetTreeApi);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);
  private readonly planApi = inject(BudgetPlanApi);
  private readonly adminApi = inject(AdminApiService);

  /** The pane sits beside the sheet only on a wide viewport. */
  readonly wide = mediaQuery(MEDIA.wide);
  /** A phone opens the tree in a sheet from the bottom, a narrow viewport in a sheet
   *  from the start. */
  readonly phone = mediaQuery(MEDIA.phone);

  /** The choices of the view switch of the Budget tab. */
  readonly modeOptions = computed(() => [
    { value: 'run', label: this.i18n.translate('budget.view.run') },
    { value: 'plan', label: this.i18n.translate('budget.view.plan') },
  ]);
  /** The top-level cost centre whose Haushaltsplan the view Planung opens: the selected
   *  root when its plan switch is on, else the first root with the switch on. The view
   *  switch shows only when there is one. */
  readonly planTop = computed<BudgetTreeNode | null>(() => {
    const enabled = this.tree().filter((n) => !n.parentId && n.planEnabled);
    return enabled.find((n) => n.id === this.selectedBudgetId()) ?? enabled[0] ?? null;
  });

  /** Open the view Planung with the year of this view. */
  setMode(mode: string | null): void {
    const top = this.planTop();
    if (mode !== 'plan' || !top) return;
    void this.router.navigate(['/budget/plan'], {
      queryParams: {
        budget: top.id,
        fy: top.id === this.selectedBudgetId() ? this.selectedFyId() : null,
        costCentre: top.id === this.selectedBudgetId() && this.selectedKsId() !== top.id ? this.selectedKsId() || null : null,
      },
    });
  }

  readonly canExport = computed(() => this.auth.can('finance.export'));
  /** The bookings page needs a global budget permission; a gremium scope alone has none. */
  readonly canSeeBookings = computed(() => this.auth.canAny(...BUDGET_PERMISSIONS));
  /** Only a reader with `budget.structure` can open /admin/budgets and add a year. */
  readonly canManageStructure = computed(() => this.auth.can('budget.structure'));
  readonly exporting = signal(false);

  readonly loading = signal(true);
  readonly error = signal(false);
  readonly tree = signal<readonly BudgetTreeNode[]>([]);
  /** Fiscal years per root of the tree. */
  readonly fiscalYearsByBudget = signal<Readonly<Record<Uuid, readonly FiscalYear[]>>>({});

  /** The root (top budget, or a scoped sub cost centre) the selection hangs under. */
  readonly selectedBudgetId = signal('');
  readonly selectedKsId = signal('');
  readonly selectedFyId = signal('');

  /** Narrow and phone: the side sheet with the tree. */
  readonly navOpen = signal(false);
  /** The text of "Kostenstelle suchen". */
  readonly query = signal('');
  /** Tree nodes the reader opened. The path to the selection is always open. */
  readonly expanded = signal<ReadonlySet<string>>(new Set());
  /** The figure the "Verteilung" chart shows. */
  readonly metric = signal<DistributionMetric>('allocated');
  readonly metrics: readonly DistributionMetric[] = [
    'allocated',
    'requested',
    'bound',
    'expended',
    'available',
  ];

  /** The tree without the inactive Kostenstellen and their subtrees. This changes the
   *  display only: the values still count in the parent rollups. A person with
   *  `budget.structure` sees them, marked "inaktiv", to set them active again. */
  private readonly visibleTree = computed<readonly BudgetTreeNode[]>(() => {
    const shown = this.canManageStructure() ? this.tree() : activeOnly(this.tree());
    const members = memberIds(inForce(this.yearPlan()?.versions ?? []));
    return members
      ? shown.map((n) => (n.id === this.selectedBudgetId() ? yearMembers(n, members, this.selectedFyId()) : n))
      : shown;
  });

  /**
   * The Haushaltsplan of the selected year: `undefined` while it is not read, `null` for a
   * year without a plan. A year with a version in force shows only its Kostenstellen.
   */
  readonly yearPlan = signal<BudgetPlan | null | undefined>(undefined);
  /** The selected root is a budget and its selected year has no version in force, so its
   *  Kostenstellen and allocations are set here by hand. */
  readonly byHand = computed(() => {
    const plan = this.yearPlan();
    return (
      this.canManageStructure() &&
      plan !== undefined &&
      !inForce(plan?.versions ?? []) &&
      !!this.selectedTop() &&
      !!this.selectedFyId()
    );
  });
  private readonly selectedTop = computed(
    () => this.tree().find((n) => n.id === this.selectedBudgetId() && !n.parentId) ?? null,
  );
  readonly createTop = this.selectedTop;
  readonly createOpen = signal(false);
  /** The Kostenstelle that waits for the confirmation of its delete. */
  readonly deleteTarget = signal<BudgetTreeNode | null>(null);
  /** The text of the delete confirmation: the name and the path of the Kostenstelle. */
  readonly deleteBody = computed(() => {
    const node = this.deleteTarget();
    return node ? this.i18n.translate('budget.tree.deleteConfirm', { name: node.name, path: node.pathKey }) : '';
  });
  readonly gremiumOptions = signal<readonly SelectOption[]>([]);
  /** The allocation a person typed and did not leave yet. */
  private readonly allocationDraft = signal<string | null>(null);
  /** The parents of a new Kostenstelle: the budget with each Kostenstelle below it. */
  readonly parentNodes = computed<readonly BudgetTreeNode[]>(() => {
    const top = this.selectedTop();
    return top ? [top] : [];
  });
  /** The selected Kostenstelle is below a budget, so the page edits and deletes it. */
  readonly editable = computed(() => this.canManageStructure() && !!this.current()?.parentId);
  /** The allocation of the selected year is set by hand and the year is open. */
  readonly allocatable = computed(() => this.byHand() && !this.selectedYear()?.closedAt);

  /** Roots of the tree: the forest roots of the server response that HAVE a fiscal year.
   *  The full view gives the top budgets; a gremium scope gives the assigned sub cost
   *  centres. The fiscal-year endpoint resolves a sub cost centre to its top budget. */
  readonly tops = computed(() => {
    const fy = this.fiscalYearsByBudget();
    return this.visibleTree().filter((n) => (fy[n.id]?.length ?? 0) > 0);
  });

  /**
   * Why the page shows nothing, or `null` while it has something to show.
   *
   * `'noBudgets'` — no cost centre is visible to this reader.
   * `'noFiscalYear'` — cost centres exist, but not one of them has a fiscal year. Every
   * figure on this page belongs to a fiscal year, so the tree stays empty until one
   * exists.
   *
   * The years arrive as one response per root, after the tree. Until the last of them is
   * in, "no root has a year" is not yet a fact, so neither claim is made.
   */
  readonly emptyReason = computed<'noBudgets' | 'noFiscalYear' | null>(() => {
    if (!this.visibleTree().length) return 'noBudgets';
    if (this.tops().length) return null;
    return this.pendingFiscalYears() > 0 ? null : 'noFiscalYear';
  });

  private readonly nodeById = computed<ReadonlyMap<string, BudgetTreeNode>>(
    () => new Map(flattenTree(this.visibleTree()).map((n) => [n.id, n] as const)),
  );

  /** Own or inherited colour of every visible node, `null` when it has none. */
  private readonly setColors = computed(() => resolveNodeColors(this.visibleTree()));
  /** Display colour of every visible node. The tree, the bars and the charts all use it,
   *  so a cost centre has one colour on the page. */
  readonly colors = computed(() => nodeColors(this.visibleTree()));

  private readonly selectedKs = computed(() => this.nodeById().get(this.selectedKsId()) ?? null);
  /** The selected cost centre, for the template. */
  readonly current = this.selectedKs;

  /** The fiscal years of the selected root, for the year chip. */
  readonly years = computed<readonly FiscalYear[]>(
    () => this.fiscalYearsByBudget()[this.selectedBudgetId()] ?? [],
  );
  /** The choices of the year chip. */
  readonly yearOptions = computed(() =>
    this.years().map((fy) => ({
      value: fy.id,
      label: this.i18n.translate(fy.closedAt ? 'budget.dash.yearShortClosed' : 'budget.dash.yearShort', {
        year: fy.display,
      }),
    })),
  );
  readonly selectedYear = computed<FiscalYear | null>(
    () => this.years().find((f) => f.id === this.selectedFyId()) ?? null,
  );

  /** The path from the root to the selected cost centre. */
  readonly breadcrumbs = computed<readonly BudgetTreeNode[]>(() =>
    pathTo(this.nodeById(), this.selectedKs()),
  );

  /** The label of the path chip on a narrow viewport. */
  readonly pathLabel = computed(() => this.breadcrumbs().map((n) => n.name).join(' › '));

  /**
   * The fiscal year whose figures a node in this root shows.
   *
   * Fiscal years belong to a top budget, so another root has its own ids. A node there
   * shows the year with the same start year as the selected one.
   */
  private fyIdFor(rootId: string): string {
    if (rootId === this.selectedBudgetId()) return this.selectedFyId();
    const year = this.selectedYear()?.year;
    return (this.fiscalYearsByBudget()[rootId] ?? []).find((f) => f.year === year)?.id ?? '';
  }

  /** The figures of a node in a fiscal year. A missing allocation counts as zero. */
  figuresOf(node: BudgetTreeNode, fyId = this.selectedFyId()): Figures {
    const a = node.byFiscalYear.find((x) => x.fiscalYearId === fyId);
    return a ? toFigures(a) : ZERO;
  }

  /** The visible rows of the tree, flattened in display order. */
  readonly treeRows = computed<readonly TreeRow[]>(() => {
    const q = this.query().trim().toLowerCase();
    const open = this.expanded();
    const colors = this.colors();
    const set = this.setColors();
    const matches = (n: BudgetTreeNode): boolean =>
      n.name.toLowerCase().includes(q) ||
      n.key.toLowerCase().includes(q) ||
      n.pathKey.toLowerCase().includes(q);
    const hits: ReadonlySet<string> = new Set(
      q ? this.tops().flatMap((t) => hitIds(t, matches)) : [],
    );
    const rowOf = (n: BudgetTreeNode, depth: number, fyId: string, expanded: boolean): TreeRow => {
      const f = this.figuresOf(n, fyId);
      if (isIncome(n, fyId)) {
        const planned = f.planned ?? 0;
        return {
          node: n,
          depth,
          hasChildren: n.children.length > 0,
          expanded,
          color: colors.get(n.id) ?? '',
          swatch: set.get(n.id) != null,
          allocated: planned,
          segments: [{ value: Math.max(0, Math.min(f.incomeActual, planned)), tone: 'filled' }],
          total: planned > 0 ? planned : null,
          percent: reached(f),
          income: true,
        };
      }
      const total = f.available + f.committed;
      return {
        income: false,
        node: n,
        depth,
        hasChildren: n.children.length > 0,
        expanded,
        color: colors.get(n.id) ?? '',
        swatch: set.get(n.id) != null,
        allocated: f.allocated,
        segments: [{ value: f.committed, tone: f.available < 0 ? 'error' : 'filled' }],
        total: total > 0 ? total : null,
        percent: utilisation(f),
      };
    };
    const rowsOf = (n: BudgetTreeNode, depth: number, fyId: string): readonly TreeRow[] => {
      if (q && !hits.has(n.id)) return [];
      const children = q ? n.children.filter((c) => hits.has(c.id)) : n.children;
      const expanded = children.length > 0 && (q ? true : open.has(n.id));
      const below = expanded ? children.flatMap((c) => rowsOf(c, depth + 1, fyId)) : [];
      return [rowOf(n, depth, fyId, expanded), ...below];
    };
    return this.tops().flatMap((t) => rowsOf(t, 0, this.fyIdFor(t.id)));
  });

  toggle(id: string): void {
    this.expanded.update((s) => toggled(s, id));
  }

  /** Open the path to a node and the node itself, so its sub cost centres show. */
  private expandPath(id: string): void {
    const map = this.nodeById();
    const add = pathTo(map, map.get(id) ?? null).map((n) => n.id);
    if (add.every((x) => this.expanded().has(x))) return;
    this.expanded.update((s) => new Set([...s, ...add]));
  }

  /** The six figures of the selected cost centre. */
  readonly figures = computed<Figures>(() => {
    const ks = this.selectedKs();
    return ks ? this.figuresOf(ks) : ZERO;
  });

  /** The selected cost centre is on the income side in the selected year (spec 001260). */
  readonly selectedIsIncome = computed(() => {
    const ks = this.selectedKs();
    return !!ks && isIncome(ks, this.selectedFyId());
  });

  /**
   * The tiles of the sheet. An income node shows Ansatz, Ist and the Mehr- or
   * Mindereinnahmen (spec 001260). Another node shows the six figures, and a node above an
   * income Titel adds its Ist as "Einnahmen (Ist)" (spec 001262).
   */
  readonly figureList = computed<readonly FigureTile[]>(() => {
    const f = this.figures();
    const t = (key: TranslationKey): string => this.i18n.translate(key);
    if (this.selectedIsIncome()) {
      const diff = f.incomeActual - (f.planned ?? 0);
      return [
        { key: 'planned', label: t('budget.dash.fig.planned'), value: f.planned ?? 0, main: false },
        { key: 'incomeActual', label: t('budget.dash.fig.actual'), value: f.incomeActual, main: true },
        { key: 'deviation', label: t(deviationKey(diff)), value: diff, main: false },
      ];
    }
    const keys: FigureKey[] = ['allocated', 'requested', 'bound', 'expended', 'income', 'available'];
    const tiles = keys.map((k) => ({ key: k, label: this.figureLabel(k), value: f[k], main: k === 'available' }));
    const ks = this.selectedKs();
    const aboveIncome = !!ks && hasIncomeBelow(ks, this.selectedFyId());
    return aboveIncome
      ? [
          ...tiles.slice(0, 5),
          { key: 'incomeActual', label: t('budget.dash.fig.incomeActual'), value: f.incomeActual, main: false },
          tiles[5]!,
        ]
      : tiles;
  });

  /** The figure grid of the loaded sheet, for its width. */
  private readonly figsEl = viewChild<ElementRef<HTMLElement>>('figs');
  private readonly figsSize = elementSize(() => this.figsEl()?.nativeElement);

  /** The narrowest column of the figure grid, in rem: the longest amount at least. */
  private readonly figMinRem = computed(() => {
    const currency = this.current()?.currency;
    return figureMinRem(Math.max(...this.figureList().map((f) => this.money(f.value, currency).length)));
  });
  /** The narrowest column of the figure grid, as a CSS length. */
  readonly figMin = computed(() => `${this.figMinRem().toFixed(2)}rem`);
  /** The columns of the figure grid, spread evenly over its rows (see figureColumns). */
  readonly figCols = computed(() => {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    return figureColumns(this.figureList().length, this.figsSize().width, this.figMinRem() * rem);
  });

  /** The amount of a year is the Ansatz when the Haushalt has a Haushaltsplan, else the Zuteilung. */
  figureLabel(key: FigureKey): string {
    const planned = key === 'allocated' && !!this.selectedTop()?.planEnabled;
    return this.i18n.translate(planned ? 'budget.dash.fig.planned' : (`budget.dash.fig.${key}` as TranslationKey));
  }

  /** The heading of the section of a node: Haushalt, Titel or Kostenstelle. */
  levelKey(node: BudgetTreeNode): TranslationKey {
    return levelKey(node, this.selectedTop());
  }
  /** The floating button creates a Titel below the Haushalt, a Kostenstelle below a node. */
  readonly createKey = computed(() => createKey(this.selectedKsId(), this.selectedTop()));

  /** The selected cost centre has sub cost centres to distribute over. */
  readonly hasChildren = computed(() => (this.selectedKs()?.children.length ?? 0) > 0);

  /** "Verteilung": the chosen figure over the direct sub cost centres. The part the
   *  selected cost centre keeps for itself is its own grey slice. */
  readonly distribution = computed<readonly PieSlice[]>(() => {
    const ks = this.selectedKs();
    if (!ks?.children.length) return [];
    const metric = this.metric();
    const colors = this.colors();
    const slices: readonly PieSlice[] = ks.children.map((c) => ({
      label: c.name,
      value: this.figuresOf(c)[metric],
      color: colors.get(c.id) ?? '',
      id: c.id,
    }));
    const own = this.figuresOf(ks)[metric] - slices.reduce((s, x) => s + x.value, 0);
    const ownSlice: PieSlice = {
      label: this.i18n.translate('budget.dash.ownShare', { name: ks.name }),
      value: own,
      color: 'var(--color-text-subtle)',
    };
    return [...slices, ...(own > 0.005 ? [ownSlice] : [])].filter((s) => s.value > 0);
  });

  metricLabel(m: DistributionMetric | SunburstMetric): string {
    return this.figureLabel(m);
  }

  /** The choices of the metric chip. */
  readonly metricOptions = computed(() =>
    this.metrics.map((m) => ({ value: m, label: this.metricLabel(m) })),
  );

  onMetricChange(value: string): void {
    this.metric.set(value as DistributionMetric);
  }

  /** "Auslastung": the direct sub cost centres, or the cost centre itself when
   *  it has none. */
  readonly usageRows = computed<UsageRow[]>(() => {
    const ks = this.selectedKs();
    if (!ks) return [];
    const nodes = ks.children.length ? ks.children : [ks];
    const colors = this.colors();
    const fy = this.selectedFyId();
    return nodes.map((node) => {
      const f = this.figuresOf(node);
      if (isIncome(node, fy)) {
        const planned = f.planned ?? 0;
        return {
          node,
          income: true,
          color: colors.get(node.id) ?? '',
          figures: f,
          percent: reached(f),
          segments: [{ value: Math.max(0, Math.min(f.incomeActual, planned)), tone: 'filled' }],
          total: planned > 0 ? planned : null,
        };
      }
      const total = f.available + f.committed;
      return {
        node,
        income: false,
        color: colors.get(node.id) ?? '',
        figures: f,
        percent: utilisation(f),
        segments: [
          { value: f.expended, tone: f.available < 0 ? 'error' : 'filled' },
          { value: f.bound, tone: f.available < 0 ? 'error' : 'second' },
        ],
        total: total > 0 ? total : null,
      };
    });
  });

  /** The rows of "Auslastung": the nodes on the expense side. */
  readonly expenseRows = computed(() => this.usageRows().filter((r) => !r.income));
  /** The rows of "Einnahmen": the nodes on the income side (spec 001264). */
  readonly incomeRows = computed(() => this.usageRows().filter((r) => r.income));

  /** The screen-reader text of a utilisation bar, or of the reached part of an income. */
  usageLabel(row: UsageRow): string {
    const f = row.figures;
    if (row.income) {
      return this.i18n.translate('budget.dash.reachedLabel', {
        percent: row.percent ?? 0,
        actual: this.money(f.incomeActual, row.node.currency),
        planned: this.money(f.planned ?? 0, row.node.currency),
      });
    }
    return this.i18n.translate('budget.dash.usageLabel', {
      percent: row.percent ?? 0,
      expended: this.money(f.expended, row.node.currency),
      bound: this.money(f.bound, row.node.currency),
      total: this.money(f.available + f.committed, row.node.currency),
    });
  }

  /** The applications of the selected cost centre and its subtree; `null` while loading. */
  readonly apps = signal<readonly BudgetApplication[] | null>(null);
  /** The newest bookings of the same cost centre and year, at most {@link APPS_SHOWN}. Empty
   *  for a reader who may not read the bookings. */
  readonly previewBookings = signal<readonly Expense[]>([]);
  readonly appsError = signal(false);
  private readonly appsKey = new Subject<{ ks: string; fy: string; bookings: boolean }>();

  /** The card lists the bookings too when the reader may read them. */
  readonly itemsTitle = computed(() =>
    this.i18n.translate(this.canSeeBookings() ? 'budget.dash.items' : 'budget.dash.apps'),
  );
  /** The newest applications and bookings first, at most {@link APPS_SHOWN}. The preview
   *  holds the newest of each type, so the newest of both are among them. */
  readonly previewItems = computed<BudgetItem[]>(() =>
    mergeBudgetItems(this.apps() ?? [], this.previewBookings(), true).slice(0, APPS_SHOWN),
  );
  /** The names of the cost centres, for the rows of the list. */
  readonly nodeNames = computed<ReadonlyMap<string, { name: string; incomeIn?: readonly string[] }>>(() => this.nodeById());
  readonly overviewOpen = signal(false);
  readonly overviewMetric = signal<SunburstMetric>('allocated');
  readonly overviewMetrics: readonly SunburstMetric[] = ['allocated', 'available', 'expended'];
  /** Root of the sunburst: the cost centre that is selected now. */
  readonly overviewRoot = computed(() => this.selectedKs());

  /** Subtree sum of a metric. It uses the same calculation as the sunburst. */
  private metricTotal(node: BudgetTreeNode, metric: SunburstMetric): number {
    const valueOf = (n: BudgetTreeNode): number => this.figuresOf(n)[metric];
    const subtree = (n: BudgetTreeNode): number => {
      const children = n.children.reduce((s, c) => s + subtree(c), 0);
      const own = Math.max(0, valueOf(n) - n.children.reduce((s, c) => s + valueOf(c), 0));
      return own + children;
    };
    return subtree(node);
  }

  /** Only metrics WITH data get a tab. */
  readonly visibleOverviewMetrics = computed<SunburstMetric[]>(() => {
    const root = this.overviewRoot();
    if (!root) return [];
    return this.overviewMetrics.filter((m) => this.metricTotal(root, m) > 0);
  });

  /** Selected metric. It falls back to a visible metric when its data is gone. */
  readonly activeOverviewMetric = computed<SunburstMetric>(() => {
    const visible = this.visibleOverviewMetrics();
    const current = this.overviewMetric();
    return visible.includes(current) ? current : (visible[0] ?? 'allocated');
  });

  onOverviewPick(id: string): void {
    this.overviewOpen.set(false);
    this.selectKs(id);
  }

  /**
   * The query params to resolve the selection from.
   *
   * A field rather than `route.snapshot`, because the snapshot is read while the tree
   * and the fiscal years are still arriving: by then the reader may already have been
   * sent somewhere else, and the restore would answer the URL the page opened with
   * instead of the one it is on.
   */
  private urlParams: ParamMap = this.route.snapshot.queryParamMap;

  /** Outstanding fiscal-year requests. See `resolveSelection` and `emptyReason`. */
  private readonly pendingFiscalYears = signal(0);
  /** The round of fiscal-year reads that the counter belongs to. See `load`. */
  private fyRound = 0;

  /**
   * The page shows its skeleton, not the tree, until it knows the year of its figures.
   *
   * Every amount belongs to a fiscal year, and the years arrive after the tree. Without a
   * year every figure reads as zero, so the tree would show 0 € for a round trip and then
   * jump to the real amounts. When every read is in and still no year is selected, the
   * page has nothing to wait for, and `emptyReason` says why.
   */
  /** Depth and name width of the rows the skeleton draws in the tree. */
  readonly skeletonRows: readonly { depth: number; width: number }[] = [
    { depth: 0, width: 55 },
    { depth: 1, width: 70 },
    { depth: 1, width: 50 },
    { depth: 2, width: 60 },
    { depth: 2, width: 45 },
    { depth: 1, width: 65 },
    { depth: 0, width: 50 },
    { depth: 1, width: 60 },
  ];

  /** Name widths (%) of the rows the skeleton draws in the use per child. */
  readonly skeletonUsage: readonly number[] = [55, 70, 48, 40];

  readonly showSkeleton = computed(
    () => this.loading() || (!this.selectedFyId() && this.pendingFiscalYears() > 0),
  );

  /**
   * The query param map is subscribed, because the router keeps this component alive for a
   * query-string-only change; otherwise the URL named one cost centre and the page went on showing
   * another.
   */
  protected readonly previewState = computed<'loading' | 'error' | 'empty' | 'list'>(() =>
    this.apps() === null
      ? 'loading'
      : !this.previewItems().length && this.appsError()
      ? 'error'
      : !this.previewItems().length
      ? 'empty'
      : 'list',
  );

  protected readonly pageState = computed<'error' | 'loading' | 'noFiscalYear' | 'empty' | 'ready'>(() =>
    this.error()
      ? 'error'
      : this.showSkeleton()
      ? 'loading'
      : this.emptyReason() === 'noFiscalYear'
      ? 'noFiscalYear'
      : this.emptyReason()
      ? 'empty'
      : 'ready',
  );

  constructor() {
    this.api.changed.pipe(takeUntilDestroyed()).subscribe(() => this.refreshTree());
    pageItemTitle(() => {
      const ks = this.current();
      return ks?.parentId ? ks.name : null;
    });
    this.appsKey
      .pipe(
        switchMap(({ ks, fy, bookings }) =>
          forkJoin({
            list: this.api.applications(ks as Uuid, fy || undefined),
            bookings: bookings
              ? this.api
                  .listExpenses({
                    budget: ks as Uuid,
                    fiscalYear: (fy || undefined) as Uuid | undefined,
                    sort: 'createdAt',
                    order: 'desc',
                    limit: APPS_SHOWN,
                  })
                  .pipe(map((page) => page.items))
              : of([] as Expense[]),
          }).pipe(
            map(({ list, bookings: items }) => ({ list, items, failed: false })),
            catchError(() => of({ list: [] as BudgetApplication[], items: [] as Expense[], failed: true })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe(({ list, items, failed }) => {
        this.apps.set(list);
        this.previewBookings.set(items);
        this.appsError.set(failed);
      });

    this.load();
    if (this.canManageStructure())
      this.adminApi.listGremienOptions().subscribe({
        next: (list) => this.gremiumOptions.set(list.map((g) => ({ value: g.id, label: g.name }))),
        error: () => this.gremiumOptions.set([]),
      });

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((qp) => {
      this.urlParams = qp;
      this.applyUrlSelection();
    });
  }

  money(value: string | number | null | undefined, currency = 'EUR'): string {
    return formatMoney(value || 0, this.i18n.formatLocale(), { currency });
  }

  /** Whole currency units, for the tree and the charts. */
  moneyShort(value: number, currency = 'EUR'): string {
    return formatMoney(value, this.i18n.formatLocale(), { currency, whole: true });
  }

  /**
   * The fiscal years of every root load in parallel, so one failure does not stop the others. The
   * counter tells "this root has no years" from "its years have not arrived yet".
   *
   * The tree and the years are cached reads, which emit a second time when the fresh answer
   * differs. A root therefore counts once, and only in the newest round: a second tree answer
   * starts a new round, and a late answer of the old one must not count against it.
   *
   * The tree read has a number like each later one: a read for a save of the page before
   * can go out after it and be answered first, and its tree is then the newer one.
   */
  protected load(): void {
    this.loading.set(true);
    this.error.set(false);
    this.treeSent += 1;
    const sent = this.treeSent;
    this.api.tree().subscribe({
      next: (answer) => {
        if (sent >= this.treeShown) this.tree.set(answer);
        this.treeShown = Math.max(sent, this.treeShown);
        const tree = this.tree();
        this.loading.set(false);
        const tops = this.shownTops(tree);
        const round = ++this.fyRound;
        this.pendingFiscalYears.set(tops.length);
        for (const top of tops) {
          let settled = false;
          const settle = (): void => {
            if (settled || round !== this.fyRound) return;
            settled = true;
            this.pendingFiscalYears.update((n) => n - 1);
          };
          this.api.cachedFiscalYears(top.id as Uuid).subscribe({
            next: (fys) => {
              this.fiscalYearsByBudget.update((m) => ({ ...m, [top.id]: fys }));
              settle();
              this.restoreOrDefault(tops);
            },
            error: () => {
              settle();
              this.restoreOrDefault(tops);
            },
          });
        }
        if (tops.length) this.restoreOrDefault(tops);
      },
      error: () => {
        this.error.set(true);
        this.loading.set(false);
      },
    });
  }

  /** The roots the reader sees: an inactive one only with `budget.structure`. */
  private shownTops(tree: readonly BudgetTreeNode[]): readonly BudgetTreeNode[] {
    return this.canManageStructure() ? tree : tree.filter((n) => n.active);
  }

  /** Restore the first selection from the query params. Else take the first root and
   *  its newest fiscal year. */
  private restored = false;
  private restoreOrDefault(tops: readonly BudgetTreeNode[]): void {
    if (this.restored || !tops.length) return;
    const next = this.resolveSelection(tops);
    if (next === null) return;
    this.restored = true;
    this.setSelection(next.budgetId, next.ksId, next.fyId);
  }

  /**
   * Follow the URL after the first restore, so a link into this page works while the
   * reader is already on it.
   *
   * The global search sends a cost centre here as `/budget?costCentre=…`, and the router keeps
   * this component alive for a query-string-only change. `restoreOrDefault` cannot do
   * this job: it is latched, because its OTHER job is to pick a default exactly once
   * while the tree and the fiscal years trickle in.
   */
  private applyUrlSelection(): void {
    const tops = this.shownTops(this.tree());
    const next = this.resolveSelection(tops);
    if (next === null) return;
    if (
      next.budgetId === this.selectedBudgetId() &&
      next.ksId === this.selectedKsId() &&
      next.fyId === this.selectedFyId()
    ) {
      return;
    }
    this.restored = true;
    this.setSelection(next.budgetId, next.ksId, next.fyId);
  }

  /**
   * What the current URL selects, or `null` while the data it names is still arriving.
   *
   * One resolver for both entry points, so a deep link cannot mean one thing on arrival
   * and another when it is followed later.
   *
   * A root that the URL names waits for its years too, so the root of the cost centre does not
   * take its place only because its years landed first.
   * A cost centre of the URL that is not below the chosen root is dropped: the root itself is
   * shown, so the page never names a cost centre beside a budget that is not its own.
   *
   * A search hit is `?costCentre=…` alone, so the root comes from the cost centre itself when the URL does
   * not name one. The choice is latched, so it waits until the years of every root have landed:
   * the default is then the first root of the tree that has a year, and not the root whose
   * years arrived first.
   */
  private resolveSelection(
    tops: readonly BudgetTreeNode[],
  ): { budgetId: string; ksId: string; fyId: string } | null {
    if (!tops.length) return null;
    const withFy = tops.filter((t) => (this.fiscalYearsByBudget()[t.id]?.length ?? 0) > 0);
    if (!withFy.length) return null;
    const qp = this.urlParams;
    const selectable = (id: string | null): boolean =>
      !!id && !!this.nodeById().get(id) && (this.fiscalYearsByBudget()[id]?.length ?? 0) > 0;

    const ks = qp.get('costCentre');
    const qpBudget = qp.get('budget');
    const derived = ks && this.nodeById().get(ks) ? this.rootOf(ks) : null;
    const wanted = selectable(qpBudget) ? qpBudget : selectable(derived) ? derived : null;
    const named = !!qpBudget && !!this.nodeById().get(qpBudget) && !selectable(qpBudget);
    if ((wanted === null || named) && this.pendingFiscalYears() > 0) return null;
    const budgetId = wanted ?? withFy[0].id;

    const fys = this.fiscalYearsByBudget()[budgetId];
    const fy = qp.get('fy');
    return {
      budgetId,
      ksId: ks && derived === budgetId ? ks : budgetId,
      fyId: fy && fys.some((f) => f.id === fy) ? fy : defaultFiscalYearId(fys),
    };
  }

  /** The root a cost centre hangs under. */
  private rootOf(id: string): string | null {
    const map = this.nodeById();
    const node = map.get(id);
    return node ? rootIn(map, node).id : null;
  }

  /** The one place that changes the selection: it opens the path in the tree and loads
   *  the applications of the new cost centre and year. */
  private setSelection(budgetId: string, ksId: string, fyId: string): void {
    const changed = ksId !== this.selectedKsId() || fyId !== this.selectedFyId();
    const yearChanged = budgetId !== this.selectedBudgetId() || fyId !== this.selectedFyId();
    this.selectedBudgetId.set(budgetId);
    this.selectedKsId.set(ksId);
    this.selectedFyId.set(fyId);
    this.allocationDraft.set(null);
    if (yearChanged) this.loadYearPlan();
    if (ksId) this.expandPath(ksId);
    if (changed || this.apps() === null) this.loadApps();
  }

  /** Read the plan of the selected year. Only a budget with the plan switch on has one. */
  private loadYearPlan(): void {
    const top = this.selectedTop();
    const fy = this.selectedFyId();
    if (!top?.planEnabled || !fy) {
      this.yearPlan.set(top ? null : undefined);
      return;
    }
    this.yearPlan.set(undefined);
    this.planApi.plan(top.id, fy as Uuid).subscribe({
      next: (plan) => {
        if (fy !== this.selectedFyId()) return;
        this.yearPlan.set(plan);
        if (!this.selectedKs()) this.setSelection(top.id, top.id, fy);
      },
      error: () => this.yearPlan.set(fy === this.selectedFyId() ? null : this.yearPlan()),
    });
  }

  private treeSent = 0;
  private treeShown = 0;

  /**
   * Read the tree again after a write, without the skeleton of the first load. `select`
   * names the Kostenstelle that the page then shows. The answer of a read that went out
   * before the read on the page is dropped, because it can hold the state before a save.
   * A page that has not taken its budget from the URL yet selects nothing here, because a
   * selection would write the URL without its budget, Kostenstelle and year. A failed read
   * after a refused save says nothing (`quiet`), because the person must read the cause of
   * the refusal, and a phone shows one message at a time.
   */
  refreshTree(select: string | null = null, quiet = false): void {
    this.treeSent += 1;
    const sent = this.treeSent;
    this.api.tree().subscribe({
      next: (tree) => {
        if (sent < this.treeShown) return;
        this.treeShown = sent;
        this.tree.set(tree);
        if (select && this.nodeById().get(select)) this.selectKs(select);
        else if (!this.selectedKs() && this.selectedBudgetId()) this.selectKs(this.selectedBudgetId());
      },
      error: () => quiet || this.toast.show(this.i18n.translate('budget.error'), 'error'),
    });
  }

  /** The dialog created a Kostenstelle: the page shows it. */
  onCreated(created: CostCentreCreated): void {
    this.createOpen.set(false);
    this.refreshTree(created.id);
  }

  /** Delete the Kostenstelle after the confirmation. A refusal shows its reason. */
  deleteNode(): void {
    const node = this.deleteTarget();
    this.deleteTarget.set(null);
    if (!node) return;
    this.api.deleteNode(node.id).subscribe({
      next: () => {
        this.toast.show(this.i18n.translate('budget.tree.toast.deleted'), 'success');
        this.selectedKsId.set(node.parentId ?? this.selectedBudgetId());
        this.refreshTree();
        this.syncUrl();
      },
      error: (err: unknown) =>
        this.toast.show(
          this.i18n.translate(costCentreError(problemCode(err), 'budget.tree.toast.deleteFailed')),
          'error',
        ),
    });
  }

  editAllocation(value: string | null): void {
    this.allocationDraft.set(value ?? '');
  }

  /** The amount of the allocation field: the text a person types, else the saved allocation. */
  readonly allocationValue = computed<string | number>(() => this.allocationDraft() ?? this.figures().allocated);

  /**
   * The allocation field lost the focus: save the typed amount. An empty field saves
   * nothing, and a refused amount goes: the field then shows the saved allocation again.
   */
  saveAllocation(): void {
    const ks = this.current();
    const value = this.allocationDraft();
    this.allocationDraft.set(null);
    if (!ks || value === null || value === '' || Number(value) === this.figures().allocated) return;
    const problem = amountProblem(value);
    if (problem) {
      this.toast.show(
        this.i18n.translate(
          problem === 'negative'
            ? 'budget.plan.error.amountNegative'
            : 'budget.plan.error.amountTooLarge',
        ),
        'error',
      );
      return;
    }
    this.api.setAllocation(ks.id, this.selectedFyId() as Uuid, value).subscribe({
      next: () => {
        this.toast.show(this.i18n.translate('budget.cc.toast.allocated'), 'success');
        this.refreshTree();
      },
      error: (err: unknown) => {
        this.toast.show(
          this.i18n.translate(costCentreError(problemCode(err), 'budget.cc.error.allocation')),
          'error',
        );
        this.refreshTree();
      },
    });
  }

  protected loadApps(): void {
    const ks = this.selectedKsId();
    if (!ks) {
      this.apps.set([]);
      this.previewBookings.set([]);
      return;
    }
    this.apps.set(null);
    this.previewBookings.set([]);
    this.appsError.set(false);
    this.appsKey.next({ ks, fy: this.selectedFyId(), bookings: this.canSeeBookings() });
  }

  private syncUrl(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        budget: this.selectedBudgetId() || null,
        costCentre: this.selectedKsId() || null,
        fy: this.selectedFyId() || null,
      },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  /** Select a cost centre. A node under another root switches the root and keeps the
   *  start year where that root has it, else takes its newest year. */
  selectKs(id: string): void {
    const root = this.rootOf(id) ?? id;
    if (root !== this.selectedBudgetId()) {
      const fys = this.fiscalYearsByBudget()[root] ?? [];
      const fy = this.fyIdFor(root) || defaultFiscalYearId(fys);
      this.setSelection(root, id, fy);
    } else {
      this.setSelection(root, id, this.selectedFyId());
    }
    this.navOpen.set(false);
    this.syncUrl();
  }

  /** Keyboard focus on a tree row scrolls the row into view, clear of the fades. */
  revealRow(event: FocusEvent): void {
    const row = (event.target as HTMLElement | null)?.closest<HTMLElement>('.tn');
    row?.scrollIntoView?.({ block: 'nearest' });
  }

  drillInto(node: BudgetTreeNode): void {
    this.selectKs(node.id);
  }

  /** Pick a fiscal year of the selected root. */
  selectYear(fyId: string): void {
    if (fyId === this.selectedFyId()) return;
    this.setSelection(this.selectedBudgetId(), this.selectedKsId(), fyId);
    this.syncUrl();
  }

  /** "Anträge ansehen": the Anträge of the cost centre and its subtree (spec 001873). */
  openApplications(): void {
    void this.router.navigate(['/applications'], { queryParams: { budget: this.selectedKsId() } });
  }

  /** The action on the structure: the delete of the selected Kostenstelle. */
  private structureItems(): RowMenuSection[] {
    return this.editable()
      ? [{ items: [{ id: 'delete', label: this.i18n.translate('budget.cc.delete'), icon: 'trash', danger: true }] }]
      : [];
  }

  /** The actions of the page, as the "more" menu of a phone. */
  actionSections(): RowMenuSection[] {
    const exportItem: RowMenuItem = {
      id: 'export',
      label: this.i18n.translate('budget.dash.export'),
      icon: 'download',
    };
    const bookingsItem: RowMenuItem = {
      id: 'bookings',
      label: this.i18n.translate('budget.usage.viewExpenses'),
      icon: 'receipt',
    };
    const items: RowMenuItem[] = [
      ...(this.canExport() ? [exportItem] : []),
      ...(this.canSeeBookings() ? [bookingsItem] : []),
    ];
    return [{ items }, ...this.structureItems()];
  }

  /** The ⋮ menu of the head on a wide screen: the same actions, the export among them (spec github.com/STUPA-MAKERS/ui-kit:001812). */
  moreSections(): RowMenuSection[] {
    return this.actionSections().filter((section) => section.items.length);
  }

  onAction(item: RowMenuItem): void {
    if (item.id === 'export') this.onExport();
    else if (item.id === 'bookings') this.openBookings();
    else if (item.id === 'delete') this.deleteTarget.set(this.current());
  }

  /**
   * "Buchungen ansehen": the bookings of the cost centre and its subtree in the selected
   * Haushaltsjahr (spec 001872).
   */
  openBookings(): void {
    void this.router.navigate(['/expenses'], {
      queryParams: { budget: this.selectedKsId(), fiscalYear: this.selectedFyId() || null },
    });
  }

  onExport(): void {
    exportDownload(
      this.exporting,
      () =>
        this.api.exportXlsx({
          node: this.selectedKsId() || undefined,
          fiscalYear: this.selectedFyId() || undefined,
        }),
      'budget.xlsx',
      () => this.toast.show(this.i18n.translate('budget.dash.exportError'), 'error'),
    );
  }
}

/** The allocation view as numbers. Money is a string on the wire. */
function toFigures(a: BudgetAllocationView): Figures {
  return {
    allocated: Number(a.allocated),
    requested: Number(a.requested),
    bound: Number(a.bound),
    expended: Number(a.expended),
    income: Number(a.income),
    committed: Number(a.committed),
    available: Number(a.available),
    incomeActual: Number(a.incomeActual ?? 0),
    planned: a.planned == null ? null : Number(a.planned),
  };
}

/** The node is on the income side in the fiscal year: its Titel is income in the plan in
 *  force (spec 000853, 001030). */
export function isIncome(node: BudgetTreeNode, fiscalYearId: string): boolean {
  return !!fiscalYearId && !!node.incomeIn?.includes(fiscalYearId);
}

/** A node below the given one is on the income side in the fiscal year. */
function hasIncomeBelow(node: BudgetTreeNode, fiscalYearId: string): boolean {
  return node.children.some((c) => isIncome(c, fiscalYearId) || hasIncomeBelow(c, fiscalYearId));
}

/** The reached part of an income Ansatz in percent, `null` without an Ansatz (spec 001263). */
export function reached(f: Figures): number | null {
  const planned = f.planned ?? 0;
  return planned > 0 ? Math.round((f.incomeActual / planned) * 100) : null;
}

/** The label of the deviation of an income: Mehr- or Mindereinnahmen by its sign. */
export function deviationKey(diff: number): TranslationKey {
  if (diff > 0.005) return 'budget.dash.fig.surplus';
  if (diff < -0.005) return 'budget.dash.fig.shortfall';
  return 'budget.dash.fig.deviation';
}

/** Utilisation in percent: committed / (allocated + income), where allocated + income =
 *  available + committed. `null` when there is nothing to use. */
export function utilisation(f: Figures): number | null {
  const total = f.available + f.committed;
  return total > 0 ? Math.round((f.committed / total) * 100) : null;
}

/** Every node of a forest, each before its subtree. */
function flattenTree(nodes: readonly BudgetTreeNode[]): readonly BudgetTreeNode[] {
  return nodes.flatMap((n) => [n, ...flattenTree(n.children)]);
}

/** The path from the root down to `node`, empty without a node. */
function pathTo(
  map: ReadonlyMap<string, BudgetTreeNode>,
  node: BudgetTreeNode | null,
): readonly BudgetTreeNode[] {
  const parent = node?.parentId ? (map.get(node.parentId) ?? null) : null;
  return node ? [...pathTo(map, parent), node] : [];
}

/** The topmost ancestor of `node` in `map`, or `node` itself when its parent is missing. */
function rootIn(map: ReadonlyMap<string, BudgetTreeNode>, node: BudgetTreeNode): BudgetTreeNode {
  const parent = node.parentId ? map.get(node.parentId) : undefined;
  return parent ? rootIn(map, parent) : node;
}

/** The ids of the nodes of a subtree that match, or that have a match below them. */
function hitIds(n: BudgetTreeNode, matches: (n: BudgetTreeNode) => boolean): readonly string[] {
  const below = n.children.flatMap((c) => hitIds(c, matches));
  return matches(n) || below.length > 0 ? [n.id, ...below] : below;
}
