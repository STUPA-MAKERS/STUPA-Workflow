import { of } from 'rxjs';
import type { SalesApiService } from '@core/api/sales.service';
import {
  NO_PRETIX,
  type PretixChoice,
  pretixChoice,
  pretixDateOptions,
  pretixOptions,
  pretixSteps,
  pretixValue,
} from './event-pretix-link';

const EVENTS = [
  { slug: 'a', name: 'A', dateFrom: '2026-12-11', taken: false, series: false },
  { slug: 'b', name: 'B', dateFrom: null, taken: true, series: false },
  { slug: 'c', name: 'C', dateFrom: null, taken: true, series: false },
];

const DATES = [
  { id: 3, name: 'März', dateFrom: '2027-03-11', taken: false },
  { id: 2, name: 'Februar', dateFrom: null, taken: true },
  { id: 1, name: 'Januar', dateFrom: null, taken: true },
];

function api() {
  return {
    link: jest.fn(() => of({})),
    unlink: jest.fn(() => of(undefined)),
    setIncomeBudget: jest.fn(() => of({})),
  };
}

const choice = (slug: string, incomeBudgetId = '', subeventId = ''): PretixChoice => ({ slug, subeventId, incomeBudgetId });

const run = (a: ReturnType<typeof api>, before = NO_PRETIX, after = NO_PRETIX, mayBook = true) => {
  const done = jest.fn();
  pretixSteps(a as unknown as SalesApiService, 'e-1', before, after, mayBook).subscribe(done);
  expect(done).toHaveBeenCalledTimes(1);
};

describe('pretixOptions', () => {
  it('offers none, the free events and the own one, with the date', () => {
    expect(pretixOptions(EVENTS, 'b', 'Keine', (d) => `am ${d}`)).toEqual([
      { value: '', label: 'Keine' },
      { value: 'a', label: 'A · am 2026-12-11' },
      { value: 'b', label: 'B' },
    ]);
  });
});

describe('pretixDateOptions', () => {
  it('offers the whole series, the free dates and the own one (spec 003083)', () => {
    expect(pretixDateOptions(DATES, '1', 'Ganze Reihe', (d) => `am ${d}`)).toEqual([
      { value: '', label: 'Ganze Reihe' },
      { value: '3', label: 'März · am 2027-03-11' },
      { value: '1', label: 'Januar' },
    ]);
  });
});

describe('pretixValue', () => {
  it('names the three fields of the form and reads them back', () => {
    const value = pretixValue(choice('a', 'b-1', '7'));
    expect(value).toEqual({ pretixSlug: 'a', pretixDate: '7', incomeBudgetId: 'b-1' });
    expect(pretixChoice(value)).toEqual(choice('a', 'b-1', '7'));
    expect(pretixChoice({})).toEqual(NO_PRETIX);
  });
});

describe('pretixSteps', () => {
  it('does nothing without a change', () => {
    const a = api();
    run(a, choice('a', 'x'), choice('a', 'x'));
    expect(a.link).not.toHaveBeenCalled();
    expect(a.setIncomeBudget).not.toHaveBeenCalled();
  });

  it('links a new event and sets its cost centre', () => {
    const a = api();
    run(a, NO_PRETIX, choice('a', 'b-1'));
    expect(a.link).toHaveBeenCalledWith('e-1', 'a', null);
    expect(a.setIncomeBudget).toHaveBeenCalledWith('e-1', 'b-1');
  });

  it('links a date and a new date of the same series', () => {
    const a = api();
    run(a, choice('s', 'b-1'), choice('s', 'b-1', '7'));
    expect(a.link).toHaveBeenCalledWith('e-1', 's', 7);
    expect(a.setIncomeBudget).toHaveBeenCalledWith('e-1', 'b-1');
    const b = api();
    run(b, choice('s', '', '7'), choice('s', '', '8'));
    expect(b.link).toHaveBeenCalledWith('e-1', 's', 8);
  });

  it('links without a cost centre and keeps it away without the right', () => {
    const a = api();
    run(a, choice('a', 'b-1'), choice('c'));
    expect(a.link).toHaveBeenCalledWith('e-1', 'c', null);
    expect(a.setIncomeBudget).not.toHaveBeenCalled();
    const b = api();
    run(b, choice('a'), choice('a', 'b-2'), false);
    expect(b.setIncomeBudget).not.toHaveBeenCalled();
  });

  it('clears the cost centre and removes the link', () => {
    const a = api();
    run(a, choice('a', 'b-1'), choice('a'));
    expect(a.setIncomeBudget).toHaveBeenCalledWith('e-1', null);
    const b = api();
    run(b, choice('a', 'b-1'), NO_PRETIX);
    expect(b.unlink).toHaveBeenCalledWith('e-1');
    expect(b.setIncomeBudget).not.toHaveBeenCalled();
  });
});
