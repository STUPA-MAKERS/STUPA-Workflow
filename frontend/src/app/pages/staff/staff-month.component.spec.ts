import { StaffApiService } from '@core/api/staff.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { render, screen } from '@testing-library/angular';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { day, entry, month, staffApiMock } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { StaffMonthComponent, entryBody, staffNow } from './staff-month.component';
import { StaffUiService } from './staff-ui.service';
import { momentOf } from './staff.util';

interface Inner {
  rows(): { state: string; retry?: () => void };
  act(key: string): void;
  rowAct(key: string): void;
}

async function setup(inputs: Record<string, unknown> = {}, data = month()) {
  const api = staffApiMock();
  api['month'].mockReturnValue(of(data));
  localStorage.setItem('ap.locale', 'de');
  const view = await render(StaffMonthComponent, {
    inputs: { employmentId: 'e-1', ...inputs },
    providers: [
      provideRouter([]),
      StaffUiService,
      { provide: StaffApiService, useValue: api },
      { provide: ToastService, useValue: toastMock() },
    ],
  });
  const settle = async (): Promise<void> => {
    view.fixture.detectChanges();
    await view.fixture.whenStable();
    view.fixture.detectChanges();
  };
  await settle();
  const ui = view.fixture.debugElement.injector.get(StaffUiService);
  return { ...view, api, ui, settle, inner: view.fixture.componentInstance as unknown as Inner };
}

describe('StaffMonthComponent (spec 003605, 003607, 003619)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('shows the current month with its days, sums and state', async () => {
    const { api } = await setup();
    expect(api['month']).toHaveBeenCalledWith('e-1', 2026, 3);
    expect(screen.getByRole('heading', { name: 'März 2026 · Offen' })).toBeInTheDocument();
    expect(screen.getByText('Mo, 02.03.2026')).toBeInTheDocument();
    expect(screen.getByText('SOLL 8:00 · IST 8:00 · 0:00')).toBeInTheDocument();
    expect(screen.getByText('Zeitguthaben')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Zeit eintragen/ })).toBeNull();
    expect(screen.queryByRole('button', { name: /Monat abschließen/ })).toBeNull();
  });

  it('marks a day with an icon that has only the name of the case (spec 003609)', async () => {
    await setup({}, month({ days: [day({ marks: ['missing_break'] })] }));
    const mark = screen.getByRole('img', { name: 'Pause fehlt' });
    expect(mark.textContent?.trim()).toBe('');
    expect(screen.queryByText(/Pause fehlt/)).toBeNull();
  });

  it('moves to the month before and after', async () => {
    const { api, inner, settle } = await setup({ start: { year: 2026, month: 1 } });
    expect(api['month']).toHaveBeenLastCalledWith('e-1', 2026, 1);
    inner.act('previous');
    await settle();
    expect(api['month']).toHaveBeenLastCalledWith('e-1', 2025, 12);
    inner.act('next');
    inner.act('next');
    await settle();
    expect(api['month']).toHaveBeenLastCalledWith('e-1', 2026, 2);
  });

  it('adds an entry on today or on the first day of a different month', async () => {
    const { api, ui, inner, settle } = await setup({ writes: true, own: true });
    expect(screen.getByRole('button', { name: /Zeit eintragen/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Monat abschließen/ })).toBeInTheDocument();
    inner.act('add');
    expect(ui.dialog()?.value).toMatchObject({ day: '2026-03-14', begin: '', end: '', break: 0 });
    ui.dialog()?.save({ day: '2026-03-14', begin: '08:00', end: '12:00', break: 15, remark: ' Büro ' });
    expect(api['addEntry']).toHaveBeenCalledWith('e-1', {
      beginsAt: momentOf('2026-03-14', '08:00'),
      endsAt: momentOf('2026-03-14', '12:00'),
      breakMinutes: 15,
      remark: 'Büro',
      reason: null,
    });
    inner.act('next');
    await settle();
    inner.act('add');
    expect(ui.dialog()?.value).toMatchObject({ day: '2026-04-01' });
    inner.rowAct('add:2026-03-05');
    expect(ui.dialog()?.value).toMatchObject({ day: '2026-03-05' });
  });

  it('changes and deletes an entry of an open month', async () => {
    const { api, ui, inner, settle } = await setup({ writes: true });
    inner.rowAct('edit:en-1');
    expect(ui.dialog()?.value).toMatchObject({ day: '2026-03-02', begin: '08:00', end: '16:30', break: 30 });
    ui.dialog()?.save({ day: '2026-03-02', begin: '09:00', end: '16:30', break: 30 });
    expect(api['updateEntry']).toHaveBeenCalledWith('en-1', expect.objectContaining({ beginsAt: momentOf('2026-03-02', '09:00') }));
    await settle();
    expect(api['month']).toHaveBeenCalledTimes(2);
    inner.rowAct('delete:en-1');
    expect(ui.dialog()).toMatchObject({ heading: 'Zeit löschen', subtitle: 'Mo, 02.03.2026, 08:00', danger: true });
    ui.dialog()?.save({});
    expect(api['removeEntry']).toHaveBeenCalledWith('en-1', null);
    inner.rowAct('edit:none');
    inner.act('unknown');
  });

  it('asks for a reason in a month that is not open (spec 003621)', async () => {
    const closed = month({ state: 'closed', documentId: 'd-1', days: [day({ entries: [entry({ endsAt: null })] })] });
    const { api, ui, inner } = await setup({ writes: true, own: true }, closed);
    expect(screen.queryByRole('button', { name: /Monat abschließen/ })).toBeNull();
    expect(screen.getByRole('button', { name: /Dokument öffnen/ })).toBeInTheDocument();
    inner.rowAct('edit:en-1');
    const dialog = ui.dialog();
    const form = typeof dialog?.form === 'function' ? dialog.form({}) : dialog?.form;
    const fields = form?.sections[0].fields ?? [];
    expect(fields.find((f) => f.key === 'reason')?.visible).toBe(true);
    expect(fields.find((f) => f.key === 'end')?.required).toBe(false);
    expect(dialog?.value).toMatchObject({ end: '' });
    inner.rowAct('delete:en-1');
    ui.dialog()?.save({ reason: 'doppelt' });
    expect(api['removeEntry']).toHaveBeenCalledWith('en-1', 'doppelt');
  });

  it('closes the own month after a question', async () => {
    const { api, ui, inner } = await setup({ own: true, name: 'Erika' });
    inner.act('close');
    expect(ui.dialog()?.subtitle).toBe('Erika · März 2026');
    ui.dialog()?.save({});
    expect(api['closeMonth']).toHaveBeenCalledWith('e-1', 2026, 3);
  });

  it('shows the empty state and a load error', async () => {
    await setup({}, month({ days: [] }));
    expect(screen.getByText('Kein Arbeitstag in diesem Monat')).toBeInTheDocument();
  });

  it('keeps the heading without a state when the month does not load', async () => {
    const api = staffApiMock();
    api['month'].mockReturnValue(throwError(() => new Error('x')));
    const view = await render(StaffMonthComponent, {
      inputs: { employmentId: 'e-1' },
      providers: [provideRouter([]), StaffUiService, { provide: StaffApiService, useValue: api }, { provide: ToastService, useValue: toastMock() }],
    });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    expect(screen.getByRole('heading', { name: 'März 2026' })).toBeInTheDocument();
    const rows = (view.fixture.componentInstance as unknown as Inner).rows();
    expect(rows.state).toBe('error');
    rows.retry?.();
    view.fixture.detectChanges();
    await view.fixture.whenStable();
    expect(api['month']).toHaveBeenCalledTimes(2);
  });
});

describe('entryBody', () => {
  it('leaves the end open and the break at 0 for empty fields', () => {
    expect(entryBody({ day: '2026-03-02', begin: '08:00', end: '', break: '', reason: 'x' })).toEqual({
      beginsAt: momentOf('2026-03-02', '08:00'),
      endsAt: null,
      breakMinutes: 0,
      remark: null,
      reason: 'x',
    });
    expect(entryBody({ day: '2026-03-02', begin: '08:00' }).breakMinutes).toBe(0);
  });
});
