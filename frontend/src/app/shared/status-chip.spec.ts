import { DEFAULT_STATUS_LISTS } from '@core/api/statuses.service';
import { openKeys, pickedKeys, statusChip, wantedKeys } from './status-chip';

describe('status-chip (spec 003440)', () => {
  const list = DEFAULT_STATUS_LISTS.order;

  it('offers the statuses of the list in their order and picks those of the kind open', () => {
    const chip = statusChip('Status', list, (s) => s.name['de'] ?? s.key);
    expect(chip.kind).toBe('multi');
    expect(chip.options?.map((o) => o.label)).toEqual(['Geplant', 'Bestellt', 'Geliefert', 'Storniert']);
    expect(chip.value).toEqual(['planned', 'ordered']);
  });

  it('reads the picked keys and falls back to the statuses of the kind open', () => {
    expect(pickedKeys(['delivered', ''])).toEqual(['delivered']);
    expect(pickedKeys('cancelled')).toEqual(['cancelled']);
    expect(pickedKeys(null)).toEqual([]);
    expect(wantedKeys(['delivered'], list)).toEqual(['delivered']);
    expect(wantedKeys([], list)).toEqual(openKeys(list));
  });
});
