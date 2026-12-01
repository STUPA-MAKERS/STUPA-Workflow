import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { Appointment } from '@core/api/calendar.service';
import { AuthService } from '@core/auth/auth.service';
import { LIVE_SEARCH_DEBOUNCE_MS, ToastService } from '@stupa-makers/ui-kit';
import { appointment } from '../../../../testing/calendar-fixtures';
import { runAxe } from '../../../../testing/a11y';
import { errorToasts } from '../../../../testing/load-error';
import { AppointmentDialogComponent } from './appointment-dialog.component';

const TEAMS = [
  { id: 'g-1', name: 'Haushaltsausschuss', gremiumId: 'gr-1', parentName: null, logoUrl: null },
  { id: 'g-2', name: 'Studierendenparlament', gremiumId: 'gr-2', parentName: null, logoUrl: null },
  { id: 't-9', name: 'Fremdes Team', gremiumId: null, parentName: null, logoUrl: null },
];
/** The teams of the caller: the third team is not one of them. */
const OWN = ['g-1', 'g-2'];

async function setup(
  opts: { appointment?: Appointment | null; publish?: boolean; manage?: boolean; teams?: typeof TEAMS | null } = {},
) {
  const on = { closed: jest.fn(), saved: jest.fn() };
  const view = await render(AppointmentDialogComponent, {
    inputs: { open: true, appointment: opts.appointment ?? null, day: '2026-11-17' },
    on,
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      {
        provide: AuthService,
        useValue: {
          can: (p: string) => (p === 'calendar.publish' && !!opts.publish) || (p === 'calendar.manage' && !!opts.manage),
        },
      },
    ],
  });
  const injector = view.fixture.debugElement.injector;
  const http = injector.get(HttpTestingController);
  const options = http.expectOne((r) => r.url === '/api/todos/entry-options');
  if (opts.teams === null) options.flush(null, { status: 500, statusText: 'Error' });
  else {
    options.flush({ teams: opts.teams ?? TEAMS, persons: [] });
    http
      .expectOne('/api/teams')
      .flush(TEAMS.map((t) => ({ ...t, parentId: null, boardId: null, isMember: OWN.includes(t.id), canManage: false })));
  }
  view.fixture.detectChanges();
  const toasts = () => injector.get(ToastService).toasts().map((t) => t.message);
  return { ...view, on, http, toasts, cmp: view.fixture.componentInstance };
}

jest.setTimeout(20_000);

describe('AppointmentDialogComponent', () => {
  it('starts a new Termin all-day on the picked day and saves it', async () => {
    const view = await setup();
    const dialog = screen.getByRole('dialog', { name: 'Termin anlegen' });
    const create = within(dialog).getByRole('button', { name: 'Anlegen' });
    expect(create).toBeDisabled();
    expect(view.cmp.form()).toMatchObject({ allDay: true, startsOn: '2026-11-17', endsOn: '2026-11-17' });
    expect(within(dialog).queryByLabelText(/Uhrzeit Beginn/)).toBeNull();
    expect(within(dialog).queryByText('Für alle sichtbar')).toBeNull();
    await userEvent.type(within(dialog).getByLabelText(/Titel/), 'Klausurtagung');
    await userEvent.type(within(dialog).getByLabelText('Ort'), 'Tübingen');
    await userEvent.type(within(dialog).getByLabelText('Beschreibung'), 'Mit Übernachtung');
    expect(create).toBeEnabled();
    expect(await runAxe(view.container)).toHaveNoViolations();
    await userEvent.click(create);
    const req = view.http.expectOne('/api/calendar/appointments');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      title: 'Klausurtagung',
      startsOn: '2026-11-17',
      endsOn: '2026-11-17',
      startTime: null,
      endTime: null,
      place: 'Tübingen',
      description: 'Mit Übernachtung',
      forAll: false,
      public: false,
      teamIds: [],
      principalIds: [],
    });
    view.cmp.submit();
    const saved = appointment({ id: 'a-9' });
    req.flush(saved);
    expect(view.on.saved).toHaveBeenCalledWith(saved);
    expect(view.toasts()).toEqual(['Termin angelegt.']);
    view.http.verify();
  });

  it('shows the times of a timed Termin and keeps the end on or after the start', async () => {
    const view = await setup();
    const dialog = screen.getByRole('dialog', { name: 'Termin anlegen' });
    await userEvent.click(within(dialog).getByRole('switch', { name: 'Ganztägig' }));
    expect(within(dialog).getByLabelText(/Uhrzeit Beginn/)).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/Uhrzeit Ende/)).toBeInTheDocument();
    view.cmp.setStart('2026-11-20');
    expect(view.cmp.form()).toMatchObject({ startsOn: '2026-11-20', endsOn: '2026-11-20' });
    view.cmp.patch({ endsOn: '2026-11-22' });
    view.cmp.setStart('2026-11-21');
    expect(view.cmp.form().endsOn).toBe('2026-11-22');
    view.cmp.patch({ title: 'X', endsOn: '2026-11-21', startTime: '10:00', endTime: '09:00' });
    expect(view.cmp.valid()).toBe(false);
    view.cmp.submit();
    view.http.expectNone('/api/calendar/appointments');
  });

  /** (spec 000717), 001074, 003069: one field finds the teams of the creator. */
  it('invites the own teams of the person in the one field', async () => {
    const view = await setup();
    const dialog = screen.getByRole('dialog', { name: 'Termin anlegen' });
    expect(within(dialog).queryByRole('button', { name: /^Gremium$/ })).toBeNull();
    const field = within(dialog).getByLabelText('Team oder Person einladen');
    fireEvent.pointerDown(field);
    view.fixture.detectChanges();
    const all = screen.getByRole('listbox', { name: 'Treffer' });
    expect(all.closest('[popover]')).not.toBeNull();
    expect(within(all).getAllByRole('option').map((o) => o.querySelector('.gpp__name')?.textContent)).toEqual([
      'Haushaltsausschuss',
      'Studierendenparlament',
    ]);
    fireEvent.click(within(all).getByRole('option', { name: /Studierendenparlament/ }));
    view.fixture.detectChanges();
    expect(view.cmp.teams()).toEqual([{ id: 'g-2', name: 'Studierendenparlament' }]);
    expect(screen.queryByRole('listbox', { name: 'Treffer' })).toBeNull();
    fireEvent.pointerDown(field);
    view.fixture.detectChanges();
    expect(within(screen.getByRole('listbox', { name: 'Treffer' })).getAllByRole('option')).toHaveLength(1);
    await userEvent.click(within(dialog).getByRole('button', { name: 'Studierendenparlament entfernen' }));
    expect(view.cmp.teams()).toEqual([]);
  });

  it('offers no team when the read of the teams fails', async () => {
    const view = await setup({ teams: null });
    expect(view.cmp.known()).toEqual([]);
  });

  /** (spec 003069): the own teams, every team with calendar.manage. */
  it('offers only the own teams', async () => {
    expect((await setup()).cmp.known().map((t) => t.id)).toEqual(['g-1', 'g-2']);
  });

  it('offers every team to calendar.manage', async () => {
    expect((await setup({ manage: true })).cmp.known().map((t) => t.id)).toEqual(['g-1', 'g-2', 't-9']);
  });

  /** (spec 000738), 001074: teams and persons in one popover, from two characters on for persons. */
  it('finds a team and a person in one popover and invites both once', async () => {
    jest.useFakeTimers();
    try {
      const view = await setup({ appointment: appointment() });
      const dialog = screen.getByRole('dialog', { name: 'Termin bearbeiten' });
      const field = within(dialog).getByLabelText('Team oder Person einladen');
      fireEvent.input(field, { target: { value: 'j' } });
      jest.advanceTimersByTime(LIVE_SEARCH_DEBOUNCE_MS);
      view.http.expectNone((r) => r.url === '/api/calendar/people');
      fireEvent.input(field, { target: { value: 'st' } });
      jest.advanceTimersByTime(LIVE_SEARCH_DEBOUNCE_MS);
      const req = view.http.expectOne((r) => r.url === '/api/calendar/people');
      expect(req.request.params.get('q')).toBe('st');
      req.flush([
        { id: 'p-2', name: 'Jonas Weber' },
        { id: 'p-3', name: 'Stefan Schmid' },
      ]);
      view.fixture.detectChanges();
      const hits = screen.getByRole('listbox', { name: 'Treffer' });
      expect(hits.closest('[popover]')).not.toBeNull();
      expect(within(hits).getAllByRole('option').map((o) => o.querySelector('.gpp__name')?.textContent)).toEqual([
        'Studierendenparlament',
        'Stefan Schmid',
      ]);
      fireEvent.click(within(hits).getByRole('option', { name: /Stefan Schmid/ }));
      view.fixture.detectChanges();
      expect((field as HTMLInputElement).value).toBe('');
      fireEvent.input(field, { target: { value: 'stu' } });
      view.fixture.detectChanges();
      fireEvent.click(within(screen.getByRole('listbox', { name: 'Treffer' })).getByRole('option', { name: /Studierendenparlament/ }));
      view.fixture.detectChanges();
      expect(view.cmp.persons().map((p) => p.name)).toEqual(['Jonas Weber', 'Stefan Schmid']);
      expect(view.cmp.teams().map((g) => g.name)).toEqual(['Haushaltsausschuss', 'Studierendenparlament']);
      expect(within(dialog).getByRole('button', { name: 'Stefan Schmid entfernen' })).toBeInTheDocument();
      expect(within(dialog).getByRole('button', { name: 'Studierendenparlament entfernen' })).toBeInTheDocument();
      fireEvent.click(within(dialog).getByRole('button', { name: 'Jonas Weber entfernen' }));
      expect(view.cmp.persons().map((p) => p.id)).toEqual(['p-3']);
      jest.advanceTimersByTime(LIVE_SEARCH_DEBOUNCE_MS);
      view.http.match((r) => r.url === '/api/calendar/people').forEach((r) => r.flush([]));

      fireEvent.input(field, { target: { value: 'xy' } });
      jest.advanceTimersByTime(LIVE_SEARCH_DEBOUNCE_MS);
      view.http.expectOne((r) => r.url === '/api/calendar/people').flush(null, { status: 500, statusText: 'Error' });
      view.fixture.detectChanges();
      expect(screen.getByText('Keine Treffer')).toBeInTheDocument();
    } finally {
      jest.useRealTimers();
    }
  });

  it('opens an existing Termin with its data and saves the change', async () => {
    const view = await setup({ appointment: appointment() });
    const dialog = screen.getByRole('dialog', { name: 'Termin bearbeiten' });
    expect(view.cmp.form()).toMatchObject({
      title: 'Jour fixe',
      allDay: false,
      startTime: '14:00',
      endTime: '15:30',
      place: 'AStA-Büro',
      description: 'Offene Buchungen',
    });
    expect(view.cmp.teams()).toEqual([{ id: 'g-1', name: 'Haushaltsausschuss', gremiumId: 'g-1' }]);
    await userEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
    const req = view.http.expectOne('/api/calendar/appointments/a-1');
    expect(req.request.method).toBe('PUT');
    expect(req.request.body).toMatchObject({
      startTime: '14:00:00',
      endTime: '15:30:00',
      teamIds: ['g-1'],
      principalIds: ['p-2'],
    });
    req.flush(appointment());
    expect(view.toasts()).toEqual(['Termin gespeichert.']);
    await userEvent.click(within(dialog).getByRole('button', { name: 'Abbrechen' }));
    expect(view.on.closed).toHaveBeenCalled();
  });

  it('opens an all-day Termin without a place with empty fields', async () => {
    const view = await setup({
      appointment: appointment({ startTime: null, endTime: null, place: null, description: null, forAll: true }),
    });
    expect(view.cmp.form()).toMatchObject({
      allDay: true,
      startTime: '09:00',
      endTime: '10:00',
      place: '',
      description: '',
      forAll: true,
      public: false,
    });
  });

  /** (spec 000718): only a person with `calendar.publish` sets the switch. */
  it('shows "Für alle sichtbar" with the permission calendar.publish', async () => {
    const view = await setup({ publish: true });
    await userEvent.click(screen.getByRole('switch', { name: 'Für alle sichtbar' }));
    expect(view.cmp.form().forAll).toBe(true);
  });

  /** (spec 000730): the switch "Öffentlich" needs `calendar.publish` too, and an edit keeps its value. */
  it('shows "Öffentlich" with the permission calendar.publish', async () => {
    const view = await setup({ publish: true, appointment: appointment({ public: true }) });
    const toggle = screen.getByRole('switch', { name: 'Öffentlich' });
    expect(toggle).toBeChecked();
    await userEvent.click(toggle);
    expect(view.cmp.form().public).toBe(false);
  });

  it('hides "Öffentlich" without the permission', async () => {
    await setup();
    expect(screen.queryByRole('switch', { name: 'Öffentlich' })).toBeNull();
  });

  it.each([
    ['calendar_team_forbidden', 'Du kannst nur Teams einladen, in denen du Mitglied bist.'],
    ['calendar_publish', 'Dir fehlt das Recht, einen Termin für alle sichtbar zu machen.'],
    ['other', 'Der Termin konnte nicht gespeichert werden.'],
  ])('reports the refusal %s of the server', async (code, text) => {
    const view = await setup();
    view.cmp.patch({ title: 'Klausur' });
    view.cmp.submit();
    view.http
      .expectOne('/api/calendar/appointments')
      .flush({ code }, { status: 403, statusText: 'Forbidden' });
    expect(errorToasts()).toEqual([text]);
    expect(view.cmp.saving()).toBe(false);
    expect(view.on.saved).not.toHaveBeenCalled();
  });

  it('reads nothing while it is closed', async () => {
    const view = await render(AppointmentDialogComponent, {
      inputs: { open: false },
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: AuthService, useValue: { can: () => false } }],
    });
    view.fixture.debugElement.injector.get(HttpTestingController).expectNone('/api/teams');
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});
