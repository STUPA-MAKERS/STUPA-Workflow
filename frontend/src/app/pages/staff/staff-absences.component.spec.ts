import { provideRouter } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { ToastService, type FormDef } from '@stupa-makers/ui-kit';
import { render, screen } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { BALANCES, DETAIL, KINDS, absence, staffApiMock } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { StaffAbsencesComponent, absenceBody } from './staff-absences.component';
import { staffNow } from './staff-month.component';
import { StaffUiService } from './staff-ui.service';

interface Inner {
  act(key: string): void;
  rowAct(id: string, key: string): void;
}

const VALUE = { kindId: 'k-vac', firstDay: '2026-03-09', lastDay: '2026-03-11' };

async function setup(inputs: Record<string, unknown> = {}, detail = DETAIL, list = [absence()]) {
  const api = staffApiMock();
  api['absences'].mockReturnValue(of(list));
  api['employment'].mockReturnValue(of(detail));
  localStorage.setItem('ap.locale', 'de');
  const view = await render(StaffAbsencesComponent, {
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
  ui.kinds.set(KINDS);
  return { ...view, api, ui, settle, inner: view.fixture.componentInstance as unknown as Inner };
}

const formOf = (ui: StaffUiService, value: Record<string, unknown>): FormDef => {
  const form = ui.dialog()?.form;
  return typeof form === 'function' ? form(value) : (form as FormDef);
};

describe('StaffAbsencesComponent (spec 003610, 003612, 003616)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('shows the balances and the absences of the year, and moves the year', async () => {
    const { api, inner, settle } = await setup({ own: true });
    expect(api['absences']).toHaveBeenCalledWith('e-1', 2026);
    expect(screen.getByRole('heading', { name: 'Abwesenheiten 2026' })).toBeInTheDocument();
    expect(screen.getByText('Resturlaub 2026')).toBeInTheDocument();
    expect(screen.getByText('Urlaub')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Abwesenheit eintragen/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Urlaubsanspruch bestätigen/ })).toBeNull();
    inner.act('previous');
    await settle();
    expect(api['absences']).toHaveBeenLastCalledWith('e-1', 2025);
    inner.act('next');
    inner.act('next');
    await settle();
    expect(api['absences']).toHaveBeenLastCalledWith('e-1', 2027);
    inner.act('unknown');
  });

  it('gives a reader no button to add', async () => {
    await setup();
    expect(screen.queryByRole('button', { name: /Abwesenheit eintragen/ })).toBeNull();
  });

  it('sends a request and shows what it does before the send (spec 003612, 003614)', async () => {
    const { api, ui, inner } = await setup({ own: true });
    api['previewAbsence'].mockReturnValue(
      of({ workDays: '3.0', effect: 'vacation', vacationAfter: '24.5', creditAfter: null, overBalance: true }),
    );
    ui.hints.set({ over_balance: 'Bitte absprechen' });
    inner.act('add');
    const kinds = formOf(ui, {}).sections[0].fields[0];
    expect(kinds.kind === 'select' && kinds.options.map((o) => o.label)).toEqual(['Urlaub', 'Krankheit']);
    expect(formOf(ui, VALUE).sections[0].fields.find((f) => f.key === 'certificate')?.visible).toBe(false);
    ui.dialog()?.changed?.({ kindId: 'k-vac' });
    expect(ui.notes()).toEqual([]);
    ui.dialog()?.changed?.(VALUE);
    expect(ui.notes()).toEqual(['Arbeitstage: 3', 'Resturlaub danach: 24,5', 'Über dem Saldo: Bitte absprechen']);
    api['previewAbsence'].mockReturnValue(
      of({ workDays: '1.0', effect: 'time_off', vacationAfter: null, creditAfter: -60, overBalance: true }),
    );
    ui.hints.set({});
    ui.dialog()?.changed?.(VALUE);
    expect(ui.notes()).toEqual(['Arbeitstage: 1', 'Zeitguthaben danach: −1:00', 'Über dem Saldo']);
    api['previewAbsence'].mockReturnValue(
      of({ workDays: '1.0', effect: 'none', vacationAfter: null, creditAfter: null, overBalance: false }),
    );
    ui.dialog()?.changed?.(VALUE);
    expect(ui.notes()).toEqual(['Arbeitstage: 1']);
    api['previewAbsence'].mockReturnValue(throwError(() => new Error('x')));
    ui.dialog()?.changed?.(VALUE);
    expect(ui.notes()).toEqual([]);
    ui.dialog()?.save({ kindId: '' });
    expect(api['addAbsence']).not.toHaveBeenCalled();
    ui.dialog()?.save(VALUE);
    expect(api['addAbsence']).toHaveBeenCalledWith('e-1', absenceBody(VALUE));
  });

  it('lets a holder of the staff data enter, change and delete an absence (spec 003615)', async () => {
    const entered = absence({ id: 'a-2', state: 'approved', kindId: 'k-sick', kind: 'Krankheit', certificate: true });
    const { api, ui, inner } = await setup({ manages: true }, DETAIL, [entered]);
    inner.rowAct('a-2', 'edit');
    expect(ui.dialog()?.value).toMatchObject({ kindId: 'k-sick', firstDay: '2026-03-09', certificate: true });
    const value = { kindId: 'k-sick', firstDay: '2026-03-09', lastDay: '2026-03-10', certificate: true, reason: ' Nachtrag ' };
    const fields = formOf(ui, value).sections[0].fields;
    expect(fields[0].kind === 'select' && fields[0].options.map((o) => o.label)).toEqual(['Krankheit']);
    expect(fields.find((f) => f.key === 'certificate')?.visible).toBe(true);
    expect(fields.find((f) => f.key === 'reason')?.visible).toBe(true);
    ui.dialog()?.save(value);
    expect(api['updateAbsence']).toHaveBeenCalledWith('a-2', expect.objectContaining({ certificate: true, reason: 'Nachtrag' }));
    inner.rowAct('a-2', 'remove');
    expect(ui.dialog()?.heading).toBe('Abwesenheit löschen');
    inner.rowAct('none', 'edit');
  });

  it('marks an entitlement that is a proposal and lets a holder confirm it (spec 003617)', async () => {
    const proposal = { ...DETAIL, balances: { ...BALANCES, vacation: { ...BALANCES.vacation, proposal: true, entitlement: '15.0' } } };
    const { api, ui, inner } = await setup({ manages: true }, proposal);
    expect(screen.getByText('Urlaubsanspruch ist ein Vorschlag')).toBeInTheDocument();
    inner.act('entitlement');
    expect(ui.dialog()).toMatchObject({ subtitle: '2026', value: { days: 15 } });
    ui.dialog()?.save({ days: 12.5 });
    expect(api['putEntitlement']).toHaveBeenCalledWith('e-1', 2026, '12.5');
  });

  it('shows the empty list and survives a failed read', async () => {
    const view = await setup({}, DETAIL, []);
    expect(screen.getByText('Keine Abwesenheit in diesem Jahr')).toBeInTheDocument();
    view.api['employment'].mockReturnValue(throwError(() => new Error('x')));
    view.api['absences'].mockReturnValue(throwError(() => new Error('x')));
    view.ui.version.update((v) => v + 1);
    await view.settle();
    view.inner.act('entitlement');
    expect(view.ui.dialog()).toBeNull();
    const rows = (view.fixture.componentInstance as unknown as { rows(): { retry?: () => void } }).rows();
    rows.retry?.();
  });
});

describe('absenceBody', () => {
  it('needs a kind and days in order, and takes the first day as the last one', () => {
    expect(absenceBody({})).toBeNull();
    expect(absenceBody({ kindId: 'k' })).toBeNull();
    expect(absenceBody({ kindId: 'k', firstDay: '2026-03-09', lastDay: '2026-03-08' })).toBeNull();
    expect(absenceBody({ kindId: 'k', firstDay: '2026-03-09', firstHalf: true, lastHalf: true })).toEqual({
      kindId: 'k',
      firstDay: '2026-03-09',
      lastDay: '2026-03-09',
      firstHalf: true,
      lastHalf: true,
      remark: null,
      certificate: false,
      reason: null,
    });
  });
});
