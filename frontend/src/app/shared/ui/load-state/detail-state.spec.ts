import { signal } from '@angular/core';
import { detailStateOf } from './detail-state';

describe('detailStateOf', () => {
  const make = (loading: boolean, notFound: boolean, error: boolean, record: unknown) =>
    detailStateOf(signal(loading), signal(notFound), signal(error), signal(record))();

  it('names the first true case in order', () => {
    expect(make(true, true, true, {})).toBe('loading');
    expect(make(false, true, true, {})).toBe('notFound');
    expect(make(false, false, true, {})).toBe('error');
    expect(make(false, false, false, {})).toBe('ready');
    expect(make(false, false, false, null)).toBe('none');
  });
});
