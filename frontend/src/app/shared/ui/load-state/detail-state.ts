import { computed, type Signal } from '@angular/core';

/** The case of a detail page that reads one record (spec github.com/STUPA-MAKERS/ui-kit:003113). */
export type DetailState = 'loading' | 'notFound' | 'error' | 'ready' | 'none';

/**
 * The case of a detail page from its signals: `loading` while the read runs, `notFound` and
 * `error` after a failed read, `ready` while the record is there, else `none`. The first true
 * signal wins, in this order.
 */
export function detailStateOf(
  loading: Signal<boolean>,
  notFound: Signal<boolean>,
  error: Signal<boolean>,
  record: Signal<unknown>,
): Signal<DetailState> {
  return computed(() =>
    loading()
      ? 'loading'
      : notFound()
        ? 'notFound'
        : error()
          ? 'error'
          : record() !== null && record() !== undefined
            ? 'ready'
            : 'none',
  );
}
