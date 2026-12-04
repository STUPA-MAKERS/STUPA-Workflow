import { provideTestStatuses } from '@core/api/statuses.service';
import { render, screen } from '@testing-library/angular';
import type { SelectOption } from '@stupa-makers/ui-kit';
import type { TransitionDef } from '../admin.models';
import { BudgetTreeApi, type BudgetTreeNode, type StoredCostCentre } from '../../budget/budget-tree.api';
import { NOT_IN_YEAR, SUCCESSOR, storedApi } from '../../../../testing/stored-cost-centres';
import { TransitionDetailComponent, guardBudgetIds, storedBudgetIds } from './transition-detail.component';

const ROLES: SelectOption[] = [{ value: 'finance', label: 'Finanzen (finance)' }];
const GREMIEN: SelectOption[] = [{ value: 'g1', label: 'StuPa' }];

const TREE: BudgetTreeNode[] = [
  {
    id: 'b1',
    parentId: null,
    gremiumId: null,
    key: 'VSM',
    pathKey: 'VSM',
    name: 'Studierendenschaft',
    currency: 'EUR',
    active: true,
    color: null,
    viewGremiumId: null,
    fiscalStartMonth: 1,
    fiscalStartDay: 1,
    byFiscalYear: [],
    children: [],
  },
];

async function setup(transition: TransitionDef, extra: Record<string, unknown> = {}, stored: StoredCostCentre[] = []) {
  const storedCostCentres = storedApi(stored);
  const view = await render(TransitionDetailComponent, {
    providers: [provideTestStatuses(), { provide: BudgetTreeApi, useValue: { storedCostCentres } }],
    inputs: {
      transition,
      roleOptions: ROLES,
      gremiumOptions: GREMIEN,
      ...extra,
    },
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const c = view.fixture.componentInstance as any;
  return { ...view, c, storedCostCentres };
}

describe('TransitionDetailComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * The label is the card title; the closed add field renders no options. The email recipient
   * renders a free-text ref input.
   */
  it('renders every action kind with its param control and recipient rows', async () => {
    const { c } = await setup({
      from: 'a',
      to: 'b',
      actions: [
        { type: 'addToNextSession', gremiumId: 'g1' },
        { type: 'assignBudget', budgetId: 'b1' },
        {
          type: 'notify',
          recipients: [
            { kind: 'applicant' },
            { kind: 'gremium', ref: 'g1' },
            { kind: 'role', ref: 'finance' },
            { kind: 'email', ref: 'x@y.de' },
          ],
        },
      ],
    });
    expect(screen.getAllByText('Zur nächsten Sitzung').length).toBeGreaterThanOrEqual(1);
    expect(c.actionParam({ type: 'assignBudget', budgetId: 'b1' }, 'budgetId')).toBe('b1');
    expect(c.actionParam({ type: 'assignBudget' }, 'budgetId')).toBe('');
    expect(c.recipientsOf({ type: 'notify' })).toEqual([]);
    expect(c.recipientNeedsRef('gremium')).toBe(true);
    expect(c.recipientNeedsRef('applicant')).toBe(false);
    expect(c.actionOptions().length).toBeGreaterThan(0);
    expect(c.recipientKindOptions().length).toBeGreaterThan(0);
    expect(c.actionLabel('notify')).toBeTruthy();
    expect(document.querySelector('input[placeholder="name@beispiel.de"]')).not.toBeNull();
  });

  it('emits add/remove/param/recipient events instead of mutating the graph', async () => {
    const { c } = await setup({
      from: 'a',
      to: 'b',
      actions: [{ type: 'notify', recipients: [{ kind: 'applicant' }] }],
    });
    const events: unknown[] = [];
    c.actionAdd.subscribe((e: unknown) => events.push(['add', e]));
    c.actionRemove.subscribe((e: unknown) => events.push(['remove', e]));
    c.actionParamChange.subscribe((e: unknown) => events.push(['param', e]));
    c.recipientAdd.subscribe((e: unknown) => events.push(['rcpt+', e]));
    c.recipientRemove.subscribe((e: unknown) => events.push(['rcpt-', e]));
    c.guardChange.subscribe((e: unknown) => events.push(['guard', e]));
    c.actionAdd.emit('notify');
    c.actionRemove.emit(0);
    c.actionParamChange.emit({ ai: 0, key: 'gremiumId', value: 'g1' });
    c.recipientAdd.emit(0);
    c.recipientRemove.emit({ ai: 0, ri: 0 });
    c.guardChange.emit(null);
    expect(events).toEqual([
      ['add', 'notify'],
      ['remove', 0],
      ['param', { ai: 0, key: 'gremiumId', value: 'g1' }],
      ['rcpt+', 0],
      ['rcpt-', { ai: 0, ri: 0 }],
      ['guard', null],
    ]);
  });

  it('adds the chosen action kind only on "Hinzufügen" and clears the choice', async () => {
    const { c, fixture } = await setup({ from: 'a', to: 'b', actions: [] });
    const added: string[] = [];
    c.actionAdd.subscribe((e: string) => added.push(e));
    expect(screen.getByText('Noch keine Aktionen für diesen Übergang. Oben eine hinzufügen.')).toBeInTheDocument();
    const add = screen.getByRole('button', { name: 'Hinzufügen' });
    expect(add).toBeDisabled();
    c.addPending();
    expect(added).toEqual([]);
    c.pendingAction.set('notify');
    fixture.detectChanges();
    expect(add).toBeEnabled();
    add.click();
    expect(added).toEqual(['notify']);
    expect(c.pendingAction()).toBe('');
  });

  it('puts the value of a recipient under its kind and names the remove button of an action', async () => {
    const { container } = await setup({
      from: 'a',
      to: 'b',
      actions: [{ type: 'notify', recipients: [{ kind: 'applicant' }, { kind: 'gremium', ref: 'g1' }] }],
    });
    const rows = container.querySelectorAll('.td__recipient');
    expect(rows).toHaveLength(2);
    expect(rows[0].classList).not.toContain('td__recipient--ref');
    expect(rows[1].classList).toContain('td__recipient--ref');
    expect(screen.getByRole('button', { name: 'Entfernen: Benachrichtigen' })).toBeInTheDocument();
  });

  /** The fields show the name, and an unknown id shows no id. */
  it('offers an optional gremium for addToNextSession and the cost-center pickers', async () => {
    await setup(
      {
        from: 'a',
        to: 'b',
        actions: [
          { type: 'addToNextSession' },
          { type: 'assignBudgetFromApplicantGremium', parentId: 'b1' },
          { type: 'assignBudgetFromMap', field: 'fs', map: { technik: 'b1', alt: 'gone' } },
        ],
      },
      { budgetTree: TREE },
    );
    expect(screen.getAllByText('Studierendenschaft')).toHaveLength(2);
    expect(screen.getByText('Unbekannte Kostenstelle')).toBeInTheDocument();
    expect(screen.queryByText('gone')).toBeNull();
  });

  /** Spec 000761: the editor offers no step of a feature that is off. */
  /** (spec 002931): the setting "nach Bestellung anbieten" of a transition. */
  it('offers every status of the list of the Bestellungen and emits the choice', async () => {
    const { c } = await setup({ from: 'a', to: 'b', actions: [], offerOnOrderStatus: 'ordered' });
    expect(c.ordersOn()).toBe(true);
    expect(document.querySelector('[data-testid="td-order-offer"]')).not.toBeNull();
    expect(c.orderOfferOptions()).toEqual([
      { value: 'planned', label: 'Geplant' },
      { value: 'ordered', label: 'Bestellt' },
      { value: 'delivered', label: 'Geliefert' },
      { value: 'cancelled', label: 'Storniert' },
    ]);
  });

  it('hides the setting of the Bestellungen while their feature is off', async () => {
    localStorage.setItem('ap.features.off', JSON.stringify(['orders']));
    const { c } = await setup({ from: 'a', to: 'b', actions: [] });
    localStorage.removeItem('ap.features.off');
    expect(c.ordersOn()).toBe(false);
    expect(document.querySelector('[data-testid="td-order-offer"]')).toBeNull();
  });

  it('offers no action of a feature that is off', async () => {
    localStorage.setItem('ap.features.off', JSON.stringify(['budget', 'meetings']));
    const { c } = await setup({ from: 'a', to: 'b', actions: [] });
    localStorage.removeItem('ap.features.off');
    const values = c.actionOptions().map((o: { value: string }) => o.value);
    expect(values).toContain('notify');
    expect(values).not.toContain('addToNextSession');
    expect(values).not.toContain('assignBudget');
    expect(values).not.toContain('assignBudgetFromMap');
  });

  it('hides the cost-center actions when the target takes its gremium from the cost center', async () => {
    const { c } = await setup({ from: 'a', to: 'b', actions: [] }, { targetBudgetVote: true });
    const values = c.actionOptions().map((o: { value: string }) => o.value);
    expect(values).toContain('addToNextSession');
    expect(values).not.toContain('assignBudget');
    expect(values).not.toContain('assignBudgetFromMap');
  });

  /** While a blank row exists, there is no second one. */
  it('edits the value → cost center rows through actionMapChange', async () => {
    const { c } = await setup({ from: 'a', to: 'b', actions: [] });
    const maps: unknown[] = [];
    c.actionMapChange.subscribe((e: { map: unknown }) => maps.push(e.map));
    const act = { type: 'assignBudgetFromMap', field: 'fs', map: { a: 'b1', b: 'b2' } };
    expect(c.mapRows(act)).toEqual([
      { value: 'a', budgetId: 'b1' },
      { value: 'b', budgetId: 'b2' },
    ]);
    expect(c.mapRows({ type: 'assignBudgetFromMap', map: ['x'] })).toEqual([]);
    expect(c.mapRows({ type: 'assignBudgetFromMap' })).toEqual([]);
    c.addMapRow(0, act);
    c.setMapValue(0, act, 0, 'c');
    c.setMapBudget(0, act, 1, 'b3');
    c.removeMapRow(0, act, 0);
    c.addMapRow(0, { type: 'assignBudgetFromMap', map: { '': '' } });
    expect(maps).toEqual([
      { a: 'b1', b: 'b2', '': '' },
      { c: 'b1', b: 'b2' },
      { a: 'b1', b: 'b3' },
      { b: 'b2' },
    ]);
    expect(c.hasBlankMapRow({ type: 'assignBudgetFromMap', map: { '': '' } })).toBe(true);
  });

  it('renders a map row per entry and an empty note without rows', async () => {
    const { container } = await setup(
      { from: 'a', to: 'b', actions: [{ type: 'assignBudgetFromMap', field: '', map: {} }] },
      { budgetTree: TREE },
    );
    expect(screen.getByText('Noch keine Zuordnung.')).toBeInTheDocument();
    expect(container.querySelectorAll('.td__mapRow')).toHaveLength(0);
  });

  /** (spec 003287): "Kostenstelle setzen" picks from the tree, not from an ID field. */
  it('offers the cost-centre picker for assignBudget', async () => {
    const { container } = await setup(
      { from: 'a', to: 'b', actions: [{ type: 'assignBudget', budgetId: 'b1' }] },
      { budgetTree: TREE },
    );
    expect(container.querySelector('app-cost-centre-select')).not.toBeNull();
    expect(screen.getByText('Studierendenschaft')).toBeInTheDocument();
    expect(container.querySelector('app-input.ins__mono')).toBeNull();
  });

  /** (spec 003287): the hint of each stored cost centre of the transition. */
  it('shows the hint of each stored cost centre at its picker', async () => {
    const { container, storedCostCentres } = await setup(
      {
        from: 'a',
        to: 'b',
        actions: [
          { type: 'assignBudget', budgetId: 'b1' },
          { type: 'assignBudgetFromApplicantGremium', parentId: 'old' },
        ],
      },
      { budgetTree: TREE },
      [SUCCESSOR('b1'), NOT_IN_YEAR('old')],
    );
    expect(storedCostCentres).toHaveBeenCalledWith(['b1', 'old']);
    expect(container.querySelector('.ccs__hint')?.textContent?.trim()).toBe(
      'Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen',
    );
    expect(container.querySelector('.ccs__msg app-error-text')?.textContent?.trim()).toBe('Gilt im Haushaltsjahr 2027 nicht');
  });

  it('shows the hint of a guard "Kostenstelle ist" below the guard', async () => {
    await setup(
      { from: 'a', to: 'b', guard: { and: [{ budgetIs: 'b1' }, { not: { budgetIs: 'gone' } }] } },
      { budgetTree: TREE },
      [SUCCESSOR('b1'), NOT_IN_YEAR('gone')],
    );
    expect(screen.getByText('„Kostenstelle ist VSM Studierendenschaft“: Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen')).toBeInTheDocument();
    expect(screen.getByText(/„Kostenstelle ist Unbekannte Kostenstelle“: Gilt im Haushaltsjahr 2027 nicht/)).toBeInTheDocument();
  });

  it('shows no guard hint for a cost centre that applies as it is', async () => {
    await setup({ from: 'a', to: 'b', guard: { budgetIs: 'b1' } }, { budgetTree: TREE });
    expect(screen.queryByText(/Kostenstelle ist/)).toBeNull();
  });
});

describe('storedBudgetIds', () => {
  it('collects the cost centres of the actions and of the guard', () => {
    expect(
      storedBudgetIds({
        from: 'a',
        to: 'b',
        guard: { or: [{ budgetIs: 'g' }, { hasField: 'x' }] },
        actions: [
          { type: 'assignBudget', budgetId: 'a1' },
          { type: 'assignBudget' },
          { type: 'assignBudgetFromMap', field: 'f', map: { x: 'm1', y: 'm2' } },
          { type: 'notify' },
        ],
      }),
    ).toEqual(['a1', 'm1', 'm2', 'g']);
  });

  it('reads no cost centre from a guard without budgetIs', () => {
    expect(guardBudgetIds(null)).toEqual([]);
    expect(guardBudgetIds({ budgetIs: '' })).toEqual([]);
    expect(guardBudgetIds({ not: { budgetIs: 'n' } })).toEqual(['n']);
    expect(guardBudgetIds({ and: [{ budgetIs: 'a' }, 'x' as never, [] as never] })).toEqual(['a']);
  });
});
