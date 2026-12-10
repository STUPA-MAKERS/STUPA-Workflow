import { computed, signal } from '@angular/core';
import { type Observable, Subject, of, throwError } from 'rxjs';
import { fireEvent, render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import type {
  ApplicantCandidate,
  ApplicationListItem,
  ApplicationPrefill,
  ApplicationType,
  EffectiveForm,
  OnBehalfApplication,
  ProblemDetail,
} from '@core/api/models';
import { BrandingService } from '@core/branding/branding.service';
import { provideFormly } from '@shared/formly/formly.providers';
import { ToastService } from '@stupa-makers/ui-kit';
import { DraftAttachmentsService, type DraftFile } from '../../../features/apply/draft-attachments.service';
import { FormlyDraftFilesType } from '../../../features/apply/draft-files/formly-draft-files.type';
import { runAxe } from '../../../../testing/a11y';
import { optionLabels } from '../../../../testing/select';
import {
  APPLICANT_SEARCH_DELAY_MS,
  ApplicationCaptureComponent,
  candidateLabel,
} from './application-capture.component';
import { localToday } from '@shared/date-format';
import { toastMock } from '../../../../testing/toast';

const TYPES: ApplicationType[] = [
  { id: 't1', name: 'Förderantrag', active: true, hasBudget: true, activeFormVersionId: 'v1', key: null, gremiumId: null },
  { id: 't2', name: 'Alt', active: false, hasBudget: false, activeFormVersionId: 'v2', key: null, gremiumId: null },
];

const EFF: EffectiveForm = {
  applicationTypeId: 't1',
  formVersionId: 'v1',
  hasBudget: true,
  sections: [
    {
      key: 'main',
      label: { de: 'Antrag' },
      fields: [
        { key: 'title', type: 'text', label: { de: 'Titel' }, required: true },
        { key: 'receipt', type: 'file', label: { de: 'Beleg' } },
      ],
    },
  ],
};

const ANNA: ApplicantCandidate = { id: 'p1', displayName: 'Anna Antrag', email: 'anna@example.org' };

function fakeDrafts(files: DraftFile[] = []) {
  const list = signal<DraftFile[]>(files);
  const usable = computed(() => list().filter((f) => !f.failed));
  return {
    files: list,
    pending: signal([]),
    busy: signal(false),
    hasFailed: computed(() => list().some((f) => f.failed)),
    usable,
    limits: signal({ maxFileBytes: 10, maxDraftFiles: 20, maxDraftBytes: 50 }),
    count: computed(() => usable().length),
    bytes: computed(() => 0),
    filesOf: (k: string | null) => list().filter((f) => f.fieldKey === k),
    token: jest.fn(() => (list().length ? 'tok' : null)),
    attachmentIds: jest.fn(() => usable().map((f) => f.id)),
    markFailed: jest.fn(() => []),
    clear: jest.fn(),
    discard: jest.fn(async () => undefined),
    scopeToFields: jest.fn(async () => undefined),
    upload: jest.fn(),
    remove: jest.fn(),
  };
}

const PRED: ApplicationListItem = {
  id: 'p-1',
  typeId: 't1',
  title: 'Sommerfest 2025',
  state: null,
  gremiumId: null,
  amount: null,
  currency: null,
  createdAt: '2025-05-12T10:00:00Z',
  updatedAt: '2025-05-12T10:00:00Z',
  archivedAt: null,
};

interface Opts {
  search?: jest.Mock;
  create?: jest.Mock;
  effectiveForm?: jest.Mock;
  drafts?: ReturnType<typeof fakeDrafts>;
  layout?: 'pane' | 'page' | 'sheet';
  prefill?: jest.Mock;
}

async function setup(opts: Opts = {}) {
  localStorage.setItem('ap.locale', 'de');
  const search = opts.search ?? jest.fn(() => of([ANNA]));
  const create = opts.create ?? jest.fn(() => of({ applicationId: 'new-1' }));
  const effectiveForm = opts.effectiveForm ?? jest.fn(() => of(EFF));
  const drafts = opts.drafts ?? fakeDrafts();
  const toast = toastMock();
  const api: Partial<ApiClient> = {
    searchOnBehalfApplicants: search as unknown as ApiClient['searchOnBehalfApplicants'],
    createApplicationOnBehalf: create as unknown as ApiClient['createApplicationOnBehalf'],
    effectiveForm: effectiveForm as unknown as ApiClient['effectiveForm'],
    applicationPrefill: (opts.prefill ?? jest.fn(() => of({ typeId: 't1', data: {} }))) as unknown as ApiClient['applicationPrefill'],
    listApplications: (() => of({ items: [], nextCursor: null })) as unknown as ApiClient['listApplications'],
  };
  const created = jest.fn();
  const closed = jest.fn();
  const view = await render(ApplicationCaptureComponent, {
    providers: [
      provideFormly(),
      { provide: ApiClient, useValue: api },
      { provide: ToastService, useValue: toast },
      {
        provide: BrandingService,
        useValue: { attachmentLimits: signal({ maxFileBytes: 10, maxDraftFiles: 20, maxDraftBytes: 50 }) },
      },
    ],
    componentProviders: [{ provide: DraftAttachmentsService, useValue: drafts }],
    componentInputs: { types: TYPES, layout: opts.layout ?? 'pane' },
    on: { created, closed },
  });
  const comp = view.fixture.componentInstance;
  const flush = () => {
    view.fixture.detectChanges();
  };
  return { ...view, comp, search, create, effectiveForm, drafts, toast, created, closed, flush };
}

type Setup = Awaited<ReturnType<typeof setup>>;

/** Type into the account field and wait for the search of the kit field. */
function typeAccount(s: Setup, text: string): void {
  fireEvent.input(screen.getByRole('combobox', { name: 'Konto suchen' }), { target: { value: text } });
  jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
  s.flush();
}

/** Fill a complete capture for Anna: the account, the type and the title. */
async function fillAccount(s: Setup) {
  s.comp.pick(ANNA);
  s.comp.selectType('t1');
  s.flush();
  await s.fixture.whenStable();
  s.comp.model['title'] = 'Papierantrag';
  s.comp.form.get('title')?.setValue('Papierantrag');
  s.flush();
}

describe('ApplicationCaptureComponent', () => {
  afterEach(() => jest.useRealTimers());

  it('shows the head, the sections and offers only the active types', async () => {
    const s = await setup();
    expect(screen.getByRole('heading', { name: 'Antrag erfassen' })).toBeTruthy();
    expect(await optionLabels(screen.getByRole('combobox', { name: 'Antragsart' }))).toEqual([
      'Förderantrag',
    ]);
    expect(screen.getByText('Wähle eine Antragsart, dann erscheinen die Felder.')).toBeTruthy();
    expect(s.comp.receivedOn()).toBe(localToday());
    expect((screen.getByTestId('cap-submit').querySelector('button') as HTMLButtonElement).disabled).toBe(true);
    expect(await runAxe(s.container)).toHaveNoViolations();
  });

  it('the sheet layout leaves out the head and uses the short submit label', async () => {
    await setup({ layout: 'sheet' });
    expect(screen.queryByRole('heading', { name: 'Antrag erfassen' })).toBeNull();
    expect(screen.getByText('Erfassen')).toBeTruthy();
  });

  it('searches accounts with the lookup field of the kit after a pause and picks one (spec 003429)', async () => {
    jest.useFakeTimers();
    const s = await setup();
    expect(s.container.querySelector('app-lookup')).not.toBeNull();
    typeAccount(s, 'a');
    expect(s.search).not.toHaveBeenCalled();
    fireEvent.input(screen.getByRole('combobox', { name: 'Konto suchen' }), { target: { value: 'an' } });
    fireEvent.input(screen.getByRole('combobox', { name: 'Konto suchen' }), { target: { value: 'ann' } });
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    s.flush();
    expect(s.search).toHaveBeenCalledTimes(1);
    expect(s.search).toHaveBeenCalledWith('ann');
    expect(screen.getByRole('option', { name: /Anna Antrag/ })).toBeTruthy();
    expect(screen.getByText('anna@example.org')).toBeTruthy();
    screen.getByRole('option', { name: /Anna Antrag/ }).click();
    s.flush();
    expect(s.comp.picked()).toEqual(ANNA);
    expect(s.container.querySelector('.ac__picked')?.textContent).toContain('Anna Antrag · anna@example.org');
    s.comp.onChoice(null);
    s.flush();
    expect(s.comp.picked()).toBeNull();
    expect(s.comp.query()).toBe('');
    s.comp.onChoice({ value: 'gone', label: 'X' });
    expect(s.comp.picked()).toBeNull();
  });

  it('shows the way to a new person after a search without a hit, and a failed search has no hits', async () => {
    jest.useFakeTimers();
    const search = jest
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('down')))
      .mockReturnValueOnce(of([]))
      .mockReturnValueOnce(of([{ id: 'p2', displayName: null, email: 'x@example.org' }]));
    const s = await setup({ search });
    typeAccount(s, 'an');
    expect(s.comp.candidates()).toEqual([]);
    expect(s.comp.searching()).toBe(false);
    typeAccount(s, 'zz');
    expect(screen.getAllByText('Kein Konto gefunden.').length).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: 'Als neue Person erfassen' })).toBeTruthy();
    typeAccount(s, 'xx');
    expect(screen.getByRole('option', { name: 'x@example.org' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Als neue Person erfassen' })).toBeNull();
  });

  it('turns the search text into a new person', async () => {
    const s = await setup();
    s.comp.query.set('neu@example.org');
    s.comp.useAsGuest();
    expect(s.comp.mode()).toBe('guest');
    expect(s.comp.guestEmail()).toBe('neu@example.org');
    s.comp.setMode('account');
    s.comp.query.set('Gisela Gast');
    s.comp.useAsGuest();
    expect(s.comp.guestName()).toBe('Gisela Gast');
    s.flush();
    expect(screen.getByLabelText(/^Name/)).toBeTruthy();
  });

  it('checks the e-mail of a new person', async () => {
    const s = await setup();
    s.comp.setMode('guest');
    s.comp.guestEmail.set('kaputt');
    s.flush();
    expect(screen.getByText('Bitte eine gültige E-Mail-Adresse eingeben.')).toBeTruthy();
    s.comp.guestEmail.set('');
    s.flush();
    expect(screen.queryByText('Bitte eine gültige E-Mail-Adresse eingeben.')).toBeNull();
  });

  it('loads the form of a type and turns a file field into draft files', async () => {
    const s = await setup();
    s.comp.selectType('');
    s.comp.selectType('t1');
    s.comp.selectType('t1');
    expect(s.effectiveForm).toHaveBeenCalledTimes(1);
    s.flush();
    expect(s.drafts.scopeToFields).toHaveBeenCalledWith(new Set(['receipt']));
    const group = s.comp.fields()[0].fieldGroup ?? [];
    expect(group.find((f) => f.key === 'receipt')?.type).toBe(FormlyDraftFilesType);
    expect(group.find((f) => f.key === 'title')?.type).not.toBe(FormlyDraftFilesType);
    expect(screen.getByText('Angaben')).toBeTruthy();
  });

  it('reports a form that fails to load', async () => {
    const s = await setup({ effectiveForm: jest.fn(() => throwError(() => new Error('x'))) });
    s.comp.selectType('t1');
    expect(s.comp.effForm()).toBeNull();
    expect(s.comp.loadingForm()).toBe(false);
    expect(s.toast.error).toHaveBeenCalled();
  });

  /** A Vorgänger fills the form and goes with the capture; a new type drops it. */
  it('prefills from a Vorgänger and sends it with the capture', async () => {
    const prefill = jest.fn(() => of({ typeId: 't1', data: { title: 'Sommerfest' } }));
    const s = await setup({ prefill });
    s.comp.pick(ANNA);
    s.comp.selectType('t1');
    s.flush();
    await s.fixture.whenStable();
    s.comp.choosePredecessor({ ...PRED, title: null });
    s.flush();
    expect(prefill).toHaveBeenCalledWith('p-1');
    expect(s.comp.predecessor()).toEqual({ id: 'p-1', title: 'Ohne Titel' });
    expect(s.comp.model['title']).toBe('Sommerfest');
    expect(s.toast.info).toHaveBeenCalledWith('Angaben aus dem Vorgänger übernommen');
    s.comp.form.get('title')?.setValue('Sommerfest');
    s.flush();
    s.comp.submit(new Event('submit'));
    expect(s.create.mock.calls[0][0]).toMatchObject({ predecessorId: 'p-1' });
  });

  it('drops a Vorgänger whose prefill fails and ignores one of another type', async () => {
    const prefill = jest.fn<Observable<ApplicationPrefill>, []>(() => throwError(() => ({ status: 403 })));
    const s = await setup({ prefill });
    s.comp.selectType('t1');
    s.flush();
    await s.fixture.whenStable();
    s.comp.choosePredecessor(PRED);
    expect(s.comp.predecessor()).toBeNull();
    expect(s.toast.error).toHaveBeenCalledWith('Der Vorgänger konnte nicht geändert werden.');
    prefill.mockImplementation(() => of({ typeId: 't9', data: { title: 'Fremd' } }));
    s.comp.choosePredecessor(PRED);
    expect(s.comp.predecessor()).toEqual({ id: 'p-1', title: 'Sommerfest 2025' });
    expect(s.comp.model['title']).toBeUndefined();
    s.comp.selectType('t2');
    expect(s.comp.predecessor()).toBeNull();
  });

  it('captures for an account and emits the new id', async () => {
    const s = await setup();
    await fillAccount(s);
    s.comp.intake.set('  per PDF ');
    expect(s.comp.canSubmit()).toBe(true);
    s.comp.submit(new Event('submit'));
    const body = s.create.mock.calls[0][0] as OnBehalfApplication;
    expect(body).toMatchObject({
      typeId: 't1',
      data: { title: 'Papierantrag' },
      applicantPrincipalId: 'p1',
      applicantName: null,
      applicantEmail: null,
      receivedOn: localToday(),
      intake: 'per PDF',
      lang: 'de',
      attachmentIds: [],
      draftToken: null,
    });
    expect(s.created).toHaveBeenCalledWith('new-1');
    expect(s.drafts.clear).toHaveBeenCalled();
    expect(s.toast.success).toHaveBeenCalled();
  });

  it('captures for a new person with draft files', async () => {
    const file: DraftFile = {
      id: 'd1',
      filename: 'antrag.pdf',
      mime: 'application/pdf',
      size: 1,
      scanned: false,
      scanState: 'scanning',
      fieldKey: null,
    };
    const s = await setup({ drafts: fakeDrafts([file]) });
    s.comp.setMode('guest');
    s.comp.guestName.set(' Gisela ');
    s.comp.guestEmail.set('g@example.org');
    s.comp.selectType('t1');
    s.flush();
    s.comp.model['title'] = 'X';
    s.comp.form.get('title')?.setValue('X');
    s.comp.submit();
    expect(s.create.mock.calls[0][0]).toMatchObject({
      applicantPrincipalId: null,
      applicantName: 'Gisela',
      applicantEmail: 'g@example.org',
      intake: null,
      attachmentIds: ['d1'],
      draftToken: 'tok',
    });
  });

  it('refuses an incomplete form and a date in the future', async () => {
    const s = await setup();
    s.comp.submit();
    expect(s.create).not.toHaveBeenCalled();
    expect(s.toast.error).toHaveBeenCalledWith('Bitte alle Pflichtangaben ausfüllen.');
    await fillAccount(s);
    s.comp.receivedOn.set('2999-01-01');
    s.flush();
    expect(s.comp.canSubmit()).toBe(false);
    expect(screen.getByText('Das Datum darf nicht in der Zukunft liegen.')).toBeTruthy();
    s.comp.receivedOn.set('');
    expect(s.comp.canSubmit()).toBe(false);
  });

  it('ignores a second submit while one runs', async () => {
    const pending = new Subject<{ applicationId: string }>();
    const s = await setup({ create: jest.fn(() => pending) });
    await fillAccount(s);
    s.comp.submit();
    s.comp.submit();
    expect(s.create).toHaveBeenCalledTimes(1);
  });

  it('puts a 422 onto the fields it names', async () => {
    const problem: ProblemDetail = {
      type: 'about:blank',
      title: 'Unprocessable',
      status: 422,
      code: 'validation_error',
      detail: 'Invalid application data.',
      errors: [{ field: 'title', msg: 'required' }],
    };
    const s = await setup({ create: jest.fn(() => throwError(() => ({ status: 422, error: problem }))) });
    await fillAccount(s);
    s.comp.submit();
    expect(s.drafts.markFailed).toHaveBeenCalledWith(problem);
    expect(s.toast.error).toHaveBeenCalledWith('Bitte prüfe die markierten Felder.');
    expect(s.created).not.toHaveBeenCalled();
  });

  it('maps the refusal codes to texts and never shows the server detail', async () => {
    const problem = (code: string, errors?: { field: string; msg: string }[]): ProblemDetail => ({
      type: 'about:blank',
      title: 'Unprocessable',
      status: 422,
      code,
      detail: 'An English server text.',
      errors,
    });
    const create = jest
      .fn()
      .mockReturnValueOnce(throwError(() => ({ status: 422, error: problem('applicant_unavailable') })))
      .mockReturnValueOnce(throwError(() => ({ status: 422, error: problem('received_on_in_future') })))
      .mockReturnValueOnce(throwError(() => ({ status: 422, error: problem('received_on_too_old') })))
      .mockReturnValueOnce(throwError(() => ({ status: 500 })))
      .mockReturnValueOnce(throwError(() => ({ status: 422, error: problem('validation_error', []) })))
      .mockReturnValueOnce(
        throwError(() => ({ status: 422, error: problem('x', [{ field: 'nope', msg: 'bad' }]) })),
      );
    const s = await setup({ create });
    await fillAccount(s);
    s.comp.submit();
    expect(s.toast.error).toHaveBeenLastCalledWith(
      'Dieses Konto kann keinen Antrag bekommen (unbekannt, deaktiviert oder ohne E-Mail).',
    );
    s.comp.submit();
    expect(s.toast.error).toHaveBeenLastCalledWith('Das Datum darf nicht in der Zukunft liegen.');
    s.comp.submit();
    expect(s.toast.error).toHaveBeenLastCalledWith('Das Datum darf höchstens ein Jahr zurückliegen.');
    for (let i = 0; i < 3; i++) {
      s.comp.submit();
      expect(s.toast.error).toHaveBeenLastCalledWith('Der Antrag konnte nicht erfasst werden.');
    }
    expect(s.toast.error).not.toHaveBeenCalledWith('An English server text.');
  });

  it('refuses a received date more than a year back', async () => {
    const s = await setup();
    await fillAccount(s);
    s.comp.receivedOn.set('2000-01-01');
    s.flush();
    expect(s.comp.canSubmit()).toBe(false);
    expect(screen.getByText('Das Datum darf höchstens ein Jahr zurückliegen.')).toBeTruthy();
    s.comp.receivedOn.set(s.comp.minReceived);
    expect(s.comp.canSubmit()).toBe(true);
  });

  /**
   * An invalid address asks nothing. Back on a new person the note goes, and an address without an
   * exact match stays. A failed lookup leaves the new person. A late answer after a switch to the
   * account mode changes nothing. A pending lookup ends with the component.
   */
  it('switches a guest e-mail of an account to that account', async () => {
    jest.useFakeTimers();
    const search = jest
      .fn()
      .mockReturnValueOnce(of([{ ...ANNA, email: 'Anna@Example.org' }]))
      .mockReturnValueOnce(of([ANNA]))
      .mockReturnValueOnce(throwError(() => new Error('down')))
      .mockReturnValueOnce(of([ANNA]));
    const s = await setup({ search });
    s.comp.setMode('guest');
    s.comp.onGuestEmail('anna@');
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(search).not.toHaveBeenCalled();
    s.comp.onGuestEmail('ANNA@example.org');
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(search).toHaveBeenCalledWith('ANNA@example.org');
    s.flush();
    expect(s.comp.mode()).toBe('account');
    expect(s.comp.picked()?.id).toBe('p1');
    expect(screen.getByTestId('cap-email-match').textContent).toContain(
      'Zu dieser E-Mail gibt es ein Konto: Anna Antrag',
    );
    s.comp.setMode('guest');
    expect(s.comp.emailMatch()).toBeNull();
    s.comp.onGuestEmail('other@example.org');
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(s.comp.mode()).toBe('guest');
    s.comp.onGuestEmail('anna@example.org');
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(s.comp.mode()).toBe('guest');
    s.comp.onGuestEmail('anna@example.org');
    s.comp.setMode('account');
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(s.comp.picked()?.id).toBe('p1');
    expect(s.comp.emailMatch()).toBeNull();
    s.comp.clearPick();
    expect(s.comp.picked()).toBeNull();
    s.comp.setMode('guest');
    s.comp.onGuestEmail('anna@example.org');
    s.fixture.destroy();
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(search).toHaveBeenCalledTimes(4);
  });

  it('close discards the draft files and emits closed', async () => {
    const s = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(s.drafts.discard).toHaveBeenCalled();
    expect(s.closed).toHaveBeenCalled();
  });

  it('clears a pending search when it is destroyed', async () => {
    jest.useFakeTimers();
    const s = await setup();
    fireEvent.input(screen.getByRole('combobox', { name: 'Konto suchen' }), { target: { value: 'anna' } });
    s.fixture.destroy();
    jest.advanceTimersByTime(APPLICANT_SEARCH_DELAY_MS);
    expect(s.search).not.toHaveBeenCalled();
  });

  it('labels a candidate', () => {
    expect(candidateLabel(ANNA)).toBe('Anna Antrag · anna@example.org');
    expect(candidateLabel({ id: 'x', displayName: null, email: 'x@example.org' })).toBe('x@example.org');
  });
});
