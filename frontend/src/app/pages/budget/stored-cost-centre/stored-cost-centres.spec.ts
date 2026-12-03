import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Subject, of, throwError } from 'rxjs';
import type { StoredCostCentres } from '../budget-tree.api';
import { BudgetTreeApi } from '../budget-tree.api';
import { NOT_IN_YEAR, SUCCESSOR, storedApi } from '../../../../testing/stored-cost-centres';
import { storedCostCentres, storedHint } from './stored-cost-centres';

const t = (key: string, params: Record<string, string>) => `${key} ${JSON.stringify(params)}`;

describe('storedHint (spec 003287)', () => {
  it('names the successor, says when none applies, and is silent otherwise', () => {
    expect(storedHint(SUCCESSOR('a'), t)).toEqual({
      hint: 'budget.stored.successor {"year":"2027","key":"2.1","name":"Einnahmen"}',
      error: '',
    });
    expect(storedHint(NOT_IN_YEAR('a'), t)).toEqual({ hint: '', error: 'budget.stored.none {"year":"2027"}' });
    expect(storedHint({ budgetId: 'a', state: 'successor' }, t).hint).toBe(
      'budget.stored.successor {"year":"","key":"","name":""}',
    );
    expect(storedHint({ budgetId: 'a', state: 'none' }, t).error).toBe('budget.stored.none {"year":""}');
    expect(storedHint({ budgetId: 'a', state: 'asIs' }, t)).toEqual({ hint: '', error: '' });
    expect(storedHint({ budgetId: 'a', state: 'noYear' }, t)).toEqual({ hint: '', error: '' });
    expect(storedHint(undefined, t)).toEqual({ hint: '', error: '' });
  });
});

@Component({ template: '' })
class Host {
  readonly ids = signal<readonly string[] | null>(null);
  readonly stored = storedCostCentres(() => this.ids());
}

describe('storedCostCentres', () => {
  function setup(api: Record<string, jest.Mock>) {
    localStorage.setItem('ap.locale', 'de');
    TestBed.configureTestingModule({ providers: [{ provide: BudgetTreeApi, useValue: api }] });
    const fixture = TestBed.createComponent(Host);
    fixture.detectChanges();
    return fixture;
  }

  it('reads nothing while the ids are null, then once per set of ids', () => {
    const read = storedApi([SUCCESSOR('b'), NOT_IN_YEAR('c')], [{ budgetId: 'top', fiscalYearId: 'fy' }]);
    const fixture = setup({ storedCostCentres: read });
    const host = fixture.componentInstance;
    expect(read).not.toHaveBeenCalled();
    host.ids.set(['c', 'b', '', 'b']);
    fixture.detectChanges();
    expect(read).toHaveBeenCalledWith(['b', 'c']);
    expect(host.stored.years().get('top')).toBe('fy');
    expect(host.stored.hint('b').hint).toBe('Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen');
    expect(host.stored.hint('c').error).toBe('Gilt im Haushaltsjahr 2027 nicht');
    expect(host.stored.hint('')).toEqual({ hint: '', error: '' });
    host.ids.set(['b', 'c']);
    fixture.detectChanges();
    expect(read).toHaveBeenCalledTimes(1);
  });

  it('shows no hint when the read fails', () => {
    const fixture = setup({ storedCostCentres: jest.fn(() => throwError(() => new Error('x'))) });
    fixture.componentInstance.ids.set(['b']);
    fixture.detectChanges();
    expect(fixture.componentInstance.stored.hint('b')).toEqual({ hint: '', error: '' });
  });

  it('drops the late answer of an older set of ids', () => {
    const late = new Subject<StoredCostCentres>();
    const read = jest
      .fn()
      .mockReturnValueOnce(late)
      .mockReturnValueOnce(of({ years: [], items: [SUCCESSOR('c')] }));
    const fixture = setup({ storedCostCentres: read });
    const host = fixture.componentInstance;
    host.ids.set(['b']);
    fixture.detectChanges();
    host.ids.set(['c']);
    fixture.detectChanges();
    late.next({ years: [], items: [NOT_IN_YEAR('b')] });
    expect(host.stored.hint('c').hint).toBe('Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen');
    expect(host.stored.hint('b').error).toBe('');
  });
});
