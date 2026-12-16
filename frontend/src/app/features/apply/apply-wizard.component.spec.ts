import { AuthService } from '@core/auth/auth.service';
import { computed, signal } from '@angular/core';
import { ActivatedRoute, NavigationEnd, Router, convertToParamMap, provideRouter, type Event } from '@angular/router';
import { ReplaySubject, Subject, of, throwError } from 'rxjs';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import type { ApplicationListItem, ApplicationType, EffectiveForm, ProblemDetail } from '@core/api/models';
import { BrandingService } from '@core/branding/branding.service';
import { provideFormly } from '@shared/formly/formly.providers';
import { ToastService } from '@stupa-makers/ui-kit';
import { DRAFT_LAST_TYPE, DRAFT_PREFIX, ApplyWizardComponent } from './apply-wizard.component';
import { DraftAttachmentsService, type DraftFile } from './draft-attachments.service';
import { FormlyDraftFilesType } from './draft-files/formly-draft-files.type';
import { toastMock } from '../../../testing/toast';

const TYPES: ApplicationType[] = [
  { id: 't1', name: 'Förderantrag', active: true, hasBudget: true, activeFormVersionId: 'v1', key: 'foerderantrag', gremiumId: null },
  { id: 't2', name: 'Alt', active: false, hasBudget: false, activeFormVersionId: 'v2', key: null, gremiumId: null },
];

/** A form with a PII section (IBAN plus its display text) and a file field. */
const EFF: EffectiveForm = {
  applicationTypeId: 't1',
  formVersionId: 'v1',
  hasBudget: true,
  sections: [
    {
      key: 'plan',
      label: { de: 'Vorhaben' },
      fields: [
        { key: 'title', type: 'text', label: { de: 'Titel' }, required: true },
        { key: 'needs', type: 'checkbox', label: { de: 'Details nötig' } },
        {
          key: 'detail',
          type: 'textarea',
          label: { de: 'Details' },
          required: true,
          visibleIf: { '==': [{ var: 'needs' }, true] },
        },
        { key: 'receipt', type: 'file', label: { de: 'Beleg' } },
      ],
    },
    {
      key: 'costs',
      label: { de: 'Kosten' },
      fields: [{ key: 'amount', type: 'currency', label: { de: 'Betrag' } }],
    },
    {
      key: 'contact',
      label: { de: 'Kontakt' },
      fields: [
        { key: 'note', type: 'markdown', label: { de: 'Hinweis' }, help: { de: 'Auszahlung' } },
        { key: 'iban', type: 'iban', label: { de: 'IBAN' }, isPII: true, required: true },
      ],
    },
  ],
};

/** A form without PII and without files. */
const PLAIN: EffectiveForm = {
  applicationTypeId: 't1',
  formVersionId: 'v1',
  hasBudget: false,
  sections: [
    { key: 'main', label: { de: 'Antrag' }, fields: [{ key: 'title', type: 'text', label: { de: 'Titel' }, required: true }] },
  ],
};

const PRINCIPAL = {
  sub: 'u-7',
  email: 'user@example.org',
  display_name: 'Userin',
  roles: [],
  permissions: [],
  groups: [],
};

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
    markFailed: jest.fn((p: ProblemDetail | null) => {
      const ids = (p?.errors ?? [])
        .map((e) => /^attachmentIds\.(.+)$/.exec(e.field)?.[1])
        .filter((x): x is string => !!x);
      list.update((l) => l.map((f) => (ids.includes(f.id) ? { ...f, failed: true } : f)));
      return ids;
    }),
    clear: jest.fn(),
    discard: jest.fn(async () => undefined),
    scopeToFields: jest.fn(async () => undefined),
    upload: jest.fn(),
    remove: jest.fn(),
  };
}

function draft(id: string, fieldKey: string | null = null): DraftFile {
  return {
    id,
    filename: `${id}.pdf`,
    mime: 'application/pdf',
    size: 1,
    scanned: false,
    scanState: 'scanning',
    fieldKey,
  };
}

interface SetupOpts {
  form?: EffectiveForm;
  loggedIn?: boolean;
  create?: jest.Mock;
  drafts?: ReturnType<typeof fakeDrafts>;
  types?: () => ReturnType<ApiClient['applicationTypes']>;
  effectiveForm?: () => ReturnType<ApiClient['effectiveForm']>;
  freetexts?: Record<string, Record<string, string>>;
  groups?: () => ReturnType<ApiClient['applicationTypeGroups']>;
  /** The query params of the route, for example `{ type: 't1' }` (old link). */
  query?: Record<string, string>;
  /** The params of the child route, for example `{ type: 'foerderantrag' }`. */
  params?: Record<string, string>;
  prefill?: jest.Mock;
}

async function setup(opts: SetupOpts = {}) {
  const create = opts.create ?? jest.fn(() => of({ applicationId: 'app-1' }));
  const drafts = opts.drafts ?? fakeDrafts();
  const toast = toastMock();
  const api: Partial<ApiClient> = {
    applicationTypes: opts.types ?? (() => of(TYPES)),
    applicationTypeGroups: opts.groups ?? (() => of([])),
    effectiveForm: opts.effectiveForm ?? (() => of(opts.form ?? EFF)),
    createApplication: create as unknown as ApiClient['createApplication'],
    me: (() => (opts.loggedIn ? of(PRINCIPAL) : throwError(() => ({ status: 401 })))) as unknown as ApiClient['me'],
    altchaChallenge: () => of(null),
    applicationPrefill: (opts.prefill ?? jest.fn(() => of({ typeId: 't1', data: {} }))) as unknown as ApiClient['applicationPrefill'],
    listApplications: (() => of({ items: [], nextCursor: null })) as unknown as ApiClient['listApplications'],
  };
  const branding = {
    freetexts: signal(opts.freetexts ?? {}),
    attachmentLimits: signal({ maxFileBytes: 10, maxDraftFiles: 20, maxDraftBytes: 50 }),
  };
  const url = { type: opts.params?.['type'] ?? null };
  const route = {
    get snapshot() {
      return {
        firstChild: url.type ? { paramMap: convertToParamMap({ type: url.type }) } : null,
        queryParamMap: convertToParamMap(opts.query ?? {}),
      };
    },
  };
  const navigate = jest.spyOn(Router.prototype, 'navigate').mockResolvedValue(true);
  const view = await render(ApplyWizardComponent, {
    providers: [
      provideRouter([]),
      provideFormly(),
      { provide: ApiClient, useValue: api },
      { provide: BrandingService, useValue: branding },
      { provide: ToastService, useValue: toast },
      { provide: ActivatedRoute, useValue: route },
    ],
    componentProviders: [{ provide: DraftAttachmentsService, useValue: drafts }],
  });
  const comp = view.fixture.componentInstance;
  /** The browser buttons: only the type segment of the URL changes. */
  const router = view.fixture.debugElement.injector.get(Router);
  const urlTo = (type: string | null) => {
    url.type = type;
    const path = type ? `/apply/${type}` : '/apply';
    (router.events as Subject<Event>).next(new NavigationEnd(1, path, path));
    view.fixture.detectChanges();
  };
  return { ...view, comp, create, drafts, toast, navigate, urlTo };
}

type Setup = Awaited<ReturnType<typeof setup>>;

async function pickType(s: Setup) {
  await userEvent.click(screen.getByRole('radio', { name: 'Förderantrag' }));
  s.fixture.detectChanges();
  await s.fixture.whenStable();
}

/** The Formly input of a label in the visible step. */
function field(label: RegExp | string): HTMLInputElement {
  return screen.getByLabelText(label) as HTMLInputElement;
}

async function toReview(s: Setup) {
  await pickType(s);
  s.comp.next();
  s.fixture.detectChanges();
  await userEvent.type(field(/Titel/), 'Party');
  s.comp.next();
  s.fixture.detectChanges();
  await userEvent.type(screen.getByLabelText(/^E-Mail/), 'a@b.de');
  await userEvent.type(screen.getByLabelText(/Name \(optional\)/), 'Erika');
  await userEvent.type(field(/IBAN/), 'DE89370400440532013000');
  s.comp.next();
  s.fixture.detectChanges();
}

describe('ApplyWizardComponent', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    localStorage.setItem('ap.locale', 'de');
    window.scrollTo = jest.fn();
  });
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    jest.restoreAllMocks();
  });

  /** Only active types show, and Next does nothing without a type. */
  it('shows the title and four steps before a type is chosen', async () => {
    const s = await setup();
    expect(screen.getByRole('heading', { level: 1, name: 'Antrag stellen' })).toBeInTheDocument();
    const steps = screen.getByRole('list', { name: 'Antrags-Fortschritt' });
    expect(steps.querySelectorAll('li')).toHaveLength(4);
    // Beside the stepper the step line is redundant (spec github.com/STUPA-MAKERS/ui-kit:003802).
    expect(screen.queryByText('Schritt 1 von 4')).toBeNull();
    expect(screen.getByRole('heading', { level: 2, name: 'Antragsart wählen' })).toBeInTheDocument();
    expect(screen.getAllByRole('radio')).toHaveLength(1);
    s.comp.next();
    expect(s.comp.activeIndex()).toBe(0);
  });

  /** The PII field and its display text belong to "Kontakt", not to "Angaben". */
  it('names the type and the parts of each step once the form is in', async () => {
    const s = await setup();
    await pickType(s);
    expect(s.comp.steps().map((x) => x.hint)).toEqual([
      'Förderantrag',
      'Vorhaben und Kosten',
      'Name, E-Mail und IBAN',
      'Zusammenfassung',
    ]);
    s.comp.next();
    s.fixture.detectChanges();
    expect(s.comp.stepLine()).toBe('Schritt 2 von 4 · Förderantrag');
    expect(screen.getByRole('heading', { level: 2, name: 'Angaben zum Vorhaben' })).toBeInTheDocument();
    const details = s.comp.detailsFields()[0].fieldGroup ?? [];
    expect(details.map((f) => f.key).filter(Boolean)).toEqual(['title', 'needs', 'detail', 'receipt', 'amount']);
    expect(details.find((f) => f.key === 'receipt')?.type).toBe(FormlyDraftFilesType);
    expect(s.comp.piiFields()[0].fieldGroup?.map((f) => [f.key, f.className])).toEqual([
      ['note', 'fe-full'],
      ['iban', 'fe-half'],
    ]);
  });

  it('reveals a conditional field when its visibleIf becomes true', async () => {
    const s = await setup();
    await pickType(s);
    s.comp.next();
    s.fixture.detectChanges();
    expect(screen.queryByRole('textbox', { name: /^Details/ })).toBeNull();
    await userEvent.click(screen.getByLabelText('Details nötig'));
    s.fixture.detectChanges();
    expect(await screen.findByRole('textbox', { name: /^Details/ })).toBeInTheDocument();
  });

  /** The contact step needs a valid e-mail and the required IBAN. */
  it('blocks an invalid step with the errors and a toast', async () => {
    const s = await setup();
    await pickType(s);
    s.comp.next();
    s.comp.next();
    expect(s.comp.currentStep()).toBe('details');
    expect(s.toast.error).toHaveBeenCalledWith('Bitte prüfe die markierten Felder.');
    await userEvent.type(field(/Titel/), 'Party');
    s.comp.next();
    expect(s.comp.currentStep()).toBe('contact');
    s.comp.next();
    expect(s.comp.currentStep()).toBe('contact');
    await userEvent.type(screen.getByLabelText(/^E-Mail/), 'a@b.de');
    s.comp.next();
    expect(s.comp.currentStep()).toBe('contact');
  });

  it('waits for running uploads before it leaves the details', async () => {
    const drafts = fakeDrafts();
    drafts.busy.set(true);
    const s = await setup({ drafts });
    await pickType(s);
    s.comp.next();
    s.comp.next();
    expect(s.comp.currentStep()).toBe('details');
    expect(s.toast.info).toHaveBeenCalledWith('Bitte warte, bis alle Dateien hochgeladen sind.');
  });

  it('goes back by the button and by a done step, never forward by the stepper', async () => {
    const s = await setup();
    await pickType(s);
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.click(screen.getByRole('button', { name: /Antragsart/ }));
    expect(s.comp.activeIndex()).toBe(0);
    s.comp.goToStep(2);
    expect(s.comp.activeIndex()).toBe(0);
    s.comp.next();
    s.comp.prev();
    s.comp.prev();
    expect(s.comp.activeIndex()).toBe(0);
  });

  /**
   * The model holds the file ids of the field, and one of them is lost before the submit. "Weiter"
   * has no step after the review.
   */
  it('reviews the answers, the applicant and the files, and submits with drafts and altcha', async () => {
    const drafts = fakeDrafts([draft('d1'), draft('d2', 'receipt')]);
    const s = await setup({ drafts });
    await toReview(s);
    expect(screen.getByRole('heading', { level: 2, name: 'Prüfen & absenden' })).toBeInTheDocument();
    expect(screen.getByText('Party')).toBeInTheDocument();
    expect(screen.getByText('Antragsteller:in')).toBeInTheDocument();
    expect(screen.getByText('a@b.de')).toBeInTheDocument();
    expect(screen.getByText('Erika')).toBeInTheDocument();
    const review = document.querySelector('.wz__review') as HTMLElement;
    expect(within(review).getByText('d1.pdf')).toBeInTheDocument();
    s.comp.model['receipt'] = ['d2', 'gone'];
    s.comp.next();
    expect(s.comp.currentStep()).toBe('review');
    const submit = screen.getByRole('button', { name: 'Antrag anlegen' });
    expect(submit.closest('app-button')?.querySelector('button')).toBeDisabled();
    s.comp.onAltchaSolved('sol');
    s.fixture.detectChanges();
    s.comp.submit();
    expect(s.create).toHaveBeenCalledTimes(1);
    const payload = s.create.mock.calls[0][0];
    expect(payload).toMatchObject({
      typeId: 't1',
      applicantEmail: 'a@b.de',
      applicantName: 'Erika',
      lang: 'de',
      altcha: 'sol',
      attachmentIds: ['d1', 'd2'],
      draftToken: 'tok',
    });
    expect(payload.data).toMatchObject({ title: 'Party', iban: 'DE89370400440532013000', receipt: ['d2'] });
    expect(drafts.clear).toHaveBeenCalled();
    expect(s.navigate).toHaveBeenCalledWith(['/apply/confirmation'], { queryParams: { id: 'app-1' } });
    expect(sessionStorage.getItem(`${DRAFT_PREFIX}t1`)).toBeNull();
    expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBeNull();
  });

  /** A Vorgänger fills the form, shows in the review and goes with the submit. */
  it('prefills from a Vorgänger and sends it with the submit', async () => {
    const prefill = jest.fn(() => of({ typeId: 't1', data: { title: 'Sommerfest' } }));
    const s = await setup({ form: PLAIN, loggedIn: true, prefill });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    expect(screen.getByRole('combobox', { name: 'Vorgänger' })).toBeInTheDocument();
    s.comp.choosePredecessor(PRED);
    s.fixture.detectChanges();
    expect(prefill).toHaveBeenCalledWith('p-1');
    expect(s.toast.info).toHaveBeenCalledWith('Angaben aus dem Vorgänger übernommen');
    expect(s.comp.predecessor()).toEqual({ id: 'p-1', title: 'Sommerfest 2025' });
    s.comp.next();
    s.fixture.detectChanges();
    expect(field(/Titel/).value).toBe('Sommerfest');
    s.comp.next();
    s.fixture.detectChanges();
    expect(screen.getAllByText('Sommerfest 2025').length).toBeGreaterThan(0);
    s.comp.submit();
    expect(s.create).toHaveBeenCalledWith(expect.objectContaining({ predecessorId: 'p-1' }));
  });

  it('names a Vorgänger without a title and drops it when the prefill fails', async () => {
    const prefill = jest.fn(() => throwError(() => ({ status: 403 })));
    const s = await setup({ form: PLAIN, loggedIn: true, prefill });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    s.comp.choosePredecessor({ ...PRED, title: null });
    expect(s.comp.predecessor()).toBeNull();
    expect(s.toast.error).toHaveBeenCalledWith('Der Vorgänger konnte nicht geändert werden.');
  });

  it('ignores a prefill of another type and clears the Vorgänger on demand', async () => {
    const prefill = jest.fn(() => of({ typeId: 't9', data: { title: 'Fremd' } }));
    const s = await setup({ form: PLAIN, loggedIn: true, prefill });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    s.comp.choosePredecessor({ ...PRED, title: null });
    expect(s.comp.predecessor()).toEqual({ id: 'p-1', title: 'Ohne Titel' });
    expect(s.toast.show).not.toHaveBeenCalled();
    s.comp.clearPredecessor();
    expect(s.comp.predecessor()).toBeNull();
  });

  it('clears the autosave of every type on the submit', async () => {
    sessionStorage.setItem(`${DRAFT_PREFIX}t9`, JSON.stringify({ v: 1, model: { title: 'Alt' } }));
    sessionStorage.setItem('ap.other', 'keep');
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'X');
    s.comp.persistDraft();
    s.comp.next();
    s.comp.submit();
    expect(s.create).toHaveBeenCalled();
    expect(sessionStorage.getItem(`${DRAFT_PREFIX}t9`)).toBeNull();
    expect(sessionStorage.getItem(`${DRAFT_PREFIX}t1`)).toBeNull();
    expect(sessionStorage.getItem('ap.other')).toBe('keep');
  });

  /** After a tab reload the autosave (without the file field) and the draft files are back. */
  it('gives a file field its draft files back after a reload, so a required field passes', async () => {
    const required: EffectiveForm = {
      ...PLAIN,
      sections: [
        {
          key: 'main',
          label: { de: 'Antrag' },
          fields: [
            { key: 'title', type: 'text', label: { de: 'Titel' }, required: true },
            { key: 'receipt', type: 'file', label: { de: 'Beleg' }, required: true },
          ],
        },
      ],
    };
    sessionStorage.setItem(DRAFT_LAST_TYPE, 't1');
    sessionStorage.setItem(`${DRAFT_PREFIX}t1`, JSON.stringify({ v: 1, model: { title: 'X' }, step: 'details' }));
    const lost = { ...draft('d3', 'receipt'), failed: true };
    const drafts = fakeDrafts([draft('d1'), draft('d2', 'receipt'), lost]);
    const s = await setup({ form: required, loggedIn: true, drafts });
    await waitFor(() => expect(s.comp.currentStep()).toBe('details'));
    s.fixture.detectChanges();
    expect(drafts.scopeToFields).toHaveBeenCalledWith(new Set(['receipt']));
    expect(s.comp.model['receipt']).toEqual(['d2']);
    expect(s.comp.detailsForm.get('receipt')?.value).toEqual(['d2']);
    s.comp.next();
    expect(s.comp.currentStep()).toBe('review');
  });

  it('submits without a solution when ALTCHA is off, and without drafts no token', async () => {
    const s = await setup({ form: PLAIN });
    await pickType(s);
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'X');
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.type(screen.getByLabelText(/^E-Mail/), 'a@b.de');
    s.comp.next();
    s.fixture.detectChanges();
    expect(s.comp.canSubmit()).toBe(false);
    s.comp.onAltchaUnavailable();
    s.comp.submit();
    expect(s.create.mock.calls[0][0]).toMatchObject({
      altcha: null,
      applicantName: null,
      attachmentIds: [],
      draftToken: null,
    });
  });

  it('skips the contact step for a signed-in user without PII fields', async () => {
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp.stepKeys()).toEqual(['type', 'details', 'review']));
    await pickType(s);
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'X');
    s.comp.next();
    s.fixture.detectChanges();
    expect(s.comp.currentStep()).toBe('review');
    expect(screen.queryByRole('button', { name: /kein Roboter/ })).toBeNull();
    expect(screen.getByText('user@example.org')).toBeInTheDocument();
    s.comp.submit();
    expect(s.create.mock.calls[0][0]).toMatchObject({ applicantEmail: null, applicantName: null, altcha: null });
  });

  it('shows the account and the PII fields in the contact step of a signed-in user', async () => {
    const s = await setup({ loggedIn: true });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    expect(s.comp.stepKeys()).toHaveLength(4);
    expect(s.comp.steps()[2].hint).toBe('IBAN');
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'X');
    s.comp.next();
    s.fixture.detectChanges();
    expect(screen.getByText('Dein Konto')).toBeInTheDocument();
    expect(screen.getAllByText('Userin').length).toBeGreaterThan(0);
    expect(screen.queryByLabelText(/^E-Mail/)).toBeNull();
  });

  it('falls back to the display name when the account has no e-mail', async () => {
    const s = await setup({ loggedIn: true });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    const auth = s.fixture.debugElement.injector.get(
      (await import('@core/auth/auth.service')).AuthService,
    );
    (auth as unknown as { _principal: { set(v: unknown): void } })._principal.set({
      ...PRINCIPAL,
      email: null,
    });
    expect(s.comp.reviewEmail()).toBe('Userin');
  });

  /** The next submit needs a new solution. */
  it('sends lost files back to the details step', async () => {
    const drafts = fakeDrafts([draft('d1', 'receipt'), draft('d2')]);
    const problem = {
      code: 'draft_attachments_missing',
      errors: [{ field: 'attachmentIds.d1', msg: 'missing' }],
    };
    const create = jest.fn(() => throwError(() => ({ status: 422, error: problem })));
    const s = await setup({ drafts, create });
    await toReview(s);
    s.comp.model['receipt'] = ['d1'];
    s.comp.model['other'] = 'x';
    s.comp.onAltchaSolved('sol');
    s.comp.submit();
    expect(drafts.markFailed).toHaveBeenCalledWith(problem);
    expect(s.comp.currentStep()).toBe('details');
    expect(s.comp.model['receipt']).toBeNull();
    expect(s.toast.error).toHaveBeenCalledWith(
      'Einige Dateien sind nicht mehr vorhanden. Bitte lade sie neu hoch.',
    );
    expect(s.comp.altchaSolution()).toBeNull();
    expect(s.comp.altchaRound()).toBe(1);
  });

  it('puts a 422 on the PII field and opens the contact step', async () => {
    const problem = { code: 'validation_error', errors: [{ field: 'iban', msg: 'invalid IBAN' }] };
    const create = jest.fn(() => throwError(() => ({ status: 422, error: problem })));
    const s = await setup({ create });
    await toReview(s);
    s.comp.onAltchaSolved('sol');
    s.comp.submit();
    expect(s.comp.currentStep()).toBe('contact');
    expect(s.toast.error).toHaveBeenCalledWith('Bitte prüfe die markierten Felder.');
  });

  it('puts a 422 on a details field and opens the details step', async () => {
    const problem = { code: 'x', errors: [{ field: 'title', msg: 'too long' }] };
    const create = jest.fn(() => throwError(() => ({ status: 422, error: problem })));
    const s = await setup({ create });
    await toReview(s);
    s.comp.onAltchaSolved('sol');
    s.comp.submit();
    expect(s.comp.currentStep()).toBe('details');
  });

  it('toasts the problem of a 422 it cannot place, and other errors', async () => {
    const create = jest
      .fn()
      .mockReturnValueOnce(throwError(() => ({ status: 422, error: { code: 'x', detail: 'Nope.' } })))
      .mockReturnValueOnce(throwError(() => ({ status: 422, error: null })))
      .mockReturnValueOnce(throwError(() => ({ status: 500, error: { detail: 'Server kaputt.' } })))
      .mockReturnValueOnce(throwError(() => ({ status: 0 })));
    const s = await setup({ create });
    await toReview(s);
    for (let i = 0; i < 4; i++) {
      s.comp.onAltchaSolved(`sol${i}`);
      s.comp.submit();
    }
    expect(s.toast.error.mock.calls.map((c) => c[0])).toEqual([
      'Nope.',
      'Antrag konnte nicht gesendet werden.',
      'Server kaputt.',
      'Antrag konnte nicht gesendet werden.',
    ]);
    expect(s.comp.submitting()).toBe(false);
  });

  it('does not submit when it cannot or while it submits', async () => {
    const s = await setup();
    s.comp.submit();
    expect(s.create).not.toHaveBeenCalled();
    await toReview(s);
    s.comp.onAltchaSolved('sol');
    s.comp.submitting.set(true);
    s.comp.submit();
    expect(s.create).not.toHaveBeenCalled();
    s.comp.submitting.set(false);
    s.comp.typeId.set(null);
    s.comp.submit();
    expect(s.create).not.toHaveBeenCalled();
  });

  /** Nothing of the draft goes into localStorage; only the language is there. */
  it('autosaves the answers without contact, PII and file fields', async () => {
    const s = await setup();
    await toReview(s);
    s.comp.model['receipt'] = ['d1'];
    s.comp.persistDraft();
    const stored = JSON.parse(sessionStorage.getItem(`${DRAFT_PREFIX}t1`) as string);
    expect(stored).toEqual({ v: 1, model: { title: 'Party' }, step: 'review' });
    expect(JSON.stringify(stored)).not.toContain('a@b.de');
    expect(JSON.stringify(stored)).not.toContain('Erika');
    expect(JSON.stringify(stored)).not.toContain('DE89');
    expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBe('t1');
    s.fixture.detectChanges();
    expect(screen.getByText('Entwurf in diesem Tab gespeichert')).toBeInTheDocument();
    expect(Object.keys(localStorage)).toEqual(['ap.locale']);
  });

  it('writes the autosave a short time after a change', async () => {
    jest.useFakeTimers();
    try {
      const s = await setup({ form: PLAIN });
      s.comp.selectType('t1');
      s.fixture.detectChanges();
      s.comp.model['title'] = 'Neu';
      s.comp.activeIndex.set(1);
      s.fixture.detectChanges();
      jest.advanceTimersByTime(500);
      expect(JSON.parse(sessionStorage.getItem(`${DRAFT_PREFIX}t1`) as string).model).toEqual({ title: 'Neu' });
    } finally {
      jest.useRealTimers();
    }
  });

  it('restores the autosave of the last type, but not past an empty contact step', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 't1');
    sessionStorage.setItem(
      `${DRAFT_PREFIX}t1`,
      JSON.stringify({ v: 1, model: { title: 'Gespeichert', iban: 'leak', receipt: ['x'] }, step: 'review' }),
    );
    const s = await setup();
    await waitFor(() => expect(s.comp.typeId()).toBe('t1'));
    expect(s.comp.model['title']).toBe('Gespeichert');
    expect(s.comp.model['iban']).toBeUndefined();
    expect(s.comp.model['receipt']).toBeUndefined();
    expect(s.comp.currentStep()).toBe('contact');
    expect(s.comp.saved()).toBe(true);
  });

  it('restores the stored step of a signed-in user', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 't1');
    sessionStorage.setItem(`${DRAFT_PREFIX}t1`, JSON.stringify({ v: 1, model: { title: 'X' }, step: 'review' }));
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp.currentStep()).toBe('review'));
  });

  /** (spec 001173) */
  it('replaces an old type id link with the key URL', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 't1');
    const s = await setup({ query: { type: 't1' } });
    expect(s.navigate).toHaveBeenCalledWith(['/apply', 'foerderantrag'], { replaceUrl: true });
    expect(s.comp.typeId()).toBeNull();
  });

  /** (spec 001171) */
  it('sends an old link to a type that is not active back to the type step', async () => {
    const s = await setup({ query: { type: 't2' } });
    expect(s.navigate).toHaveBeenCalledWith(['/apply'], { replaceUrl: true });
    expect(s.toast.error).toHaveBeenCalledWith('Diese Antragsart gibt es nicht oder sie nimmt keine Anträge mehr an.');
    expect(s.comp.typeId()).toBeNull();
  });

  /** (spec 001170) */
  it('opens the type that the URL names past the type step', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 'unknown');
    const s = await setup({ params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.typeId()).toBe('t1'));
    expect(s.comp.currentStep()).toBe('details');
    expect(s.navigate).not.toHaveBeenCalled();
  });

  /** (spec 003452) */
  it('sends a visitor with an unknown type key to the sign-in and back to the link', async () => {
    const login = jest.spyOn(AuthService.prototype, 'login').mockImplementation(() => undefined);
    try {
      const s = await setup({ params: { type: 'nur-fuer-teams' } });
      await waitFor(() => expect(login).toHaveBeenCalledWith('/apply/nur-fuer-teams'));
      expect(s.toast.error).not.toHaveBeenCalled();
    } finally {
      login.mockRestore();
    }
  });

  /** (spec 003451) */
  it('offers only the types whose audience holds the person', async () => {
    const types = [...TYPES, { ...TYPES[0], id: 't3', name: 'Intern', key: 'intern', usable: false }];
    const s = await setup({ loggedIn: true, types: () => of(types) });
    expect(s.comp.types().map((t) => t.id)).toEqual(['t1']);
  });

  /** (spec 001170) */
  it('opens the type that the URL names on the step of its autosave', async () => {
    sessionStorage.setItem(`${DRAFT_PREFIX}t1`, JSON.stringify({ v: 1, model: { title: 'X' }, step: 'review' }));
    const s = await setup({ form: PLAIN, loggedIn: true, params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.currentStep()).toBe('review'));
  });

  /** (spec 001170) */
  it('takes the type id in the URL too', async () => {
    const s = await setup({ params: { type: 't1' } });
    await waitFor(() => expect(s.comp.typeId()).toBe('t1'));
    expect(s.comp.currentStep()).toBe('details');
  });

  /** (spec 001171) */
  it('sends an unknown type key back to the type step', async () => {
    const s = await setup({ loggedIn: true, params: { type: 'gibt-es-nicht' } });
    expect(s.navigate).toHaveBeenCalledWith(['/apply'], { replaceUrl: true });
    expect(s.toast.error).toHaveBeenCalledWith('Diese Antragsart gibt es nicht oder sie nimmt keine Anträge mehr an.');
    expect(s.comp.typeId()).toBeNull();
    expect(s.comp.activeIndex()).toBe(0);
  });

  /** (spec 001170) */
  it('puts the key of the type into the URL on Weiter', async () => {
    const s = await setup();
    await pickType(s);
    expect(s.navigate).not.toHaveBeenCalled();
    s.comp.next();
    expect(s.navigate).toHaveBeenCalledWith(['/apply', 'foerderantrag'], { replaceUrl: false });
    expect(s.comp.currentStep()).toBe('details');
    s.navigate.mockClear();
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'Party');
    s.comp.next();
    expect(s.navigate).not.toHaveBeenCalled();
  });

  /** (spec 001170) */
  it('leads Zurück to the type step back to /apply with the type kept', async () => {
    const s = await setup();
    await pickType(s);
    s.comp.next();
    s.comp.prev();
    expect(s.navigate).toHaveBeenLastCalledWith(['/apply'], { replaceUrl: false });
    expect(s.comp.currentStep()).toBe('type');
    expect(s.comp.typeId()).toBe('t1');
  });

  /** (spec 001170) */
  it('follows the browser buttons between /apply and /apply/<key>', async () => {
    const s = await setup({ params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.currentStep()).toBe('details'));
    s.urlTo(null);
    expect(s.comp.currentStep()).toBe('type');
    expect(s.comp.typeId()).toBe('t1');
    s.urlTo('foerderantrag');
    expect(s.comp.currentStep()).toBe('details');
  });

  /** (spec 001170) */
  it('names a type without a key by its id', async () => {
    const noKey = TYPES.map((t) => ({ ...t, key: null }));
    const s = await setup({ types: () => of(noKey) });
    await pickType(s);
    s.comp.next();
    expect(s.navigate).toHaveBeenCalledWith(['/apply', 't1'], { replaceUrl: false });
  });

  /** (spec 001173) */
  it('replaces an old link to a type without a key with its id URL', async () => {
    const noKey = TYPES.map((t) => ({ ...t, key: null }));
    const s = await setup({ types: () => of(noKey), query: { type: 't1' } });
    expect(s.navigate).toHaveBeenCalledWith(['/apply', 't1'], { replaceUrl: true });
  });

  /** (spec 001170) */
  it('leads a stepper click on the type step back to /apply', async () => {
    const s = await setup({ params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.currentStep()).toBe('details'));
    s.comp.goToStep(0);
    expect(s.navigate).toHaveBeenCalledWith(['/apply'], { replaceUrl: false });
    expect(s.comp.currentStep()).toBe('type');
  });

  /** (spec 001170) */
  it('leaves /apply/<key> for /apply when the draft is discarded', async () => {
    const s = await setup({ params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.currentStep()).toBe('details'));
    await s.comp.discardDraft();
    expect(s.navigate).toHaveBeenCalledWith(['/apply'], { replaceUrl: true });
    expect(s.comp.currentStep()).toBe('type');
  });

  /** (spec 001170) */
  it('ignores a navigation that keeps the type of the URL', async () => {
    const s = await setup({ params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.currentStep()).toBe('details'));
    s.urlTo('foerderantrag');
    expect(s.comp.currentStep()).toBe('details');
  });

  /** (spec 001170) */
  it('switches to another type that the URL names', async () => {
    const two = [TYPES[0], { ...TYPES[0], id: 't3', name: 'Zweiter', key: 'zweiter' }];
    const s = await setup({ types: () => of(two), params: { type: 'foerderantrag' } });
    await waitFor(() => expect(s.comp.currentStep()).toBe('details'));
    s.urlTo('zweiter');
    await waitFor(() => expect(s.comp.typeId()).toBe('t3'));
    expect(s.comp.currentStep()).toBe('details');
  });

  /** (spec 001170) */
  it('drops the form of a type that the user left while it loaded', async () => {
    const forms = new Map<string, Subject<EffectiveForm>>();
    const two = [TYPES[0], { ...TYPES[0], id: 't3', name: 'Zweiter', key: 'zweiter' }];
    const s = await setup({
      types: () => of(two),
      effectiveForm: ((id: string) => {
        const form = new ReplaySubject<EffectiveForm>(1);
        forms.set(id, form);
        return form;
      }) as unknown as () => ReturnType<ApiClient['effectiveForm']>,
    });
    s.comp.selectType('t1');
    s.comp.selectType('t3');
    forms.get('t1')?.next(EFF);
    expect(s.comp.effForm()).toBeNull();
    forms.get('t3')?.next({ ...EFF, applicationTypeId: 't3' });
    expect(s.comp.effForm()?.applicationTypeId).toBe('t3');
  });

  /** (spec 001170) */
  it('waits for the form before it leaves the type step', async () => {
    const s = await setup({ params: { type: 'foerderantrag' }, effectiveForm: () => new Subject<EffectiveForm>() });
    expect(s.comp.typeId()).toBe('t1');
    s.urlTo(null);
    expect(s.comp.currentStep()).toBe('type');
    s.urlTo('foerderantrag');
    expect(s.comp.currentStep()).toBe('type');
  });

  /** (spec 001170) */
  it('takes back only the last autosave type that is an id', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 'foerderantrag');
    const s = await setup();
    expect(s.comp.typeId()).toBeNull();
  });

  /** (spec 001170) */
  it('puts the key into the URL when the autosave of /apply is past the type step', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 't1');
    sessionStorage.setItem(`${DRAFT_PREFIX}t1`, JSON.stringify({ v: 1, model: { title: 'X' }, step: 'review' }));
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp.currentStep()).toBe('review'));
    expect(s.navigate).toHaveBeenCalledWith(['/apply', 'foerderantrag'], { replaceUrl: true });
  });

  it('ignores a broken autosave and an unknown last type', async () => {
    sessionStorage.setItem(DRAFT_LAST_TYPE, 'unknown');
    sessionStorage.setItem(`${DRAFT_PREFIX}t1`, '{broken');
    const s = await setup();
    expect(s.comp.typeId()).toBeNull();
    await pickType(s);
    expect(s.comp.activeIndex()).toBe(0);
  });

  it('ignores an autosave without answers and with an unknown step', async () => {
    sessionStorage.setItem(`${DRAFT_PREFIX}t1`, JSON.stringify({ v: 1, step: 'nowhere' }));
    const s = await setup();
    s.comp.selectType('t1');
    expect(s.comp.activeIndex()).toBe(0);
    expect(s.comp.saved()).toBe(false);
  });

  it('keeps working when the storage throws', async () => {
    jest.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    jest.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    jest.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    s.comp.next();
    s.comp.persistDraft();
    expect(s.comp.saved()).toBe(false);
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'X');
    s.comp.next();
    s.comp.submit();
    expect(s.create).toHaveBeenCalled();
  });

  it('does not autosave without a type', async () => {
    const s = await setup();
    s.comp.persistDraft();
    expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBeNull();
  });

  /** The autosave effect runs after the discard, and past its pause it stores nothing. */
  it('discards the draft after the confirmation', async () => {
    const drafts = fakeDrafts([draft('d1')]);
    const s = await setup({ drafts });
    await pickType(s);
    s.comp.next();
    s.fixture.detectChanges();
    await userEvent.type(field(/Titel/), 'Weg');
    s.comp.persistDraft();
    await userEvent.click(screen.getAllByRole('button', { name: 'Entwurf verwerfen' })[0]);
    expect(s.comp.confirmDiscard()).toBe(true);
    s.fixture.detectChanges();
    const dialogButtons = screen.getAllByRole('button', { name: 'Entwurf verwerfen' });
    await userEvent.click(dialogButtons[dialogButtons.length - 1]);
    await waitFor(() => expect(drafts.discard).toHaveBeenCalled());
    expect(s.comp.model).toEqual({});
    expect(s.comp.activeIndex()).toBe(0);
    s.fixture.detectChanges();
    await new Promise((r) => setTimeout(r, 600));
    expect(sessionStorage.getItem(`${DRAFT_PREFIX}t1`)).toBeNull();
    expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBeNull();
    expect(s.comp.saved()).toBe(false);
    expect(screen.queryByText('Entwurf in diesem Tab gespeichert')).toBeNull();
  });

  it('stores no autosave for a type pick without an answer', async () => {
    jest.useFakeTimers();
    try {
      const s = await setup({ form: PLAIN });
      s.comp.selectType('t1');
      s.fixture.detectChanges();
      s.comp.model['title'] = '  ';
      s.comp.model['list'] = [null, { a: '', b: false }];
      s.comp.activeIndex.set(1);
      s.fixture.detectChanges();
      jest.advanceTimersByTime(500);
      expect(sessionStorage.getItem(`${DRAFT_PREFIX}t1`)).toBeNull();
      expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBeNull();
      expect(s.comp.saved()).toBe(false);
    } finally {
      jest.useRealTimers();
    }
  });

  it('removes the autosave when the last answer goes, but keeps the last type of another', async () => {
    const s = await setup({ form: PLAIN });
    s.comp.selectType('t1');
    s.comp.model['title'] = 'X';
    s.comp.model['amount'] = 0;
    s.comp.persistDraft();
    expect(s.comp.saved()).toBe(true);
    delete s.comp.model['amount'];
    s.comp.model['title'] = '';
    s.comp.persistDraft();
    expect(sessionStorage.getItem(`${DRAFT_PREFIX}t1`)).toBeNull();
    expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBeNull();
    expect(s.comp.saved()).toBe(false);
    sessionStorage.setItem(DRAFT_LAST_TYPE, 't9');
    s.comp.persistDraft();
    expect(sessionStorage.getItem(DRAFT_LAST_TYPE)).toBe('t9');
  });

  it('keeps the draft when the confirmation is cancelled', async () => {
    const s = await setup();
    await pickType(s);
    s.comp.confirmDiscard.set(true);
    s.fixture.detectChanges();
    await userEvent.click(screen.getAllByRole('button', { name: 'Abbrechen' })[0]);
    expect(s.comp.confirmDiscard()).toBe(false);
  });

  it('discards without a loaded form', async () => {
    const s = await setup();
    await s.comp.discardDraft();
    expect(s.comp.activeIndex()).toBe(0);
  });

  it('shows no general apply text (spec 001184)', async () => {
    await setup({ freetexts: { applyInfo: { de: '**Frist:** 1. Mai' } } });
    expect(screen.queryByText('Frist:')).not.toBeInTheDocument();
  });

  describe('groups of Antragsarten (spec 001181, 001182)', () => {
    const GROUPED: ApplicationType[] = [
      { ...TYPES[0], id: 'g1t', name: 'VSM', groupId: 'g1' },
      { ...TYPES[0], id: 'g2t', name: 'Ersti', groupId: 'g2' },
      { ...TYPES[0], id: 'loose', name: 'Sonstiges', groupId: null },
      { ...TYPES[0], id: 'lost', name: 'Verwaist', groupId: 'gone' },
    ];
    const GROUPS = [
      { id: 'g1', name: 'Projektanträge', text: 'Mit **Kostenaufstellung**' },
      { id: 'g2', name: 'Spezielle Anträge', text: '' },
      { id: 'g3', name: 'Leer', text: 'Nie sichtbar' },
    ];

    it('shows each group with its heading, its text and its types, in order', async () => {
      await setup({ types: () => of(GROUPED), groups: () => of(GROUPS) });
      const first = screen.getByRole('group', { name: 'Projektanträge' });
      expect(within(first).getByText('Kostenaufstellung').tagName).toBe('STRONG');
      expect(within(first).getAllByRole('radio').map((r) => r.textContent?.trim())).toEqual(['VSM']);
      const second = screen.getByRole('group', { name: 'Spezielle Anträge' });
      expect(within(second).getAllByRole('radio').map((r) => r.textContent?.trim())).toEqual(['Ersti']);
      expect(screen.queryByText('Leer')).not.toBeInTheDocument();
      expect(screen.queryByText('Nie sichtbar')).not.toBeInTheDocument();
      const headings = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent?.trim());
      expect(headings).toEqual(['Projektanträge', 'Spezielle Anträge', 'Weitere Anträge']);
    });

    it('puts the types without a known group last under Weitere Anträge', async () => {
      await setup({ types: () => of(GROUPED), groups: () => of(GROUPS) });
      const other = screen.getByRole('group', { name: 'Weitere Anträge' });
      expect(within(other).getAllByRole('radio').map((r) => r.textContent?.trim())).toEqual([
        'Sonstiges',
        'Verwaist',
      ]);
    });

    it('shows one list without a heading when no group is shown', async () => {
      const s = await setup({ groups: () => of([GROUPS[2]]) });
      expect(s.comp.typeBlocks()).toEqual([expect.objectContaining({ heading: '', html: '' })]);
      expect(screen.queryByRole('heading', { level: 3 })).not.toBeInTheDocument();
      expect(screen.getByRole('radio', { name: 'Förderantrag' })).toBeInTheDocument();
    });

    it('shows no Weitere Anträge when every type has a group', async () => {
      const s = await setup({ types: () => of(GROUPED.slice(0, 2)), groups: () => of(GROUPS) });
      expect(s.comp.typeBlocks().map((b) => b.id)).toEqual(['g1', 'g2']);
      expect(screen.queryByText('Weitere Anträge')).not.toBeInTheDocument();
    });

    it('shows one list when the groups fail to load', async () => {
      const s = await setup({ types: () => of(GROUPED), groups: () => throwError(() => new Error('x')) });
      expect(s.comp.typeBlocks().length).toBe(1);
      expect(screen.getAllByRole('radio').length).toBe(4);
    });
  });

  it('gives the field Folgeantrag no own margin (spec github.com/STUPA-MAKERS/ui-kit:001185)', async () => {
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    await pickType(s);
    const section = screen.getByRole('group', { name: 'Folgeantrag' });
    expect(section.classList).toContain('wz__block');
    expect(section.classList).not.toContain('wz__predecessor');
  });

  it('toasts when the types fail to load', async () => {
    const s = await setup({ types: () => throwError(() => new Error('x')) });
    expect(s.toast.error).toHaveBeenCalledWith('Antragsarten konnten nicht geladen werden.');
  });

  it('toasts when the form fails to load', async () => {
    const s = await setup({ effectiveForm: () => throwError(() => new Error('x')) });
    s.comp.selectType('t1');
    expect(s.toast.error).toHaveBeenCalledWith('Formular konnte nicht geladen werden.');
    expect(s.comp.loadingForm()).toBe(false);
  });

  it('ignores a second pick of the same type', async () => {
    const effectiveForm = jest.fn(() => of(PLAIN));
    const s = await setup({ effectiveForm });
    s.comp.selectType('t1');
    s.comp.selectType('t1');
    expect(effectiveForm).toHaveBeenCalledTimes(1);
  });

  it('names a single part without a list and a type without a name', async () => {
    const s = await setup({ form: PLAIN, loggedIn: true });
    await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
    s.comp.selectType('t1');
    expect(s.comp.steps()[1].hint).toBe('Antrag');
    s.comp.types.set([]);
    expect(s.comp.steps()[0].hint).toBe('');
    s.comp.activeIndex.set(1);
    expect(s.comp.stepLine()).toBe('Schritt 2 von 3');
  });
  describe('form rules and files (spec 001641, 001671, 001731, 001732)', () => {
    /** A form with a cost position, a sum and two rules over the sum. */
    const RULES: EffectiveForm = {
      applicationTypeId: 't1',
      formVersionId: 'v1',
      hasBudget: false,
      sections: [
        {
          key: 'main',
          label: { de: 'Antrag' },
          fields: [
            { key: 'title', type: 'text', label: { de: 'Titel' }, required: true },
            { key: 'summe', type: 'number', label: { de: 'Summe' } },
          ],
        },
      ],
      rules: [
        {
          logic: { '>=': [{ var: 'summe' }, 500] },
          message: { de: 'Ab 500 €.', en: 'From 500 €.' },
          severity: 'block',
        },
        {
          logic: { '>=': [{ var: 'summe' }, 1000] },
          message: { de: 'Besser ab 1000 €.', en: 'Better from 1000 €.' },
          severity: 'warn',
        },
      ],
    };

    /** A form with a `positions` field that takes one offer. */
    const COSTS: EffectiveForm = {
      ...PLAIN,
      sections: [
        {
          key: 'main',
          label: { de: 'Antrag' },
          fields: [
            { key: 'title', type: 'text', label: { de: 'Titel' }, required: true },
            {
              key: 'kosten',
              type: 'positions',
              label: { de: 'Kosten' },
              validation: {
                minOffers: 1,
                hints: {
                  placeholderValue: { de: 'Wie ein Platzhalter.' },
                  noFileTitle: { de: 'Ohne Anhang einreichen?' },
                  noFileBody: { de: 'Dein Antrag über {kosten} hat keinen Anhang.' },
                },
              },
            },
          ],
        },
      ],
    };

    async function toReviewSignedIn(s: Setup, fill: () => Promise<void>) {
      await waitFor(() => expect(s.comp['loggedIn']()).toBe(true));
      await pickType(s);
      s.comp.next();
      s.fixture.detectChanges();
      await userEvent.type(field(/Titel/), 'Fahrt');
      await fill();
      s.comp.next();
      s.fixture.detectChanges();
      expect(s.comp.currentStep()).toBe('review');
    }

    it('blocks the submit while a block rule is broken and only shows a warn rule', async () => {
      const s = await setup({ form: RULES, loggedIn: true });
      await toReviewSignedIn(s, () => userEvent.type(field(/Summe/), '100'));
      expect(s.comp.ruleMessages()).toEqual({ block: ['Ab 500 €.'], warn: ['Besser ab 1000 €.'] });
      // The note shows in the details step and in the review step.
      expect(screen.getAllByText('Ab 500 €.')).toHaveLength(2);
      expect(s.comp.canSubmit()).toBe(false);
      s.comp.submit();
      expect(s.create).not.toHaveBeenCalled();

      s.comp.prev();
      s.fixture.detectChanges();
      await userEvent.clear(field(/Summe/));
      await userEvent.type(field(/Summe/), '600');
      expect(s.comp.ruleMessages()).toEqual({ block: [], warn: ['Besser ab 1000 €.'] });
      expect(s.comp.canSubmit()).toBe(true);
      s.comp.submit();
      expect(s.create).toHaveBeenCalledTimes(1);
    });

    it('shows the messages of the rules that the server refuses', async () => {
      const create = jest.fn(() =>
        throwError(() => ({
          status: 422,
          error: {
            code: 'form_rule_failed',
            errors: [
              { field: 'rules[0]', msg: 'From 500 €.' },
              { field: 'rules[7]', msg: 'Unknown rule.' },
            ],
          },
        })),
      );
      const s = await setup({ form: RULES, loggedIn: true, create });
      await toReviewSignedIn(s, () => userEvent.type(field(/Summe/), '600'));
      s.comp.submit();
      expect(s.toast.error).toHaveBeenCalledWith('Ab 500 €. Unknown rule.');
    });

    it('needs a file for a type with "Anhang Pflicht"', async () => {
      const drafts = fakeDrafts();
      const s = await setup({ form: { ...PLAIN, attachmentRequired: true }, loggedIn: true, drafts });
      await toReviewSignedIn(s, async () => undefined);
      expect(s.comp.fileMissing()).toBe(true);
      expect(s.comp.canSubmit()).toBe(false);
      expect(screen.getByText('Diese Antragsart braucht mindestens einen Anhang.')).toBeInTheDocument();
      drafts.files.set([draft('f1')]);
      expect(s.comp.canSubmit()).toBe(true);
    });

    it('sends the applicant back to the files when the server needs one', async () => {
      const create = jest.fn(() =>
        throwError(() => ({ status: 422, error: { code: 'attachment_required' } })),
      );
      const s = await setup({ form: PLAIN, loggedIn: true, create });
      await toReviewSignedIn(s, async () => undefined);
      s.comp.submit();
      expect(s.toast.error).toHaveBeenCalledWith('Diese Antragsart braucht mindestens einen Anhang.');
      expect(s.comp.currentStep()).toBe('details');
    });

    it('asks before a submit without a file and submits a placeholder offer after the yes', async () => {
      const s = await setup({ form: COSTS, loggedIn: true });
      await toReviewSignedIn(s, async () => {
        await userEvent.click(screen.getByRole('button', { name: /Position hinzufügen/ }));
        s.fixture.detectChanges();
        await userEvent.type(screen.getByLabelText('Position'), 'Bus');
        await userEvent.type(screen.getByLabelText('Anbieter'), 'x');
        await userEvent.type(screen.getByLabelText(/^Betrag/), '1');
        s.fixture.detectChanges();
        expect(screen.getByText(/Wie ein Platzhalter/)).toBeInTheDocument();
      });
      s.comp.submit();
      s.fixture.detectChanges();
      expect(s.create).not.toHaveBeenCalled();
      expect(s.comp.confirmNoFile()).toBe(true);
      expect(await screen.findByText('Dein Antrag über 1,00 € hat keinen Anhang.')).toBeInTheDocument();
      s.comp.submit(true);
      expect(s.comp.confirmNoFile()).toBe(false);
      expect(s.create).toHaveBeenCalledTimes(1);
      const sent = s.create.mock.calls[0][0] as { data: { kosten: { label: string }[] } };
      expect(sent.data.kosten[0].label).toBe('Bus');

      s.drafts.files.set([draft('f1')]);
      s.comp.submit();
      expect(s.comp.confirmNoFile()).toBe(false);
      expect(s.create).toHaveBeenCalledTimes(2);
    });

    it('file reminder: submits without the question when the form has no texts for it (spec 003010)', async () => {
      const kosten = COSTS.sections[0].fields[1];
      const off: EffectiveForm = {
        ...COSTS,
        sections: [
          {
            ...COSTS.sections[0],
            fields: [COSTS.sections[0].fields[0], { ...kosten, validation: { minOffers: 1 } }],
          },
        ],
      };
      const s = await setup({ form: off, loggedIn: true });
      await toReviewSignedIn(s, async () => {
        await userEvent.click(screen.getByRole('button', { name: /Position hinzufügen/ }));
        s.fixture.detectChanges();
        await userEvent.type(screen.getByLabelText('Position'), 'Bus');
        await userEvent.type(screen.getByLabelText('Anbieter'), 'Reisen AG');
        await userEvent.type(screen.getByLabelText(/^Betrag/), '120');
        s.fixture.detectChanges();
      });
      s.comp.submit();
      expect(s.comp.confirmNoFile()).toBe(false);
      expect(s.create).toHaveBeenCalledTimes(1);
    });
  });
});
