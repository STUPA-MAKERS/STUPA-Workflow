import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { TodosApiService } from '@core/api/todos.service';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { documentItem, documentVersion } from '../../../testing/document-fixtures';
import { DocumentDetailComponent } from './document-detail.component';
import { DocumentsRefresh } from './documents-refresh';

const OWN = '11qYAYKxCrfVS/7TyWQHOg7hcvPapiMlrwIaaPcHURo=';
const OTHER = 'q7Lm2ZpRAAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBk=';

const VERSIONS = [
  documentVersion({ number: 2, current: true, signerKey: OWN, signerOwn: true }),
  documentVersion({
    number: 1,
    origin: 'uploaded',
    signature: 'unknown_key',
    edition: null,
    createdBy: null,
    readSource: 'markers',
    fields: [
      { label: 'Name', kind: 'text', value: 'Ada' },
      { label: 'Art', kind: 'choice', value: ['Bar', 'Karte'] },
    ],
    scanState: 'done',
    scanFields: [
      { index: 0, label: 'Zweck', kind: 'text', page: 1, value: null, image: true },
      { index: 2, label: 'Art', kind: 'choice', page: 1, value: ['Bar'], image: true },
      { index: 3, label: 'Kassenwart', kind: 'signature', page: 2, value: null, image: false },
    ],
  }),
];

/** The scan of version 1 as the current version 3: its fields show in their own section. */
const CURRENT_SCAN = [
  { ...VERSIONS[1]!, number: 3, current: true },
  { ...VERSIONS[0]!, current: false },
];

const keys = (items: readonly { key?: string; id?: string }[]): (string | undefined)[] =>
  items.map((i) => i.key ?? i.id);

async function setup(doc = documentItem(), versions = VERSIONS) {
  localStorage.setItem('ap.locale', 'de');
  const params = new BehaviorSubject(convertToParamMap({ id: doc.id }));
  const api = {
    get: jest.fn(() => of(doc)),
    versions: jest.fn(() => of(versions)),
    pdfUrl: jest.fn((id: string, v?: number) => `/api/documents/${id}/pdf${v ? `?version=${v}` : ''}`),
    fieldImageUrl: jest.fn((id: string, v: number, i: number) => `/api/documents/${id}/versions/${v}/fields/${i}/image`),
    restore: jest.fn(() => of(documentItem({ current: 1 }))),
    rename: jest.fn(() => of(documentItem({ title: 'Neu' }))),
    remove: jest.fn(() => of(undefined)),
  };
  const files = { open: jest.fn(), click: jest.fn() };
  const todos = {
    links: jest.fn(() => of({ canLink: false, links: [] })),
    boards: jest.fn(() => of([])),
    linkSearch: jest.fn(() => of({ hits: [] })),
  };
  const view = await render(DocumentDetailComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: TodosApiService, useValue: todos },
      { provide: FileOpenService, useValue: files },
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: params,
          snapshot: { queryParamMap: convertToParamMap({}) },
          queryParamMap: of(convertToParamMap({})),
        },
      },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const router = view.fixture.debugElement.injector.get(Router);
  const refresh = view.fixture.debugElement.injector.get(DocumentsRefresh);
  jest.spyOn(toast, 'show');
  jest.spyOn(router, 'navigate').mockResolvedValue(true);
  jest.spyOn(refresh, 'touch');
  return { ...view, cmp, api, files, toast, router, refresh, params };
}

describe('DocumentDetailComponent', () => {
  it('shows the head, the facts and the versions (spec 003475)', async () => {
    const { cmp, fixture } = await setup(
      documentItem({ correspondent: 'AStA', signerKey: OWN, signerOwn: true }),
    );
    expect(cmp.head()).toMatchObject({
      title: 'Ausgabe Handkasse',
      kicker: 'D-7K3QX9MD',
      status: { label: '11qYAYKx', kind: 'accent' },
    });
    expect(keys(cmp.facts())).toEqual(['number', 'title', 'type', 'edition', 'correspondent', 'date', 'from']);
    expect(cmp.facts()[2]).toMatchObject({ value: 'Ausgabe Handkasse (VS-FIN-KAS-01)' });
    expect(cmp.facts()[6]).toMatchObject({ value: 'Antrag Sommerfest', link: ['/applications', 'a-1'] });
    expect(cmp.facts()[5]).toMatchObject({ value: '02.12.2026' });
    expect(cmp.versionTitle(VERSIONS[0])).toBe('Version 2 (aktuell)');
    expect(cmp.versionTitle(VERSIONS[1])).toBe('Version 1');
    expect(cmp.versionSub(VERSIONS[0])).toContain('Erstellt · Ada Admin · ');
    expect(cmp.versionSub(VERSIONS[0])).toContain('11qYAYKx · Ausgabe 2026-12.1');
    expect(fixture.nativeElement.textContent).not.toContain('Ed25519');
    expect(cmp.versionSub(VERSIONS[1])).toMatch(/^Hochgeladen · .* · Schlüssel unbekannt · Code auf dem Papier$/);
    expect(cmp.pdfHref(1)).toBe('/api/documents/d-1/pdf?version=1');
    expect(cmp.state()).toMatchObject({ state: 'ready' });
    expect(fixture.nativeElement.querySelector('[data-testid="dd-fields"]')).toBeNull();
    expect(fixture.nativeElement.querySelectorAll('[data-testid="dd-field"]')).toHaveLength(0);
  });

  it('shows the key of another platform as neutral and a valid upload without a key in words (spec 003475)', async () => {
    const { cmp } = await setup(documentItem({ signature: 'valid', signerKey: OTHER, signerOwn: false }));
    expect(cmp.head().status).toEqual({ label: 'q7Lm2ZpR', kind: 'neutral' });
    const bare = documentVersion({ number: 4, signature: 'valid', signerKey: null });
    expect(cmp.versionSub(bare)).toContain('Signatur gültig');
  });

  it('shows the form fields of the current version in a section of their own', async () => {
    const { cmp, fixture } = await setup(documentItem(), CURRENT_SCAN);
    const section = fixture.nativeElement.querySelector('[data-testid="dd-fields"]') as HTMLElement;
    expect(section.textContent).toContain('Felder');
    expect(section.querySelectorAll('[data-testid="dd-field"]')).toHaveLength(2);
    expect(fixture.nativeElement.querySelectorAll('[data-testid="dd-version"] [data-testid="dd-field"]')).toHaveLength(0);
    expect(VERSIONS[1]!.fields.map((f) => cmp.fieldValue(f))).toEqual(['Ada', 'Bar, Karte']);
  });

  it('shows the fields with handwriting of a scan with a button for each image', async () => {
    const { cmp, fixture, files } = await setup(documentItem(), CURRENT_SCAN);
    const rows = fixture.nativeElement.querySelectorAll('[data-testid="dd-fields"] [data-testid="dd-scan-field"]');
    expect(rows).toHaveLength(3);
    expect(fixture.nativeElement.querySelectorAll('[data-testid="dd-scan-field"] img')).toHaveLength(0);
    const buttons = fixture.nativeElement.querySelectorAll('[data-testid="dd-scan-image"] button');
    expect(buttons).toHaveLength(2);
    expect(buttons[0].getAttribute('aria-label')).toBe('Bild von „Zweck“ ansehen');
    buttons[1].click();
    expect(files.open).toHaveBeenCalledWith({
      name: 'Art',
      url: '/api/documents/d-1/versions/3/fields/2/image',
      mime: 'image/png',
      kind: 'image',
    });
    expect(VERSIONS[1]!.scanFields.map((f) => cmp.fieldValue(f))).toEqual(['', 'Bar', '']);
  });

  it.each(['pending', 'done', 'failed'] as const)('shows no text about the scan state %s', async (scanState) => {
    VERSIONS.push(documentVersion({ number: 9, scanState, scanFields: [] }));
    const { fixture } = await setup();
    VERSIONS.pop();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).not.toMatch(/wertet|auswerten/u);
  });

  it('shows a document without type, edition and element', async () => {
    const { cmp } = await setup(
      documentItem({ type: null, edition: null, from: { kind: 'protocol', id: 'p-1' }, fromTitle: null, canManage: false }),
    );
    expect(keys(cmp.facts())).toEqual(['number', 'title', 'date', 'from']);
    expect(cmp.facts()[3]).toMatchObject({ value: 'Protokoll', link: undefined });
    expect(keys(cmp.actions())).toEqual(['open', 'download']);
    expect(keys(cmp.versionMenu(VERSIONS[1])[0].items)).toEqual(['open']);
    cmp.doc.set(documentItem({ from: null }));
    expect(keys(cmp.facts())).not.toContain('from');
  });

  it('shows the name of the element as title of a document that has none yet', async () => {
    const { cmp } = await setup(documentItem({ title: null, fromTitle: 'Sitzung des AStA am 8. Dezember 2026' }));
    expect(cmp.facts()[1]).toMatchObject({ key: 'title', value: 'Sitzung des AStA am 8. Dezember 2026' });
    cmp.doc.set(documentItem({ title: null, from: null, fromTitle: null }));
    expect(keys(cmp.facts())).not.toContain('title');
  });

  it('shows the loading and error states and reads again', async () => {
    const { cmp, api } = await setup();
    cmp.doc.set(null);
    expect(cmp.state()).toEqual({ state: 'loading' });
    expect(cmp.head()).toEqual({ title: 'Dokumente', back: null });
    expect(cmp.actions()).toEqual([]);
    expect(cmp.facts()).toEqual([]);
    expect(cmp.title()).toBe('');
    api.get.mockReturnValueOnce(throwError(() => ({ status: 404 })));
    cmp.load();
    const failed = cmp.state();
    expect(failed).toMatchObject({ state: 'error' });
    failed.retry();
    expect(cmp.doc()).not.toBeNull();
  });

  it('drops the answers of another document', async () => {
    const { cmp, api } = await setup();
    let reply: ((v: unknown) => void) | undefined;
    let versions: ((v: unknown) => void) | undefined;
    let fail: ((e: unknown) => void) | undefined;
    api.get.mockReturnValueOnce({ subscribe: (o: { next: (v: unknown) => void }) => (reply = o.next) } as never);
    cmp.load();
    api.get.mockReturnValueOnce({ subscribe: (o: { error: (e: unknown) => void }) => (fail = o.error) } as never);
    cmp.load();
    api.versions.mockReturnValueOnce({ subscribe: (o: { next: (v: unknown) => void }) => (versions = o.next) } as never);
    cmp.loadVersions();
    api.versions.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.loadVersions();
    cmp.id = 'other';
    reply?.(documentItem({ title: 'Alt' }));
    fail?.({});
    versions?.([]);
    expect(cmp.doc()?.title).toBe('Ausgabe Handkasse');
    expect(cmp.versions()).toHaveLength(2);
    expect(cmp.failed()).toBe(false);
  });

  it('opens the current PDF and a version in the file viewer', async () => {
    const { cmp, files } = await setup();
    cmp.onAction('open');
    expect(files.open).toHaveBeenLastCalledWith({
      name: 'D-7K3QX9MD.pdf',
      url: '/api/documents/d-1/pdf',
      mime: 'application/pdf',
    });
    cmp.onVersion(VERSIONS[1], 'open');
    expect(files.open).toHaveBeenLastCalledWith(expect.objectContaining({ name: 'D-7K3QX9MD_v1.pdf' }));
    const click = { target: document.createElement('div') } as unknown as MouseEvent;
    cmp.openVersion(click, 2);
    expect(files.click).toHaveBeenCalledWith(click, expect.objectContaining({ name: 'D-7K3QX9MD_v2.pdf' }));
    const menu = document.createElement('app-row-menu');
    const inner = document.createElement('button');
    menu.appendChild(inner);
    cmp.openVersion({ target: inner } as unknown as MouseEvent, 2);
    expect(files.click).toHaveBeenCalledTimes(1);
    expect(cmp.actions().find((a: { key: string }) => a.key === 'download').href).toBe('/api/documents/d-1/pdf');
  });

  it('restores an earlier version', async () => {
    const { cmp, api, refresh, toast } = await setup();
    expect(keys(cmp.actions())).toEqual(['open', 'download', 'rename']);
    expect(keys(cmp.versionMenu(VERSIONS[1])[0].items)).toEqual(['open', 'restore']);
    cmp.onVersion(VERSIONS[1], 'restore');
    expect(api.restore).toHaveBeenCalledWith('d-1', 1);
    expect(refresh.touch).toHaveBeenCalled();
    cmp.onVersion(VERSIONS[1], 'other');
    api.restore.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onVersion(VERSIONS[1], 'restore');
    expect(toast.show).toHaveBeenCalledWith('Das konnte nicht gespeichert werden.', 'error');
    cmp.busy.set(true);
    api.restore.mockClear();
    cmp.onVersion(VERSIONS[1], 'restore');
    expect(api.restore).not.toHaveBeenCalled();
  });

  /** (spec 003469), (spec 003470): a scan from Paperless names its origin and links its document. */
  it('opens the Paperless document of an imported version', async () => {
    const imported = documentVersion({
      number: 3,
      origin: 'paperless',
      paperlessId: 3417,
      paperlessUrl: 'https://paperless.example.org/documents/3417/details',
    });
    const { cmp } = await setup(documentItem(), [imported, ...VERSIONS]);
    expect(cmp.versionSub(imported)).toContain('Aus Paperless');
    expect(keys(cmp.versionMenu(imported)[0].items)).toContain('paperless');
    expect(keys(cmp.versionMenu(VERSIONS[0])[0].items)).not.toContain('paperless');
    const open = jest.spyOn(window, 'open').mockImplementation(() => null);
    cmp.onVersion(imported, 'paperless');
    expect(open).toHaveBeenCalledWith(imported.paperlessUrl, '_blank', 'noopener');
    open.mockClear();
    cmp.onVersion(VERSIONS[0], 'paperless');
    expect(open).not.toHaveBeenCalled();
    open.mockRestore();
  });

  it('reads a document without title or loaded data', async () => {
    const { cmp, files } = await setup(documentItem({ title: null }));
    expect(cmp.facts()[1]).toMatchObject({ key: 'title', value: 'Antrag Sommerfest' });
    cmp.onAction('rename');
    expect(cmp.draft()).toBe('');
    cmp.doc.set(null);
    cmp.onVersion(VERSIONS[1], 'open');
    expect(files.open).toHaveBeenLastCalledWith(expect.objectContaining({ name: 'document_v1.pdf' }));
  });

  it('renames the document in place', async () => {
    const { cmp, api } = await setup();
    cmp.rename();
    expect(api.rename).not.toHaveBeenCalled();
    cmp.onAction('rename');
    expect(cmp.renaming()).toBe(true);
    expect(cmp.draft()).toBe('Ausgabe Handkasse');
    cmp.rename();
    expect(api.rename).not.toHaveBeenCalled();
    cmp.onAction('rename');
    cmp.draft.set('  ');
    cmp.rename();
    expect(api.rename).not.toHaveBeenCalled();
    cmp.onAction('rename');
    cmp.draft.set(' Neu ');
    cmp.rename();
    expect(api.rename).toHaveBeenCalledWith('d-1', 'Neu');
    expect(cmp.doc().title).toBe('Neu');
    expect(cmp.renaming()).toBe(false);
  });

  it('deletes a document without an element', async () => {
    const { cmp, api, router, toast } = await setup(documentItem({ from: null, canDelete: true }));
    expect(keys(cmp.actions())).toContain('delete');
    cmp.onAction('other');
    cmp.onAction('delete');
    expect(cmp.deleting()).toBe(true);
    cmp.remove();
    expect(api.remove).toHaveBeenCalledWith('d-1');
    expect(cmp.deleting()).toBe(false);
    expect(router.navigate).toHaveBeenCalledWith(['/documents'], { queryParamsHandling: 'preserve' });
    api.remove.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.remove();
    expect(toast.show).toHaveBeenCalledWith('Das konnte nicht gelöscht werden.', 'error');
    cmp.busy.set(true);
    api.remove.mockClear();
    cmp.remove();
    expect(api.remove).not.toHaveBeenCalled();
  });

  it('reads the next document of the address', async () => {
    const { api, params } = await setup();
    params.next(convertToParamMap({}));
    expect(api.get).toHaveBeenLastCalledWith('');
  });
});
