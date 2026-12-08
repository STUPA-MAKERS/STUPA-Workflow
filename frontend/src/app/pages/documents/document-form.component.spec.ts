import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { type DocumentCatalog, DocumentsApiService } from '@core/api/documents.service';
import { TodosApiService } from '@core/api/todos.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { documentItem } from '../../../testing/document-fixtures';
import { DocumentFormComponent, errorField } from './document-form.component';
import { DocumentsRefresh } from './documents-refresh';

const SCHEMA = {
  type: 'object',
  required: ['place'],
  properties: {
    place: { type: 'string', maxLength: 100 },
    value: { type: 'integer', enum: [1, 2] },
    rows: { type: 'array', items: { type: 'object', properties: { n: { type: 'string', maxLength: 9 } } } },
  },
};

const CATALOG: DocumentCatalog = {
  types: [
    { type: 'VS-FIN-KAS-01', title: 'Ausgabe', newest: '2026-12.1', editions: [{ version: '2026-12.1', schema: SCHEMA }] },
    { type: 'VS-OLD', title: 'Alt', newest: '9', editions: [] },
  ],
  fallbackSchema: null,
};

async function setup(query: Record<string, string> = {}, failCatalog = false) {
  localStorage.setItem('ap.locale', 'de');
  jest.spyOn(ToastService.prototype, 'show').mockImplementation(() => undefined as never);
  const api = {
    catalog: jest.fn(() => (failCatalog ? throwError(() => ({ status: 503 })) : of(CATALOG))),
    prefill: jest.fn(() => of({ type: 'VS-FIN-KAS-01', edition: '2026-12.1', data: { place: 'Reutlingen', value: 2 } })),
    create: jest.fn(() => of(documentItem({ id: 'd-5' }))),
  };
  const view = await render(DocumentFormComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: TodosApiService, useValue: { linkSearch: jest.fn(() => of({ hits: [] })) } },
      { provide: ActivatedRoute, useValue: { snapshot: { queryParamMap: convertToParamMap(query) } } },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const router = view.fixture.debugElement.injector.get(Router);
  const refresh = view.fixture.debugElement.injector.get(DocumentsRefresh);
  jest.spyOn(router, 'navigate').mockResolvedValue(true);
  jest.spyOn(refresh, 'touch');
  return { ...view, cmp, api, toast, router, refresh };
}

const pickType = (cmp: { onValue: (v: object) => void; value: () => object }, type = 'VS-FIN-KAS-01'): void =>
  cmp.onValue({ ...cmp.value(), __type: type });

describe('DocumentFormComponent', () => {
  it('offers the types of the catalog and builds the form of the picked type', async () => {
    const { cmp } = await setup();
    expect(cmp.form().sections).toHaveLength(1);
    expect(cmp.form().sections[0].fields[0].options).toEqual([
      { value: 'VS-FIN-KAS-01', label: 'Ausgabe (VS-FIN-KAS-01)' },
      { value: 'VS-OLD', label: 'Alt (VS-OLD)' },
    ]);
    pickType(cmp);
    expect(cmp.form().sections.map((s: { key: string }) => s.key)).toEqual(['type', 'main', 'rows']);
    expect(cmp.value()).toMatchObject({ __type: 'VS-FIN-KAS-01', place: '', rows: [] });
    pickType(cmp, 'VS-OLD');
    expect(cmp.form().sections).toHaveLength(1);
  });

  it('fills the form from the mappings of an Antrag of the address', async () => {
    const { cmp, api } = await setup({ from: 'application', id: 'a-1', title: 'Technik' });
    expect(cmp.source()).toEqual({ kind: 'application', id: 'a-1', title: 'Technik' });
    pickType(cmp);
    expect(api.prefill).toHaveBeenCalledWith('a-1', 'VS-FIN-KAS-01', '2026-12.1');
    expect(cmp.value()).toMatchObject({ place: 'Reutlingen', value: '2' });
    cmp.onValue({ ...cmp.value(), place: 'Tübingen' });
    expect(api.prefill).toHaveBeenCalledTimes(1);
    api.prefill.mockReturnValueOnce(throwError(() => ({ status: 403 })));
    cmp.setSource({ kind: 'application', targetId: 'a-2', title: 'Zwei', detail: {} });
    expect(cmp.value()).toMatchObject({ place: '' });
  });

  it('drops an older answer of the mappings', async () => {
    const { cmp, api } = await setup({ from: 'application', id: 'a-1' });
    expect(cmp.source().title).toBe('a-1');
    let reply: ((v: unknown) => void) | undefined;
    let fail: ((e: unknown) => void) | undefined;
    api.prefill.mockReturnValueOnce({ subscribe: (o: { next: (v: unknown) => void }) => (reply = o.next) } as never);
    pickType(cmp);
    api.prefill.mockReturnValueOnce({ subscribe: (o: { error: (e: unknown) => void }) => (fail = o.error) } as never);
    cmp.setSource({ kind: 'application', targetId: 'a-2', title: 'Zwei', detail: {} });
    cmp.setSource({ kind: 'order', targetId: 'o-1', title: 'Beamer', detail: {} });
    reply?.({ data: { place: 'Alt' } });
    fail?.({});
    expect(cmp.value()).toMatchObject({ place: '' });
    cmp.setSource(null);
    expect(cmp.source()).toBeNull();
  });

  it('makes the document with the source and opens it', async () => {
    const { cmp, api, router, refresh } = await setup();
    cmp.save({});
    expect(api.create).not.toHaveBeenCalled();
    cmp.setSource({ kind: 'order', targetId: 'o-1', title: 'Beamer', detail: {} });
    pickType(cmp);
    cmp.save({ ...cmp.value(), place: 'Reutlingen', value: '1' });
    expect(api.create).toHaveBeenCalledWith({
      type: 'VS-FIN-KAS-01',
      edition: '2026-12.1',
      data: { place: 'Reutlingen', value: 1 },
      from: { kind: 'order', id: 'o-1' },
    });
    expect(refresh.touch).toHaveBeenCalled();
    expect(router.navigate).toHaveBeenCalledWith(['/documents', 'd-5']);
    cmp.setSource(null);
    cmp.save({ ...cmp.value(), place: 'X' });
    expect(api.create).toHaveBeenLastCalledWith(expect.objectContaining({ from: null }));
    cmp.saving.set(true);
    api.create.mockClear();
    cmp.save(cmp.value());
    expect(api.create).not.toHaveBeenCalled();
  });

  it('shows a refusal of the service on its field, else as a toast', async () => {
    const { cmp, api, toast } = await setup();
    pickType(cmp);
    api.create.mockReturnValueOnce(
      throwError(() => ({
        error: { code: 'document_data_invalid', errors: [{ field: 'rows.0.n', msg: 'too long' }, { field: 'data', msg: 'bad' }] },
      })),
    );
    cmp.save(cmp.value());
    expect(cmp.errors()).toEqual({ rows: 'too long', __type: 'bad' });
    api.create.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_data_invalid' } })));
    cmp.save(cmp.value());
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
    api.create.mockReturnValueOnce(throwError(() => ({ error: { code: 'documents_service_unavailable' } })));
    cmp.save(cmp.value());
    expect(toast.show).toHaveBeenLastCalledWith(
      'Der Dokumentdienst antwortet nicht. Bitte später erneut versuchen.',
      'error',
    );
    api.create.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.save(cmp.value());
    expect(cmp.saving()).toBe(false);
  });

  it('says when the catalog cannot be read, and goes back on cancel', async () => {
    const { cmp, toast, router } = await setup({}, true);
    expect(toast.show).toHaveBeenCalledWith('Die Dokumenttypen konnten nicht geladen werden.', 'error');
    cmp.close();
    expect(router.navigate).toHaveBeenCalledWith(['/documents']);
  });
});

describe('errorField', () => {
  it('finds the longest field key of a path', () => {
    const fields = [
      { key: 'a', label: 'a', kind: 'text' },
      { key: 'a.b', label: 'b', kind: 'text' },
    ] as const;
    expect(errorField(fields, 'a.b.0')).toBe('a.b');
    expect(errorField(fields, 'a')).toBe('a');
    expect(errorField(fields, 'z')).toBe('__type');
  });
});
