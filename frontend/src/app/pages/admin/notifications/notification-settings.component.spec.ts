import { errorToasts } from '../../../../testing/load-error';
import { of, throwError } from 'rxjs';
import { render, screen, fireEvent } from '@testing-library/angular';
import type { NotificationSettings } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { NotificationSettingsComponent } from './notification-settings.component';
import { toastWith } from '../../../../testing/load-error';

const SETTINGS: NotificationSettings = {
  taskReminderEnabled: true,
  taskReminderAfterDays: 5,
  taskReminderRepeatDays: 7,
};

async function setup(settings: NotificationSettings = SETTINGS) {
  const putNotificationSettings = jest.fn((s: NotificationSettings) => of(s));
  const api = {
    getNotificationSettings: jest.fn(() => of(settings)),
    putNotificationSettings,
  };
  const view = await render(NotificationSettingsComponent, {
    providers: [{ provide: AdminApiService, useValue: api }],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, putNotificationSettings };
}

describe('NotificationSettingsComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows the loaded settings', async () => {
    await setup();
    expect(screen.getByText('Aufgaben-Erinnerungen')).toBeInTheDocument();
    expect(screen.getByLabelText(/Erinnern nach/)).toHaveValue(5);
    expect(screen.getByLabelText(/Wiederholen alle/)).toHaveValue(7);
    expect(screen.getByRole('switch', { name: 'Aktiviert' })).toHaveAttribute('aria-checked', 'true');
  });

  it('saves changed values via PUT', async () => {
    const { fixture, putNotificationSettings } = await setup();
    fireEvent.input(screen.getByLabelText(/Erinnern nach/), { target: { value: '3' } });
    fixture.detectChanges();
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(putNotificationSettings).toHaveBeenCalledWith({
      taskReminderEnabled: true,
      taskReminderAfterDays: 3,
      taskReminderRepeatDays: 7,
    });
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000635) */
  it('"Verwerfen" sets the fields back and hides with "Speichern"', async () => {
    const { fixture } = await setup();
    const field = screen.getByLabelText<HTMLInputElement>(/Erinnern nach/);
    const before = field.value;
    fireEvent.input(field, { target: { value: '3' } });
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(screen.getByLabelText<HTMLInputElement>(/Erinnern nach/).value).toBe(before);
    expect(screen.queryByRole('button', { name: 'Verwerfen' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('shows "Speichern" only while something changed', async () => {
    const { fixture } = await setup();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    fireEvent.input(screen.getByLabelText(/Erinnern nach/), { target: { value: '3' } });
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeEnabled();
  });

  it('shows an error state and stops loading when the GET fails', async () => {
    const api = {
      getNotificationSettings: jest.fn(() => throwError(() => new Error('boom'))),
      putNotificationSettings: jest.fn(),
    };
    const view = await render(NotificationSettingsComponent, {
      providers: [{ provide: AdminApiService, useValue: api }],
    });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = view.fixture.componentInstance as any;
    expect(c.loading()).toBe(false);
    expect(c.error()).toBe('admin.notifications.error');
    expect(c.settings()).toBeNull();
  });

  it('surfaces a save error and re-enables the form', async () => {
    const putNotificationSettings = jest.fn(() => throwError(() => new Error('nope')));
    const api = {
      getNotificationSettings: jest.fn(() => of(SETTINGS)),
      putNotificationSettings,
    };
    const view = await render(NotificationSettingsComponent, {
      providers: [{ provide: AdminApiService, useValue: api }],
    });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = view.fixture.componentInstance as any;
    c.save();
    expect(putNotificationSettings).toHaveBeenCalled();
    expect(c.saving()).toBe(false);
    expect(c.error()).toBeNull();
    expect(errorToasts()).toHaveLength(1);
    expect(view.container.querySelector('app-note')).toBeNull();
  });

  it('patch is a no-op when settings are not loaded', async () => {
    const api = {
      getNotificationSettings: jest.fn(() => throwError(() => new Error('boom'))),
      putNotificationSettings: jest.fn(),
    };
    const view = await render(NotificationSettingsComponent, {
      providers: [{ provide: AdminApiService, useValue: api }],
    });
    await view.fixture.whenStable();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = view.fixture.componentInstance as any;
    c.patch({ taskReminderEnabled: false });
    expect(c.settings()).toBeNull();
    expect(c.dirty()).toBe(false);
  });

  it('save is a no-op when settings are not loaded', async () => {
    const putNotificationSettings = jest.fn();
    const api = {
      getNotificationSettings: jest.fn(() => throwError(() => new Error('boom'))),
      putNotificationSettings,
    };
    const view = await render(NotificationSettingsComponent, {
      providers: [{ provide: AdminApiService, useValue: api }],
    });
    await view.fixture.whenStable();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = view.fixture.componentInstance as any;
    c.save();
    expect(putNotificationSettings).not.toHaveBeenCalled();
  });

  it('shows a success toast on a successful save', async () => {
    const toast = { success: jest.fn(), error: jest.fn() };
    const putNotificationSettings = jest.fn((s: NotificationSettings) => of(s));
    const api = {
      getNotificationSettings: jest.fn(() => of(SETTINGS)),
      putNotificationSettings,
    };
    const view = await render(NotificationSettingsComponent, {
      providers: [
        { provide: AdminApiService, useValue: api },
        { provide: ToastService, useFactory: () => toastWith(toast) },
      ],
    });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = view.fixture.componentInstance as any;
    c.save();
    expect(toast.success).toHaveBeenCalled();
    expect(c.dirty()).toBe(false);
    expect(c.saving()).toBe(false);
  });

  it('names a day count that is not a whole number in range and blocks the save', async () => {
    const { fixture, putNotificationSettings } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.patch({ taskReminderAfterDays: c.toNumber('0') });
    c.patch({ taskReminderRepeatDays: c.toNumber('') });
    fixture.detectChanges();
    expect(screen.getByText('Eine ganze Zahl ab 1.')).toBeInTheDocument();
    expect(screen.getByText('Eine ganze Zahl ab 0.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeDisabled();
    c.save();
    expect(putNotificationSettings).not.toHaveBeenCalled();
    c.patch({ taskReminderAfterDays: c.toNumber(' 2 '), taskReminderRepeatDays: 0 });
    expect(c.valid()).toBe(true);
  });
});
