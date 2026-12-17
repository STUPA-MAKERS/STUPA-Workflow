import { BALANCES, DETAIL, EMPLOYMENT, absence, day, entry, month, monthRow, tDe } from '../../../testing/staff-fixtures';
import {
  absenceRows,
  absenceSpan,
  absenceStatus,
  balanceFacts,
  correctionRows,
  dayRows,
  daysText,
  employmentRows,
  employmentSpan,
  entrySpan,
  hoursText,
  marksOf,
  momentOf,
  monthFacts,
  monthKey,
  monthOf,
  monthRowId,
  monthRows,
  monthStatus,
  monthTitle,
  parseHours,
  parseMonth,
  parseMonthRowId,
  shiftMonth,
  signedHours,
  startValueRows,
  today,
  valueSetRows,
  weekdayLabel,
  type AbsenceRights,
  monthForm,
  yearForm,
} from './staff.util';
import type { Translate } from '@core/i18n/translations';

const t = tDe as Translate;
const DE = 'de-DE';
const NOBODY: AbsenceRights = { own: false, manages: false, approves: false, named: false };

describe('staff.util: times and months', () => {
  it('writes minutes as hours and minutes, with and without a sign', () => {
    expect(hoursText(485)).toBe('8:05');
    expect(hoursText(-75)).toBe('−1:15');
    expect(signedHours(30)).toBe('+0:30');
    expect(signedHours(-75)).toBe('−1:15');
    expect(signedHours(0)).toBe('0:00');
    expect(daysText('12.5', DE)).toBe('12,5');
  });

  it('reads hours as H:MM or as a number, and nothing else', () => {
    expect(parseHours('8:30')).toBe(510);
    expect(parseHours(' −1:15 ')).toBe(-75);
    expect(parseHours('8,5')).toBe(510);
    expect(parseHours('-2')).toBe(-120);
    expect(parseHours('8:75')).toBeNull();
    expect(parseHours('acht')).toBeNull();
    expect(parseHours('')).toBeNull();
  });

  it('reads, shifts and names a month', () => {
    expect(parseMonth('2026-03')).toEqual({ year: 2026, month: 3 });
    expect(parseMonth('2026-03-14')).toEqual({ year: 2026, month: 3 });
    expect(parseMonth('2026-13')).toBeNull();
    expect(parseMonth(null)).toBeNull();
    expect(monthKey({ year: 2026, month: 3 })).toBe('2026-03');
    expect(shiftMonth({ year: 2026, month: 1 }, -1)).toEqual({ year: 2025, month: 12 });
    expect(shiftMonth({ year: 2026, month: 12 }, 1)).toEqual({ year: 2027, month: 1 });
    expect(monthOf(new Date(2026, 2, 14))).toEqual({ year: 2026, month: 3 });
    expect(monthTitle({ year: 2026, month: 3 }, DE)).toBe('März 2026');
    expect(today(new Date(2026, 2, 4))).toBe('2026-03-04');
    expect(momentOf('2026-03-02', '08:00')).toBe(new Date(2026, 2, 2, 8, 0).toISOString());
  });

  it('writes the span of an entry, also while it runs', () => {
    expect(entrySpan(entry(), DE)).toBe('08:00–16:30');
    expect(entrySpan(entry({ endsAt: null }), DE)).toBe('08:00–');
  });

  it('keeps the employment and the month in the id of a month row', () => {
    const id = monthRowId(monthRow());
    expect(id).toBe('e-1:2026-02');
    expect(parseMonthRowId(id)).toEqual({ employmentId: 'e-1', year: 2026, month: 2 });
    expect(parseMonthRowId('e-1')).toBeNull();
    expect(parseMonthRowId(':2026-02')).toBeNull();
  });
});

describe('staff.util: marks (spec 003609)', () => {
  it('gives a mark its name and only the text of the settings', () => {
    expect(marksOf(['missing_break', 'unknown'], {}, t)).toEqual([{ name: 'Pause fehlt', text: '' }]);
    expect(marksOf(['long_day'], { long_day: ' Bitte melden ' }, t)).toEqual([
      { name: 'Langer Tag', text: 'Bitte melden' },
    ]);
  });
});

describe('staff.util: the rows of a month', () => {
  it('shows a work day with its entries, absences, marks and sums', () => {
    const m = month({
      days: [
        day({
          marks: ['missing_break'],
          entries: [entry({ remark: 'Messe' }), entry({ id: 'en-2', breakMinutes: 0 })],
          absences: [
            { id: 'a-1', kind: 'Urlaub', part: '0.5' },
            { id: 'a-2', kind: null, part: '1.0' },
          ],
        }),
        day({ day: '2026-03-07', soll: 0, entries: [], free: true }),
      ],
    });
    const rows = dayRows(m, { missing_break: 'Pause nachtragen' }, DE, t, true);
    expect(rows).toHaveLength(1);
    expect(rows[0].row.title).toBe('Mo, 02.03.2026');
    expect(rows[0].sub).toBe(
      '08:00–16:30 · Pause 30 min · Messe · 08:00–16:30 · Urlaub (halber Tag) · abwesend · Pause nachtragen',
    );
    expect(rows[0].marks).toEqual([{ name: 'Pause fehlt', text: 'Pause nachtragen' }]);
    expect(rows[0].trailing).toBe('SOLL 8:00 · IST 8:00 · 0:00');
    expect(rows[0].actions.map((a) => a.key)).toEqual([
      'add:2026-03-02',
      'edit:en-1',
      'delete:en-1',
      'edit:en-2',
      'delete:en-2',
    ]);
  });

  it('gives a reader no action and keeps a free day with an entry', () => {
    const m = month({ days: [day({ soll: 0, free: true }), day({ day: '2026-03-03', soll: 0, entries: [], absences: [{ id: 'a', kind: 'Krankheit', part: '1.0' }] })] });
    const rows = dayRows(m, {}, DE, t, false);
    expect(rows).toHaveLength(2);
    expect(rows[0].actions).toEqual([]);
    expect(rows[1].sub).toBe('Krankheit');
  });

  it('lists the facts of a month and leaves out an empty one', () => {
    const open = monthFacts(month({ reason: 'Tag fehlt' }), DE, t);
    expect(open.map((f) => f.label)).toEqual(['SOLL', 'IST', 'Differenz', 'Zeitguthaben', 'Resturlaub 2026', 'Grund der Rückgabe']);
    const signed = monthFacts(
      month({ state: 'signed_off', reason: 'alt', closedBy: 'Erika', closedAt: '2026-04-01T09:00:00', signedBy: 'Max', signedAt: '2026-04-02T10:00:00' }),
      DE,
      t,
    );
    expect(signed.find((f) => f.label === 'Abgeschlossen von')?.value).toBe('Erika, 01.04.2026 09:00');
    expect(signed.find((f) => f.label === 'Abgezeichnet von')?.value).toBe('Max, 02.04.2026 10:00');
    expect(signed.some((f) => f.label === 'Grund der Rückgabe')).toBe(false);
    expect(monthFacts(month(), DE, t).some((f) => f.label === 'Grund der Rückgabe')).toBe(false);
  });

  it('names the states', () => {
    expect(monthStatus('closed', t)).toEqual({ label: 'Abgeschlossen', kind: 'warn' });
    expect(absenceStatus('rejected', t)).toEqual({ label: 'Abgelehnt', kind: 'error' });
  });
});

describe('staff.util: absences', () => {
  it('writes the span with its half days', () => {
    expect(absenceSpan(absence(), DE, t)).toBe('09.03.2026 – 11.03.2026');
    expect(absenceSpan(absence({ firstHalf: true, lastHalf: true }), DE, t)).toBe(
      '09.03.2026 – 11.03.2026 (erster Tag halb, letzter Tag halb)',
    );
    expect(absenceSpan(absence({ lastDay: '2026-03-09', firstHalf: true, lastHalf: true }), DE, t)).toBe(
      '09.03.2026 (erster Tag halb)',
    );
  });

  it('gives each reader the steps of the state', () => {
    const keys = (a: ReturnType<typeof absence>, rights: Partial<AbsenceRights>) =>
      absenceRows([a], { ...NOBODY, ...rights }, {}, DE, t)[0].actions?.map((x) => x.key);
    expect(keys(absence(), { approves: true })).toEqual(['approve', 'reject']);
    expect(keys(absence(), { own: true })).toEqual(['withdraw']);
    expect(keys(absence(), {})).toEqual([]);
    const approved = absence({ state: 'approved', decidedBy: 'Max', documentId: 'd-1' });
    expect(keys(approved, { own: true })).toEqual(['cancel', 'document']);
    expect(keys(approved, {})).toEqual(['document']);
    const entered = absence({ state: 'approved', kind: 'Krankheit' });
    expect(keys(entered, { manages: true })).toEqual(['edit', 'remove']);
    expect(keys(entered, { own: true })).toEqual(['cancel']);
    expect(keys(absence({ state: 'rejected' }), { own: true, manages: true, approves: true })).toEqual([]);
  });

  it('writes what the row knows, and the name only in a list of several persons', () => {
    const full = absence({
      kind: null,
      returnedDays: '1.0',
      sender: 'Max',
      decidedBy: 'Anna',
      remark: 'Reise',
      reason: 'Dienst',
      overBalance: true,
      noApprover: true,
      state: 'approved',
    });
    const [row] = absenceRows([full], { ...NOBODY, named: true }, { over_balance: 'Bitte prüfen' }, DE, t);
    expect(row.title).toBe('Erika Beispiel · abwesend');
    expect(row.meta).toEqual([
      '09.03.2026 – 11.03.2026',
      'Arbeitstage: 3',
      'Zurückgegeben: 1',
      'Gestellt von Max',
      'Entschieden von Anna',
      'Reise',
      'Dienst',
      'Über dem Saldo: Bitte prüfen',
      'Niemand kann entscheiden',
    ]);
    expect(row.status).toEqual({ label: 'Genehmigt', kind: 'accent' });
    expect(absenceRows([absence()], NOBODY, {}, DE, t)[0].title).toBe('Urlaub');
  });
});

describe('staff.util: lists', () => {
  it('lists the months, the newest first, with the steps of the reader', () => {
    const list = [monthRow(), monthRow({ month: 3, state: 'closed' }), monthRow({ year: 2025, month: 12, state: 'signed_off' })];
    const own = monthRows(list, { own: true, approves: false, named: false }, DE, t);
    expect(own.map((r) => r.title)).toEqual(['März 2026', 'Februar 2026', 'Dezember 2025']);
    expect(own.map((r) => r.actions?.map((a) => a.key))).toEqual([['open'], ['open', 'close'], ['open']]);
    expect(own[1].meta).toEqual(['SOLL 160:00 · IST 160:30 · +0:30']);
    const approver = monthRows(list, { own: false, approves: true, named: true }, DE, t);
    expect(approver[0].title).toBe('Erika Beispiel · März 2026');
    expect(approver[0].actions?.map((a) => a.key)).toEqual(['open', 'signOff', 'return']);
    expect(approver[1].actions?.map((a) => a.key)).toEqual(['open']);
  });

  it('writes the balances as facts', () => {
    expect(balanceFacts(BALANCES, DE, t)).toEqual([
      { label: 'Zeitguthaben', value: '+1:30' },
      { label: 'Resturlaub 2026', value: '27,5' },
      { label: 'Urlaubsanspruch', value: '30' },
      { label: 'Resturlaub aus dem Vorjahr', value: '2' },
      { label: 'Genommen', value: '4,5' },
    ]);
  });

  it('lists the employments, an erased person with the placeholder', () => {
    const rows = employmentRows(
      [EMPLOYMENT, { ...EMPLOYMENT, id: 'e-2', name: '', active: false, endsOn: '2026-06-30' }],
      DE,
      t,
    );
    expect(rows[0]).toMatchObject({ title: 'Erika Beispiel', meta: ['seit 01.01.2026'], status: undefined });
    expect(rows[1]).toMatchObject({
      title: 'Gelöschte Person',
      meta: ['01.01.2026 – 30.06.2026'],
      status: { label: 'Beendet', kind: 'muted' },
    });
    expect(employmentSpan(EMPLOYMENT, DE, t)).toBe('seit 01.01.2026');
  });

  it('lists the value sets, the start values and the corrections', () => {
    const one = valueSetRows(DETAIL.valueSets, DE, t);
    expect(one[0].title).toBe('Gültig ab 01.01.2026');
    expect(one[0].meta).toEqual(['Mo 8:00 · Di 8:00 · Mi 8:00 · Do 8:00 · Fr 4:00', 'Urlaubstage im Jahr: 30']);
    expect(one[0].actions?.map((a) => a.key)).toEqual(['edit']);
    const two = valueSetRows(
      [...DETAIL.valueSets, { id: 'v-2', validFrom: '2026-06-01', sollMinutes: [0, 0, 0, 0, 0, 0, 0], vacationDays: '20.0' }],
      DE,
      t,
    );
    expect(two.map((r) => r.id)).toEqual(['v-2', 'v-1']);
    expect(two[0].meta).toEqual(['Urlaubstage im Jahr: 20']);
    expect(two[0].actions?.map((a) => a.key)).toEqual(['edit', 'remove']);
    expect(startValueRows(DETAIL.startValues, DE, t)[0]).toMatchObject({
      title: '01.01.2026',
      meta: ['Zeitguthaben +2:00 · Urlaubstage 2'],
    });
    expect(correctionRows(DETAIL.corrections, DE, t)[0].meta).toEqual(['Zeitguthaben −0:30 · Urlaubstage 0', 'Nachtrag']);
    expect(weekdayLabel(6, t)).toBe('So');
  });
});

describe('the fields of the month and the year', () => {
  it('offers the next month, the current one and the months before, the newest first', () => {
    const form = monthForm({ year: 2026, month: 3 }, { year: 2026, month: 3 }, 'de-DE', 'Monat');
    const field = form.sections[0]?.fields[0] as unknown as { options: { value: string; label: string }[] };
    expect(field.options.slice(0, 3)).toEqual([
      { value: '2026-04', label: 'April 2026' },
      { value: '2026-03', label: 'März 2026' },
      { value: '2026-02', label: 'Februar 2026' },
    ]);
    expect(field.options.at(-1)?.value).toBe('2023-03');
  });

  it('adds a shown month and a shown year outside the list', () => {
    const month = monthForm({ year: 2026, month: 3 }, { year: 2019, month: 7 }, 'de-DE', 'Monat');
    const months = (month.sections[0]?.fields[0] as unknown as { options: { value: string }[] }).options;
    expect(months.at(-1)?.value).toBe('2019-07');
    const years = (y: number): string[] =>
      (yearForm(2026, y, 'Jahr').sections[0]?.fields[0] as unknown as { options: { value: string }[] }).options.map((o) => o.value);
    expect(years(2026).slice(0, 2)).toEqual(['2027', '2026']);
    expect(years(2026).at(-1)).toBe('2016');
    expect(years(2030)[0]).toBe('2030');
  });
});
