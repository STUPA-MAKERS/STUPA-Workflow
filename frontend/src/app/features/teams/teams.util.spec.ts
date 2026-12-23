import type { TeamAttendanceMonth, TeamAttendanceRow } from '@core/api/team-tabs.service';
import { teamInfo } from '../../../testing/teams-fixtures';
import {
  cellStrength,
  infoEmpty,
  teamTree,
  infoTabShown,
  infoUrlShown,
  infoUrlValid,
  cellView,
  fileSlug,
  localized,
  monthAverages,
  monthDate,
  monthKey,
  oneDecimal,
  personName,
  presetRange,
  rangeLabel,
  roleRank,
  rowTotals,
  semesterOf,
  shiftMonth,
  sortRows,
  toCsv,
  rangeDays,
  readsRoleHistory,
  readsRootRoles,
} from './teams.util';

const MONTHS: TeamAttendanceMonth[] = [
  { month: '2026-08', meetings: 0 },
  { month: '2026-09', meetings: 2 },
  { month: '2026-10', meetings: 1 },
];

function row(name: string | null, cells: [boolean, number][], id = name ?? 'x'): TeamAttendanceRow {
  return {
    principalId: id,
    displayName: name,
    roleKey: 'member',
    roleName: { de: 'Mitglied' },
    isSelf: false,
    unexcused: 0,
    cells: cells.map(([member, present], i) => ({
      month: MONTHS[i].month,
      member,
      present,
      excused: 0,
      delegated: 0,
    })),
  };
}

describe('teams.util', () => {
  it('orders the roles as the server does', () => {
    expect(['member', 'kasse', 'manager', 'vorstand', null].map(roleRank)).toEqual([3, 2, 1, 0, 2]);
  });

  it('picks the text of the locale, then German, then any', () => {
    expect(localized({ de: 'Vorstand', en: 'Board' }, 'en')).toBe('Board');
    expect(localized({ de: 'Vorstand' }, 'en')).toBe('Vorstand');
    expect(localized({ fr: 'Bureau' }, 'en')).toBe('Bureau');
    expect(localized({}, 'en', 'x')).toBe('x');
    expect(localized(null, 'de', 'key')).toBe('key');
    expect(localized(undefined, 'de')).toBe('');
  });

  it('counts months', () => {
    expect(monthKey(new Date(2026, 0, 31))).toBe('2026-01');
    expect(monthDate('2026-10').getMonth()).toBe(9);
    expect(shiftMonth('2026-01', -1)).toBe('2025-12');
    expect(shiftMonth('2026-11', 3)).toBe('2027-02');
  });

  it('names months and ranges', () => {
    expect(rangeLabel('2026-05', '2026-10', 'de')).toBe('Mai – Okt 2026');
    expect(rangeLabel('2025-11', '2026-04', 'de')).toBe('Nov 2025 – Apr 2026');
    expect(rangeLabel('2026-10', '2026-10', 'de')).toBe('Okt 2026');
  });

  it('gives the months of each preset', () => {
    const oct = new Date(2026, 9, 15);
    expect(presetRange('last6', oct)).toEqual({ from: '2026-05', to: '2026-10' });
    expect(presetRange('last12', oct)).toEqual({ from: '2025-11', to: '2026-10' });
    expect(presetRange('last24', oct)).toEqual({ from: '2024-11', to: '2026-10' });
    expect(presetRange('semester', oct)).toEqual({ from: '2026-10', to: '2027-03' });
    expect(presetRange('prevSemester', oct)).toEqual({ from: '2026-04', to: '2026-09' });
    expect(presetRange('semester', new Date(2026, 5, 1))).toEqual({ from: '2026-04', to: '2026-09' });
    expect(presetRange('semester', new Date(2026, 1, 1))).toEqual({ from: '2025-10', to: '2026-03' });
  });

  it('tells the semester of a range', () => {
    expect(semesterOf({ from: '2026-04', to: '2026-09' })).toEqual({ summer: true, year: 2026 });
    expect(semesterOf({ from: '2025-10', to: '2026-03' })).toEqual({ summer: false, year: 2025 });
    expect(semesterOf({ from: '2026-05', to: '2026-10' })).toBeNull();
    expect(semesterOf({ from: '2026-04', to: '2026-10' })).toBeNull();
  });

  it('shows a cell as not a member, no meeting or counts', () => {
    const cell = { month: '2026-09', member: true, present: 1, excused: 1, delegated: 0 };
    expect(cellView({ ...cell, member: false }, 2).kind).toBe('na');
    expect(cellView(cell, 0).kind).toBe('none');
    expect(cellView(cell, 2)).toEqual({ kind: 'count', share: 0.5, present: 1, held: 2, excused: 1, delegated: 0 });
    expect(cellView({ ...cell, present: 3 }, 2).share).toBe(1);
  });

  it('mixes the accent by the share', () => {
    expect(cellStrength(1)).toBe(100);
    expect(cellStrength(0)).toBe(0);
    expect(cellStrength(0.5)).toBe(45);
  });

  /** A cell without a month counts no meeting. */
  it('sums a row over the months of the membership only', () => {
    const r = row('A', [
      [true, 0],
      [true, 1],
      [false, 0],
    ]);
    expect(rowTotals(r, MONTHS)).toEqual({ present: 1, held: 2, pct: 50 });
    expect(rowTotals(row('B', [[true, 0], [false, 0], [false, 0]]), MONTHS).pct).toBeNull();
    expect(rowTotals(row('C', [[true, 0], [true, 2], [true, 1]]), MONTHS.slice(0, 2)).held).toBe(2);
  });

  it('names a person', () => {
    expect(personName('  ')).toBe('—');
    expect(personName(null)).toBe('—');
    expect(personName('Mara')).toBe('Mara');
  });

  it('sorts by quota with ties by name, rows without meetings last', () => {
    const full = row('Zoe', [[true, 0], [true, 2], [true, 1]]);
    const half = row('Ben', [[true, 0], [true, 1], [true, 0]]);
    const halfToo = row('Ada', [[true, 0], [true, 1], [true, 0]]);
    const none = row('Cem', [[true, 0], [false, 0], [false, 0]]);
    const noneToo = row(null, [[false, 0], [false, 0], [false, 0]]);
    const rows = [full, none, half, noneToo, halfToo];
    const names = (rs: TeamAttendanceRow[]) => rs.map((r) => r.displayName);
    expect(names(sortRows(rows, MONTHS, 'quotaAsc', 'de'))).toEqual(['Ada', 'Ben', 'Zoe', 'Cem', null]);
    expect(names(sortRows(rows, MONTHS, 'quotaDesc', 'de'))).toEqual(['Zoe', 'Ada', 'Ben', 'Cem', null]);
    expect(names(sortRows(rows, MONTHS, 'name', 'de'))).toEqual(['Ada', 'Ben', 'Cem', 'Zoe', null]);
    const nameless = row(null, [[true, 0], [true, 1], [true, 0]], 'y');
    expect(names(sortRows([nameless, half, noneToo], MONTHS, 'name', 'de'))).toEqual(['Ben', null, null]);
  });

  /** A row with more cells than months adds nothing beyond the months. */
  it('averages the present members per meeting', () => {
    const rows = [row('A', [[true, 0], [true, 2], [true, 1]]), row('B', [[true, 0], [true, 1], [true, 0]])];
    expect(monthAverages(rows, MONTHS)).toEqual({ months: [null, 1.5, 1], total: 4 / 3 });
    expect(monthAverages([], [{ month: '2026-08', meetings: 0 }])).toEqual({ months: [null], total: null });
    expect(monthAverages(rows, MONTHS.slice(0, 2)).months).toEqual([null, 1.5]);
    expect(oneDecimal(27, 'de')).toBe('27,0');
    expect(oneDecimal(2.25, 'en')).toBe('2.3');
  });

  it('writes a CSV for a spreadsheet', () => {
    const csv = toCsv([
      ['Name', 'Wert'],
      ['A;B', '"x"'],
      ['=1+1', null],
      [undefined, 3],
    ]);
    expect(csv).toBe('﻿Name;Wert\r\n"A;B";"""x"""\r\n\'=1+1;\r\n;3\r\n');
  });

  it('makes a file name part', () => {
    expect(fileSlug('Fachschaft Wirtschaft & Recht')).toBe('fachschaft-wirtschaft-recht');
    expect(fileSlug('Ärzte-Ausschuss')).toBe('arzte-ausschuss');
    expect(fileSlug('!!!')).toBe('team');
  });
});

describe('rangeDays', () => {
  it('gives the first and the last day of a range of months', () => {
    expect(rangeDays({ from: '2026-10', to: '2027-02' })).toEqual({ from: '2026-10-01', to: '2027-02-28' });
    expect(rangeDays({ from: '2024-02', to: '2024-02' })).toEqual({ from: '2024-02-01', to: '2024-02-29' });
  });

  it('checks the Info links and when the tab shows (spec 001012, 001015)', () => {
    expect(infoUrlValid('https://wiki.example.org')).toBe(true);
    expect(infoUrlValid(' MAILTO:a@b.de ')).toBe(true);
    expect(infoUrlValid('https://')).toBe(false);
    expect(infoUrlValid('javascript:alert(1)')).toBe(false);
    expect(infoUrlShown('mailto:a@b.de')).toBe('a@b.de');
    expect(infoUrlShown('https://w.de')).toBe('https://w.de');
    expect(infoEmpty(teamInfo({ bodyMd: '  ' }))).toBe(true);
    expect(infoTabShown(undefined)).toBe(true);
    expect(infoTabShown(null)).toBe(true);
    expect(infoTabShown(teamInfo())).toBe(false);
    expect(infoTabShown(teamInfo({ canEdit: true }))).toBe(true);
    expect(infoTabShown(teamInfo({ links: [{ label: 'W', url: 'https://w.de' }] }))).toBe(true);
  });
});

describe('teamTree (spec 003527)', () => {
  const t = (id: string, parentId: string | null = null) => ({ id, parentId });

  it('puts each sub-team under its parent, one level deeper', () => {
    const tree = teamTree([t('a'), t('b'), t('a1', 'a'), t('a11', 'a1'), t('b1', 'b')]);
    expect(tree.map((n) => [n.team.id, n.depth])).toEqual([
      ['a', 0],
      ['a1', 1],
      ['a11', 2],
      ['b', 0],
      ['b1', 1],
    ]);
  });

  it('starts a tree for a team whose parent is not shown', () => {
    expect(teamTree([t('x1', 'x')]).map((n) => [n.team.id, n.depth])).toEqual([['x1', 0]]);
  });
});

describe('who reads the holders of roles (spec 003909, 003572)', () => {
  const auth = (...held: string[]) => ({
    can: (p: string) => held.includes(p),
    canInTeam: (id: string, p: string) => held.includes(`${id}:${p}`),
  });

  it.each(['org.admin.role.manage', 'org.admin.office.assign'])('%s reads all of them', (key) => {
    expect(readsRootRoles(auth(key))).toBe(true);
    expect(readsRoleHistory(auth(key), 'g-1')).toBe(true);
  });

  it('a role manager of a team reads the history of that team only', () => {
    const manager = auth('g-1:team.role.manage');
    expect(readsRootRoles(manager)).toBe(false);
    expect(readsRoleHistory(manager, 'g-1')).toBe(true);
    expect(readsRoleHistory(manager, 'g-2')).toBe(false);
  });
});
