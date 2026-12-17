import { provideRouter } from '@angular/router';
import { StaffApiService } from '@core/api/staff.service';
import { ToastService, type FormDef } from '@stupa-makers/ui-kit';
import { render, screen } from '@testing-library/angular';
import { firstValueFrom, of, throwError, type Observable } from 'rxjs';
import { DETAIL, EMPLOYMENT, month, staffApiMock, tDe } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { StaffEmployeesComponent, balanceBody, valueSetBody } from './staff-employees.component';
import { staffNow } from './staff-month.component';
import { StaffUiService } from './staff-ui.service';

interface Inner {
  rows(): { retry?: () => void };
  month: { set(at: { year: number; month: number } | null): void };
  listAct(): void;
  rowAct(id: string): void;
  rowMenuAct(id: string, key: string): void;
  valueSetAdd(): void;
  valueSetAct(id: string, key: string): void;
  startAct(current: null): void;
  startRowAct(id: string, key: string): void;
  correctionAct(): void;
}

async function setup(detail = DETAIL) {
  const api = staffApiMock();
  api['employments'].mockReturnValue(of([EMPLOYMENT]));
  api['employment'].mockReturnValue(of(detail));
  api['absences'].mockReturnValue(of([]));
  api['months'].mockReturnValue(of([]));
  api['month'].mockReturnValue(of(month({ year: 2026, month: 2 })));
  localStorage.setItem('ap.locale', 'de');
  const view = await render(StaffEmployeesComponent, {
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

describe('StaffEmployeesComponent (spec 003604, 003632)', () => {
  beforeEach(() => jest.spyOn(staffNow, 'now').mockReturnValue(new Date(2026, 2, 14)));
  afterEach(() => jest.restoreAllMocks());

  it('lists the employments and opens one with its value sets, start values and corrections', async () => {
    const { api, inner, settle } = await setup();
    expect(screen.getByRole('heading', { name: tDe('staff.employees.heading') })).toBeInTheDocument();
    expect(screen.getByText('Erika Beispiel')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: tDe('staff.startValue.heading') })).toBeNull();
    screen.getAllByRole('button', { name: /Erika Beispiel/ })[0]!.click();
    await settle();
    expect(api['employment']).toHaveBeenCalledWith('e-1');
    expect(screen.getByRole('heading', { name: tDe('staff.valueSet.heading') })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: tDe('staff.startValue.heading') })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: tDe('staff.correction.heading') })).toBeInTheDocument();
    expect(screen.getByText('Nachtrag', { exact: false })).toBeInTheDocument();
    inner.month.set({ year: 2026, month: 2 });
    await settle();
    expect(api['month']).toHaveBeenCalledWith('e-1', 2026, 2);
  });

  it('creates an employment for a found person with the start as the date of the values', async () => {
    const { api, inner, ui, settle } = await setup();
    api['people'].mockReturnValue(of([{ id: 'p-2', name: 'Max Muster' }]));
    api['createEmployment'].mockReturnValue(of({ ...EMPLOYMENT, id: 'e-2' }));
    inner.listAct();
    const form = ui.dialog()?.form as FormDef;
    const person = form.sections[0]?.fields[0] as unknown as { search(q: string): Observable<unknown> };
    expect(await firstValueFrom(person.search('ma'))).toEqual([{ value: 'p-2', label: 'Max Muster' }]);
    ui.dialog()?.save({
      person: { value: 'p-2', label: 'Max Muster' },
      startsOn: '2026-04-01',
      endsOn: '',
      mon: '8:00',
      tue: '7,5',
      vacationDays: 30,
    });
    expect(api['createEmployment']).toHaveBeenCalledWith({
      principalId: 'p-2',
      startsOn: '2026-04-01',
      endsOn: null,
      values: { validFrom: '2026-04-01', sollMinutes: [480, 450, 0, 0, 0, 0, 0], vacationDays: '30.0' },
    });
    await settle();
    expect(api['employment']).toHaveBeenLastCalledWith('e-2');
    inner.listAct();
    ui.dialog()?.save({ person: null, startsOn: '2026-04-01', endsOn: '2026-12-31' });
    expect(api['createEmployment']).toHaveBeenLastCalledWith(
      expect.objectContaining({ principalId: '', endsOn: '2026-12-31' }),
    );
  });

  it('changes and deletes the open employment and its value sets', async () => {
    const { api, inner, ui, settle } = await setup();
    inner.rowAct('e-1');
    await settle();
    inner.rowMenuAct('e-1', 'edit');
    expect(ui.dialog()?.subtitle).toBe('Erika Beispiel');
    ui.dialog()?.save({ startsOn: '2026-02-01', endsOn: '' });
    expect(api['updateEmployment']).toHaveBeenCalledWith('e-1', { startsOn: '2026-02-01', endsOn: null });
    inner.rowMenuAct('e-1', 'edit');
    ui.dialog()?.save({ startsOn: '2026-02-01', endsOn: '2026-12-31' });
    expect(api['updateEmployment']).toHaveBeenLastCalledWith('e-1', { startsOn: '2026-02-01', endsOn: '2026-12-31' });
    inner.valueSetAdd();
    expect(ui.dialog()?.value).toEqual(expect.objectContaining({ validFrom: '', mon: '', vacationDays: 0 }));
    ui.dialog()?.save({ validFrom: '2026-06-01', fri: '4:00', vacationDays: 28.5 });
    expect(api['putValueSet']).toHaveBeenCalledWith('e-1', {
      validFrom: '2026-06-01',
      sollMinutes: [0, 0, 0, 0, 240, 0, 0],
      vacationDays: '28.5',
    });
    inner.valueSetAct('v-1', 'edit');
    expect(ui.dialog()?.value).toEqual(expect.objectContaining({ validFrom: '2026-01-01', mon: '8:00', fri: '4:00', vacationDays: 30 }));
    ui.close();
    inner.valueSetAct('v-1', 'remove');
    ui.dialog()?.save({});
    expect(api['removeValueSet']).toHaveBeenCalledWith('e-1', 'v-1');
    inner.valueSetAct('none', 'edit');
    expect(ui.dialog()).toBeNull();
    inner.rowMenuAct('none', 'edit');
    expect(ui.dialog()).toBeNull();
    inner.rowMenuAct('e-1', 'remove');
    ui.dialog()?.save({});
    expect(api['removeEmployment']).toHaveBeenCalledWith('e-1');
    await settle();
    expect(screen.queryByRole('heading', { name: tDe('staff.startValue.heading') })).toBeNull();
  });

  it('sets start values and adds a correction with a reason', async () => {
    const { api, inner, ui, settle } = await setup();
    inner.rowAct('e-1');
    await settle();
    inner.startAct(null);
    ui.dialog()?.save({ onDate: '2026-01-01', credit: '-1:30', vacationDays: 3 });
    expect(api['putStartValue']).toHaveBeenCalledWith('e-1', { onDate: '2026-01-01', creditMinutes: -90, vacationDays: '3.0' });
    inner.startRowAct('s-1', 'edit');
    expect(ui.dialog()?.value).toEqual({ onDate: '2026-01-01', credit: '2:00', vacationDays: 2 });
    ui.close();
    inner.startRowAct('s-1', 'remove');
    ui.dialog()?.save({});
    expect(api['removeStartValue']).toHaveBeenCalledWith('e-1', 's-1');
    inner.startRowAct('none', 'edit');
    expect(ui.dialog()).toBeNull();
    inner.correctionAct();
    ui.dialog()?.save({ onDate: '2026-03-01', credit: '0:30', vacationDays: 0, reason: ' Nachtrag ' });
    expect(api['addCorrection']).toHaveBeenCalledWith('e-1', {
      onDate: '2026-03-01',
      creditMinutes: 30,
      vacationDays: '0.0',
      reason: 'Nachtrag',
    });
    inner.correctionAct();
    ui.dialog()?.save({ onDate: '2026-03-01' });
    expect(api['addCorrection']).toHaveBeenLastCalledWith('e-1', expect.objectContaining({ reason: '', creditMinutes: 0 }));
  });

  it('does nothing while no employment is open, and names an erased person', async () => {
    const { inner, ui, settle } = await setup({ ...DETAIL, name: '', valueSets: [], startValues: [], corrections: [] });
    inner.valueSetAdd();
    inner.startAct(null);
    inner.correctionAct();
    inner.valueSetAct('v-1', 'edit');
    inner.startRowAct('s-1', 'edit');
    expect(ui.dialog()).toBeNull();
    inner.rowAct('e-1');
    await settle();
    inner.startAct(null);
    expect(ui.dialog()?.subtitle).toBe(tDe('staff.employee.erased'));
    ui.close();
    expect(screen.getByText(tDe('staff.valueSet.empty'))).toBeInTheDocument();
    expect(screen.getByText(tDe('staff.startValue.empty'))).toBeInTheDocument();
    expect(screen.getByText(tDe('staff.correction.empty'))).toBeInTheDocument();
  });

  it('deletes an employment that is not open and names an erased person in the question', async () => {
    const { api, inner, ui, settle } = await setup();
    api['employments'].mockReturnValue(of([{ ...EMPLOYMENT, name: '' }]));
    ui.version.update((v) => v + 1);
    await settle();
    inner.rowMenuAct('e-1', 'remove');
    expect(ui.dialog()?.subtitle).toBe(tDe('staff.employee.erased'));
    ui.dialog()?.save({});
    expect(api['removeEmployment']).toHaveBeenCalledWith('e-1');
  });

  it('shows an error of the list with a retry', async () => {
    const { api, inner, ui, settle } = await setup();
    api['employments'].mockReturnValue(throwError(() => new Error('x')));
    ui.version.update((v) => v + 1);
    await settle();
    inner.rows().retry?.();
  });
});

describe('the bodies of the employee forms', () => {
  it('reads hours and days of a form value', () => {
    expect(valueSetBody({ validFrom: '2026-01-01' })).toEqual({
      validFrom: '2026-01-01',
      sollMinutes: [0, 0, 0, 0, 0, 0, 0],
      vacationDays: '0.0',
    });
    expect(balanceBody({ onDate: '2026-01-01' })).toEqual({ onDate: '2026-01-01', creditMinutes: 0, vacationDays: '0.0' });
  });
});
