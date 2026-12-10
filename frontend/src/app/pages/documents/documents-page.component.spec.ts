import { provideRouter, Router } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { AuthService } from '@core/auth/auth.service';
import { type ListQuery, type ListRow, type LoadState, ToastService } from '@stupa-makers/ui-kit';
import { documentItem } from '../../../testing/document-fixtures';
import { DOCUMENTS_PAGE_SIZE, DocumentsPageComponent } from './documents-page.component';
import { DocumentsRefresh } from './documents-refresh';

const query = (filters: Record<string, unknown> = {}, search = ''): ListQuery =>
  ({ search, filters, sort: null }) as unknown as ListQuery;

async function setup(permissions: readonly string[] = ['document.manage']) {
  localStorage.setItem('ap.locale', 'de');
  const api = {
    page: jest.fn(() => of({ items: [documentItem()], total: 2 })),
    upload: jest.fn(() => of({ document: documentItem({ id: 'd-9' }), created: true })),
    downloadMany: jest.fn(() => of(new Blob(['zip']))),
    remove: jest.fn(() => of(undefined)),
  };
  const view = await render(DocumentsPageComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: AuthService, useValue: { can: (p: string) => permissions.includes(p) } },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const router = view.fixture.debugElement.injector.get(Router);
  const refresh = view.fixture.debugElement.injector.get(DocumentsRefresh);
  jest.spyOn(toast, 'show');
  jest.spyOn(router, 'navigate').mockResolvedValue(true);
  const rows = (): LoadState<readonly ListRow[]> => cmp.rows();
  return { ...view, cmp, api, toast, router, refresh, rows };
}

const picked = (...files: File[]): HTMLInputElement => ({ files }) as unknown as HTMLInputElement;
const none = (): HTMLInputElement => ({ files: null }) as unknown as HTMLInputElement;

describe('DocumentsPageComponent', () => {
  it('reads the segment of the chip and pages the list', async () => {
    const { cmp, api, rows } = await setup();
    cmp.onQuery(query({ segment: 'forms' }));
    expect(api.page).toHaveBeenLastCalledWith('forms', 0, DOCUMENTS_PAGE_SIZE, '');
    expect(rows()).toMatchObject({ state: 'ready', more: true });
    cmp.more();
    expect(api.page).toHaveBeenLastCalledWith('forms', 1, DOCUMENTS_PAGE_SIZE, '');
    cmp.onQuery(query({ segment: 'nope' }, 'Sommerfest'));
    expect(api.page).toHaveBeenLastCalledWith('all', 0, DOCUMENTS_PAGE_SIZE, 'Sommerfest');
    expect(cmp.filters()[0].options.map((o: { value: string }) => o.value)).toEqual(['all', 'forms', 'elements']);
  });

  it('shows the loading, empty and error states and reads again on a change', async () => {
    const { cmp, api, rows, refresh } = await setup();
    api.page.mockReturnValueOnce(of({ items: [], total: 0 }));
    cmp.load();
    expect(rows()).toMatchObject({ state: 'empty' });
    cmp.phase.set('loading');
    expect(rows()).toEqual({ state: 'loading' });
    cmp.documents.set([documentItem()]);
    expect(rows()).toMatchObject({ state: 'loading', previous: [expect.anything()] });
    api.page.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.load();
    const failed = rows();
    expect(failed).toMatchObject({ state: 'error' });
    api.page.mockClear();
    (failed as { retry: () => void }).retry();
    expect(api.page).toHaveBeenCalled();
    refresh.touch();
    expect(api.page).toHaveBeenCalledTimes(2);
  });

  it('drops the answer of an older read', async () => {
    const { cmp, api } = await setup();
    let reply: ((v: unknown) => void) | undefined;
    let fail: ((e: unknown) => void) | undefined;
    api.page.mockReturnValueOnce({ subscribe: (o: { next: (v: unknown) => void }) => (reply = o.next) } as never);
    cmp.load();
    api.page.mockReturnValueOnce({ subscribe: (o: { error: (e: unknown) => void }) => (fail = o.error) } as never);
    cmp.load();
    cmp.load();
    reply?.({ items: [], total: 0 });
    fail?.({});
    expect(cmp.phase()).toBe('ready');
  });

  it('offers make and upload with document.manage', async () => {
    expect((await setup()).cmp.actions().map((a: { key: string }) => a.key)).toEqual(['new', 'upload']);
  });

  it('offers nothing without document.manage', async () => {
    expect((await setup([])).cmp.actions()).toEqual([]);
  });

  it('opens the file choice and uploads the picked PDF', async () => {
    const { cmp, api, toast, router, fixture } = await setup();
    const input = fixture.nativeElement.querySelector('[data-testid="documents-upload"]') as HTMLInputElement;
    const click = jest.spyOn(input, 'click').mockImplementation(() => undefined);
    cmp.onAction({ key: 'other' });
    cmp.onAction({ key: 'upload' });
    expect(click).toHaveBeenCalledTimes(1);
    cmp.upload(picked());
    cmp.upload(none());
    expect(api.upload).not.toHaveBeenCalled();
    const file = new File(['%PDF'], 'scan.pdf');
    cmp.upload(picked(file));
    expect(api.upload).toHaveBeenCalledWith([file]);
    expect(toast.show).toHaveBeenCalledWith('Das PDF ist ein neues Dokument.', 'success');
    expect(router.navigate).toHaveBeenCalledWith(['/documents', 'd-9']);
    api.upload.mockReturnValueOnce(of({ document: documentItem(), created: false }));
    cmp.upload(picked(file));
    expect(toast.show).toHaveBeenLastCalledWith('Das PDF ist die neue Version seines Dokuments.', 'success');
  });

  it('says why an upload failed and takes one upload at a time', async () => {
    const { cmp, api, toast } = await setup();
    const file = new File(['x'], 'x.pdf');
    api.upload.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_not_recognized' } })));
    cmp.upload(picked(file));
    expect(toast.show).toHaveBeenLastCalledWith('Das PDF konnte nicht gelesen werden.', 'error');
    api.upload.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_signature_invalid' } })));
    cmp.upload(picked(file));
    expect(toast.show).toHaveBeenLastCalledWith('Die Signatur des PDFs ist ungültig.', 'error');
    api.upload.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_scan_mixed' } })));
    cmp.upload(picked(file, file));
    expect(api.upload).toHaveBeenLastCalledWith([file, file]);
    expect(toast.show).toHaveBeenLastCalledWith(
      'Die Datei zeigt mehr als einen Ausdruck. Bitte jeden Ausdruck einzeln hochladen.',
      'error',
    );
    api.upload.mockReturnValueOnce(
      throwError(() => ({
        error: {
          code: 'document_scan_incomplete',
          errors: [{ field: 'pages.2' }, { field: 'pages.4' }, {}],
        },
      })),
    );
    cmp.upload(picked(file));
    expect(toast.show).toHaveBeenLastCalledWith(
      'Dem Scan fehlen Seiten des Ausdrucks: 2, 4. Bitte den ganzen Ausdruck scannen.',
      'error',
    );
    api.upload.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.upload(picked(file));
    expect(toast.show).toHaveBeenLastCalledWith('Das PDF konnte nicht hochgeladen werden.', 'error');
    cmp.uploading.set(true);
    api.upload.mockClear();
    cmp.upload(picked(file));
    expect(api.upload).not.toHaveBeenCalled();
  });

  /** (spec 003284): the selection starts with a long press on a row. */
  it('starts the selection with a long press on a row', async () => {
    const { cmp, fixture } = await setup();
    cmp.onQuery(query());
    fixture.detectChanges();
    const row = screen.getByText('Ausgabe Handkasse').closest('app-list-item')!;
    row.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
    await new Promise((r) => setTimeout(r, 0));
    fixture.detectChanges();
    expect(screen.getByRole('checkbox', { name: 'Ausgabe Handkasse auswählen' })).toBeChecked();
    expect(screen.getByRole('button', { name: 'Herunterladen' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Löschen' })).toBeInTheDocument();
  });

  /** (spec 003284): a document that the person cannot delete blocks the bulk delete. */
  it('offers the delete only with document.manage and blocks it for a kept document', async () => {
    const { cmp, rows } = await setup();
    cmp.documents.set([documentItem({ id: 'd-1', canDelete: true }), documentItem({ id: 'd-2', canDelete: false })]);
    const data = (rows() as { data: readonly ListRow[] }).data;
    expect(data.map((r) => r.blocks)).toEqual([undefined, ['bulkDelete']]);
    expect(cmp.selection().actions.map((a: { key: string }) => a.key)).toEqual(['bulkDownload', 'bulkDelete']);
  });

  it('offers only the download without document.manage', async () => {
    const { cmp } = await setup(['document.view']);
    expect(cmp.selection().actions.map((a: { key: string }) => a.key)).toEqual(['bulkDownload']);
  });

  /** (spec 003402): the selected documents download as one ZIP file. */
  it('downloads the selected documents as one ZIP file', async () => {
    const { cmp, api, toast } = await setup();
    const click = jest.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    URL.createObjectURL = jest.fn(() => 'blob:zip');
    URL.revokeObjectURL = jest.fn();
    cmp.onAction({ key: 'bulkDownload', ids: ['d-1', 'd-2'] });
    expect(api.downloadMany).toHaveBeenCalledWith(['d-1', 'd-2']);
    expect(cmp.downloading()).toBe(false);
    api.downloadMany.mockReturnValueOnce(throwError(() => ({ status: 404 })));
    cmp.onAction({ key: 'bulkDownload', ids: ['d-1'] });
    expect(toast.show).toHaveBeenCalledWith('Die Dokumente konnten nicht heruntergeladen werden.', 'error');
    cmp.downloading.set(true);
    api.downloadMany.mockClear();
    cmp.onAction({ key: 'bulkDownload', ids: ['d-1'] });
    expect(api.downloadMany).not.toHaveBeenCalled();
    click.mockRestore();
  });

  /** (spec 003284): the bulk delete runs through the shared bulk actions. */
  it('deletes the selected documents after the confirm', async () => {
    const { cmp, api } = await setup();
    cmp.documents.set([documentItem({ id: 'd-1' }), documentItem({ id: 'd-2' }), documentItem({ id: 'd-3' })]);
    cmp.onAction({ key: 'bulkDelete', ids: ['d-1', 'd-2'] });
    const bulk = cmp.bulk();
    expect(bulk.mode()).toBe('bulkDelete');
    bulk.applyDelete();
    expect(api.remove.mock.calls.map((c: unknown[]) => c[0])).toEqual(['d-1', 'd-2']);
  });
});
