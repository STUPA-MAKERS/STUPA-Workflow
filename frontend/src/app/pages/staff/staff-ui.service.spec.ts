import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { ToastService } from '@stupa-makers/ui-kit';
import { NEVER, of, throwError } from 'rxjs';
import { toastMock } from '../../../testing/toast';
import { StaffUiService, errorKey } from './staff-ui.service';

const firstField = (ui: StaffUiService): unknown =>
  (ui.dialog()?.form as unknown as { sections: { fields: unknown[] }[] }).sections[0].fields[0];

const refused = (code: string, errors?: readonly { field: string; message: string }[]) =>
  new HttpErrorResponse({ status: 409, error: { code, type: `app://error/${code}`, errors } });

/** The dialog of a page of the feature Personal and the run of a write (spec 003645). */
describe('StaffUiService', () => {
  function setup() {
    localStorage.setItem('ap.locale', 'de');
    const toast = toastMock();
    TestBed.configureTestingModule({ providers: [StaffUiService, { provide: ToastService, useValue: toast }] });
    return { ui: TestBed.inject(StaffUiService), toast };
  }

  it('gives a known refusal its text and each other one the general text', () => {
    expect(errorKey(refused('staff_kind_in_use'))).toBe('staff.error.kindInUse');
    expect(errorKey(refused('other'))).toBe('staff.error.save');
    expect(errorKey(null)).toBe('staff.error.save');
  });

  it('opens a dialog without the errors, facts and marks of the dialog before', () => {
    const { ui } = setup();
    ui.errors.set({ a: 'b' });
    ui.facts.set([{ label: 'l', value: 'v' }]);
    ui.open({ heading: 'h', form: { sections: [] }, value: {}, save: jest.fn() });
    expect(ui.errors()).toEqual({});
    expect(ui.facts()).toEqual([]);
    expect(ui.marks()).toEqual([]);
    ui.close();
    expect(ui.dialog()).toBeNull();
  });

  it('asks before a step and asks for a reason', () => {
    const { ui } = setup();
    const step = jest.fn();
    ui.confirm('Löschen', 'Urlaub', step);
    expect(ui.dialog()).toMatchObject({ heading: 'Löschen', submitLabel: 'Löschen', danger: false });
    ui.dialog()?.save?.({});
    expect(step).toHaveBeenCalled();
    const why = jest.fn();
    ui.reason('Ablehnen', 'Jonas Muster', why);
    expect(firstField(ui)).toMatchObject({ key: 'reason', required: true });
    ui.dialog()?.save?.({ reason: '  zu viele fehlen ' });
    expect(why).toHaveBeenCalledWith('zu viele fehlen');
    ui.reason('Stornieren', 'Urlaub', why, false, true);
    expect(ui.dialog()).toMatchObject({ danger: true, errorField: 'reason' });
    expect(firstField(ui)).toMatchObject({ required: false });
    ui.dialog()?.save?.({});
    expect(why).toHaveBeenLastCalledWith('');
  });

  it('closes the dialog after a write and lets the page read again', () => {
    const { ui } = setup();
    ui.open({ heading: 'h', form: { sections: [] }, value: {}, save: jest.fn() });
    const done = jest.fn();
    ui.run(of('made'), done);
    expect(ui.dialog()).toBeNull();
    expect(ui.version()).toBe(1);
    expect(done).toHaveBeenCalledWith('made');
    ui.run(of(1));
    expect(ui.version()).toBe(2);
  });

  it('starts no second write while one runs', () => {
    const { ui } = setup();
    ui.run(NEVER);
    expect(ui.busy()).toBe(true);
    ui.run(of(1));
    expect(ui.version()).toBe(0);
  });

  it('shows a refusal at the named fields, else at the error field, else as a toast', () => {
    const { ui, toast } = setup();
    ui.run(throwError(() => refused('staff_month_locked')));
    expect(toast.show).toHaveBeenCalledWith(expect.any(String), 'error');
    expect(ui.busy()).toBe(false);

    ui.open({ heading: 'h', errorField: 'day', fields: { beginsAt: 'begin' }, form: { sections: [] }, value: {}, save: jest.fn() });
    ui.run(
      throwError(() =>
        refused('validation_error', [
          { field: 'body.beginsAt', message: 'x' },
          { field: 'remark', message: 'y' },
        ]),
      ),
    );
    expect(Object.keys(ui.errors())).toEqual(['begin', 'remark']);
    ui.run(throwError(() => refused('staff_month_locked')));
    expect(Object.keys(ui.errors())).toEqual(['day']);

    ui.open({ heading: 'h', form: { sections: [] }, value: {}, save: jest.fn() });
    ui.run(throwError(() => refused('staff_month_locked')));
    expect(toast.show).toHaveBeenCalledTimes(2);
    expect(ui.dialog()).not.toBeNull();
  });
});
