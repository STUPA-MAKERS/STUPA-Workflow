import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { provideRouter } from '@angular/router';
import { type Observable, Subject, of, throwError } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { AdminApiService } from '../admin-api.service';
import type {
  PaperlessConnection,
  PaperlessConnectionIn,
  PaperlessImportState,
  PaperlessTag,
} from '../admin.models';
import { PaperlessComponent, inRange, isPaperlessUrl, isWebUrl, toNumber } from './paperless.component';
import { loadErrorToast, toastWith } from '../../../../testing/load-error';

const STORED: PaperlessConnection = {
  baseUrl: 'https://paperless.example.org',
  publicUrl: null,
  tokenSet: true,
  insertEnabled: false,
  allowedHosts: ['paperless.example.org'],
  importEnabled: false,
  importTagInbox: 2,
  importTagDone: 3,
  importTagRefused: 1,
  importInterval: 5,
  importBatch: 20,
};

const TAGS: readonly PaperlessTag[] = [
  { id: 1, name: 'Abgelehnt' },
  { id: 3, name: 'Übernommen' },
  { id: 2, name: 'Workflow' },
  { id: 4, name: 'Rechnung' },
];

const RUN: PaperlessImportState = {
  startedAt: '2026-12-13T21:40:00Z',
  accepted: 3,
  refused: 1,
  error: 'paperless_no_write_right',
  refusals: [
    {
      paperlessId: 3417,
      code: 'document_not_recognized: no_revision',
      processedAt: '2026-12-13T21:40:04Z',
      url: 'https://paperless.example.org/documents/3417/details',
    },
  ],
};

function makeApi(initial: PaperlessConnection = STORED) {
  return {
    getPaperless: jest.fn(() => of({ ...initial })),
    putPaperless: jest.fn((b: PaperlessConnectionIn) =>
      of({ ...initial, ...b, tokenSet: initial.tokenSet || !!b.token } as PaperlessConnection),
    ),
    testPaperless: jest.fn(() => of({ ok: true, error: null as string | null })),
    getPaperlessTags: jest.fn((): Observable<readonly PaperlessTag[]> => of(TAGS)),
    getPaperlessImport: jest.fn((): Observable<PaperlessImportState> => of(RUN)),
  };
}

type Api = ReturnType<typeof makeApi>;

interface Page {
  act(key: string): void;
  set(key: string, value: boolean): void;
  save(): void;
  errorText(code: string | null): string;
}

async function setup(opts: { api?: Api; perms?: string[] } = {}) {
  localStorage.setItem('ap.locale', 'de');
  const api = opts.api ?? makeApi();
  const perms = new Set(opts.perms ?? ['org.admin.integration.manage']);
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(PaperlessComponent, {
    providers: [
      provideRouter([]),
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: { can: (p: string) => perms.has(p) } },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  const page = view.fixture.componentInstance as unknown as Page;
  return { ...view, api, toast, page };
}

const urlField = () => screen.getByLabelText(/Adresse von Paperless/) as HTMLInputElement;
const publicField = () => screen.getByLabelText(/Adresse für Links/) as HTMLInputElement;
const tokenField = (name: RegExp = /Neuer Token/) =>
  screen.getByLabelText(name) as HTMLInputElement;
const save = () => screen.getByRole('button', { name: 'Speichern' });
const sw = (name: string) => screen.getByRole('switch', { name });

describe('isPaperlessUrl', () => {
  it.each([
    ['https://paperless.example.org', true],
    ['http://paperless.internal:8000/', true],
    [' https://paperless.example.org ', true],
    ['https://user@paperless.example.org', false],
    ['ftp://paperless.example.org', false],
    ['paperless.example.org', false],
    ['', false],
  ])('%s → %s', (text, ok) => {
    expect(isPaperlessUrl(text)).toBe(ok);
  });
});

describe('isWebUrl', () => {
  it.each([
    ['https://paperless.example.org', true],
    ['http://paperless.example.org:8000/dms', true],
    ['ftp://paperless.example.org', false],
    ['paperless.example.org', false],
  ])('%s → %s', (text, ok) => {
    expect(isWebUrl(text)).toBe(ok);
  });
});

describe('PaperlessComponent', () => {
  afterEach(() => localStorage.clear());

  /** (spec 002511), (spec 002515): the token never shows. */
  it('shows the stored connection without the token, with nothing to save', async () => {
    const { api } = await setup();
    expect(api.getPaperless).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('heading', { name: 'Paperless' })).toBeInTheDocument();
    expect(urlField().value).toBe(STORED.baseUrl);
    expect(tokenField().value).toBe('');
    expect(tokenField().type).toBe('password');
    expect(screen.queryByRole('switch', { name: 'Protokolle ablegen' })).toBeNull();
    expect(screen.queryByRole('switch', { name: 'Paperless-Dokumente verknüpfen' })).toBeNull();
    expect(sw('Aus Paperless einfügen')).toHaveAttribute('aria-checked', 'false');
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('names the token field "Token" while none is stored', async () => {
    await setup({ api: makeApi({ ...STORED, baseUrl: null, tokenSet: false }) });
    expect(tokenField(/^Token/).value).toBe('');
    expect(urlField().value).toBe('');
    expect(screen.getByRole('button', { name: 'Verbindung testen' })).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Bestehende Dokumente ablegen' })).toBeNull();
  });

  /** (spec 002512): the switch of the insert. An empty token field keeps the stored token. */
  it('saves the switch and the address, and sends a token only when one is typed', async () => {
    const { api, toast, fixture } = await setup();
    await userEvent.click(sw('Aus Paperless einfügen'));
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith({
      baseUrl: 'https://paperless.example.org',
      publicUrl: null,
      insertEnabled: true,
      importEnabled: false,
      importTagInbox: 2,
      importTagDone: 3,
      importTagRefused: 1,
      importInterval: 5,
      importBatch: 20,
    });
    expect(toast.success).toHaveBeenCalledWith('Gespeichert.');
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();

    await userEvent.type(tokenField(), 'new-token');
    await userEvent.click(sw('Aus Paperless einfügen'));
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(
      expect.objectContaining({ token: 'new-token', insertEnabled: false }),
    );
    fixture.detectChanges();
    expect(tokenField().value).toBe('');
  });

  it('sends no address when the field is empty and ignores an unknown switch', async () => {
    const { api, page } = await setup();
    page.set('other', true);
    await userEvent.clear(urlField());
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(expect.objectContaining({ baseUrl: null }));
  });

  it('refuses an address that is not http(s)', async () => {
    const { api, page } = await setup();
    await userEvent.clear(urlField());
    await userEvent.type(urlField(), 'paperless');
    expect(
      screen.getByText('Bitte eine Adresse mit http:// oder https:// eingeben.'),
    ).toBeInTheDocument();
    expect(save()).toBeDisabled();
    page.save();
    expect(api.putPaperless).not.toHaveBeenCalled();
  });

  /** (spec 002514): the server refuses a host outside the allowlist. */
  it('names the allowed hosts when the server refuses the host', async () => {
    const api = makeApi();
    api.putPaperless.mockReturnValueOnce(
      throwError(() => ({ status: 422, error: { code: 'paperless_host_not_allowed' } })),
    );
    const { fixture } = await setup({ api });
    await userEvent.clear(urlField());
    await userEvent.type(urlField(), 'https://other.example.org');
    await userEvent.type(tokenField(), 'new-token');
    await userEvent.click(save());
    fixture.detectChanges();
    expect(
      screen.getByText(
        'Dieser Host ist im Betrieb nicht freigegeben. Freigegeben: paperless.example.org',
      ),
    ).toBeInTheDocument();
    expect(save()).toBeDisabled();
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    fixture.detectChanges();
    expect(urlField().value).toBe(STORED.baseUrl);
    expect(screen.queryByText(/nicht freigegeben/)).toBeNull();
  });

  /** (spec 002813): a new address needs the token again. */
  it('asks for the token again when the address changes', async () => {
    const { api, page } = await setup();
    await userEvent.clear(urlField());
    await userEvent.type(urlField(), 'https://paperless.example.org/dms');
    expect(
      screen.getByText('Bei einer neuen Adresse bitte den Token erneut eingeben.'),
    ).toBeInTheDocument();
    expect(save()).toBeDisabled();
    page.save();
    expect(api.putPaperless).not.toHaveBeenCalled();
    await userEvent.type(tokenField(), 'new-token');
    expect(screen.queryByText(/Token erneut/)).toBeNull();
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(
      expect.objectContaining({ baseUrl: 'https://paperless.example.org/dms', token: 'new-token' }),
    );
  });

  /** (spec 002844): the address for links needs no token and no allowed host. */
  it('saves the address for links without the token', async () => {
    const { api } = await setup();
    expect(publicField().value).toBe('');
    expect(screen.getByText(/Leer: Links nutzen die Adresse von Paperless/)).toBeInTheDocument();
    await userEvent.type(publicField(), 'https://dms.example.net');
    expect(screen.queryByText(/Token erneut/)).toBeNull();
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(
      expect.objectContaining({
        baseUrl: 'https://paperless.example.org',
        publicUrl: 'https://dms.example.net',
      }),
    );
    expect(api.putPaperless.mock.lastCall?.[0]).not.toHaveProperty('token');
  });

  it('refuses an address for links that is not http(s)', async () => {
    const { api, page } = await setup();
    await userEvent.type(publicField(), 'dms.example.net');
    expect(
      screen.getByText('Bitte eine Adresse mit http:// oder https:// eingeben.'),
    ).toBeInTheDocument();
    expect(save()).toBeDisabled();
    page.save();
    expect(api.putPaperless).not.toHaveBeenCalled();
  });

  it('shows the stored address for links and sends null when it is emptied', async () => {
    const { api } = await setup({
      api: makeApi({ ...STORED, publicUrl: 'https://dms.example.net' }),
    });
    expect(publicField().value).toBe('https://dms.example.net');
    await userEvent.clear(publicField());
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(expect.objectContaining({ publicUrl: null }));
  });

  it('asks for no token for the stored address with a slash at its end', async () => {
    await setup();
    await userEvent.type(urlField(), '/');
    expect(screen.queryByText(/Token erneut/)).toBeNull();
  });

  it('shows no host error for another failed save', async () => {
    const api = makeApi();
    api.putPaperless.mockReturnValueOnce(throwError(() => null));
    const { toast, fixture } = await setup({ api });
    await userEvent.click(sw('Aus Paperless einfügen'));
    await userEvent.click(save());
    fixture.detectChanges();
    expect(toast.error).toHaveBeenCalledWith('Speichern fehlgeschlagen.');
    expect(screen.queryByText(/nicht freigegeben/)).toBeNull();
  });

  it('tests the stored connection and names the result', async () => {
    const api = makeApi();
    const { toast, page } = await setup({ api });
    await userEvent.click(screen.getByRole('button', { name: 'Verbindung testen' }));
    expect(api.testPaperless).toHaveBeenCalledTimes(1);
    expect(toast.success).toHaveBeenCalledWith('Die Verbindung zu Paperless steht.');

    api.testPaperless.mockReturnValueOnce(of({ ok: false, error: 'unauthorized' }));
    page.act('test');
    expect(toast.error).toHaveBeenLastCalledWith('Paperless lehnt den Token ab.');

    api.testPaperless.mockReturnValueOnce(throwError(() => null));
    page.act('test');
    expect(toast.error).toHaveBeenLastCalledWith('Unbekannter Fehler.');
    expect(page.errorText('new_code')).toBe('Unbekannter Fehler.');
  });

  it('runs one test at a time and none while the form has a change', async () => {
    const api = makeApi();
    const pending = new Subject<{ ok: boolean; error: string | null }>();
    api.testPaperless.mockReturnValueOnce(pending);
    const { page, fixture } = await setup({ api });
    page.act('test');
    page.act('test');
    expect(api.testPaperless).toHaveBeenCalledTimes(1);
    pending.next({ ok: true, error: null });
    await userEvent.click(sw('Aus Paperless einfügen'));
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Verbindung testen' })).toBeDisabled();
  });

  it('shows no form without the right', async () => {
    const { api } = await setup({ perms: [] });
    expect(api.getPaperless).not.toHaveBeenCalled();
    expect(api.getPaperlessTags).not.toHaveBeenCalled();
    expect(api.getPaperlessImport).not.toHaveBeenCalled();
    expect(screen.getByRole('alert')).toHaveTextContent('fehlt das Recht, Paperless zu verwalten');
  });

  it('names a failed read', async () => {
    const api = makeApi();
    api.getPaperless.mockReturnValueOnce(throwError(() => null));
    await setup({ api });
    expect(loadErrorToast()).toContain('Die Einstellungen konnten nicht geladen werden.');
  });

  it('shows the skeleton while it loads', async () => {
    const api = makeApi();
    api.getPaperless.mockReturnValueOnce(new Subject<PaperlessConnection>());
    await setup({ api });
    expect(screen.queryByLabelText(/Adresse von Paperless/)).toBeNull();
    expect(document.querySelectorAll('.sts__skelSwitch')).toHaveLength(2);
  });

  /** (spec 003460): the switch of the import starts off and saves on its own. */
  it('saves the switch of the import', async () => {
    const { api } = await setup();
    expect(sw('Scans übernehmen')).toHaveAttribute('aria-checked', 'false');
    await userEvent.click(sw('Scans übernehmen'));
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(
      expect.objectContaining({ importEnabled: true, insertEnabled: false }),
    );
  });

  /** (spec 003461): the three tags come from Paperless and are stored by their ID. */
  it('offers the tags of Paperless and saves the picked IDs', async () => {
    const { api, page, fixture } = await setup();
    const p = page as unknown as Page & { setTag(f: string, id: string | null): void };
    expect(screen.getByLabelText(/Tag zu übernehmen/)).toBeInTheDocument();
    p.setTag('importTagRefused', '4');
    p.setTag('importTagDone', null);
    fixture.detectChanges();
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(
      expect.objectContaining({ importTagInbox: 2, importTagDone: null, importTagRefused: 4 }),
    );
  });

  it('refuses the same tag in two fields', async () => {
    const { api, page, fixture } = await setup();
    const p = page as unknown as Page & { setTag(f: string, id: string | null): void };
    p.setTag('importTagDone', '2');
    fixture.detectChanges();
    expect(screen.getByText('Die drei Tags müssen verschieden sein.')).toBeInTheDocument();
    expect(save()).toBeDisabled();
    page.save();
    expect(api.putPaperless).not.toHaveBeenCalled();
  });

  it('names a stored tag that Paperless no longer has', async () => {
    const { fixture } = await setup({ api: makeApi({ ...STORED, importTagRefused: 9 }) });
    const options = (fixture.componentInstance as unknown as { tagOptions(): { label: string }[] })
      .tagOptions()
      .map((o) => o.label);
    expect(options).toContain('Tag 9 (nicht in Paperless)');
  });

  it('names tags that could not be loaded', async () => {
    const api = makeApi();
    api.getPaperlessTags.mockReturnValueOnce(throwError(() => null));
    const { page } = await setup({ api });
    expect(
      screen.getByText('Die Tags konnten nicht aus Paperless geladen werden.'),
    ).toBeInTheDocument();
    await userEvent.click(sw('Scans übernehmen'));
    page.save();
    expect(api.putPaperless).toHaveBeenCalled();
  });

  it('names no tag error without a stored connection', async () => {
    const api = makeApi({ ...STORED, baseUrl: null, tokenSet: false });
    api.getPaperlessTags.mockReturnValueOnce(throwError(() => null));
    await setup({ api });
    expect(screen.queryByText(/Tags konnten nicht/)).toBeNull();
  });

  /** (spec 003462): the interval and the batch size in their ranges. */
  it('refuses an interval or a batch size outside its range', async () => {
    const { api, page } = await setup();
    const interval = screen.getByLabelText(/Abstand \(Minuten\)/) as HTMLInputElement;
    const batch = screen.getByLabelText(/Dokumente je Lauf/) as HTMLInputElement;
    await userEvent.clear(interval);
    expect(screen.getByText('Eine ganze Zahl von 1 bis 1440.')).toBeInTheDocument();
    await userEvent.type(interval, '10');
    await userEvent.clear(batch);
    await userEvent.type(batch, '501');
    expect(screen.getByText('Eine ganze Zahl von 1 bis 500.')).toBeInTheDocument();
    page.save();
    expect(api.putPaperless).not.toHaveBeenCalled();
    await userEvent.clear(batch);
    await userEvent.type(batch, '2');
    await userEvent.click(save());
    expect(api.putPaperless).toHaveBeenLastCalledWith(
      expect.objectContaining({ importInterval: 10, importBatch: 2 }),
    );
  });

  /** (spec 003473): the last run and the refused scans with their link to Paperless. */
  it('shows the last run and the refused scans', async () => {
    await setup();
    expect(screen.getByText('Letzter Lauf')).toBeInTheDocument();
    expect(screen.getByText('paperless_no_write_right')).toBeInTheDocument();
    const row = screen.getByRole('link', { name: /Paperless 3417/ });
    expect(row).toHaveAttribute('href', RUN.refusals[0].url);
    expect(screen.getByText(/document_not_recognized: no_revision · /)).toBeInTheDocument();
  });

  it('shows dashes before the first run and no list without refusals', async () => {
    const api = makeApi();
    api.getPaperlessImport.mockReturnValueOnce(
      of({ startedAt: null, accepted: 0, refused: 0, error: null, refusals: [] }),
    );
    await setup({ api });
    expect(screen.getAllByText('–')).toHaveLength(2);
    expect(screen.queryByText('Abgelehnte Scans')).toBeNull();
  });

  it('shows no run when its read fails', async () => {
    const api = makeApi();
    api.getPaperlessImport.mockReturnValueOnce(throwError(() => null));
    await setup({ api });
    expect(screen.queryByText('Letzter Lauf')).toBeNull();
  });
});

describe('number fields of the import', () => {
  it('reads an empty field as NaN', () => {
    expect(toNumber('')).toBeNaN();
    expect(toNumber('12')).toBe(12);
    expect(inRange(Number.NaN, { min: 1, max: 5 })).toBe(false);
    expect(inRange(1.5, { min: 1, max: 5 })).toBe(false);
    expect(inRange(5, { min: 1, max: 5 })).toBe(true);
  });
});
