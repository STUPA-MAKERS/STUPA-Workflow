import { ChangeDetectionStrategy, Component, signal } from '@angular/core';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { BudgetAllocationView, BudgetTreeNode } from '../budget-tree.api';
import { CostCentreSelectComponent } from './cost-centre-select.component';

const FIG = (fiscalYearId: string, available: string): BudgetAllocationView => ({
  fiscalYearId,
  allocated: '0',
  bound: '0',
  expended: '0',
  income: '0',
  committed: '0',
  requested: '0',
  available,
});

const NODE = (
  id: string,
  parentId: string | null,
  key: string,
  pathKey: string,
  name: string,
  extra: Partial<BudgetTreeNode> = {},
): BudgetTreeNode => ({
  id,
  parentId,
  gremiumId: null,
  key,
  pathKey,
  name,
  currency: 'EUR',
  active: true,
  color: null,
  viewGremiumId: null,
  fiscalStartMonth: 1,
  fiscalStartDay: 1,
  byFiscalYear: [],
  children: [],
  ...extra,
});

const TREE: BudgetTreeNode[] = [
  NODE('vsm', null, 'VSM', 'VSM', 'VS-Mittel', {
    color: '#4a86d8',
    byFiscalYear: [FIG('fy-v', '9000')],
    children: [
      NODE('p6', 'vsm', '6', 'VSM-6', 'Personalausgaben', {
        byFiscalYear: [FIG('fy-v', '4000')],
        children: [
          NODE('p60', 'p6', '60', 'VSM-6-60', 'Personal', {
            children: [
              NODE('erst', 'p60', '120', 'VSM-6-60-120', 'Erstsemesterparty', {
                color: '#7c4dd8',
                byFiscalYear: [FIG('fy-v', '2750'), FIG('fy-old', '10')],
              }),
              NODE('woche', 'p60', '121', 'VSM-6-60-121', 'Erstsemesterwoche', {
                byFiscalYear: [FIG('fy-v', '980')],
              }),
            ],
          }),
        ],
      }),
    ],
  }),
  NODE('qsm', null, 'QSM', 'QSM', 'QS-Mittel', {
    byFiscalYear: [FIG('fy-q', '500'), FIG('fy-q2', '1')],
    children: [
      NODE('tut', 'qsm', '310', 'QSM-310', 'Ersti-Tutorien', {
        byFiscalYear: [FIG('fy-q', '-120')],
      }),
    ],
  }),
];

@Component({
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: true,
  imports: [CostCentreSelectComponent],
  template: `
    <app-cost-centre-select
      label="Kostenstelle"
      placeholder="Kostenstelle wählen …"
      emptyLabel="Keine Kostenstellen sichtbar."
      [required]="true"
      [nodes]="nodes()"
      [value]="value()"
      [fiscalYearId]="fy()"
      [fiscalYears]="years()"
      [expenseOnly]="expense()"
      [leavesOnly]="leaves()"
      [hint]="hint()"
      [error]="error()"
      (picked)="value.set($event); picks.push($event)"
      (opened)="opens = opens + 1"
    />
    <button type="button">Draußen</button>
  `,
})
class Host {
  readonly nodes = signal<BudgetTreeNode[]>(TREE);
  readonly value = signal('');
  readonly fy = signal('');
  readonly expense = signal(false);
  readonly leaves = signal(false);
  readonly hint = signal('');
  readonly error = signal('');
  readonly years = signal<ReadonlyMap<string, string>>(new Map([['qsm', 'fy-q']]));
  readonly picks: string[] = [];
  opens = 0;
}

function setPhone(matches: boolean): void {
  window.matchMedia = ((query: string) => ({
    matches: matches && query.includes('max-width'),
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  })) as unknown as typeof window.matchMedia;
}

async function setup(init: (h: Host) => void = () => undefined) {
  const view = await render(Host);
  init(view.fixture.componentInstance);
  view.fixture.detectChanges();
  const tick = async () => {
    await new Promise((r) => setTimeout(r));
    await new Promise((r) => setTimeout(r));
    view.fixture.detectChanges();
  };
  // The field: while the list is open on a desktop it hides behind its search (spec github.com/STUPA-MAKERS/ui-kit:003288).
  const field = () => document.querySelector<HTMLElement>('button[data-cc-trigger]')!;
  return { view, host: view.fixture.componentInstance, field, tick, user: userEvent.setup() };
}

describe('CostCentreSelectComponent', () => {
  const realMatchMedia = window.matchMedia;
  beforeEach(() => setPhone(false));
  afterEach(() => {
    window.matchMedia = realMatchMedia;
  });

  it('(spec 000822) (spec 000834): offers no inactive Kostenstelle and, in a planned year, only those of the plan or in use', async () => {
    const used = { ...FIG('fy-v', '0'), expended: '5' };
    const tree = [
      NODE('vsm', null, 'VSM', 'VSM', 'VS-Mittel', {
        plannedIn: ['fy-v'],
        children: [
          NODE('in', 'vsm', '1', 'VSM-1', 'Im Plan', { plannedIn: ['fy-v'] }),
          NODE('out', 'vsm', '2', 'VSM-2', 'Nicht im Plan'),
          NODE('used', 'vsm', '3', 'VSM-3', 'Mit Buchung', { byFiscalYear: [used] }),
          NODE('off', 'vsm', '4', 'VSM-4', 'Stillgelegt', { plannedIn: ['fy-v'], active: false }),
        ],
      }),
      NODE('qsm', null, 'QSM', 'QSM', 'QS-Mittel', { children: [NODE('q1', 'qsm', '1', 'QSM-1', 'Frei'), NODE('q2', 'qsm', '2', 'QSM-2', 'Aus', { active: false })] }),
    ];
    const names = () => screen.getAllByRole('option').map((o) => o.querySelector('.ccs__optName')?.textContent?.trim() ?? o.textContent?.trim());
    const { field, tick, user, host } = await setup((h) => {
      h.nodes.set(tree);
      h.fy.set('fy-v');
    });
    await user.click(field());
    await tick();
    const shown = names().join('|');
    for (const name of ['Im Plan', 'Mit Buchung', 'Frei']) expect(shown).toContain(name);
    for (const name of ['Nicht im Plan', 'Stillgelegt', 'Aus']) expect(shown).not.toContain(name);
    await user.keyboard('{Escape}');
    host.fy.set('fy-other');
    await tick();
    await user.click(field());
    await tick();
    expect(names().join('|')).toContain('Nicht im Plan');
    expect(names().join('|')).not.toContain('Stillgelegt');
  });

  it('(spec 001030): offers no income Kostenstelle of the year for an Antrag', async () => {
    const tree = [
      NODE('vsm', null, 'VSM', 'VSM', 'VS-Mittel', {
        children: [
          NODE('inc', 'vsm', '1', 'VSM-1', 'Beiträge', { incomeIn: ['fy-v'] }),
          NODE('exp', 'vsm', '8', 'VSM-8', 'Zuschüsse'),
        ],
      }),
    ];
    const names = () => screen.getAllByRole('option').map((o) => o.textContent ?? '').join('|');
    const { field, tick, user, host } = await setup((h) => {
      h.nodes.set(tree);
      h.fy.set('fy-v');
    });
    await user.click(field());
    await tick();
    expect(names()).toContain('Beiträge');
    await user.keyboard('{Escape}');
    host.expense.set(true);
    await tick();
    await user.click(field());
    await tick();
    expect(names()).not.toContain('Beiträge');
    expect(names()).toContain('Zuschüsse');
  });

  it('(spec 001031) (spec 001032): shows a node with Kostenstellen below it as not choosable', async () => {
    const tree = [
      NODE('vsm', null, 'VSM', 'VSM', 'VS-Mittel', {
        children: [
          NODE('t8', 'vsm', '8', 'VSM-8', 'Zuschüsse', {
            children: [NODE('fs', 't8', '1', 'VSM-8-1', 'Fachschaften')],
          }),
          NODE('t9', 'vsm', '9', 'VSM-9', 'Sonstiges'),
        ],
      }),
    ];
    const option = (name: string) => screen.getByRole('option', { name: new RegExp(name) });
    const { field, tick, user, host } = await setup((h) => {
      h.nodes.set(tree);
      h.leaves.set(true);
    });
    await user.click(field());
    await tick();
    expect(option('VS-Mittel').getAttribute('aria-disabled')).toBe('true');
    expect(option('Zuschüsse').getAttribute('aria-disabled')).toBe('true');
    expect(option('Fachschaften').getAttribute('aria-disabled')).toBeNull();
    await user.click(option('Zuschüsse'));
    expect(host.picks).toEqual([]);
    await user.keyboard('{ArrowDown}{Enter}');
    expect(host.picks).toEqual(['t9']);
  });

  it('(spec 001031): a Kostenstelle that only another year plans leaves its Titel choosable', async () => {
    const tree = [
      NODE('vsm', null, 'VSM', 'VSM', 'VS-Mittel', {
        plannedIn: ['fy-v'],
        children: [
          NODE('t3', 'vsm', '3', 'VSM-3', 'Einnahmen', {
            plannedIn: ['fy-v'],
            children: [NODE('g359', 't3', '59', 'VSM-359', 'Entnahmen', { plannedIn: ['fy-next'] })],
          }),
        ],
      }),
    ];
    const option = (name: string) => screen.getByRole('option', { name: new RegExp(name) });
    const { field, tick, user, host } = await setup((h) => {
      h.nodes.set(tree);
      h.leaves.set(true);
      h.fy.set('fy-v');
    });
    await user.click(field());
    await tick();
    expect(screen.queryByRole('option', { name: /Entnahmen/ })).toBeNull();
    expect(option('Einnahmen').getAttribute('aria-disabled')).toBeNull();
    await user.click(option('Einnahmen'));
    expect(host.picks).toEqual(['t3']);
  });

  /** An id that the tree does not hold shows the placeholder. */
  it('shows the placeholder, then the pick with its swatch and path key', async () => {
    const { field, view, host } = await setup();
    expect(field()).toHaveTextContent('Kostenstelle wählen …');
    expect(field()).toHaveAttribute('aria-expanded', 'false');
    expect(field()).toHaveAccessibleName(/Pflichtfeld/);
    host.value.set('erst');
    view.fixture.detectChanges();
    expect(field()).toHaveAccessibleName(/Kostenstelle.*Erstsemesterparty VSM-6-60-120/);
    const swatch = view.container.querySelector<HTMLElement>('.ccs__box .ccs__swatch');
    expect(swatch?.style.background).toBe('rgb(124, 77, 216)');
    host.value.set('gone');
    view.fixture.detectChanges();
    expect(field()).toHaveTextContent('Kostenstelle wählen …');
  });

  /**
   * The year of the form shows where the cost centre has it, else the year of its budget. A cost
   * centre without figures shows no amount. QSM has two years and none of the form, so the year
   * comes from `fiscalYears`.
   */
  it('lists every cost centre grouped by its top-level budget with the free amount', async () => {
    const { field, tick, user, host } = await setup((h) => h.fy.set('fy-v'));
    await user.click(field());
    await tick();
    expect(host.opens).toBe(1);
    expect(field()).toHaveAttribute('aria-expanded', 'true');
    // (spec github.com/STUPA-MAKERS/ui-kit:003288): the field is the search, the list has no search row.
    expect(screen.getByRole('combobox', { name: 'Kostenstelle' }).closest('.ccs__box')).not.toBeNull();
    expect(document.querySelector('.ccs__search')).toBeNull();
    const groups = screen.getAllByRole('group');
    expect(groups.map((g) => g.getAttribute('aria-label'))).toEqual([
      'VSM · VS-Mittel',
      'QSM · QS-Mittel',
    ]);
    const erst = screen.getByRole('option', { name: /Erstsemesterparty/ });
    expect(erst).toHaveTextContent('120');
    expect(erst).toHaveTextContent('2.750,00 € frei');
    const tut = screen.getByRole('option', { name: /Ersti-Tutorien/ });
    expect(tut).toHaveTextContent(/[−-]120,00 € frei/);
    expect(tut.querySelector('.ccs__free--neg')).not.toBeNull();
    expect(screen.getByRole('option', { name: /^60 Personal$/ })).not.toHaveTextContent('frei');
    expect(screen.getByRole('option', { name: /QS-Mittel/ })).toHaveTextContent('500,00 € frei');
    await user.click(erst);
    expect(host.picks).toEqual(['erst']);
    expect(screen.queryByRole('listbox')).toBeNull();
    expect(field()).toHaveFocus();
  });

  it('takes the only year of a budget when neither the form nor the map has one', async () => {
    const { field, tick, user } = await setup((h) => h.years.set(new Map()));
    await user.click(field());
    await tick();
    expect(screen.getByRole('option', { name: /^VSM VS-Mittel/ })).toHaveTextContent(
      '9.000,00 € frei',
    );
    expect(screen.getByRole('option', { name: /QS-Mittel/ })).not.toHaveTextContent('frei');
  });

  /** The first hit is active, so Enter picks it. */
  it('searches, marks the hit and names the parents of the hits', async () => {
    const { field, tick, user, view } = await setup();
    await user.click(field());
    await tick();
    const search = screen.getByRole('combobox', { name: 'Kostenstelle' });
    expect(search).toHaveFocus();
    await user.type(search, 'erst');
    const options = screen
      .getAllByRole('option')
      .map((o) => o.textContent?.replace(/\s+/g, ' ').trim());
    expect(options).toEqual([
      expect.stringContaining('VS-Mittel'),
      expect.stringContaining('Erstsemesterparty'),
      expect.stringContaining('Erstsemesterwoche'),
      expect.stringContaining('QS-Mittel'),
      expect.stringContaining('Ersti-Tutorien'),
    ]);
    const trails = [...view.container.ownerDocument.querySelectorAll('.ccs__trail')].map(
      (t) => t.textContent,
    );
    expect(trails).toEqual(['6 Personalausgaben › 60 Personal']);
    const marks = [...view.container.ownerDocument.querySelectorAll('mark')].map(
      (m) => m.textContent,
    );
    expect(marks).toContain('Erst');
    expect(search).toHaveAttribute(
      'aria-activedescendant',
      screen.getByRole('option', { name: /Erst ?semesterparty/ }).id,
    );
    await user.clear(search);
    await user.type(search, 'zzz');
    expect(screen.queryByRole('listbox')).toBeNull();
    expect(screen.getByText('Keine Kostenstelle gefunden.')).toBeInTheDocument();
  });

  /** The same pick again reports nothing. */
  it('moves and picks with the keyboard, and closes with Escape', async () => {
    const { field, tick, user, host } = await setup((h) => h.value.set('woche'));
    field().focus();
    await user.keyboard('{ArrowDown}');
    await tick();
    const search = screen.getByRole('combobox', { name: 'Kostenstelle' });
    const active = () =>
      document.getElementById(search.getAttribute('aria-activedescendant') ?? '');
    expect(active()).toHaveTextContent('Erstsemesterwoche');
    expect(screen.getByRole('option', { name: /Erstsemesterwoche/ })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    await user.keyboard('{ArrowUp}');
    expect(active()).toHaveTextContent('Erstsemesterparty');
    await user.keyboard('{Control>}{End}{/Control}');
    expect(active()).toHaveTextContent('Ersti-Tutorien');
    await user.keyboard('{ArrowDown}');
    expect(active()).toHaveTextContent('Ersti-Tutorien');
    await user.keyboard('{Control>}{Home}{/Control}');
    expect(active()).toHaveTextContent('VS-Mittel');
    await user.keyboard('{ArrowUp}{Home}{End}');
    expect(active()).toHaveTextContent('VS-Mittel');
    await user.hover(screen.getByRole('option', { name: /QS-Mittel/ }));
    expect(active()).toHaveTextContent('QS-Mittel');
    await user.keyboard('{Enter}');
    expect(host.picks).toEqual(['qsm']);
    await user.click(field());
    await tick();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('listbox')).toBeNull();
    expect(field()).toHaveFocus();
    await user.click(field());
    await tick();
    await user.click(screen.getByRole('option', { name: /QS-Mittel/ }));
    expect(host.picks).toEqual(['qsm']);
  });

  /** Enter on an empty list picks nothing. */
  it('closes on a press outside, on Tab and on a second press of the field', async () => {
    const { field, tick, user } = await setup();
    await user.click(field());
    await tick();
    await user.click(screen.getByRole('button', { name: 'Draußen' }));
    expect(screen.queryByRole('listbox')).toBeNull();
    await user.click(field());
    await tick();
    await user.keyboard('{Tab}');
    expect(screen.queryByRole('listbox')).toBeNull();
    await user.click(field());
    await tick();
    await user.click(field());
    expect(screen.queryByRole('listbox')).toBeNull();
    await user.click(field());
    await tick();
    await user.type(screen.getByRole('combobox'), 'zzz{Enter}');
    expect(screen.getByText('Keine Kostenstelle gefunden.')).toBeInTheDocument();
  });

  it('says so when the tree is empty', async () => {
    const { field, tick, user } = await setup((h) => h.nodes.set([]));
    await user.click(field());
    await tick();
    expect(screen.getByText('Keine Kostenstellen sichtbar.')).toBeInTheDocument();
  });

  it('follows a scroll of the page and closes when the field leaves the viewport', async () => {
    const { field, tick, user, view } = await setup();
    await user.click(field());
    await tick();
    window.dispatchEvent(new Event('resize'));
    view.fixture.detectChanges();
    expect(screen.getByRole('listbox')).toBeInTheDocument();
    jest.spyOn(field(), 'getBoundingClientRect').mockReturnValue({
      top: -200,
      bottom: -100,
      left: 0,
      right: 100,
      width: 100,
      height: 100,
      x: 0,
      y: -200,
      toJSON: () => ({}),
    });
    window.dispatchEvent(new Event('scroll'));
    view.fixture.detectChanges();
    expect(screen.queryByRole('listbox')).toBeNull();
  });

  /** The layer goes once the sheet has gone, and not before. */
  it('opens the list in the shared bottom sheet on a phone', async () => {
    setPhone(true);
    const { field, tick, user, host } = await setup();
    await user.click(field());
    await tick();
    const sheet = screen.getByRole('dialog', { name: 'Kostenstelle' });
    expect(document.querySelector('.ccs__menu')).toBeNull();
    await user.click(within(sheet).getByRole('option', { name: /Erstsemesterwoche/ }));
    expect(host.picks).toEqual(['woche']);
    expect(screen.queryByRole('dialog')).toBeNull();
    await user.click(field());
    await tick();
    await user.click(within(screen.getByRole('dialog')).getAllByRole('button')[0]);
    expect(screen.queryByRole('dialog')).toBeNull();
    await tick();
    expect(document.querySelector('app-layer-sheet')).toBeNull();
  });

  /**
   * The list is 400 px tall, above the field, and 520 px wide, pulled left to stay inside the
   * viewport. A scroll inside the list moves nothing.
   */
  it('opens above the field when the room below is too small, inside the viewport', async () => {
    const { field, tick, user } = await setup();
    const rect = (top: number, left: number, width: number): DOMRect =>
      ({
        top,
        bottom: top + 56,
        left,
        right: left + width,
        width,
        height: 56,
        x: left,
        y: top,
        toJSON: () => ({}),
      }) as DOMRect;
    jest.spyOn(field(), 'getBoundingClientRect').mockReturnValue(rect(700, 900, 300));
    const [h, w] = [window.innerHeight, window.innerWidth];
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 800 });
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: 1200 });
    jest.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockReturnValue(400);
    await user.click(field());
    await tick();
    const menu = document.querySelector<HTMLElement>('.ccs__menu');
    expect(menu?.style.top).toBe('296px');
    expect(menu?.style.width).toBe('520px');
    expect(menu?.style.left).toBe('672px');
    menu?.querySelector('.ccs__search')?.dispatchEvent(new Event('scroll'));
    expect(menu?.style.top).toBe('296px');
    jest.restoreAllMocks();
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: h });
    Object.defineProperty(window, 'innerWidth', { configurable: true, value: w });
  });

  it('finds a cost centre by its key, and keeps the sheet open on Tab on a phone', async () => {
    setPhone(true);
    const { field, tick, user } = await setup();
    await user.click(field());
    await tick();
    const search = within(screen.getByRole('dialog')).getByRole('combobox');
    await user.type(search, '310');
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual([
      expect.stringContaining('QS-Mittel'),
      expect.stringContaining('Ersti-Tutorien'),
    ]);
    search.focus();
    await user.keyboard('{Tab}');
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });

  it('shows the card of a transfer leg with the projected lines and no chevron', async () => {
    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [CostCentreSelectComponent],
      template: `<app-cost-centre-select variant="card" label="Von" [nodes]="nodes" value="erst"
        ><span class="extra">Frei danach</span></app-cost-centre-select
      >`,
    })
    class CardHost {
      readonly nodes = TREE;
    }
    const view = await render(CardHost);
    const button = screen.getByRole('button', { name: /^Von/ });
    expect(button).toHaveTextContent('Erstsemesterparty');
    expect(button).toHaveTextContent('Frei danach');
    expect(view.container.querySelector('app-cost-centre-select')).toHaveClass('ccs--card');
    expect(view.container.querySelector('.ccs__chevron')).toBeNull();
  });

  /**
   * "Alle" is the first choice and is picked while no cost centre is. A search hides "Alle", and
   * Enter picks the first hit. The keyboard goes back to "Alle" from the top of the list.
   */
  it('runs as a filter chip with "Alle" on top, and names an unknown id', async () => {
    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [CostCentreSelectComponent],
      template: `<app-cost-centre-select
        variant="chip"
        label="Kostenstelle"
        allLabel="Alle"
        unknownLabel="Unbekannt"
        [nodes]="nodes"
        [value]="value()"
        (picked)="value.set($event)"
      />`,
    })
    class ChipHost {
      readonly nodes = TREE;
      readonly value = signal('');
    }
    const view = await render(ChipHost);
    const user = userEvent.setup();
    const chip = screen.getByRole('button', { name: 'Kostenstelle' });
    expect(view.container.querySelector('app-cost-centre-select')).toHaveClass('ccs--chip');
    expect(chip).toHaveTextContent('Kostenstelle');
    expect(chip).not.toHaveClass('on');
    await user.click(chip);
    const list = screen.getByRole('listbox', { name: 'Kostenstelle' });
    const options = within(list).getAllByRole('option');
    expect(options[0]).toHaveTextContent('Alle');
    expect(options[0]).toHaveAttribute('aria-selected', 'true');
    expect(options[0].querySelector('.ccs__swatch')).toBeNull();
    await user.click(screen.getByRole('option', { name: /Erstsemesterparty/ }));
    view.fixture.detectChanges();
    expect(chip).toHaveAccessibleName('Kostenstelle: Erstsemesterparty');
    expect(chip).toHaveClass('on');
    await user.click(chip);
    const search = screen.getByRole('combobox');
    await user.type(search, 'tutor');
    expect(screen.queryByRole('option', { name: 'Alle' })).toBeNull();
    await user.keyboard('{Enter}');
    expect(view.fixture.componentInstance.value()).toBe('tut');
    await user.click(chip);
    await user.click(screen.getByRole('option', { name: 'Alle' }));
    expect(view.fixture.componentInstance.value()).toBe('');
    view.fixture.componentInstance.value.set('gone');
    view.fixture.detectChanges();
    expect(chip).toHaveTextContent('Unbekannt');
  });

  it('names "Alle" in the field while no cost centre is picked', async () => {
    @Component({
      changeDetection: ChangeDetectionStrategy.Eager,
      standalone: true,
      imports: [CostCentreSelectComponent],
      template: `<app-cost-centre-select label="Kostenstelle" allLabel="Keine" [nodes]="nodes" value="" />`,
    })
    class AllHost {
      readonly nodes = TREE;
    }
    await render(AllHost);
    expect(screen.getByRole('button', { name: /^Kostenstelle/ })).toHaveTextContent('Keine');
  });

  /** (spec 003287): the hint and the error of a stored cost centre below the field. */
  it('shows a hint below the field, and an error in its place with the error state', async () => {
    const { view } = await setup((h) => h.hint.set('Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen'));
    const { container } = view;
    const trigger = () => container.querySelector('[aria-describedby]');
    const hint = container.querySelector('.ccs__hint');
    expect(hint?.textContent?.trim()).toBe('Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen');
    expect(trigger()?.getAttribute('aria-describedby')).toBe(hint?.id);
    expect(container.querySelector('.ccs__box--invalid')).toBeNull();
  });

  it('shows the error instead of the hint and marks the field invalid', async () => {
    const { view } = await setup((h) => {
      h.hint.set('Hinweis');
      h.error.set('Gilt im Haushaltsjahr 2027 nicht');
    });
    const { container } = view;
    expect(container.querySelector('.ccs__hint')).toBeNull();
    expect(screen.getByRole('alert').textContent?.trim()).toBe('Gilt im Haushaltsjahr 2027 nicht');
    expect(container.querySelector('.ccs__box--invalid')).not.toBeNull();
    expect(container.querySelector('[aria-invalid="true"]')).not.toBeNull();
  });

  it('shows no line and no description without a hint', async () => {
    const { view } = await setup();
    const { container } = view;
    expect(container.querySelector('.ccs__msg')).toBeNull();
    expect(container.querySelector('[aria-describedby]')).toBeNull();
  });
  /** Spec 001260: an income Titel shows its Ist and Ansatz, not a free amount. */
  it('shows the Ist and the Ansatz of an income Titel', async () => {
    const income = (id: string, key: string, name: string, planned: string | null): BudgetTreeNode =>
      NODE(id, 'ein', key, `E-${key}`, name, {
        incomeIn: ['fy-e'],
        byFiscalYear: [{ ...FIG('fy-e', '0'), incomeActual: '120', planned }],
      });
    const { field, tick, user } = await setup((h) => {
      h.fy.set('fy-e');
      h.nodes.set([
        NODE('ein', null, 'E', 'E', 'Einnahmen', {
          byFiscalYear: [FIG('fy-e', '-50')],
          children: [income('tick', '1', 'Tickets', '500'), income('spend', '2', 'Spenden', null)],
        }),
      ]);
    });
    await user.click(field());
    await tick();
    const tickets = screen.getByRole('option', { name: /Tickets/ });
    expect(tickets).toHaveTextContent('Ist 120,00 € von 500,00 €');
    expect(tickets).not.toHaveTextContent('frei');
    expect(screen.getByRole('option', { name: /Spenden/ })).toHaveTextContent(/Ist 120,00 €$/);
    expect(screen.getByRole('option', { name: /^E Einnahmen/ }).querySelector('.ccs__free--neg')).not.toBeNull();
  });
});
