import { signal } from '@angular/core';
import type { StaffRead } from '../../staff/staff-resource';
import { readRows } from './staff-admin.util';

/** The rows of a list page of the section "Personal" (spec 003906, spec 003907). */
describe('readRows', () => {
  const empty = { icon: 'list', heading: 'Nichts' } as const;

  function source(value: readonly string[] | undefined, error?: unknown) {
    const reload = jest.fn();
    const read: StaffRead<readonly string[]> = {
      value: signal(value),
      error: signal(error),
      isLoading: signal(value === undefined && error === undefined),
      reload,
    };
    return { read, reload };
  }
  const row = (id: string) => ({ id, title: id });

  it('is loading before the first answer', () => {
    expect(readRows(source(undefined).read, row, empty, 'Fehler')).toEqual({ state: 'loading' });
  });

  it('gives the error with a retry that reads again', () => {
    const { read, reload } = source(undefined, new Error('down'));
    const rows = readRows(read, row, empty, 'Fehler');
    expect(rows).toMatchObject({ state: 'error', message: 'Fehler' });
    if (rows.state === 'error') rows.retry?.();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('gives the empty face for an empty list and one row per element', () => {
    expect(readRows(source([]).read, row, empty, 'Fehler')).toEqual({ state: 'empty', ...empty });
    expect(readRows(source(['a', 'b']).read, row, empty, 'Fehler')).toEqual({
      state: 'ready',
      data: [row('a'), row('b')],
    });
  });
});
