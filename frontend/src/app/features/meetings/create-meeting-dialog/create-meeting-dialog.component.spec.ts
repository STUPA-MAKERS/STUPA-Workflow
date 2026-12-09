import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Router } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { USE_MOCK_API } from '@core/api/api.config';
import type { MeetingMember } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { runAxe } from '../../../../testing/a11y';
import { CreateMeetingDialogComponent } from './create-meeting-dialog.component';
import { optionLabels, pickOption } from '../../../../testing/select';

const GREMIEN = [
  { id: 'g-1', name: 'Studierendenparlament', slug: 'stupa' },
  { id: 'g-2', name: 'Finanzausschuss', slug: 'fa' },
];

const MEMBERS: MeetingMember[] = [
  { principalId: 'p-1', displayName: 'Mara Keller', email: 'mara@x.de', canKeepProtocol: true },
  { principalId: 'p-2', displayName: 'Tom Brandt', email: 'tom@x.de', canKeepProtocol: false },
  { principalId: 'p-3', displayName: null, email: 'lea@x.de', canKeepProtocol: true },
  { principalId: 'p-4', displayName: null, email: null, canKeepProtocol: true },
];

function fakeAuth(admin: boolean, managed: string[], perms: string[] = []): Partial<AuthService> {
  return {
    isAdmin: (() => admin) as unknown as AuthService['isAdmin'],
    can: ((perm: string) => perms.includes(perm)) as unknown as AuthService['can'],
    sessionManageGremien: (() => managed) as unknown as AuthService['sessionManageGremien'],
  };
}

async function setup(
  opts: {
    admin?: boolean;
    managed?: string[];
    perms?: string[];
    gremiumId?: string;
    open?: boolean;
  } = {},
) {
  const closed = jest.fn();
  const navigate = jest.fn(() => Promise.resolve(true));
  const view = await render(CreateMeetingDialogComponent, {
    inputs: { open: opts.open ?? true, gremiumId: opts.gremiumId ?? '' },
    on: { closed },
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      {
        provide: AuthService,
        useValue: fakeAuth(opts.admin ?? true, opts.managed ?? [], opts.perms ?? []),
      },
      { provide: Router, useValue: { navigate } },
    ],
  });
  const http = view.fixture.debugElement.injector.get(HttpTestingController);
  const cmp = view.fixture.componentInstance;
  const toasts = () =>
    view.fixture.debugElement.injector
      .get(ToastService)
      .toasts()
      .map((t) => t.message);
  return { ...view, http, cmp, closed, navigate, toasts };
}

function flushGremien(
  http: HttpTestingController,
  fixture: { detectChanges(): void },
  rows = GREMIEN,
): void {
  http.expectOne('/api/committees').flush(rows);
  fixture.detectChanges();
}

describe('CreateMeetingDialogComponent', () => {
  it('asks in step 1 for the Gremium, the date, the start and an optional end', async () => {
    const { http, fixture } = await setup();
    flushGremien(http, fixture);
    const dialog = screen.getByRole('dialog', { name: 'Sitzung anlegen' });
    expect(within(dialog).getByText('Schritt 1 von 2')).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/Gremium/)).toBeInTheDocument();
    expect(within(dialog).getByText('Geplantes Datum')).toBeInTheDocument();
    expect(within(dialog).getByText('Uhrzeit')).toBeInTheDocument();
    expect(within(dialog).getByText('Ende (optional)')).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Weiter' })).toBeDisabled();
  });

  /**
   * Tom has no protocol.write. A member without a name shows the e-mail; without both, "Ohne
   * Namen".
   */
  it('goes to step 2 with a prefilled title and lists only members who can keep the minutes', async () => {
    const { http, cmp, fixture } = await setup();
    flushGremien(http, fixture);
    await pickOption(screen.getByLabelText(/Gremium/), 'Studierendenparlament');
    http.expectOne('/api/committees/g-1/meeting-members').flush(MEMBERS);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Weiter' }));

    expect(screen.getByText('Schritt 2 von 2')).toBeInTheDocument();
    expect(cmp.title()).toBe('Sitzung des Studierendenparlament am 10. November 2026');
    const keeper = screen.getByLabelText('Protokollführung');
    const names = await optionLabels(keeper);
    expect(names).toEqual(['— niemand —', 'Mara Keller', 'lea@x.de', 'Ohne Namen']);
  });

  it('creates the meeting, closes and opens its page', async () => {
    const { http, cmp, fixture, closed, navigate, toasts } = await setup();
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush(MEMBERS);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.endTime.set('20:00');
    cmp.next();
    cmp.keeper.set('p-1');
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Sitzung anlegen' }));

    const req = http.expectOne('/api/meetings');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      title: 'Sitzung des Studierendenparlament am 10. November 2026',
      gremiumId: 'g-1',
      date: '2026-11-10',
      startTime: '18:00',
      endTime: '20:00',
      protokollantId: 'p-1',
      kind: 'ordinary',
      location: null,
      form: 'presence',
    });
    req.flush({ id: 'm-9', title: 'x', status: 'planned', votes: [], createdAt: '2026-10-01T00:00:00Z' });
    expect(closed).toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith(['/meetings', 'm-9']);
    expect(toasts()).toContain('Sitzung angelegt.');
  });

  /** The first submit goes to step 2, and a second submit while the first runs is ignored. */
  it('sends no end and no minute-taker when none is set, and reports a failed create', async () => {
    const { http, cmp, closed, toasts, fixture } = await setup();
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-2');
    http.expectOne('/api/committees/g-2/meeting-members').flush([]);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.submit();
    expect(cmp.step()).toBe(2);
    cmp.submit();
    cmp.submit();
    const req = http.expectOne('/api/meetings');
    expect(req.request.body.endTime).toBeNull();
    expect(req.request.body.protokollantId).toBeNull();
    req.flush({ detail: 'nope' }, { status: 403, statusText: 'Forbidden' });
    expect(cmp.creating()).toBe(false);
    expect(closed).not.toHaveBeenCalled();
    expect(toasts()).toContain('Sitzung konnte nicht angelegt werden.');
  });

  it('keeps step 1 when the end is before the start, or when a field is missing', async () => {
    const { http, cmp, toasts, fixture } = await setup();
    flushGremien(http, fixture);
    cmp.next();
    expect(cmp.step()).toBe(1);
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush([]);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.endTime.set('17:00');
    cmp.next();
    expect(cmp.step()).toBe(1);
    expect(toasts()).toContain('Die End-Uhrzeit muss nach der Start-Uhrzeit liegen.');
  });

  it('keeps a title that the user typed, and goes back to step 1', async () => {
    const { http, cmp, fixture } = await setup();
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush([]);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.next();
    cmp.title.set('Sondersitzung');
    fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: 'Zurück' }));
    expect(cmp.step()).toBe(1);
    cmp.date.set('2026-11-17');
    cmp.next();
    expect(cmp.title()).toBe('Sondersitzung');
  });

  it('follows the new date while the title is still the prefill', async () => {
    const { http, cmp, fixture } = await setup();
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush([]);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.next();
    cmp.back();
    cmp.date.set('2026-11-17');
    cmp.next();
    expect(cmp.title()).toBe('Sitzung des Studierendenparlament am 17. November 2026');
  });

  /** A required field has no row for its placeholder. */
  it('offers a non-admin only the Gremien with session.manage', async () => {
    const { http, fixture } = await setup({ admin: false, managed: ['g-2'] });
    flushGremien(http, fixture);
    expect(await optionLabels(screen.getByLabelText(/Gremium/))).toEqual(['Finanzausschuss']);
  });

  /** (spec 003318) */
  it('offers every Gremium to meeting.edit_all', async () => {
    const { http, fixture } = await setup({ admin: false, perms: ['meeting.edit_all'] });
    flushGremien(http, fixture);
    const labels = await optionLabels(screen.getByLabelText(/Gremium/));
    expect(labels).toContain('Finanzausschuss');
    expect(labels.length).toBeGreaterThan(1);
  });

  it('says so when there is no Gremium to choose, also when the list fails', async () => {
    const { http, fixture } = await setup();
    http.expectOne('/api/committees').flush(null, { status: 500, statusText: 'e' });
    fixture.detectChanges();
    expect(screen.getByRole('status')).toHaveTextContent('Kein Gremium verfügbar');
  });

  it('preselects the Gremium of the list filter', async () => {
    const { http, cmp, fixture } = await setup({ gremiumId: 'g-1' });
    http.expectOne('/api/committees/g-1/meeting-members').flush(MEMBERS);
    flushGremien(http, fixture);
    expect(cmp.gremium()).toBe('g-1');
    expect(cmp.members()).toEqual(MEMBERS);
  });

  it('drops a preselected Gremium that the user cannot manage', async () => {
    const { http, cmp, fixture } = await setup({ gremiumId: 'g-9' });
    http.expectOne('/api/committees/g-9/meeting-members').flush(MEMBERS);
    flushGremien(http, fixture);
    expect(cmp.gremium()).toBe('');
    expect(cmp.members()).toEqual([]);
  });

  it('starts empty on every opening and loads the Gremien once', async () => {
    const { http, cmp, fixture } = await setup({ open: false });
    http.expectNone('/api/committees');
    fixture.componentRef.setInput('open', true);
    fixture.detectChanges();
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush([]);
    cmp.date.set('2026-11-10');
    fixture.componentRef.setInput('open', false);
    fixture.detectChanges();
    fixture.componentRef.setInput('gremiumId', 'g-2');
    fixture.componentRef.setInput('open', true);
    fixture.detectChanges();
    http.expectNone('/api/committees');
    http.expectOne('/api/committees/g-2/meeting-members').flush([]);
    expect(cmp.date()).toBe('');
    expect(cmp.gremium()).toBe('g-2');
  });

  it('drops a members answer for a Gremium that the user changed since, and an error', async () => {
    const { http, cmp, fixture } = await setup();
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-1');
    const stale = http.expectOne('/api/committees/g-1/meeting-members');
    cmp.onGremiumChange('g-2');
    stale.flush(MEMBERS);
    expect(cmp.members()).toEqual([]);
    http.expectOne('/api/committees/g-2/meeting-members').flush(null, { status: 500, statusText: 'e' });
    expect(cmp.members()).toEqual([]);
    cmp.onGremiumChange('');
    http.expectNone((r) => r.url.includes('meeting-members'));
  });

  it('has no axe violations in both steps', async () => {
    const { http, cmp, fixture } = await setup();
    flushGremien(http, fixture);
    expect(await runAxe(document.body)).toHaveNoViolations();
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush(MEMBERS);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.next();
    fixture.detectChanges();
    expect(await runAxe(document.body)).toHaveNoViolations();
  });

  /**
   * The test clicks the footer button, because the round close button of the dialog has the same
   * name.
   */
  it('closes on cancel without a request', async () => {
    const { http, closed, fixture } = await setup();
    flushGremien(http, fixture);
    expect(screen.getByRole('button', { name: 'Schließen' })).toBeInTheDocument();
    const footerCancel = screen.getByRole('button', { name: 'Abbrechen' });
    await userEvent.click(footerCancel);
    expect(closed).toHaveBeenCalled();
    http.verify();
  });

  it('prints the prefilled date in English for the English locale', async () => {
    const { http, cmp, fixture } = await setup();
    fixture.debugElement.injector.get(I18nService).setLocale('en');
    flushGremien(http, fixture);
    cmp.onGremiumChange('g-1');
    http.expectOne('/api/committees/g-1/meeting-members').flush([]);
    cmp.date.set('2026-11-10');
    cmp.time.set('18:00');
    cmp.next();
    expect(cmp.title()).toBe('Studierendenparlament meeting on 10 November 2026');
  });

  /** (spec 000918) */
  describe('late invitation', () => {
    const inDays = (n: number): string => {
      const d = new Date();
      d.setDate(d.getDate() + n);
      return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
    };

    it('warns when the date is nearer than the period of the kind and still goes on', async () => {
      localStorage.setItem('ap.locale', 'de');
      const { http, cmp, fixture } = await setup();
      fixture.debugElement.injector.get(I18nService).setLocale('de');
      flushGremien(http, fixture);
      cmp.onGremiumChange('g-1');
      http.expectOne('/api/committees/g-1/meeting-members').flush([]);
      http
        .expectOne('/api/committees/g-1/meeting-defaults')
        .flush({ guestsVoteAllowed: false, quorumPercent: 50, inviteDaysOrdinary: 7, inviteDaysExtraordinary: 3 });
      cmp.date.set(inDays(10));
      cmp.time.set('18:00');
      fixture.detectChanges();
      expect(screen.queryByText(/Ladungsfrist/)).toBeNull();
      cmp.date.set(inDays(5));
      fixture.detectChanges();
      expect(screen.getByText('Die Ladungsfrist von 7 Tagen ist nicht mehr einzuhalten.')).toBeInTheDocument();
      cmp.kind.set('repeat');
      fixture.detectChanges();
      expect(screen.queryByText(/Ladungsfrist/)).toBeNull();
      cmp.date.set(inDays(2));
      fixture.detectChanges();
      expect(screen.getByText('Die Ladungsfrist von 3 Tagen ist nicht mehr einzuhalten.')).toBeInTheDocument();
      cmp.kind.set('extraordinary');
      fixture.detectChanges();
      expect(screen.getByRole('button', { name: 'Weiter' })).toBeEnabled();
      cmp.next();
      expect(cmp.step()).toBe(2);
    });
  });

  describe('public participation', () => {
    /** (spec 000904), (spec 000905) */
    it('lets guests only watch where the Gremium gives them no ballot', async () => {
      localStorage.setItem('ap.locale', 'de');
      const { http, cmp, fixture } = await setup();
      fixture.debugElement.injector.get(I18nService).setLocale('de');
      fixture.detectChanges();
      flushGremien(http, fixture);
      cmp.onGremiumChange('g-1');
      http.expectOne('/api/committees/g-1/meeting-members').flush([]);
      http.expectOne('/api/committees/g-1/meeting-defaults').flush({ guestsVoteAllowed: false, quorumPercent: 50 });
      cmp.onGremiumChange('g-2');
      http.expectOne('/api/committees/g-2/meeting-members').flush([]);
      const late = http.expectOne('/api/committees/g-2/meeting-defaults');
      cmp.onGremiumChange('g-1');
      late.flush({ guestsVoteAllowed: true, quorumPercent: null });
      http.expectOne('/api/committees/g-1/meeting-members').flush([]);
      http.expectOne('/api/committees/g-1/meeting-defaults').flush({ guestsVoteAllowed: false, quorumPercent: 50 });
      expect(cmp.guestsMode()).toBe('watch');
      cmp.date.set('2026-11-10');
      cmp.time.set('18:00');
      cmp.next();
      cmp.publicJoin.set(true);
      fixture.detectChanges();
      expect(screen.getByRole('switch', { name: /Öffentliche Teilnahme/ })).toBeEnabled();
      expect(screen.getByRole('dialog')).toHaveTextContent('Gäste schauen in diesem Gremium nur zu.');
      expect(screen.queryByRole('radio', { name: /Gäste dürfen abstimmen/ })).toBeNull();

      cmp.onGremiumChange('g-2');
      http.expectOne('/api/committees/g-2/meeting-members').flush([]);
      http.expectOne('/api/committees/g-2/meeting-defaults').flush({ guestsVoteAllowed: true, quorumPercent: null });
      expect(cmp.guestsMode()).toBe('vote');
      cmp.submit();
      const req = http.expectOne('/api/meetings');
      expect(req.request.body).toEqual(expect.objectContaining({ publicJoin: true, guestsMode: 'vote' }));
      req.flush({ code: 'guests_vote_off' }, { status: 422, statusText: 'x' });
      const toasts = fixture.debugElement.injector.get(ToastService).toasts().map((t) => t.message);
      expect(toasts).toContain('In diesem Gremium dürfen Gäste nicht abstimmen.');
    });

    /** (spec 000903), (spec 000907) */
    it('sends the kind, the place and the form, and refuses a place that is too long', async () => {
      localStorage.setItem('ap.locale', 'de');
      const { http, cmp, fixture } = await setup();
      fixture.debugElement.injector.get(I18nService).setLocale('de');
      fixture.detectChanges();
      flushGremien(http, fixture);
      cmp.onGremiumChange('g-1');
      http.expectOne('/api/committees/g-1/meeting-members').flush([]);
      http.expectOne('/api/committees/g-1/meeting-defaults').error(new ProgressEvent('x'));
      cmp.date.set('2026-11-10');
      cmp.time.set('18:00');
      fixture.detectChanges();
      expect(await optionLabels(screen.getByLabelText('Sitzungsart'))).toEqual([
        'Ordentliche Sitzung',
        'Außerordentliche Sitzung',
        'Wiederholungssitzung',
        'Konstituierende Sitzung',
      ]);
      expect(await optionLabels(screen.getByLabelText('Form'))).toEqual(['Präsenz', 'Hybrid', 'Videokonferenz']);
      cmp.location.set('x'.repeat(201));
      fixture.detectChanges();
      expect(cmp.step1Valid()).toBe(false);
      expect(screen.getByRole('dialog')).toHaveTextContent('Der Ort darf höchstens 200 Zeichen haben.');
      cmp.kind.set('extraordinary');
      cmp.location.set(' Raum 9-108 ');
      cmp.form.set('hybrid');
      cmp.next();
      cmp.submit();
      const req = http.expectOne({ method: 'POST', url: '/api/meetings' });
      expect(req.request.body).toEqual(
        expect.objectContaining({ kind: 'extraordinary', location: 'Raum 9-108', form: 'hybrid' }),
      );
      expect(req.request.body).not.toHaveProperty('repeatOfId');
    });

    /** (spec 000940) */
    it('asks a repeat meeting for its first meeting and sends it', async () => {
      localStorage.setItem('ap.locale', 'de');
      const { http, cmp, fixture, toasts } = await setup();
      fixture.debugElement.injector.get(I18nService).setLocale('de');
      flushGremien(http, fixture);
      cmp.onGremiumChange('g-1');
      http.expectOne('/api/meetings?gremiumId=g-1').flush([
        { id: 'm-1', title: '34. Sitzung', date: '2026-11-03', status: 'closed', votes: [], createdAt: 'x' },
        { id: 'm-2', title: '36. Sitzung', date: '2026-11-24', status: 'planned', votes: [], createdAt: 'x' },
        { id: 'm-3', title: 'Ohne Datum', status: 'planned', votes: [], createdAt: 'x' },
      ]);
      cmp.date.set('2026-11-10');
      cmp.time.set('18:00');
      fixture.detectChanges();
      expect(screen.queryByLabelText(/Erste Sitzung/)).toBeNull();
      cmp.kind.set('repeat');
      fixture.detectChanges();
      expect(cmp.step1Valid()).toBe(false);
      expect(await optionLabels(screen.getByLabelText(/Erste Sitzung/))).toEqual([
        '34. Sitzung · 03.11.2026',
        'Ohne Datum',
      ]);
      cmp.repeatOf.set('m-1');
      expect(cmp.step1Valid()).toBe(true);
      cmp.date.set('2026-11-01');
      expect(cmp.step1Valid()).toBe(false);
      cmp.date.set('2026-11-10');
      cmp.next();
      cmp.submit();
      const req = http.expectOne({ method: 'POST', url: '/api/meetings' });
      expect(req.request.body).toEqual(expect.objectContaining({ kind: 'repeat', repeatOfId: 'm-1' }));
      req.flush(
        { type: 'about:blank', status: 422, code: 'repeat_first_meeting_invalid' },
        { status: 422, statusText: 'Unprocessable' },
      );
      expect(toasts()).toContain('Die erste Sitzung muss eine frühere Sitzung des Gremiums sein.');
    });

    it('drops the first meeting with a new Gremium and has no list after a failed read', async () => {
      const { http, cmp, fixture } = await setup();
      flushGremien(http, fixture);
      cmp.onGremiumChange('g-1');
      cmp.repeatOf.set('m-1');
      cmp.onGremiumChange('g-2');
      expect(cmp.repeatOf()).toBe('');
      const [stale, current] = http.match((r) => r.url === '/api/meetings' && r.method === 'GET');
      stale!.flush([{ id: 'm-1', title: 'x', status: 'planned', votes: [], createdAt: 'x' }]);
      expect(cmp.meetings()).toEqual([]);
      current!.error(new ProgressEvent('x'));
      expect(cmp.meetings()).toEqual([]);
    });
  });
});
