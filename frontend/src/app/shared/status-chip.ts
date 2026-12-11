import type { StatusDef } from '@core/api/statuses.service';
import type { FilterDef } from '@stupa-makers/ui-kit';

/** The key of the chip Status, also its URL parameter. */
export const STATUS_CHIP = 'status';

/** The keys of the statuses of the kind `open`, in the order of the list (spec 003036). */
export const openKeys = (statuses: readonly StatusDef[]): readonly string[] =>
  statuses.filter((s) => s.phase === 'open').map((s) => s.key);

/** The picked keys of the chip from a value of the screen query. */
export function pickedKeys(value: unknown): readonly string[] {
  if (Array.isArray(value)) return value.filter((v): v is string => typeof v === 'string' && v !== '');
  return typeof value === 'string' && value !== '' ? [value] : [];
}

/**
 * The chip Status of a list (spec 003440): the statuses of the status list in their order,
 * with all statuses of the kind `open` picked while the address names none.
 */
export function statusChip(label: string, statuses: readonly StatusDef[], name: (s: StatusDef) => string): FilterDef {
  return {
    key: STATUS_CHIP,
    label,
    kind: 'multi',
    options: statuses.map((s) => ({ value: s.key, label: name(s) })),
    value: openKeys(statuses),
  };
}

/** The keys that the list reads: the picked keys, else the statuses of the kind `open`. */
export const wantedKeys = (picked: readonly string[], statuses: readonly StatusDef[]): readonly string[] =>
  picked.length ? picked : openKeys(statuses);
