import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  afterNextRender,
  booleanAttribute,
  type AfterRenderRef,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import {
  anchorOutOfView,
  ErrorTextComponent,
  IconComponent,
  type IconName,
  MEDIA,
  mediaQuery,
  placeAtField,
  showInTopLayer,
  LayerSheetComponent,
  watchAnchoredPopover,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { simplifyPathKey } from '@shared/budget-path';
import { nodeColors } from '../budget-color.util';
import type { BudgetTreeNode } from '../budget-tree.api';
import { pickable, withDescendants, withoutIncome } from '../cost-centre/cost-centre.util';
import { formatMoney } from '@shared/format-money';
import { type CostCentreFigures, costCentreFigures, findBudgetNode } from '../expense-display.util';

let nextId = 0;

/** Space between the list and the edge of the viewport, in px. */
const EDGE = 8;
/** Space between the field and the list, in px. */
const GAP = 4;
/** The popover is never higher than this, in px (30rem). */
const MAX_HEIGHT = 480;
/** The popover is at least this wide, in px, so the free amounts fit beside the names. */
const MIN_WIDTH = 520;

/** The name of a cost centre, cut in three around the first hit of the search. */
interface NameParts {
  readonly before: string;
  readonly hit: string;
  readonly after: string;
}

/** One cost centre in the list. */
export interface CostCentreChoice {
  readonly id: string;
  readonly key: string;
  readonly name: NameParts;
  readonly color: string | null;
  /** 0 for a top-level budget (the head of its group), else the depth below it. */
  readonly depth: number;
  /** "2.750,00 € frei" or for an income node "Ist 120,00 € von 500,00 €"; null when the
   *  tree has no figures for the fiscal year. */
  readonly free: string | null;
  readonly negative: boolean;
  /** The index among the choices: the keyboard moves over it. */
  readonly index: number;
  /** The node has Kostenstellen below it and `leavesOnly` is on: it shows, but cannot be
   *  picked (spec 001031, 001032). */
  readonly disabled: boolean;
}

/** One line of a group: a choice, or the path of the choices below it (while searching). */
export type CostCentreLine =
  | { readonly kind: 'choice'; readonly choice: CostCentreChoice }
  | { readonly kind: 'trail'; readonly text: string };

/** The choices of one top-level budget. */
export interface CostCentreGroup {
  readonly head: CostCentreChoice;
  readonly lines: readonly CostCentreLine[];
}

/**
 * The cost-centre field of the finance forms.
 *
 * The closed field is a filled field like `app-select`: the label, then the swatch, the
 * name and the path key of the pick in mono. The whole field opens the list. The list
 * has a search and the cost centres grouped by their top-level budget; each row shows
 * the swatch, the key, the name (the hit of the search marked) and the free amount of
 * the fiscal year (negative in the error colour). While a search runs, a line with the
 * path names the parents of the hits below it.
 *
 * - Desktop: a popover under the field, in the top layer. Phone: the shared bottom sheet.
 *   The search stays in place; only the list scrolls, in the popover and in the sheet.
 * - `allLabel` puts an extra choice with the value `''` on top of the list (for example
 *   "Alle" in a filter, "Keine" for an application). The field then names it when no cost
 *   centre is picked. An id that the tree does not hold shows as `unknownLabel`.
 * - `variant="chip"`: the trigger is a filter chip (the look of `app-filter-select`):
 *   the icon, the label and a chevron; with a pick a check mark and the name of the pick.
 * - The fiscal year of the free amount: `fiscalYearId` where the cost centre has it, else
 *   the year of its top-level budget in `fiscalYears`, else the only year it has.
 * - `invalid`: the field shows the error state; the caller puts the error text below it.
 *   `error` shows the state and the text below the field; `hint` shows a muted line there.
 * - Keyboard: the search keeps the focus; Arrow Down/Up, Home and End move the active
 *   row (`aria-activedescendant`), Enter picks it, Escape closes and returns to the
 *   field.
 *
 * On desktop the list is a popover in the top layer, so no pane or scrolling container clips it.
 */
@Component({
  selector: 'app-cost-centre-select',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SheetBodyDirective,
    ErrorTextComponent,
    IconComponent,
    NgTemplateOutlet,
    LayerSheetComponent,
    TranslatePipe,
  ],
  templateUrl: './cost-centre-select.component.html',
  styleUrl: './cost-centre-select.component.scss',
  host: {
    '[class.ccs--card]': "variant() === 'card'",
    '[class.ccs--chip]': "variant() === 'chip'",
  },
})
export class CostCentreSelectComponent {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);
  private readonly i18n = inject(I18nService);

  readonly nodes = input<readonly BudgetTreeNode[]>([]);
  /** The id of the picked cost centre, or ''. */
  readonly value = input('');
  readonly label = input.required<string>();
  /** The language of the label when it is not the UI language (app spec 000523). */
  readonly textLang = input<string | null>(null);
  readonly placeholder = input('');
  readonly required = input(false, { transform: booleanAttribute });
  /** The field shows the error state (a form field with an error below it). */
  readonly invalid = input(false, { transform: booleanAttribute });
  /** A line below the field, for example how a stored cost centre applies (spec 003287). */
  readonly hint = input('');
  /** An error below the field; the field shows the error state with it. */
  readonly error = input('');
  /** The fiscal year of the form. */
  readonly fiscalYearId = input('');
  /** The fiscal year per top-level budget, for the budgets the form has no year of. */
  readonly fiscalYears = input<ReadonlyMap<string, string>>(new Map());
  /** Offer no Kostenstelle that is income in `fiscalYearId`: the picker of an Antrag
   *  (spec 001030). */
  readonly expenseOnly = input(false, { transform: booleanAttribute });
  /** Only a node without an active Kostenstelle below it can be picked; the others show
   *  as not available: the picker of an Antrag and of a booking (spec 001031, 001032). */
  readonly leavesOnly = input(false, { transform: booleanAttribute });
  /** The text when the tree has no cost centre. */
  readonly emptyLabel = input('');
  /** The extra top choice with the value `''`, or '' for none. */
  readonly allLabel = input('');
  /** The name of a picked id that the tree does not hold. */
  readonly unknownLabel = input('');
  /**
   * `field`: a filled field like `app-select`. `card`: a larger card (a leg of a
   * transfer): the name on its own line, the path key below it, then the projected
   * content (for example the free amount after the transfer); no chevron. `chip`: a
   * filter chip.
   */
  readonly variant = input<'field' | 'card' | 'chip'>('field');
  /** The icon of the chip while nothing is picked. */
  readonly icon = input<IconName>('pie');
  /** An id for the field button, for a label outside. */
  readonly id = input(`cc-select-${nextId++}`);

  readonly picked = output<string>();
  /** The list opened. */
  readonly opened = output<void>();

  protected readonly phone = mediaQuery(MEDIA.phone);
  protected readonly open = signal(false);
  protected readonly popoverOpen = computed(() => this.open() && !this.phone());
  protected readonly sheetOpen = computed(() => this.open() && this.phone());
  /**
   * The layer of the phone sheet is in the DOM. It stays after a closing until the sheet
   * has slid out (`shown` of the sheet turns false), because a layer that goes with the
   * closing takes the sheet with it before its leave animation runs.
   */
  protected readonly sheetMounted = signal(false);
  protected readonly query = signal('');
  protected readonly active = signal(-1);
  protected readonly placed = signal(false);
  protected readonly position = signal({ top: 0, left: 0, width: 0, maxHeight: MAX_HEIGHT });

  protected readonly listId = computed(() => `${this.id()}-list`);
  protected readonly msgId = computed(() => `${this.id()}-msg`);
  protected readonly searchId = computed(() => `${this.id()}-search`);
  /** The list is open on a desktop: the field itself is the search, a chip keeps the search row (spec github.com/STUPA-MAKERS/ui-kit:003288). */
  protected readonly searchInField = computed(() => this.popoverOpen() && this.variant() !== 'chip');
  protected readonly labelId = computed(() => `${this.id()}-label`);

  private readonly colors = computed(() => nodeColors([...this.nodes()]));

  /** The picked cost centre, the top choice, an unknown id, or null. */
  protected readonly pick = computed(() => {
    const id = this.value();
    if (!id) return this.allLabel() ? { name: this.allLabel(), code: '', color: null } : null;
    const node = findBudgetNode(this.nodes(), id);
    if (!node) return this.unknownLabel() ? { name: this.unknownLabel(), code: '', color: null } : null;
    return {
      name: node.name,
      code: simplifyPathKey(node.pathKey),
      color: this.colors().get(node.id) ?? null,
    };
  });

  /** The text of the chip: the name of the pick, else the label. */
  protected readonly chipText = computed(() => (this.value() ? this.pick()?.name : '') || this.label());

  /** The extra top choice, while no search runs. */
  protected readonly allChoice = computed<CostCentreChoice | null>(() =>
    this.allLabel() && !this.query().trim()
      ? {
          id: '',
          key: '',
          name: { before: this.allLabel(), hit: '', after: '' },
          color: null,
          depth: 0,
          free: null,
          negative: false,
          index: 0,
          disabled: false,
        }
      : null,
  );

  /**
   * The cost centres of the list: no inactive one, and for a fiscal year with a plan in
   * force only the cost centres of that plan or with a booking or an application in it.
   * With `expenseOnly` no cost centre that is income in the fiscal year. The field still
   * names a pick that the list no longer offers.
   */
  private readonly offered = computed(() => {
    const nodes = this.expenseOnly()
      ? withoutIncome(this.nodes(), this.fiscalYearId())
      : this.nodes();
    return pickable(nodes, (top) => [this.fiscalYearId(), this.fiscalYears().get(top.id) ?? '']);
  });

  /**
   * The nodes with a Kostenstelle below them in the list as offered: for a fiscal year with
   * a plan in force a Kostenstelle that only the plan of another year holds does not count
   * (spec 001031).
   */
  private readonly parents = computed(
    () =>
      new Set(
        this.offered()
          .flatMap(withDescendants)
          .filter((n) => (n.children ?? []).length > 0)
          .map((n) => n.id),
      ),
  );

  /** The groups of the list: every top-level budget with a hit, its choices below. */
  protected readonly groups = computed<readonly CostCentreGroup[]>(() => {
    const q = this.query().trim().toLocaleLowerCase();
    const start = { groups: [] as readonly CostCentreGroup[], next: this.allChoice() ? 1 : 0 };
    return this.offered().reduce((acc, top) => {
      const group = this.group(top, q, acc.next);
      return group
        ? { groups: [...acc.groups, group], next: acc.next + 1 + choiceCount(group) }
        : acc;
    }, start).groups;
  });

  /**
   * The group of one top-level budget, its head at `index` and its choices after it, or
   * `null` when a search runs and nothing in it matches.
   */
  private group(top: BudgetTreeNode, q: string, index: number): CostCentreGroup | null {
    const entries = treeEntries(top.children ?? [], 1, []);
    const hits = q ? entries.filter((e) => this.matches(e.node, q)) : entries;
    const lines = hits.flatMap((e, i): readonly CostCentreLine[] => {
      const lastParent = i > 0 ? hits[i - 1].node.parentId : null;
      const trail: readonly CostCentreLine[] =
        q && e.node.parentId !== lastParent && e.trail.length
          ? [{ kind: 'trail', text: e.trail.map((t) => `${t.key} ${t.name}`).join(' › ') }]
          : [];
      const choice = this.choice(e.node, top, q ? 1 : e.depth, q, index + 1 + i);
      return [...trail, { kind: 'choice', choice }];
    });
    if (q && !lines.length && !this.matches(top, q)) return null;
    return { head: this.choice(top, top, 0, q, index), lines };
  }

  /** Every choice in the order of the list. */
  private readonly choices = computed<readonly CostCentreChoice[]>(() => {
    const all = this.allChoice();
    return [
      ...(all ? [all] : []),
      ...this.groups().flatMap((g) => [
        g.head,
        ...g.lines.flatMap((l) => (l.kind === 'choice' ? [l.choice] : [])),
      ]),
    ];
  });

  protected readonly activeId = computed(() => {
    const c = this.choices()[this.active()];
    return this.open() && c ? this.optionId(c) : null;
  });

  private readonly trigger = viewChild.required<ElementRef<HTMLButtonElement>>('trigger');
  private readonly menu = viewChild<ElementRef<HTMLElement>>('menu');
  private readonly sheet = viewChild(LayerSheetComponent);
  private timer: ReturnType<typeof setTimeout> | null = null;
  private rendered: AfterRenderRef | null = null;

  /** A resize across the phone limit swaps the popover and the sheet, so the list closes. */
  constructor() {
    effect(() => {
      this.phone();
      untracked(() => this.close(false));
    });
    effect(() => {
      const sheet = this.sheet();
      if (sheet && !sheet.shown() && !this.sheetOpen()) untracked(() => this.sheetMounted.set(false));
    });
    watchAnchoredPopover({
      isOpen: () => this.popoverOpen(),
      inside: () => [this.host.nativeElement, this.menu()?.nativeElement],
      ownScroll: () => this.menu()?.nativeElement,
      close: () => this.close(false),
      follow: () => this.follow(),
    });
    inject(DestroyRef).onDestroy(() => this.clearTimer());
  }

  protected optionId(c: CostCentreChoice): string {
    return `${this.id()}-opt-${c.index}`;
  }

  protected toggle(): void {
    if (this.open()) this.close(true);
    else this.show();
  }

  protected onTriggerKey(event: KeyboardEvent): void {
    if (this.open()) return;
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      this.show();
    }
  }

  protected onSearch(value: string): void {
    this.query.set(value);
    const first =
      this.choices().find((c) => c.depth > 0 && !c.disabled) ??
      this.choices().find((c) => !c.disabled);
    this.active.set(value.trim() && first ? first.index : this.startIndex());
  }

  /**
   * Keys in the search field: move in the list, pick, close.
   *
   * The field takes the Escape, so the form or the sheet around it stays open.
   */
  protected onListKey(event: KeyboardEvent): void {
    const count = this.choices().length;
    const i = this.active();
    switch (event.key) {
      case 'ArrowDown':
        event.preventDefault();
        this.moveTo(this.pickableFrom(Math.min(i + 1, count - 1), 1, i));
        return;
      case 'ArrowUp':
        event.preventDefault();
        this.moveTo(this.pickableFrom(Math.max(i - 1, 0), -1, i));
        return;
      case 'Home':
        if (event.ctrlKey) {
          event.preventDefault();
          this.moveTo(this.pickableFrom(0, 1, i));
        }
        return;
      case 'End':
        if (event.ctrlKey) {
          event.preventDefault();
          this.moveTo(this.pickableFrom(count - 1, -1, i));
        }
        return;
      case 'Enter': {
        event.preventDefault();
        const c = this.choices()[i];
        if (c) this.choose(c);
        return;
      }
      case 'Escape':
        event.preventDefault();
        event.stopPropagation();
        this.close(true);
        return;
      case 'Tab':
        if (!this.phone()) this.close(false);
        return;
    }
  }

  protected choose(c: CostCentreChoice): void {
    if (c.disabled) return;
    if (c.id !== this.value()) this.picked.emit(c.id);
    this.close(true);
  }

  protected hover(c: CostCentreChoice): void {
    if (!c.disabled && this.active() !== c.index) this.active.set(c.index);
  }

  protected onSheetOpen(open: boolean): void {
    if (!open) this.close(false);
  }

  private matches(n: BudgetTreeNode, q: string): boolean {
    return (
      n.name.toLocaleLowerCase().includes(q) ||
      n.key.toLocaleLowerCase().includes(q) ||
      n.pathKey.toLocaleLowerCase().includes(q)
    );
  }

  private choice(
    n: BudgetTreeNode,
    top: BudgetTreeNode,
    depth: number,
    q: string,
    index: number,
  ): CostCentreChoice {
    const at = q ? n.name.toLocaleLowerCase().indexOf(q) : -1;
    const name: NameParts =
      at >= 0
        ? {
            before: n.name.slice(0, at),
            hit: n.name.slice(at, at + q.length),
            after: n.name.slice(at + q.length),
          }
        : { before: n.name, hit: '', after: '' };
    const f = this.figuresOf(n, top);
    return {
      id: n.id,
      key: n.key,
      name,
      color: this.colors().get(n.id) ?? null,
      depth,
      free: f ? this.amountText(f) : null,
      negative: !!f && !f.income && f.available < 0,
      index,
      disabled: this.leavesOnly() && this.parents().has(n.id),
    };
  }

  /**
   * The amount of a row: the free amount, or for an income node its Ist and Ansatz
   * (spec 003386).
   */
  private amountText(f: CostCentreFigures): string {
    const money = (v: number): string => formatMoney(v, this.i18n.formatLocale());
    if (!f.income) return this.i18n.translate('expenses.field.costCentreFree', { amount: money(f.available) });
    return f.planned === null
      ? this.i18n.translate('expenses.field.costCentreActual', { actual: money(f.incomeActual) })
      : this.i18n.translate('expenses.field.costCentreActualOf', {
          actual: money(f.incomeActual),
          planned: money(f.planned),
        });
  }

  /** The figures of a cost centre in the fiscal year of the form, or null. */
  private figuresOf(n: BudgetTreeNode, top: BudgetTreeNode): CostCentreFigures | null {
    const own = this.fiscalYearId();
    const years = n.byFiscalYear ?? [];
    const fy =
      (own && years.some((f) => f.fiscalYearId === own) ? own : '') ||
      this.fiscalYears().get(top.id) ||
      ((top.byFiscalYear ?? []).length === 1 ? top.byFiscalYear[0].fiscalYearId : '');
    return fy ? costCentreFigures(n, fy) : null;
  }

  private startIndex(): number {
    const hit = this.choices().find((c) => c.id === this.value() && !c.disabled);
    return hit ? hit.index : (this.choices().find((c) => !c.disabled)?.index ?? -1);
  }

  /**
   * The first choice from `start` in the direction `step` that can be picked, else
   * `fallback`: the keyboard skips a node that is not available (spec 001031).
   */
  private pickableFrom(start: number, step: 1 | -1, fallback: number): number {
    const list = this.choices();
    const hit = (step > 0 ? list.slice(start) : list.slice(0, start + 1).reverse()).find(
      (c) => !c.disabled,
    );
    return hit ? hit.index : fallback;
  }

  private moveTo(index: number): void {
    if (index < 0) return;
    this.active.set(index);
    this.reveal();
  }

  /**
   * Open the list. On desktop the search takes the focus once it is visible, because the
   * menu is `visibility: hidden` until `placed` renders and a hidden input takes no focus.
   */
  private show(): void {
    this.opened.emit();
    this.query.set('');
    this.active.set(this.startIndex());
    this.open.set(true);
    if (this.phone()) {
      this.sheetMounted.set(true);
      this.afterRender(() => {
        this.later(() => this.reveal());
      });
      return;
    }
    this.placed.set(false);
    this.afterRender(() => {
      const menu = this.menu()?.nativeElement;
      if (!menu) return;
      showInTopLayer(menu);
      this.place(menu);
      this.placed.set(true);
      this.afterRender(() => {
        this.focusWhenShown(menu);
        this.reveal();
      });
    });
  }

  /**
   * Focus the search of the menu once it is visible. It inherits the visibility of the menu
   * through a transition, which still runs for a moment with reduced motion
   * (`transition-duration: 0.01ms`), so this waits for the input itself (at most 10 frames).
   */
  private focusWhenShown(menu: HTMLElement, frames = 10): void {
    const input = document.getElementById(this.searchId());
    if (!input || !this.open()) return;
    if (getComputedStyle(input).visibility === 'visible' || frames <= 0) {
      input.focus();
      return;
    }
    requestAnimationFrame(() => this.focusWhenShown(menu, frames - 1));
  }

  private close(returnFocus: boolean): void {
    if (!this.open()) return;
    this.open.set(false);
    this.placed.set(false);
    this.active.set(-1);
    this.clearTimer();
    if (returnFocus) this.trigger().nativeElement.focus();
  }

  private reveal(): void {
    const id = this.activeId();
    const el = id ? document.getElementById(id) : null;
    if (el && typeof el.scrollIntoView === 'function') el.scrollIntoView({ block: 'nearest' });
  }

  /**
   * Under the field (above it when the room below is too small), inside the viewport.
   *
   * The list takes the width of its field before it is measured, because the names wrap in
   * a narrower list: a height measured there sends the list above the field for no reason.
   */
  private place(menu: HTMLElement): void {
    const field = this.trigger().nativeElement.getBoundingClientRect();
    const width = Math.min(Math.max(field.width, MIN_WIDTH), window.innerWidth - 2 * EDGE);
    menu.style.setProperty('width', `${width}px`);
    this.position.set(
      placeAtField(field, menu.scrollHeight, {
        gap: GAP,
        edge: EDGE,
        maxHeight: MAX_HEIGHT,
        minWidth: MIN_WIDTH,
      }),
    );
  }

  /** The page scrolled or resized: keep the list at its field; close it when it leaves. */
  private follow(): void {
    if (anchorOutOfView(this.trigger().nativeElement.getBoundingClientRect())) {
      this.close(false);
      return;
    }
    const menu = this.menu()?.nativeElement;
    if (menu) this.place(menu);
  }

  private later(fn: () => void): void {
    this.clearTimer();
    this.timer = setTimeout(() => {
      this.timer = null;
      fn();
    });
  }

  /**
   * Run `fn` after the next render, when the list that `open` adds is in the DOM. A timer
   * from the click handler is not enough: with event coalescing the change detection of
   * the click runs after that timer, so the timer finds no list and the list stays shut.
   */
  private afterRender(fn: () => void): void {
    this.clearTimer();
    this.rendered = afterNextRender(
      () => {
        this.rendered = null;
        fn();
      },
      { injector: this.injector },
    );
  }

  private clearTimer(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    this.rendered?.destroy();
    this.rendered = null;
  }
}

/** A node of the tree below a top-level budget, with its depth and its ancestors. */
interface TreeEntry {
  readonly node: BudgetTreeNode;
  readonly depth: number;
  readonly trail: readonly BudgetTreeNode[];
}

/** Every node of `list` and below, in the order of the list, each before its children. */
function treeEntries(
  list: readonly BudgetTreeNode[],
  depth: number,
  trail: readonly BudgetTreeNode[],
): readonly TreeEntry[] {
  return list.flatMap((node) => [
    { node, depth, trail },
    ...treeEntries(node.children ?? [], depth + 1, [...trail, node]),
  ]);
}

/** The number of choices below the head of a group. */
function choiceCount(group: CostCentreGroup): number {
  return group.lines.filter((l) => l.kind === 'choice').length;
}
