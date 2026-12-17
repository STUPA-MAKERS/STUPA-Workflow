import { TestBed } from '@angular/core/testing';
import { StaffApiService } from '@core/api/staff.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { Subject, of, throwError } from 'rxjs';
import { KINDS, absence, staffApiMock } from '../../../testing/staff-fixtures';
import { toastMock } from '../../../testing/toast';
import { StaffUiService, errorKey } from './staff-ui.service';

function setup() {
  const api = staffApiMock();
  const toast = toastMock();
  localStorage.setItem('ap.locale', 'de');
  TestBed.configureTestingModule({
    providers: [StaffUiService, { provide: StaffApiService, useValue: api }, { provide: ToastService, useValue: toast }],
  });
  return { ui: TestBed.inject(StaffUiService), api, toast };
}

describe('StaffUiService', () => {
  it('reads the texts of the marks and the kinds, and keeps the defaults on an error', () => {
    const { ui, api } = setup();
    api['hints'].mockReturnValue(of({ hints: { long_day: 'Bitte melden' } }));
    api['kinds'].mockReturnValue(of(KINDS));
    ui.load();
    expect(ui.hints()).toEqual({ long_day: 'Bitte melden' });
    expect(ui.kinds()).toEqual(KINDS);
    api['hints'].mockReturnValue(throwError(() => new Error('x')));
    api['kinds'].mockReturnValue(throwError(() => new Error('x')));
    ui.load();
    expect(ui.kinds()).toEqual(KINDS);
  });

  it('runs a write once, closes the dialog and tells the views', () => {
    const { ui } = setup();
    const call = new Subject<string>();
    const done = jest.fn();
    ui.open({ heading: 'A', form: { sections: [] }, value: {}, save: jest.fn() });
    ui.run(call, done);
    ui.run(of('second'), done);
    expect(ui.busy()).toBe(true);
    call.next('first');
    expect(done).toHaveBeenCalledTimes(1);
    expect(done).toHaveBeenCalledWith('first');
    expect(ui.busy()).toBe(false);
    expect(ui.dialog()).toBeNull();
    expect(ui.version()).toBe(1);
    ui.run(of(1));
    expect(ui.version()).toBe(2);
  });

  it('shows a refusal as a toast and on its fields, and keeps the dialog', () => {
    const { ui, toast } = setup();
    ui.open({ heading: 'A', form: { sections: [] }, value: {}, save: jest.fn() });
    const err = { error: { code: 'staff_month_locked', errors: [{ field: 'beginsAt', msg: 'x' }] } };
    ui.run(throwError(() => err));
    expect(toast.error).toHaveBeenCalledWith('Der Monat ist abgeschlossen');
    expect(ui.errors()).toEqual({ beginsAt: 'Ungültiger Wert' });
    expect(ui.dialog()).not.toBeNull();
    expect(ui.version()).toBe(0);
    expect(errorKey({ error: { code: 'other' } })).toBe('staff.error.save');
  });

  it('asks before a step and for a reason', () => {
    const { ui } = setup();
    const step = jest.fn();
    ui.confirm('Löschen', 'Zeile', 'Löschen', step, true);
    expect(ui.dialog()).toMatchObject({ heading: 'Löschen', subtitle: 'Zeile', danger: true });
    ui.dialog()?.save({});
    expect(step).toHaveBeenCalled();
    const save = jest.fn();
    ui.reason('Zurückgeben', 'März', true, save);
    ui.dialog()?.save({ reason: ' Tag fehlt ' });
    ui.dialog()?.save({ reason: ' ' });
    ui.dialog()?.save({});
    expect(save.mock.calls).toEqual([['Tag fehlt'], [null], [null]]);
    ui.close();
    expect(ui.dialog()).toBeNull();
  });

  it('runs each step of an absence (spec 003612, 003613, 003615)', () => {
    const { ui, api } = setup();
    const a = absence();
    ui.absenceAction('approve', a);
    expect(ui.dialog()?.subtitle).toBe('Erika Beispiel · 09.03.2026 – 11.03.2026');
    ui.dialog()?.save({});
    expect(api['approveAbsence']).toHaveBeenCalledWith('a-1');
    ui.absenceAction('reject', a);
    ui.dialog()?.save({ reason: 'Messe' });
    expect(api['rejectAbsence']).toHaveBeenCalledWith('a-1', 'Messe');
    ui.absenceAction('reject', a);
    ui.dialog()?.save({ reason: '' });
    expect(api['rejectAbsence']).toHaveBeenLastCalledWith('a-1', '');
    ui.absenceAction('withdraw', a);
    ui.dialog()?.save({});
    expect(api['withdrawAbsence']).toHaveBeenCalledWith('a-1');
    ui.absenceAction('cancel', a);
    ui.dialog()?.save({ reason: '' });
    expect(api['cancelAbsence']).toHaveBeenCalledWith('a-1', null);
    ui.absenceAction('remove', a);
    ui.dialog()?.save({ reason: 'doppelt' });
    expect(api['removeAbsence']).toHaveBeenCalledWith('a-1', 'doppelt');
    ui.absenceAction('document', a);
    expect(ui.dialog()).toBeNull();
  });

  it('runs each step of a month (spec 003619, 003620)', () => {
    const { ui, api } = setup();
    const at = { year: 2026, month: 3 };
    ui.monthAction('signOff', 'e-1', 'Erika', at);
    expect(ui.dialog()?.subtitle).toBe('Erika · März 2026');
    ui.dialog()?.save({});
    expect(api['signOffMonth']).toHaveBeenCalledWith('e-1', 2026, 3);
    ui.monthAction('return', 'e-1', 'Erika', at);
    ui.dialog()?.save({ reason: 'Tag fehlt' });
    expect(api['returnMonth']).toHaveBeenCalledWith('e-1', 2026, 3, 'Tag fehlt');
    ui.monthAction('return', 'e-1', 'Erika', at);
    ui.dialog()?.save({});
    expect(api['returnMonth']).toHaveBeenLastCalledWith('e-1', 2026, 3, '');
    ui.monthAction('close', 'e-1', 'Erika', at);
    ui.dialog()?.save({});
    expect(api['closeMonth']).toHaveBeenCalledWith('e-1', 2026, 3);
    ui.monthAction('open', 'e-1', 'Erika', at);
    expect(ui.dialog()).toBeNull();
  });
});
