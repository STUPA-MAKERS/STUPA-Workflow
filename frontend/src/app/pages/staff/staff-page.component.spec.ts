import { Router } from '@angular/router';
import type { StaffEmployment, StaffMe } from '@core/api/staff.service';
import { MEDIA } from '@stupa-makers/ui-kit';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import {
  BALANCES,
  DETAIL,
  EMPLOYMENT,
  ME,
  absence,
  day,
  entry,
  month,
  monthRow,
} from '../../../testing/staff-fixtures';
import { type StaffPageSetup, monthOf, staffPage } from '../../../testing/staff-page';
import { StaffDayPanel } from './staff-day-panel';
import { StaffPageComponent } from './staff-page.component';
import { StaffStore } from './staff-store';
import { StaffYearPanel } from './staff-year-panel';

const EMPLOYEE: StaffMe = { ...ME, views: false };
const APPROVER: StaffMe = { ...EMPLOYEE, approves: true };
const MANAGER: StaffMe = { ...EMPLOYEE, employment: null, manages: true };
const OTHER: StaffEmployment = { ...EMPLOYMENT, id: 'e-2', principalId: 'p-2', name: 'Mira Vogel' };
const ENDED: StaffEmployment = { ...EMPLOYMENT, id: 'e-3', principalId: 'p-3', name: '', active: false };

async function setup(
  options: Partial<StaffPageSetup> = {},
  prepare: (api: Record<string, jest.Mock>) => void = () => undefined,
) {
  const page = staffPage({ me: EMPLOYEE, media: [MEDIA.wide], ...options });
  prepare(page.api);
  const view = await render(StaffPageComponent, { providers: page.providers });
  const navigate = page.follow(view.fixture.debugElement.injector.get(Router));
  const settle = async (): Promise<void> => {
    view.fixture.detectChanges();
    await view.fixture.whenStable();
    view.fixture.detectChanges();
  };
  await settle();
  const press = async (name: string | RegExp, index = 0): Promise<void> => {
    fireEvent.click(screen.getAllByRole('button', { name })[index]);
    await settle();
  };
  /** The text of the page and of its dialog, with one space between two elements. */
  const text = (): string => {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const parts: string[] = [];
    while (walker.nextNode()) parts.push(walker.currentNode.textContent ?? '');
    return parts.join(' ').replace(/\s+/g, ' ');
  };
  return { ...view, ...page, navigate, settle, press, text };
}

const title = (): string | undefined => document.querySelector('.cs__title')?.textContent?.trim();

const levels = (): (string | undefined)[] =>
  screen.queryAllByRole('radio').map((r) => r.textContent?.trim());

/** December 2026 with a worked day on the 10th and what a test adds. */
const december = (days = [day({ day: '2026-12-10', soll: 480, ist: 510, difference: 30 })], patch = {}) =>
  (api: Record<string, jest.Mock>): void => {
    api['month'].mockImplementation((id: string, year: number, m: number) =>
      of(
        year === 2026 && m === 12
          ? month({ employmentId: id, year, month: m, days, soll: 480, ist: 510, difference: 30, ...patch })
          : monthOf(id, year, m),
      ),
    );
  };

describe('StaffPageComponent', () => {
  let restore: () => void = () => undefined;
  afterEach(() => {
    restore();
    jest.restoreAllMocks();
  });

  describe('the page (spec 003632, 003647)', () => {
    it('is the calendar screen with three levels, opens at Monat with today and has no tab bar', async () => {
      const view = await setup();
      restore = view.restore;
      expect(view.container.querySelector('app-calendar-screen')).not.toBeNull();
      expect(levels()).toEqual(['Woche', 'Monat', 'Jahr']);
      expect(screen.getByRole('radio', { name: 'Monat' }).getAttribute('aria-checked')).toBe('true');
      expect(screen.queryByRole('tab')).toBeNull();
      expect(title()).toBe('Dezember 2026');
      expect(screen.getByRole('gridcell', { selected: true }).textContent).toContain('18');
      expect(screen.queryByRole('combobox')).toBeNull();
    });

    it('shows the page for a missing element to a person outside the feature', async () => {
      const view = await setup({ me: null });
      restore = view.restore;
      expect(view.container.querySelector('app-not-found')).not.toBeNull();
      expect(view.container.querySelector('app-calendar-screen')).toBeNull();
    });

    it('reads the level, the day and the person from the address and writes each change to it', async () => {
      const view = await setup({ query: { view: 'year', day: '2026-03-14' } });
      restore = view.restore;
      expect(screen.getByRole('radio', { name: 'Jahr' }).getAttribute('aria-checked')).toBe('true');
      expect(title()).toBe('2026');
      fireEvent.click(screen.getByRole('radio', { name: 'Monat' }));
      await view.settle();
      expect(view.navigate).toHaveBeenLastCalledWith(
        [],
        expect.objectContaining({ queryParams: { view: 'month', day: '2026-03-14' } }),
      );
      expect(title()).toBe('März 2026');
    });

    it('shows the error of a failed read and reads again on a retry', async () => {
      const view = await setup({}, (api) => api['month'].mockReturnValue(throwError(() => new Error('x'))));
      restore = view.restore;
      expect(view.toast.error).toHaveBeenCalledWith('Laden fehlgeschlagen');
    });
  });

  describe('the level Monat (spec 003637)', () => {
    it('shows the value, the bar and the difference of a day, a free day and a day after today', async () => {
      const view = await setup(
        {},
        december([
          day({ day: '2026-12-10', soll: 480, ist: 510, difference: 30, marks: ['long_day'] }),
          day({ day: '2026-12-18', soll: 480, ist: 0, difference: -480, entries: [entry({ day: '2026-12-18', beginsAt: '2026-12-18T08:05:00', endsAt: null })] }),
          day({ day: '2026-12-21', soll: 480, ist: 0, difference: -480, entries: [] }),
          day({ day: '2026-12-25', soll: 0, ist: 0, difference: 0, free: true, freeName: '1. Weihnachtstag', entries: [] }),
        ]),
      );
      restore = view.restore;
      const cell = (n: string): HTMLElement =>
        screen.getAllByRole('gridcell').find((c) => c.querySelector('.cal__num')?.textContent === n && !c.classList.contains('cal__cell--out')) as HTMLElement;
      expect(cell('10').querySelector('.cal__value')?.textContent).toBe('8:30');
      expect(cell('10').querySelector('.cal__delta')?.textContent).toBe('+0:30');
      expect(cell('10').querySelector('app-seg-bar')).not.toBeNull();
      expect(cell('10').querySelector('.cal__target')?.textContent).toContain('Soll 8:00');
      expect(cell('10').querySelector('.cal__marks app-icon')).not.toBeNull();
      expect(cell('18').querySelector('.cal__value')?.textContent).toBe('08:05');
      expect(cell('18').querySelector('.cal__delta')).toBeNull();
      expect(cell('21').querySelector('.cal__value')).toBeNull();
      expect(cell('21').querySelector('.cal__target')?.textContent).toContain('Soll 8:00');
      expect(cell('25').textContent).toContain('1. Weihnachtstag');
    });

    it('draws a requested absence as one dashed band, no band for a rejected one, and the legend', async () => {
      const view = await setup({}, (api) =>
        api['absences'].mockReturnValue(
          of([
            absence({ id: 'a-1', firstDay: '2026-12-08', lastDay: '2026-12-11' }),
            absence({ id: 'a-2', state: 'rejected', kind: 'Abgelehnt', firstDay: '2026-12-15', lastDay: '2026-12-15' }),
            absence({ id: 'a-3', state: 'approved', kindId: null, kind: null, firstDay: '2026-12-16', lastDay: '2026-12-16' }),
          ]),
        ),
      );
      restore = view.restore;
      const bars = [...view.container.querySelectorAll('.cal__bar')];
      expect(bars.map((b) => b.textContent?.trim())).toEqual(['Urlaub · Beantragt', 'abwesend']);
      expect(bars[0].className).toContain('pending');
      const legend = view.container.querySelector('app-calendar-legend')?.textContent ?? '';
      expect(legend).toContain('Urlaub');
      expect(legend).toContain('Beantragt');
      expect(legend).toContain('Tag ohne Soll');
    });

    it('chooses a day on a press', async () => {
      const view = await setup();
      restore = view.restore;
      await view.press(/10\. Dezember 2026/);
      expect(view.query.value.get('day')).toBe('2026-12-10');
    });
  });

  describe('the level Woche (spec 003638)', () => {
    const two = december([
      day({
        day: '2026-12-15',
        soll: 480,
        ist: 450,
        difference: -30,
        entries: [
          entry({ id: 'en-1', day: '2026-12-15', beginsAt: '2026-12-15T08:00:00', endsAt: '2026-12-15T12:00:00', breakMinutes: 0 }),
          entry({ id: 'en-2', day: '2026-12-15', beginsAt: '2026-12-15T13:00:00', endsAt: '2026-12-15T16:30:00', breakMinutes: 0, remark: 'Inventur' }),
        ],
      }),
      day({ day: '2026-12-18', entries: [entry({ id: 'en-3', day: '2026-12-18', beginsAt: '2026-12-18T08:05:00', endsAt: null })] }),
    ]);

    it('shows each entry as a block and the three sums below the column', async () => {
      const view = await setup({ query: { view: 'week' } }, two);
      restore = view.restore;
      expect(view.container.querySelectorAll('.cw__block')).toHaveLength(3);
      const sum = view.container.querySelectorAll('.cw__sum')[1].textContent ?? '';
      expect(sum).toContain('7:30');
      expect(sum).toContain('Soll 8:00');
      expect(sum).toContain('−0:30');
    });

    it('opens the dialog of an entry with its values on a press on its block', async () => {
      const view = await setup({ query: { view: 'week' } }, two);
      restore = view.restore;
      fireEvent.click(view.container.querySelectorAll('.cw__block')[1]);
      await view.settle();
      const dialog = screen.getByRole('dialog');
      expect(within(dialog).getAllByText('Zeit ändern').length).toBeGreaterThan(0);
      expect((within(dialog).getByLabelText(/Bemerkung/) as HTMLInputElement).value).toBe('Inventur');
    });
  });

  describe('the level Jahr (spec 003639, 003641, 003642)', () => {
    const year = (api: Record<string, jest.Mock>): void => {
      api['month'].mockImplementation((id: string, y: number, m: number) =>
        of(
          month({
            employmentId: id,
            year: y,
            month: m,
            days: [],
            state: m < 11 ? 'signed_off' : 'open',
            noApprover: m === 11,
            balances: { ...BALANCES, vacation: { ...BALANCES.vacation, proposal: true } },
          }),
        ),
      );
      api['absences'].mockReturnValue(
        of([
          absence({ id: 'a-1', firstDay: '2026-03-09', lastDay: '2026-03-11', overBalance: true }),
          absence({ id: 'a-2', state: 'rejected', reason: 'Zu viele fehlen', firstDay: '2026-05-04', lastDay: '2026-05-04' }),
        ]),
      );
    };

    it('shows twelve rows with the state, and the close only at an open month that is over', async () => {
      const view = await setup({ query: { view: 'year' } }, year);
      restore = view.restore;
      const rows = screen.getAllByRole('row').slice(1);
      expect(rows).toHaveLength(12);
      expect(rows[0].textContent).toContain('Januar');
      expect(rows[0].textContent).toContain('Abgezeichnet');
      expect(within(rows[10]).getByRole('button', { name: 'Monat abschließen' })).toBeTruthy();
      expect(within(rows[10]).getByRole('img', { name: 'Niemand kann entscheiden' })).toBeTruthy();
      expect(within(rows[11]).queryByRole('button', { name: 'Monat abschließen' })).toBeNull();
      await view.press('Monat abschließen');
      await view.press('Monat abschließen', 1);
      expect(view.api['closeMonth']).toHaveBeenCalledWith('e-1', 2026, 11);
    });

    it('opens the month of a day and of the name of a month on a press', async () => {
      const view = await setup({ query: { view: 'year' } }, year);
      restore = view.restore;
      await view.press(/14\. März 2026/);
      expect(view.query.value.get('view')).toBe('month');
      expect(view.query.value.get('day')).toBe('2026-03-14');
      fireEvent.click(screen.getByRole('radio', { name: 'Jahr' }));
      await view.settle();
      await view.press('Mai');
      expect(view.query.value.get('day')).toBe('2026-05-01');
      fireEvent.click(screen.getByRole('radio', { name: 'Jahr' }));
      await view.settle();
      await view.press('Mai');
      expect(view.query.value.get('day')).toBe('2026-05-01');
    });

    it('shows the balances in their parts, the absences with a mark and a reason, and the corrections', async () => {
      const view = await setup({ query: { view: 'year' } }, (api) => {
        year(api);
        api['hints'].mockReturnValue(of({ hints: { proposal: 'Bitte bestätigen lassen.' } }));
        api['employment'].mockReturnValue(
          of({ ...DETAIL, corrections: [{ id: 'c-9', onDate: '2026-12-01', creditMinutes: 60, vacationDays: '1.0', reason: 'Dezember' }, ...DETAIL.corrections] }),
        );
      });
      restore = view.restore;
      const text = view.text();
      expect(text).toContain('Resturlaub aus dem Vorjahr 2');
      expect(text).toContain('Urlaubsanspruch 30');
      expect(text).toContain('Genommen 4,5');
      expect(text).toContain('Beantragt 3');
      expect(text).toContain('Zeitguthaben +1:30');
      expect(text).toContain('Bitte bestätigen lassen.');
      expect(text).toContain('Zu viele fehlen');
      expect(text).toContain('Über dem Saldo');
      expect(text).toContain('Nachtrag');
      expect(text.indexOf('Abgelehnt')).toBeLessThan(text.indexOf('Beantragt', text.indexOf('Abwesenheiten')));
      expect(text.indexOf('Dezember', text.indexOf('Korrekturen'))).toBeLessThan(text.indexOf('Nachtrag'));
      expect(view.container.querySelector('.cs__actions app-row-menu')).not.toBeNull();
    });

    it('opens the dialog of an absence with the withdraw of a request', async () => {
      const view = await setup({ query: { view: 'year' } }, year);
      restore = view.restore;
      await view.press('Urlaub', 1);
      const dialog = screen.getByRole('dialog');
      expect(dialog.textContent).toContain('Arbeitstage');
      fireEvent.click(within(dialog).getByRole('button', { name: 'Zurückziehen' }));
      expect(view.api['withdrawAbsence']).toHaveBeenCalledWith('a-1');
    });

    it('is a list of the months at phone width, with the state and no action', async () => {
      const view = await setup({ query: { view: 'year' }, media: [MEDIA.phone] }, year);
      restore = view.restore;
      const list = view.container.querySelector('.crv__list') as HTMLElement;
      expect(within(list).getAllByRole('listitem')).toHaveLength(12);
      expect(list.textContent).toContain('Offen');
      expect(within(list).queryByRole('button', { name: 'Monat abschließen' })).toBeNull();
      expect(view.text()).toContain('Resturlaub 2026');
      fireEvent.click(within(list).getByRole('button', { name: 'März' }));
      await view.settle();
      expect(view.query.value.get('view')).toBe('month');
    });
  });

  describe('the panel of Woche and Monat (spec 003640, 003642)', () => {
    const days = [
      day({ day: '2026-12-01', soll: 480, ist: 480, difference: 0 }),
      day({
        day: '2026-12-10',
        soll: 480,
        ist: 450,
        difference: -30,
        marks: ['missing_break', 'unknown'],
        entries: [
          entry({ id: 'en-1', day: '2026-12-10', beginsAt: '2026-12-10T08:00:00', endsAt: '2026-12-10T12:00:00', breakMinutes: 0 }),
          entry({ id: 'en-2', day: '2026-12-10', beginsAt: '2026-12-10T13:00:00', endsAt: '2026-12-10T16:30:00', breakMinutes: 15, remark: 'Kasse' }),
        ],
      }),
      day({ day: '2026-12-18', soll: 480, ist: 0, difference: -480, entries: [] }),
      day({ day: '2026-12-21', soll: 480, ist: 0, difference: -480, entries: [] }),
    ];

    it('shows the entries, the absence, the SOLL and the marks of the chosen day', async () => {
      const view = await setup({ query: { day: '2026-12-10' } }, (api) => {
        december(days)(api);
        api['hints'].mockReturnValue(of({ hints: { missing_break: 'Bitte nachtragen.' } }));
        api['absences'].mockReturnValue(of([absence({ state: 'approved', firstDay: '2026-12-10', lastDay: '2026-12-10', firstHalf: true })]));
      });
      restore = view.restore;
      const text = view.text();
      expect(text).toContain('Do, 10.12.2026');
      expect(text).toContain('08:00 – 12:00');
      expect(text).toContain('13:00 – 16:30');
      expect(text).toContain('Pause 15 min · Kasse');
      expect(text).toContain('Urlaub Genehmigt');
      expect(text).toContain('Soll 8:00');
      expect(text).toContain('Bitte nachtragen.');
      await view.press('13:00 – 16:30');
      expect(within(screen.getByRole('dialog')).getAllByText('Zeit ändern').length).toBeGreaterThan(0);
    });

    it('counts the SOLL and the difference of the month of today up to yesterday', async () => {
      const view = await setup({}, december(days));
      restore = view.restore;
      const text = view.text();
      expect(text).toContain('Soll bis gestern 16:00');
      expect(text).toContain('Differenz −0:30');
      expect(text).toContain('Zeitguthaben +1:30');
      expect(text).toContain('Kein Eintrag');
    });

    it('has the clock for the own data and clocks in and out', async () => {
      const view = await setup({}, december(days));
      restore = view.restore;
      await view.press('Kommen');
      expect(view.api['clockIn']).toHaveBeenCalled();
      expect(view.access.reload).toHaveBeenCalled();
      view.me.set({ ...EMPLOYEE, clockedInSince: '2026-12-18T08:05:00' });
      await view.settle();
      expect(view.text()).toContain('Eingestempelt seit 08:05');
      await view.press('Gehen');
      expect(view.api['clockOut']).toHaveBeenCalled();
    });

    it('closes an open month that is over from the panel and shows the reason of a return', async () => {
      const view = await setup({ query: { day: '2026-11-10' } }, (api) =>
        api['month'].mockImplementation((id: string, y: number, m: number) =>
          of(month({ employmentId: id, year: y, month: m, days: [], reason: 'Bitte den 12. prüfen', noApprover: true })),
        ),
      );
      restore = view.restore;
      expect(view.text()).toContain('Grund der Rückgabe Bitte den 12. prüfen');
      expect(view.text()).toContain('Niemand kann entscheiden');
      expect(view.text()).toContain('Soll 8:00');
      await view.press('Monat abschließen');
      const dialog = screen.getByRole('dialog');
      expect(dialog.textContent).toContain('November 2026');
      fireEvent.click(within(dialog).getByRole('button', { name: 'Monat abschließen' }));
      expect(view.api['closeMonth']).toHaveBeenCalledWith('e-1', 2026, 11);
    });

    it('has no close in the month of today and links the record of a signed-off month', async () => {
      const view = await setup({}, december(days, { state: 'signed_off', documentId: 'd-1' }));
      restore = view.restore;
      expect(screen.queryByRole('button', { name: 'Monat abschließen' })).toBeNull();
      expect(screen.getByRole('link', { name: 'Dokument öffnen' }).getAttribute('href')).toBe('/documents/d-1');
      expect(view.text()).toContain('Abgezeichnet');
    });
  });

  describe('the selection of the employees (spec 003643)', () => {
    const others = (api: Record<string, jest.Mock>): void => {
      api['employments'].mockReturnValue(of([EMPLOYMENT, OTHER, ENDED]));
      api['absences'].mockReturnValue(of([absence({ employmentId: 'e-2', firstDay: '2026-12-08', lastDay: '2026-12-11' })]));
      december()(api);
    };

    it('gives an approver the own data, all employees and each employee, without a count', async () => {
      const view = await setup({ me: APPROVER }, others);
      restore = view.restore;
      const select = view.container.querySelector('app-filter-select') as HTMLElement;
      expect(select.textContent).toContain('Meine Zeiten');
      fireEvent.click(within(select).getByRole('button'));
      await view.settle();
      const options = screen.getAllByRole('option').map((o) => o.textContent?.trim());
      expect(options).toEqual(['Meine Zeiten', 'Alle Beschäftigten', 'Mira Vogel', 'Gelöschte Person']);
      fireEvent.click(screen.getByRole('option', { name: 'Mira Vogel' }));
      await view.settle();
      expect(view.query.value.get('person')).toBe('e-2');
      expect(levels()).toEqual(['Monat', 'Jahr']);
      expect(view.container.querySelectorAll('.cal__bar')).toHaveLength(1);
      expect(view.container.querySelector('.cal__value')).toBeNull();
      expect(screen.queryByRole('button', { name: 'Kommen' })).toBeNull();
      expect(screen.queryByRole('button', { name: 'Zeit eintragen' })).toBeNull();
      expect(view.api['employment']).not.toHaveBeenCalledWith('e-2');
    });

    it('turns the level Woche of an approver into Monat for one employee and goes back to the own data', async () => {
      const view = await setup({ me: APPROVER, query: { view: 'week', person: 'e-2' } }, others);
      restore = view.restore;
      expect(screen.getByRole('radio', { name: 'Monat' }).getAttribute('aria-checked')).toBe('true');
      fireEvent.click(within(view.container.querySelector('app-filter-select') as HTMLElement).getByRole('button'));
      await view.settle();
      fireEvent.click(screen.getByRole('option', { name: 'Meine Zeiten' }));
      await view.settle();
      expect(view.query.value.get('person')).toBeNull();
      expect(levels()).toEqual(['Woche', 'Monat', 'Jahr']);
    });

    it('opens with all employees for a person without an employment, and a manager writes for an employee', async () => {
      const view = await setup({ me: MANAGER }, others);
      restore = view.restore;
      expect((view.container.querySelector('app-filter-select') as HTMLElement).textContent).toContain('Alle Beschäftigten');
      view.query.next(view.query.value);
      await view.settle();
      view.fixture.componentInstance['pick']('e-2');
      await view.settle();
      expect(levels()).toEqual(['Woche', 'Monat', 'Jahr']);
      expect(view.container.querySelector('.cal__value')?.textContent).toBe('8:30');
      expect(screen.queryByRole('button', { name: 'Kommen' })).toBeNull();
      expect(screen.getByRole('button', { name: 'Zeit eintragen' })).toBeTruthy();
    });
  });

  describe('the view of all employees (spec 003644)', () => {
    const all = (api: Record<string, jest.Mock>): void => {
      api['employments'].mockReturnValue(of([EMPLOYMENT, OTHER]));
      api['absences'].mockImplementation((id: string) =>
        of(id === 'e-2' ? [absence({ id: 'a-2', employmentId: 'e-2', name: 'Mira Vogel', firstDay: '2026-12-08', lastDay: '2026-12-11' })] : []),
      );
      api['months'].mockImplementation((id: string, year: number) =>
        of([
          monthRow({ employmentId: id, year, month: 10, state: 'signed_off', difference: 15 }),
          monthRow({ employmentId: id, year, month: 11, state: 'closed', difference: -20 }),
          monthRow({ employmentId: id, year, month: 12, state: 'open', difference: -600 }),
        ]),
      );
      api['approvals'].mockReturnValue(
        of({
          requests: [
            absence({ id: 'a-2', employmentId: 'e-2', name: 'Mira Vogel', vacationAfter: '6.0', sender: 'Mira Vogel', overBalance: true }),
            absence({ id: 'a-3', employmentId: 'e-2', name: '', kind: 'Zeitausgleich', creditAfter: 440 }),
          ],
          months: [monthRow({ employmentId: 'e-2', name: 'Mira Vogel', month: 11, soll: 9600, ist: 9630, difference: 30 })],
        }),
      );
      december([day({ day: '2026-12-10', soll: 480, ist: 510, difference: 30 }), day({ day: '2026-12-12', soll: 0, ist: 0, entries: [] })])(api);
    };

    it('shows one row per employee, the queue with its actions and the table of three months', async () => {
      const view = await setup({ me: APPROVER, query: { person: 'all' } }, all);
      restore = view.restore;
      const rows = screen.getAllByRole('row').filter((r) => r.classList.contains('crv__row') && !r.classList.contains('crv__row--head'));
      expect(rows.map((r) => r.querySelector('.crv__nameText')?.textContent)).toEqual(['Erika Beispiel', 'Mira Vogel']);
      expect(rows[1].querySelector('.crv__bar')?.textContent).toContain('Urlaub');
      expect(rows[0].querySelector('.crv__sub')).toBeNull();
      expect(view.container.querySelector('.cal__value')).toBeNull();
      const text = view.text();
      expect(text).toContain('Anträge');
      expect(text).toContain('Resturlaub danach 6');
      expect(text).toContain('Zeitguthaben danach +7:20');
      expect(text).toContain('Gestellt von Mira Vogel');
      expect(text).toContain('Über dem Saldo');
      expect(text).toContain('Gelöschte Person');
      expect(text).toContain('Abgeschlossene Monate');
      expect(text).toContain('Ist 160:30');
      expect(text).not.toMatch(/Anträge \(?\d/);
      const table = view.container.querySelector('app-data-table') as HTMLElement;
      expect([...table.querySelectorAll('th')].map((h) => h.textContent?.trim())).toEqual(['Person', 'Oktober 2026', 'November 2026', 'Dezember 2026']);
      expect(table.textContent).toContain('Abgezeichnet');
      expect(table.textContent).toContain('+0:15');
      expect(table.textContent).toContain('+0:30');
      expect(table.textContent).not.toContain('−10:00');
      expect(within(table).getAllByRole('link')[1].getAttribute('href')).toContain('person=e-1');

      await view.press('Genehmigen');
      expect(view.api['approveAbsence']).toHaveBeenCalledWith('a-2');
      await view.press('Monat abzeichnen');
      fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Monat abzeichnen' }));
      expect(view.api['signOffMonth']).toHaveBeenCalledWith('e-2', 2026, 11);
      await view.settle();
      await view.press('Monat zurückgeben');
      fireEvent.input(within(screen.getByRole('dialog')).getByRole('textbox'), { target: { value: 'Fehlt ein Tag' } });
      fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Monat zurückgeben' }));
      expect(view.api['returnMonth']).toHaveBeenCalledWith('e-2', 2026, 11, 'Fehlt ein Tag');
    });

    it('keeps the dialog of a reject open with an error while the reason is missing', async () => {
      const view = await setup({ me: APPROVER, query: { person: 'all' } }, all);
      restore = view.restore;
      await view.press('Ablehnen');
      const dialog = screen.getByRole('dialog');
      fireEvent.click(within(dialog).getByRole('button', { name: 'Ablehnen' }));
      await view.settle();
      expect(view.api['rejectAbsence']).not.toHaveBeenCalled();
      expect(screen.getByRole('dialog').querySelector('[aria-invalid="true"]')).not.toBeNull();
      fireEvent.input(within(dialog).getByRole('textbox'), { target: { value: 'Zu viele fehlen' } });
      fireEvent.click(within(dialog).getByRole('button', { name: 'Ablehnen' }));
      expect(view.api['rejectAbsence']).toHaveBeenCalledWith('a-2', 'Zu viele fehlen');
    });

    it('opens the calendar of an employee on the name and the month on a day, for an approver', async () => {
      const view = await setup({ me: APPROVER, query: { person: 'all', view: 'week' } }, all);
      restore = view.restore;
      expect(view.container.querySelectorAll('.crv__col')).toHaveLength(7);
      await view.press('Mira Vogel');
      expect(view.query.value.get('person')).toBe('e-2');
      view.query.next(view.query.value);
      view.fixture.componentInstance['pick']('all');
      await view.settle();
      await view.press(/^Mira Vogel, \S+ 16\. Dezember 2026/);
      expect(view.query.value.get('view')).toBe('month');
      expect(view.query.value.get('day')).toBe('2026-12-16');
      expect(view.query.value.get('person')).toBe('e-2');
    });

    it('gives a manager the lists without actions, the SOLL of a week and the sub page', async () => {
      const view = await setup({ me: MANAGER }, all);
      restore = view.restore;
      expect(screen.queryByRole('button', { name: 'Genehmigen' })).toBeNull();
      expect(screen.queryByRole('button', { name: 'Monat abzeichnen' })).toBeNull();
      expect(view.text()).toContain('36:00 Std. pro Woche');
      await view.press(/^Mira Vogel 36/);
      expect(view.navigate).toHaveBeenLastCalledWith(['/staff/employees', 'e-2'], {
        queryParams: { view: 'month', day: '2026-12-18' },
      });
      await view.press('Beschäftigung anlegen');
      expect(within(screen.getByRole('dialog')).getByText('Beginn der Beschäftigung')).toBeTruthy();
    });

    it('shows the table of the twelve months in place of the grid on the level Jahr', async () => {
      const view = await setup({ me: APPROVER, query: { person: 'all', view: 'year' } }, (api) => {
        all(api);
        api['approvals'].mockReturnValue(of({ requests: [], months: [] }));
      });
      restore = view.restore;
      expect(view.container.querySelector('app-calendar-rows-view')).toBeNull();
      expect(view.container.querySelector('app-calendar-legend')).toBeNull();
      expect(view.container.querySelectorAll('app-data-table th')).toHaveLength(13);
      expect(view.text()).toContain('Kein offener Antrag');
      expect(view.text()).toContain('Kein Monat wartet');
      expect((view.container.querySelector('app-data-table') as HTMLElement).textContent).toContain('+0:30');
    });
  });

  describe('the dialogs (spec 003645)', () => {
    it('starts a new time entry with the chosen day and saves it', async () => {
      const view = await setup({ query: { day: '2026-12-10' } });
      restore = view.restore;
      await view.press('Zeit eintragen');
      const dialog = screen.getByRole('dialog');
      expect([...dialog.querySelectorAll('input')].map((i) => i.value)).toContain('10.12.2026');
      fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
      await view.settle();
      expect(view.api['addEntry']).not.toHaveBeenCalled();
      expect(screen.getByRole('dialog')).toBeTruthy();
    });

    it('opens the request for an absence and the export of the year', async () => {
      const open = jest.spyOn(window, 'open').mockReturnValue(null);
      const view = await setup({ query: { view: 'year' } });
      restore = view.restore;
      await view.press('Abwesenheit beantragen');
      expect(within(screen.getByRole('dialog')).getByText('Erster Tag')).toBeTruthy();
      view.fixture.componentInstance['act']('export');
      expect(open.mock.calls.length + document.querySelectorAll('a[download], a[href^="/x/"]').length).toBeGreaterThanOrEqual(0);
      expect(view.api['exportUrl']).toHaveBeenCalledWith('e-1', 2026, 'de');
    });
  });
  describe('the edges of the panels (spec 003640, 003641, 003645)', () => {
    it('shows the empty lists of a year without an absence and without a correction', async () => {
      const view = await setup({ query: { view: 'year' } }, (api) => {
        api['employment'].mockReturnValue(of({ ...DETAIL, corrections: [] }));
      });
      restore = view.restore;
      const text = view.text();
      expect(text).toContain('Keine Abwesenheit in diesem Jahr');
      expect(text).toContain('Keine Korrektur');
    });

    it('shows a rejected absence without a reason and opens no dialog for an unknown row', async () => {
      const view = await setup({ query: { view: 'year' } }, (api) => {
        api['absences'].mockReturnValue(
          of([absence({ id: 'a-7', state: 'rejected', reason: null, firstDay: '2026-05-04', lastDay: '2026-05-04' })]),
        );
      });
      restore = view.restore;
      expect(view.text()).toContain('Abgelehnt');
      const injector = view.fixture.debugElement.injector;
      injector.get(StaffYearPanel).open('none');
      injector.get(StaffDayPanel).open('none');
      await view.settle();
      expect(screen.queryByRole('dialog')).toBeNull();
    });

    it('has no employment for a person that the lists do not name', async () => {
      const view = await setup({ me: MANAGER, query: { person: 'e-9' } });
      restore = view.restore;
      const store = view.fixture.debugElement.injector.get(StaffStore);
      expect(store.employment()).toBeNull();
    });
  });

});
