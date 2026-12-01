import { render, screen, within } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { GremienApiService } from '@core/api/gremien.service';
import { AuthService } from '@core/auth/auth.service';
import { downloadBlob, MEDIA, ToastService } from '@stupa-makers/ui-kit';
import { runAxe } from '../../../../testing/a11y';
import { GREMIEN_TEST_NOW, attendance, gremienApiMock } from '../../../../testing/gremien-fixtures';
import { matchMediaQueries } from '../../../../testing/meeting-fixtures';
import { GREMIEN_NOW } from '../gremien.store';
import { GremiumAttendanceComponent } from './gremium-attendance.component';
import { loadErrorToast, retryLoadError } from '../../../../testing/load-error';

jest.mock('@stupa-makers/ui-kit', () => ({
  __esModule: true,
  ...jest.requireActual('@stupa-makers/ui-kit'),
  downloadBlob: jest.fn(),
}));

function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.readAsText(blob);
  });
}

async function setup(
  opts: { api?: ReturnType<typeof gremienApiMock>; phone?: boolean; fill?: boolean; manage?: boolean } = {},
) {
  localStorage.setItem('ap.locale', 'de');
  const restore = matchMediaQueries(...(opts.phone ? [MEDIA.phone] : []));
  const api = opts.api ?? gremienApiMock();
  const view = await render(GremiumAttendanceComponent, {
    inputs: { gremiumId: 'g-1', gremiumName: 'Studierendenparlament', fill: opts.fill ?? false },
    providers: [
      { provide: GremienApiService, useValue: api },
      { provide: GREMIEN_NOW, useValue: GREMIEN_TEST_NOW },
      { provide: AuthService, useValue: { canInGremium: () => opts.manage ?? false } },
      { provide: ApiClient, useValue: {} },
    ],
  });
  const toasts = () =>
    view.fixture.debugElement.injector
      .get(ToastService)
      .toasts()
      .map((t) => t.message);
  return { ...view, api, restore, toasts, cmp: view.fixture.componentInstance };
}

describe('GremiumAttendanceComponent', () => {
  let restore: (() => void) | null = null;
  afterEach(() => {
    restore?.();
    restore = null;
    localStorage.clear();
    (downloadBlob as jest.Mock).mockClear();
  });

  /** The quota sorts ascending: 1/2, 2/2, then the person without a meeting. */
  it('shows the matrix with the counts, the marks, the sums and the average', async () => {
    const view = await setup({ fill: true });
    restore = view.restore;
    expect(view.api.attendance).toHaveBeenCalledWith('g-1', { term: '2026-10-15' });
    expect((view.container as HTMLElement).classList.contains('gat-host--fill')).toBe(true);
    expect(view.cmp.rangeText()).toBe('Zeitraum: Okt 2026 – Sep 2027');

    const table = screen.getByRole('table');
    const heads = within(table).getAllByRole('columnheader').map((h) => h.textContent?.replace(/\s+/g, ' ').trim());
    expect(heads).toEqual(['Mitglied', 'Sep2 Sitzungen', 'Okt', 'Gesamt 2 Sitzungen']);

    const names = within(table)
      .getAllByRole('rowheader')
      .map((h) => (h.querySelector('.gat__name') ?? h).textContent?.trim());
    expect(names).toEqual(['Finn Schulze', 'Anna Berg', 'Kai Meier', 'Ø anwesend je Sitzung']);

    const cell = screen.getByRole('button', {
      name: 'Finn Schulze, September 2026: 1 von 2 Sitzungen anwesend, 1 entschuldigt, 1 Stimme übertragen',
    });
    expect(cell).toHaveTextContent('1/2');
    expect(cell.querySelector('.gat__ex:not(.gat__ex--dv)')?.textContent).toBe('1E');
    expect(cell.querySelector('.gat__ex--dv')?.textContent).toBe('1V');
    expect(screen.getByRole('button', { name: /^Anna Berg, September 2026/ }).classList.contains('gat__cell--full')).toBe(true);
    expect(screen.getByRole('img', { name: 'Finn Schulze, Oktober 2026: keine Sitzung' })).toHaveTextContent('–');
    expect(screen.getByRole('img', { name: 'Kai Meier, September 2026: nicht Mitglied' })).toBeTruthy();

    const rows = within(table).getAllByRole('row');
    expect(rows[1]).toHaveTextContent('50 %');
    expect(rows[3]).toHaveTextContent('0/0');
    expect(rows[3]).toHaveTextContent('—');
    expect([...rows[4].querySelectorAll('td')].map((c) => c.textContent?.trim())).toEqual(['1,5', '—', '1,5']);
    expect(screen.getByRole('list', { name: 'Legende' })).toHaveTextContent('Stimme übertragen');
    expect(await runAxe(view.container)).toHaveNoViolations();
  });

  it('opens the meetings of a month from a cell', async () => {
    const view = await setup();
    restore = view.restore;
    screen.getByRole('button', { name: /^Finn Schulze, September 2026/ }).click();
    view.fixture.detectChanges();
    expect(view.api.memberAttendance).toHaveBeenCalledWith('g-1', 'p-1', '2026-09');
    expect(screen.getByRole('dialog', { name: 'Finn Schulze · September 2026' })).toHaveTextContent(
      '1 von 2 Sitzungen anwesend, 1 entschuldigt, 1 Stimme übertragen',
    );
  });

  it('sorts by quota both ways and by name, and from the head', async () => {
    const view = await setup();
    restore = view.restore;
    const order = () => view.cmp.rows().map((r) => r.name);
    view.cmp.setSort('quotaDesc');
    expect(order()).toEqual(['Anna Berg', 'Finn Schulze', 'Kai Meier']);
    expect(view.cmp.sortText()).toBe('Sortierung: Quote absteigend');
    view.cmp.setSort('name');
    view.fixture.detectChanges();
    expect(order()).toEqual(['Anna Berg', 'Finn Schulze', 'Kai Meier']);
    expect(screen.getByRole('columnheader', { name: /Gesamt/ }).getAttribute('aria-sort')).toBe('none');
    view.cmp.setSort('odd');
    expect(view.cmp.sort()).toBe('quotaAsc');
    view.fixture.detectChanges();
    expect(screen.getByRole('columnheader', { name: /Gesamt/ }).getAttribute('aria-sort')).toBe('ascending');
    screen.getByRole('button', { name: /Gesamt/ }).click();
    view.fixture.detectChanges();
    expect(view.cmp.sort()).toBe('quotaDesc');
    expect(screen.getByRole('columnheader', { name: /Gesamt/ }).getAttribute('aria-sort')).toBe('descending');
    view.cmp.toggleQuotaSort();
    expect(view.cmp.sort()).toBe('quotaAsc');
  });

  it('filters by role and says when no one has it', async () => {
    const view = await setup();
    restore = view.restore;
    expect(view.cmp.roleOptions().map((o) => o.label)).toEqual(['Alle Rollen', 'Mitglied', 'Vorstand']);
    expect(view.cmp.roleText()).toBeNull();
    view.cmp.role.set('vorstand');
    expect(view.cmp.roleText()).toBe('Rolle: Vorstand');
    expect(view.cmp.rows().map((r) => r.name)).toEqual(['Anna Berg']);
    view.cmp.role.set('gone');
    view.fixture.detectChanges();
    expect(view.cmp.roleText()).toBe('Rolle: gone');
    expect(screen.getByText('Kein Mitglied hat diese Rolle.')).toBeTruthy();
  });

  it('reads another range with each preset and names the semesters', async () => {
    const view = await setup();
    restore = view.restore;
    expect(view.cmp.preset()).toBe('term');
    expect(view.cmp.rangeOptions().map((o) => o.label)).toEqual([
      'Amtszeit Okt 2026 – Sep 2027',
      'Amtszeit Okt 2025 – Sep 2026',
      'Letzte 6 Monate',
      'Letzte 12 Monate',
      'Letzte 24 Monate',
      'Wintersemester 26/27',
      'Sommersemester 2026',
    ]);
    view.cmp.setPreset('last12');
    view.fixture.detectChanges();
    expect(view.api.attendance).toHaveBeenLastCalledWith('g-1', { from: '2025-11', to: '2026-10' });
    view.cmp.setPreset('prevSemester');
    view.fixture.detectChanges();
    expect(view.api.attendance).toHaveBeenLastCalledWith('g-1', { from: '2026-04', to: '2026-09' });
    view.cmp.setPreset('term:2025-10-01');
    view.fixture.detectChanges();
    expect(view.api.attendance).toHaveBeenLastCalledWith('g-1', { term: '2025-10-01' });
    expect(view.cmp.rangeText()).toBe('Zeitraum: Okt 2025 – Sep 2026');
    view.cmp.setPreset('odd');
    expect(view.cmp.preset()).toBe('term');
  });

  it('exports the matrix as CSV', async () => {
    const view = await setup();
    restore = view.restore;
    screen.getByRole('button', { name: 'Als CSV exportieren' }).click();
    const [blob, name] = (downloadBlob as jest.Mock).mock.calls[0] as [Blob, string];
    expect(name).toBe('studierendenparlament-anwesenheit-2026-10-2027-09.csv');
    const lines = (await readBlob(blob)).replace(String.fromCharCode(0xfeff), '').split('\r\n');
    expect(lines[0]).toBe(
      'Mitglied;Rolle;September 2026 Sitzungen;September 2026 anwesend;September 2026 entschuldigt;September 2026 übertragen;' +
        'Oktober 2026 Sitzungen;Oktober 2026 anwesend;Oktober 2026 entschuldigt;Oktober 2026 übertragen;' +
        'Gesamt anwesend;Gesamt Sitzungen;Gesamt %',
    );
    expect(lines[1]).toBe('Finn Schulze;Mitglied;2;1;1;1;0;0;0;0;1;2;50');
    expect(lines[3]).toBe('Kai Meier;Mitglied;;;;;0;0;0;0;0;0;');
  });

  /** (spec 000920) */
  it('names the unexcused absences of the term with the limit, in the warning colour near it', async () => {
    const view = await setup();
    restore = view.restore;
    const finn = screen.getByRole('rowheader', { name: /Finn Schulze/ });
    expect(finn).toHaveTextContent('2 von 3 unentschuldigt');
    expect(finn.querySelector('.gat__absent')?.classList.contains('gat__absent--near')).toBe(true);
    expect(screen.getByRole('rowheader', { name: /Anna Berg/ }).querySelector('.gat__absent')).toBeNull();
  });

  it('shows the unexcused absences on a phone card too, plain below the limit', async () => {
    const data = attendance({ absenceLimit: 5 });
    const view = await setup({ phone: true, api: gremienApiMock({ attendance: jest.fn(() => of(data)) }) });
    restore = view.restore;
    const mark = screen.getByText('2 von 5 unentschuldigt');
    expect(mark.classList.contains('gat__absent--near')).toBe(false);
  });

  /** (spec 000923) */
  it('exports the attendance list of the range as XLSX for a person who leads meetings', async () => {
    const view = await setup({ manage: true });
    restore = view.restore;
    screen.getByRole('button', { name: 'Anwesenheitsliste (XLSX)' }).click();
    expect(view.api.attendanceExport).toHaveBeenCalledWith('g-1', '2026-10-01', '2027-09-30');
    const [, name] = (downloadBlob as jest.Mock).mock.calls[0] as [Blob, string];
    expect(name).toBe('studierendenparlament-anwesenheitsliste-2026-10-01-2027-09-30.xlsx');
    expect(view.cmp.exporting()).toBe(false);
  });

  it('hides the XLSX export without the right', async () => {
    const plain = await setup();
    restore = plain.restore;
    expect(screen.queryByRole('button', { name: 'Anwesenheitsliste (XLSX)' })).toBeNull();
  });

  it('reports a failed export', async () => {
    const view = await setup({
      manage: true,
      api: gremienApiMock({ attendanceExport: jest.fn(() => throwError(() => new Error('x'))) }),
    });
    restore = view.restore;
    view.cmp.exportList();
    expect(view.toasts()).toContain('Die Anwesenheitsliste konnte nicht erstellt werden.');
    expect(downloadBlob).not.toHaveBeenCalled();
  });

  it('starts no second export while one runs', async () => {
    const { Subject } = await import('rxjs');
    const pending = new Subject<Blob>();
    const view = await setup({ manage: true, api: gremienApiMock({ attendanceExport: jest.fn(() => pending) }) });
    restore = view.restore;
    view.cmp.exportList();
    view.cmp.exportList();
    expect(view.api.attendanceExport).toHaveBeenCalledTimes(1);
  });

  it('reads the matrix again after a late excuse', async () => {
    const view = await setup();
    restore = view.restore;
    view.api.attendance.mockClear();
    view.fixture.debugElement.query((d) => d.name === 'app-attendance-detail').triggerEventHandler('changed');
    expect(view.api.attendance).toHaveBeenCalledTimes(1);
  });

  it('exports nothing before the data is there', async () => {
    const view = await setup({ api: gremienApiMock({ attendance: jest.fn(() => throwError(() => new Error('x'))) }) });
    restore = view.restore;
    view.cmp.exportCsv();
    expect(downloadBlob).not.toHaveBeenCalled();
  });

  it('shows a grey skeleton for a range without a meeting', async () => {
    const empty = attendance({ months: [{ month: '2026-09', meetings: 0 }], rows: [] });
    const view = await setup({ api: gremienApiMock({ attendance: jest.fn(() => of(empty)) }) });
    restore = view.restore;
    expect(view.cmp.noMeetings()).toBe(true);
    expect(screen.getByText('Im Zeitraum gab es keine abgeschlossene Sitzung.').classList).toContain('sr-only');
    expect(screen.queryByRole('alert')).toBeNull();
    expect(view.container.querySelectorAll('.gat__ghostRow')).toHaveLength(4);
    expect(view.cmp.heads()[0].meetings).toBe('0 Sitzungen');
  });

  it('says when the range has no member', async () => {
    const empty = attendance({ months: [{ month: '2026-09', meetings: 1 }], rows: [] });
    const view = await setup({ api: gremienApiMock({ attendance: jest.fn(() => of(empty)) }) });
    restore = view.restore;
    expect(screen.getByText('Im Zeitraum gab es keine Mitglieder.')).toBeTruthy();
    expect(view.cmp.heads()[0].meetings).toBe('1 Sitzung');
    expect(view.cmp.averages().total).toBe('0,0');
  });

  it('reports a failed read and reads again', async () => {
    const attendanceFn = jest.fn((): ReturnType<GremienApiService['attendance']> => throwError(() => new Error('x')));
    const view = await setup({ api: gremienApiMock({ attendance: attendanceFn }) });
    restore = view.restore;
    expect(loadErrorToast()).toContain('Die Anwesenheit konnte nicht geladen werden.');
    attendanceFn.mockReturnValue(of(attendance()));
    retryLoadError();
    view.fixture.detectChanges();
    expect(loadErrorToast()).toBeNull();
    expect(screen.getByRole('table')).toBeTruthy();
  });

  it('shows a card per person on a phone and opens the bottom sheet', async () => {
    const view = await setup({ phone: true });
    restore = view.restore;
    expect(screen.queryByRole('table')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Als CSV exportieren' })).toBeNull();
    const cards = screen.getAllByRole('button', { name: /anwesend/ });
    expect(cards.map((c) => c.getAttribute('aria-label'))).toEqual([
      'Anna Berg, 2 von 2 anwesend',
      'Finn Schulze, 1 von 2 anwesend, 2 von 3 unentschuldigt',
      'Kai Meier, 0 von 0 anwesend',
    ]);
    expect(cards[1].querySelector('.gat__dot--ex')).toBeTruthy();
    expect(cards[1].querySelector('.gat__dot--dv')).toBeTruthy();
    cards[1].click();
    view.fixture.detectChanges();
    expect(view.api.memberAttendance).toHaveBeenCalledWith('g-1', 'p-1', '2026-09');
    expect(screen.getByRole('dialog', { name: 'Finn Schulze' })).toHaveTextContent(
      'Mitglied · 1 von 2 anwesend · Okt 2026 – Sep 2027',
    );
    expect(await runAxe(view.container)).toHaveNoViolations();
  });

  it('copes with a person without a role and a row shorter than the months', async () => {
    const data = attendance();
    const odd = attendance({
      rows: [
        {
          principalId: 'p-9',
          displayName: null,
          roleKey: null,
          roleName: null,
          isSelf: false,
          unexcused: 0,
          cells: [{ month: '2026-09', member: true, present: 1, excused: 0, delegated: 0 }, { month: '2026-11', member: true, present: 0, excused: 0, delegated: 0 }, { month: '2026-12', member: true, present: 0, excused: 0, delegated: 0 }],
        },
        { ...data.rows[0], cells: data.rows[0].cells.slice(0, 1) },
      ],
    });
    const view = await setup({ phone: true, api: gremienApiMock({ attendance: jest.fn(() => of(odd)) }) });
    restore = view.restore;
    expect(view.cmp.roleOptions()).toHaveLength(2);
    const rows = view.cmp.rows();
    expect(rows[1].name).toBe('—');
    expect(rows[1].role).toBe('');
    expect(rows[1].cells[2].view.kind).toBe('none');
    view.cmp.openPerson(rows[0], null);
    expect(view.api.memberAttendance).toHaveBeenCalledTimes(1);
  });

  it('reads no month for a person without a meeting in the range', async () => {
    const view = await setup({ phone: true });
    restore = view.restore;
    screen.getByRole('button', { name: 'Kai Meier, 0 von 0 anwesend' }).click();
    view.fixture.detectChanges();
    expect(view.api.memberAttendance).not.toHaveBeenCalled();
  });

  describe('poolRows ((spec 001310), 001311, 001312, 001313)', () => {
    const withPool = () => {
      const data = attendance();
      return attendance({
        rows: [
          ...data.rows,
          {
            principalId: 'p-7',
            displayName: 'Lea Pool',
            roleKey: null,
            roleName: null,
            isSelf: false,
            unexcused: 0,
            pool: true,
            cells: [
              { month: '2026-09', member: true, present: 1, excused: 0, delegated: 0 },
              { month: '2026-10', member: true, present: 0, excused: 0, delegated: 0 },
            ],
          },
          {
            principalId: 'p-1',
            displayName: 'Finn Schulze',
            roleKey: null,
            roleName: null,
            isSelf: false,
            unexcused: 0,
            pool: true,
            cells: [
              { month: '2026-09', member: true, present: 0, excused: 0, delegated: 0 },
              { month: '2026-10', member: true, present: 0, excused: 0, delegated: 0 },
            ],
          },
        ],
      });
    };
    const poolApi = () => gremienApiMock({ attendance: jest.fn(() => of(withPool())) });

    it('shows the pool substitutes in an own row group after the members', async () => {
      const view = await setup({ api: poolApi() });
      restore = view.restore;
      expect(view.cmp.memberRows().map((r) => r.name)).toEqual(['Finn Schulze', 'Anna Berg', 'Kai Meier']);
      expect(view.cmp.poolRows().map((r) => r.name)).toEqual(['Finn Schulze', 'Lea Pool']);
      const table = screen.getByRole('table');
      expect(within(table).getByText('Pool-Vertretungen')).toBeTruthy();
      const seat = screen.getByRole('button', { name: 'Lea Pool, September 2026: 1 von 2 Sitzungen vertreten' });
      expect(seat).toHaveTextContent('1/2');
      const rows = within(table).getAllByRole('row');
      const lea = rows.find((r) => r.textContent?.includes('Lea Pool'));
      expect(lea).toHaveTextContent('1/2');
      expect(lea).not.toHaveTextContent('%');
      const foot = rows[rows.length - 1];
      expect([...foot.querySelectorAll('td')].map((c) => c.textContent?.trim())).toEqual(['2,0', '—', '2,0']);
      expect(await runAxe(view.container)).toHaveNoViolations();
    });

    it('opens the seats of a month with the pool flag', async () => {
      const view = await setup({ api: poolApi() });
      restore = view.restore;
      screen.getByRole('button', { name: /^Lea Pool, September 2026/ }).click();
      view.fixture.detectChanges();
      expect(view.api.memberAttendance).toHaveBeenCalledWith('g-1', 'p-7', '2026-09', true);
      expect(screen.getByRole('dialog', { name: 'Lea Pool · September 2026' })).toHaveTextContent(
        '1 von 2 Sitzungen vertreten',
      );
    });

    it('filters the pool substitutes with the role chip and exports them in the CSV', async () => {
      const view = await setup({ api: poolApi() });
      restore = view.restore;
      expect(view.cmp.roleOptions().map((o) => o.label)).toContain('Pool-Vertretung');
      view.cmp.role.set('__pool');
      expect(view.cmp.rows().map((r) => r.name)).toEqual(['Finn Schulze', 'Lea Pool']);
      view.cmp.role.set('member');
      expect(view.cmp.rows().map((r) => [r.name, r.pool])).toEqual([
        ['Finn Schulze', false],
        ['Kai Meier', false],
      ]);
      view.cmp.role.set('');
      view.cmp.exportCsv();
      const csv = await readBlob((downloadBlob as jest.Mock).mock.calls[0][0] as Blob);
      expect(csv).toContain('Lea Pool;Pool-Vertretung');
    });

    it('shows the pool cards under their title on a phone', async () => {
      const view = await setup({ api: poolApi(), phone: true });
      restore = view.restore;
      expect(screen.getByRole('heading', { name: 'Pool-Vertretungen' })).toBeTruthy();
      const card = screen.getByRole('button', { name: 'Lea Pool, 1 von 2 Sitzungen vertreten' });
      card.click();
      view.fixture.detectChanges();
      expect(view.api.memberAttendance).toHaveBeenCalledWith('g-1', 'p-7', '2026-09', true);
      expect(screen.getByRole('dialog', { name: 'Lea Pool' })).toHaveTextContent(
        'Pool-Vertretung · 1 von 2 Sitzungen vertreten',
      );
    });
  });

  describe('emptyMonth (spec github.com/STUPA-MAKERS/ui-kit:000610)', () => {
    it('shows a month without a meeting as a narrow column with a dash in every row', async () => {
      const view = await setup();
      restore = view.restore;
      const table = screen.getByRole('table');
      const head = within(table).getByRole('columnheader', { name: /Okt/ });
      expect(head.classList.contains('gat__th--empty')).toBe(true);
      expect(head.querySelector('.gat__meetings')).toBeNull();
      expect(table.querySelectorAll('col.gat__colMonth--empty')).toHaveLength(1);
      const dashes = within(table).getAllByRole('img', { name: /Oktober 2026: keine Sitzung$/ });
      expect(dashes.map((d) => d.textContent)).toEqual(['–', '–', '–']);
      expect(dashes.every((d) => d.classList.contains('gat__dash'))).toBe(true);
      expect(table.querySelector('tfoot .gat__td--empty')).toHaveTextContent('—');
    });
  });

  describe('cellBadges (spec github.com/STUPA-MAKERS/ui-kit:000611)', () => {
    it('puts "nE" and "nV" inside the cell and in the legend, and mutes a cell without a presence', async () => {
      const data = attendance();
      const none = attendance({
        rows: [
          data.rows[0],
          {
            ...data.rows[0],
            principalId: 'p-0',
            displayName: 'Nora Null',
            cells: data.rows[0].cells.map((c) => ({ ...c, present: 0, excused: 2, delegated: 0 })),
          },
        ],
      });
      const view = await setup({ api: gremienApiMock({ attendance: jest.fn(() => of(none)) }) });
      restore = view.restore;
      const cell = screen.getByRole('button', { name: /^Finn Schulze, September 2026/ });
      expect([...cell.querySelectorAll('.gat__ex')].map((b) => b.textContent)).toEqual(['1E', '1V']);
      expect(cell.classList.contains('gat__cell--zero')).toBe(false);
      const zero = screen.getByRole('button', { name: /^Nora Null, September 2026/ });
      expect(zero).toHaveTextContent('0/2');
      expect(zero.querySelector('.gat__ex')?.textContent).toBe('2E');
      expect(zero.classList.contains('gat__cell--zero')).toBe(true);
      const legend = screen.getByRole('list', { name: 'Legende' });
      expect([...legend.querySelectorAll('.gat__ex')].map((b) => b.textContent)).toEqual(['1E', '1V']);
    });
  });
});
