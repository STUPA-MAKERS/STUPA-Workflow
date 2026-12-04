import { of } from 'rxjs';
import type { StoredCostCentre, StoredCostCentres } from '../app/pages/budget/budget-tree.api';

/**
 * A fake `BudgetTreeApi.storedCostCentres`: each asked id gets its entry of `items`, else
 * the state `asIs`. `years` gives the fiscal year of today of each budget.
 */
export function storedApi(items: readonly StoredCostCentre[] = [], years: StoredCostCentres['years'] = []) {
  const byId = new Map(items.map((item) => [item.budgetId, item]));
  return jest.fn((ids: readonly string[]) =>
    of<StoredCostCentres>({
      years,
      items: ids.map((id) => byId.get(id) ?? { budgetId: id, state: 'asIs' }),
    }),
  );
}

/** A stored cost centre that the successor `2.1 Einnahmen` stands for in 2027. */
export const SUCCESSOR = (budgetId: string): StoredCostCentre => ({
  budgetId,
  state: 'successor',
  fiscalYearId: 'fy-27',
  year: '2027',
  successorId: 'next',
  successorKey: '2.1',
  successorName: 'Einnahmen',
});

/** A stored cost centre that does not apply in 2027. */
export const NOT_IN_YEAR = (budgetId: string): StoredCostCentre => ({
  budgetId,
  state: 'none',
  fiscalYearId: 'fy-27',
  year: '2027',
});
