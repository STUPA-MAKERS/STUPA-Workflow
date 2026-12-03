import { node, TOP } from '../plan/budget-plan.fixtures';
import { de, type Translate } from '@core/i18n/translations';
import { NAME_MAX, activeOnly, costCentreError, deleteErrorText, findNode, keyProblem, pickable, usedIn, withDescendants, withoutIncome } from './cost-centre.util';

describe('CostCentreUtil', () => {
  it('names the message of a problem code, else the fallback', () => {
    expect(costCentreError('budget_key_exists')).toBe('budget.cc.error.keyExists');
    expect(costCentreError('other')).toBe('budget.cc.error.failed');
    expect(costCentreError('other', 'budget.cc.error.allocation')).toBe('budget.cc.error.allocation');
  });

  it('(spec 000246): a key holds only letters and digits and at most 64 characters', () => {
    expect(keyProblem('')).toBe(false);
    expect(keyProblem('A1b')).toBe(false);
    expect(keyProblem('A-1')).toBe(true);
    expect(keyProblem('ä')).toBe(true);
    expect(keyProblem('a'.repeat(64))).toBe(false);
    expect(keyProblem('a'.repeat(65))).toBe(true);
    expect(NAME_MAX).toBe(200);
  });

  it('a Kostenstelle is used in a year with a booking or an Antrag', () => {
    const figures = { fiscalYearId: 'fy', allocated: '5', bound: '0', expended: '0', income: '0', committed: '0', requested: '0', available: '0' };
    expect(usedIn(node({ id: 'a' }), 'fy')).toBe(false);
    expect(usedIn(node({ id: 'a', byFiscalYear: [figures] }), 'fy')).toBe(false);
    expect(usedIn(node({ id: 'a', byFiscalYear: [{ ...figures, requested: '1' }] }), 'fy')).toBe(true);
    expect(usedIn(node({ id: 'a', byFiscalYear: [{ ...figures, bound: '1' }] }), 'other')).toBe(false);
    expect(usedIn(node({ id: 'a', byFiscalYear: [{ ...figures, incomeActual: '4' }] }), 'fy')).toBe(true);
  });

  it('(spec 000822) (spec 000834): a picker offers no inactive Kostenstelle and, in a planned year, only those of the plan or in use', () => {
    const figures = { fiscalYearId: 'fy', allocated: '0', bound: '0', expended: '2', income: '0', committed: '0', requested: '0', available: '0' };
    const planned = node({
      id: 'p',
      plannedIn: ['fy'],
      children: [
        node({ id: 'in', plannedIn: ['fy'], children: [node({ id: 'in-out' }), node({ id: 'in-in', plannedIn: ['fy'] })] }),
        node({ id: 'out' }),
        node({ id: 'used', byFiscalYear: [figures] }),
        node({ id: 'off', plannedIn: ['fy'], active: false }),
      ],
    });
    const free = node({ id: 'f', children: [node({ id: 'f1' }), node({ id: 'f2', active: false })] });
    const ids = (forest: readonly ReturnType<typeof node>[]) => forest.flatMap(withDescendants).map((n) => n.id);
    expect(ids(pickable([planned, free], () => ['fy']))).toEqual(['p', 'in', 'in-in', 'used', 'f', 'f1']);
    expect(ids(pickable([planned], () => ['', 'other']))).toEqual(['p', 'in', 'in-out', 'in-in', 'out', 'used']);
    expect(ids(pickable([planned], () => []))).toEqual(['p', 'in', 'in-out', 'in-in', 'out', 'used']);
    expect(ids(pickable([planned], () => ['other', 'fy']))).toEqual(['p', 'in', 'in-in', 'used']);
  });

  it('(spec 001030): an Antrag picker offers no Kostenstelle that is income in the year', () => {
    const top = node({
      id: 'top',
      children: [
        node({ id: 'inc', incomeIn: ['fy'], children: [node({ id: 'inc-a', incomeIn: ['fy'] })] }),
        node({ id: 'exp', children: [node({ id: 'exp-a' })] }),
      ],
    });
    const ids = (forest: readonly ReturnType<typeof node>[]) => forest.flatMap(withDescendants).map((n) => n.id);
    expect(ids(withoutIncome([top], 'fy'))).toEqual(['top', 'exp', 'exp-a']);
    expect(ids(withoutIncome([top], 'other'))).toEqual(['top', 'inc', 'inc-a', 'exp', 'exp-a']);
  });

  it('walks a node and the nodes below it in tree order', () => {
    expect(withDescendants(TOP).map((n) => n.id)).toEqual(['vsm', 'fees', 'other', 'staff', 'wages', 'fees2', 'grants', 'noside']);
  });

  it('finds a node in a forest by its id', () => {
    expect(findNode([TOP], 'wages')?.name).toBe('Löhne');
    expect(findNode([TOP], 'nope')).toBeNull();
  });

  it('drops an inactive node together with the nodes below it', () => {
    const forest = [
      node({ id: 'a', children: [node({ id: 'a1', active: false, children: [node({ id: 'a11' })] }), node({ id: 'a2' })] }),
      node({ id: 'b', active: false }),
    ];
    expect(activeOnly(forest).flatMap(withDescendants).map((n) => n.id)).toEqual(['a', 'a2']);
  });

  /** (spec 003287): a delete that a setting blocks names each setting. */
  it('names each setting that holds a cost centre, else the message of the code', () => {
    const t: Translate = (key, params) =>
      Object.entries(params ?? {}).reduce((text, [k, v]) => text.replaceAll(`{${k}}`, String(v)), de[key] as string);
    const err = {
      error: {
        code: 'budget_in_settings',
        errors: [
          { field: 'mollie.feeBudgetId', msg: '' },
          { field: 'mollie.unassignedBudgetId', msg: '' },
          { field: 'pretix.incomeBudgetId', msg: 'Party' },
          { field: 'flow.transition', msg: 'Bewilligen' },
          { field: 'other', msg: '' },
        ],
      },
    };
    expect(deleteErrorText(err, t, 'budget.cc.error.failed')).toBe(
      'Eine Einstellung nutzt die Kostenstelle: Mollie, Kostenstelle der Gebühren, ' +
        'Mollie, Kostenstelle ohne Veranstaltung, Veranstaltung Party, Ablauf, Übergang Bewilligen, other. ' +
        'Ändere zuerst die Einstellung.',
    );
    expect(deleteErrorText({ error: { code: 'budget_key_exists' } }, t, 'budget.cc.error.failed')).toBe(
      de['budget.cc.error.keyExists'],
    );
  });
});
