import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { TodosApiService } from '@core/api/todos.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { documentItem, documentVersion } from '../../../testing/document-fixtures';
import { DocumentDetailComponent } from './document-detail.component';
import { DocumentsRefresh } from './documents-refresh';

jest.mock('@stupa-makers/ui-kit', () => ({
  ...jest.requireActual('@stupa-makers/ui-kit'),
  downloadBlob: jest.fn(),
}));
// eslint-disable-next-line @typescript-eslint/no-require-imports
const { downloadBlob } = require('@stupa-makers/ui-kit') as { downloadBlob: jest.Mock };

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const source = (cmp: any): unknown => cmp.facts().find((f: { label: string }) => f.label === 'Quelle');

const VERSIONS = [documentVersion({ number: 2, current: true }), documentVersion({ number: 1, origin: 'uploaded', signature: 'unknown_key' })];

async function setup(doc = documentItem()) {
  localStorage.setItem('ap.locale', 'de');
  const params = new BehaviorSubject(convertToParamMap({ id: doc.id }));
  const api = {
    get: jest.fn(() => of(doc)),
    versions: jest.fn(() => of(VERSIONS)),
    pdfUrl: jest.fn((id: string, v?: number, inline?: boolean) => `/api/documents/${id}/pdf?v=${v ?? ''}&i=${!!inline}`),
    pdf: jest.fn(() => of(new Blob(['%PDF']))),
    restore: jest.fn(() => of(documentItem({ current: 1 }))),
    update: jest.fn(() => of(documentItem({ from: { kind: 'order', id: 'o-1' } }))),
    remove: jest.fn(() => of(undefined)),
  };
  const todos = { links: jest.fn(() => of({ canLink: false, links: [] })), boards: jest.fn(() => of([])), linkSearch: jest.fn(() => of({ hits: [] })) };
  const view = await render(DocumentDetailComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: TodosApiService, useValue: todos },
      { provide: ActivatedRoute, useValue: { paramMap: params, snapshot: { queryParamMap: convertToParamMap({}) }, queryParamMap: of(convertToParamMap({})) } },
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
  return { ...view, cmp, api, toast, router, refresh, params };
}

describe('DocumentDetailComponent', () => {
  it('shows the head, the facts and the versions', async () => {
    const { cmp } = await setup(documentItem({ correspondent: 'AStA', variant: 'public' }));
    expect(cmp.head()).toMatchObject({
      title: 'Ausgabe Handkasse',
      kicker: 'D-7K3QX9MD',
      status: { label: 'Signatur gültig', kind: 'accent' },
      meta: [{ label: 'public' }],
    });
    expect(cmp.facts().map((f: { label: string }) => f.label)).toEqual([
      'Nummer',
      'Dokumenttyp',
      'Korrespondent',
      'Quelle',
      'Herkunft',
      'Geändert',
    ]);
    expect(cmp.facts()[3]).toMatchObject({ value: 'Antrag', link: ['/applications', 'a-1'] });
    expect(cmp.versionTitle(VERSIONS[0])).toBe('Version 2 (aktuell)');
    expect(cmp.versionTitle(VERSIONS[1])).toBe('Version 1');
    expect(cmp.versionSub(VERSIONS[1])).toBe('Hochgeladen · 01.12.2026 · Schlüssel unbekannt');
    expect(cmp.pdfHref(1)).toBe('/api/documents/d-1/pdf?v=1&i=true');
    expect(cmp.state()).toMatchObject({ state: 'ready' });
  });

  it('shows a document without type and source', async () => {
    const { cmp } = await setup(documentItem({ type: null, from: { kind: 'protocol', id: 'p-1' }, canManage: false }));
    expect(cmp.facts().map((f: { label: string }) => f.label)).not.toContain('Dokumenttyp');
    expect(cmp.facts()[1]).toMatchObject({ value: 'Protokoll', link: undefined });
    expect(cmp.actions().map((a: { key: string }) => a.key)).toEqual(['open', 'download']);
    expect(cmp.versionMenu(VERSIONS[1])[0].items.map((i: { id: string }) => i.id)).toEqual(['download']);
    cmp.doc.set(documentItem({ from: null }));
    expect(source(cmp)).toMatchObject({ value: 'Ohne Quelle' });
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
    cmp.id = 'other';
    reply?.(documentItem({ title: 'Alt' }));
    fail?.({});
    versions?.([]);
    expect(cmp.doc()?.title).toBe('Ausgabe Handkasse');
    expect(cmp.versions()).toHaveLength(2);
    expect(cmp.failed()).toBe(false);
  });

  it('downloads the current PDF and an earlier version', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onAction('download');
    expect(api.pdf).toHaveBeenLastCalledWith('d-1', undefined);
    expect(downloadBlob).toHaveBeenLastCalledWith(expect.any(Blob), 'D-7K3QX9MD.pdf');
    cmp.onVersion(VERSIONS[1], 'download');
    expect(downloadBlob).toHaveBeenLastCalledWith(expect.any(Blob), 'D-7K3QX9MD_v1.pdf');
    api.pdf.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction('download');
    expect(toast.show).toHaveBeenCalledWith('Das PDF konnte nicht geladen werden.', 'error');
    cmp.doc.set(null);
    api.pdf.mockClear();
    cmp.onAction('download');
    expect(api.pdf).not.toHaveBeenCalled();
  });

  it('restores an earlier version and sets the source', async () => {
    const { cmp, api, refresh, toast } = await setup();
    expect(cmp.actions().map((a: { key: string }) => a.key)).toEqual(['open', 'download', 'source', 'delete']);
    expect(cmp.versionMenu(VERSIONS[0])[0].items.map((i: { id: string }) => i.id)).toEqual(['download']);
    expect(cmp.versionMenu(VERSIONS[1])[0].items.map((i: { id: string }) => i.id)).toEqual(['download', 'restore']);
    cmp.onVersion(VERSIONS[1], 'restore');
    expect(api.restore).toHaveBeenCalledWith('d-1', 1);
    expect(refresh.touch).toHaveBeenCalled();
    cmp.onVersion(VERSIONS[1], 'other');
    cmp.onAction('source');
    expect(cmp.picking()).toBe(true);
    cmp.setSource({ kind: 'order', targetId: 'o-1', title: 'Beamer', detail: {} });
    expect(api.update).toHaveBeenCalledWith('d-1', { from: { kind: 'order', id: 'o-1' } });
    expect(cmp.picking()).toBe(false);
    expect(source(cmp)).toMatchObject({ link: ['/orders', 'o-1'] });
    api.restore.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onVersion(VERSIONS[1], 'restore');
    expect(toast.show).toHaveBeenCalledWith('Das konnte nicht gespeichert werden.', 'error');
    cmp.busy.set(true);
    api.restore.mockClear();
    cmp.onVersion(VERSIONS[1], 'restore');
    expect(api.restore).not.toHaveBeenCalled();
  });

  it('deletes the document and goes back to the list', async () => {
    const { cmp, api, router, toast } = await setup();
    cmp.onAction('other');
    cmp.onAction('delete');
    expect(api.remove).toHaveBeenCalledWith('d-1');
    expect(router.navigate).toHaveBeenCalledWith(['/documents'], { queryParamsHandling: 'preserve' });
    api.remove.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onAction('delete');
    expect(toast.show).toHaveBeenCalledWith('Das konnte nicht gelöscht werden.', 'error');
    cmp.busy.set(true);
    api.remove.mockClear();
    cmp.onAction('delete');
    expect(api.remove).not.toHaveBeenCalled();
  });

  it('reads the next document of the address', async () => {
    const { api, params } = await setup();
    params.next(convertToParamMap({}));
    expect(api.get).toHaveBeenLastCalledWith('');
  });
});
