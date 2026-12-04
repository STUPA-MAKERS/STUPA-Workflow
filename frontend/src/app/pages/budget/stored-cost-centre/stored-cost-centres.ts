import { type Signal, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { EMPTY, catchError, filter, switchMap } from 'rxjs';
import { I18nService } from '@core/i18n/i18n.service';
import { simplifyPathKey } from '@shared/budget-path';
import { BudgetTreeApi, type StoredCostCentre } from '../budget-tree.api';

/** The line below the picker of a stored cost centre: a hint or an error, or neither. */
export interface StoredHint {
  readonly hint: string;
  readonly error: string;
}

const NO_HINT: StoredHint = { hint: '', error: '' };

/**
 * The hint of a stored cost centre in the fiscal year of today (spec 003287): nothing when
 * it applies as it is or no fiscal year holds today, "Gilt im Haushaltsjahr <Jahr> als
 * <Schlüssel Name>" for a successor, and "Gilt im Haushaltsjahr <Jahr> nicht" as an error.
 */
export function storedHint(
  item: StoredCostCentre | undefined,
  t: (key: 'budget.stored.successor' | 'budget.stored.none', params: Record<string, string>) => string,
): StoredHint {
  switch (item?.state) {
    case 'successor':
      return {
        hint: t('budget.stored.successor', {
          year: item.year ?? '',
          key: simplifyPathKey(item.successorKey ?? ''),
          name: item.successorName ?? '',
        }),
        error: '',
      };
    case 'none':
      return { hint: '', error: t('budget.stored.none', { year: item.year ?? '' }) };
    case 'asIs':
    case 'noYear':
    case undefined:
      return NO_HINT;
  }
}

/** The state of `storedCostCentres`. */
export interface StoredCostCentresState {
  /** The fiscal year of today per top-level budget. */
  readonly years: Signal<ReadonlyMap<string, string>>;
  /** The hint of a stored cost centre; an empty id has none. */
  readonly hint: (id: string) => StoredHint;
}

/**
 * The stored cost centres of a setting page: the fiscal year of today of each budget, for
 * the pickers (`fiscalYears` of `app-cost-centre-select`, spec 000138), and the hint of
 * each stored cost centre that `ids` names. It reads again whenever the ids change, and
 * not at all while `ids` gives null (a person who cannot set the cost centres). Call it in
 * an injection context.
 */
export function storedCostCentres(ids: () => readonly string[] | null): StoredCostCentresState {
  const api = inject(BudgetTreeApi);
  const i18n = inject(I18nService);
  const items = signal<ReadonlyMap<string, StoredCostCentre>>(new Map());
  const years = signal<ReadonlyMap<string, string>>(new Map());
  const wanted = computed(
    () => {
      const list = ids();
      return list ? [...new Set(list.filter((id) => !!id))].sort() : null;
    },
    { equal: (a, b) => a?.join() === b?.join() && !a === !b },
  );
  // A newer list cancels the read of an older one, so a late answer never replaces the hints.
  toObservable(wanted)
    .pipe(
      filter((list): list is string[] => list !== null),
      switchMap((list) => api.storedCostCentres(list).pipe(catchError(() => EMPTY))),
      takeUntilDestroyed(),
    )
    .subscribe((res) => {
      years.set(new Map(res.years.map((y) => [y.budgetId, y.fiscalYearId])));
      items.set(new Map(res.items.map((item) => [item.budgetId, item])));
    });
  return {
    years: years.asReadonly(),
    hint: (id: string): StoredHint =>
      id ? storedHint(items().get(id), (key, params) => i18n.translate(key, params)) : NO_HINT,
  };
}
