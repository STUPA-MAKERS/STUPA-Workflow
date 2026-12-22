import type { IconName, ListRow, LoadState } from '@stupa-makers/ui-kit';
import type { StaffRead } from '../../staff/staff-resource';

/** The key of the permission of the settings pages of the feature (spec 003601). */
export const STAFF_SETTINGS_KEY = 'org.admin.staff.manage';

/** The rows of a list page from a read: its load state, its error with a retry, its empty face. */
export function readRows<T>(
  source: StaffRead<readonly T[]>,
  row: (item: T) => ListRow,
  empty: { readonly icon: IconName; readonly heading: string },
  error: string,
): LoadState<readonly ListRow[]> {
  const list = source.value();
  if (!list) {
    return source.error() === undefined
      ? { state: 'loading' }
      : { state: 'error', message: error, retry: () => source.reload() };
  }
  return list.length ? { state: 'ready', data: list.map(row) } : { state: 'empty', ...empty };
}
