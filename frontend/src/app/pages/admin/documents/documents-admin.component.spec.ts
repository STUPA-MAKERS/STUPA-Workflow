import { provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { type DocumentCatalog, type DocumentMapping, DocumentsApiService } from '@core/api/documents.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { DocumentsAdminComponent } from './documents-admin.component';

const SCHEMA = {
  type: 'object',
  properties: { place: { type: 'string', maxLength: 9 }, recipient: { type: 'object', properties: { name: { type: 'string', maxLength: 9 } } } },
};

const CATALOG: DocumentCatalog = {
  types: [
    { type: 'VS-FIN-KAS-01', title: 'Ausgabe', newest: '2026-12.1', editions: [{ version: '2026-12.1', schema: SCHEMA }] },
    { type: 'VS-NONE', title: 'Leer', newest: '1', editions: [] },
  ],
  fallbackSchema: null,
};

const TYPE_MAPPING: DocumentMapping = {
  id: 'm-1',
  type: 'VS-FIN-KAS-01',
  edition: '2026-12.1',
  sourceKind: 'application',
  applicationTypeId: null,
  fields: { place: { var: 'answers.place' }, 'recipient.name': { cat: ['a', 'b'] } },
  updatedAt: '2026-12-01T10:00:00Z',
};

const FORM_MAPPING: DocumentMapping = {
  ...TYPE_MAPPING,
  id: 'm-2',
  applicationTypeId: 'at-1',
  fields: { place: { var: 'title' } },
};

async function setup(options: { failCatalog?: boolean; failTypes?: boolean; failMappings?: boolean } = {}) {
  localStorage.setItem('ap.locale', 'de');
  jest.spyOn(ToastService.prototype, 'show').mockImplementation(() => undefined as never);
  const fail = () => throwError(() => ({ status: 500 }));
  const api = {
    catalog: jest.fn(() => (options.failCatalog ? fail() : of(CATALOG))),
    mappings: jest.fn(() => (options.failMappings ? fail() : of([TYPE_MAPPING, FORM_MAPPING]))),
    putTypeMapping: jest.fn(() => of(TYPE_MAPPING)),
    putFormMapping: jest.fn(() => of(FORM_MAPPING)),
    removeMapping: jest.fn(() => of(undefined)),
  };
  const client = {
    applicationTypes: jest.fn(() =>
      options.failTypes ? fail() : of([{ id: 'at-1', name: 'Förderantrag' }, { id: 'at-2', name: 'Reise' }]),
    ),
  };
  const view = await render(DocumentsAdminComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: ApiClient, useValue: client },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const router = view.fixture.debugElement.injector.get(Router);
  jest.spyOn(router, 'navigate').mockResolvedValue(true);
  return { ...view, cmp, api, toast, router };
}

const keys = (cmp: { form: () => { sections: readonly { fields: readonly { key: string }[] }[] } }): string[] =>
  cmp.form().sections.flatMap((s) => s.fields.map((f) => f.key));

describe('DocumentsAdminComponent', () => {
  it('offers each type and each form, and shows the stored mapping of a type', async () => {
    const { cmp } = await setup();
    expect(cmp.form().sections[0].fields[0].options.map((o: { label: string }) => o.label)).toEqual([
      'Dokumenttyp Ausgabe (VS-FIN-KAS-01)',
      'Dokumenttyp Leer (VS-NONE)',
      'Formular Förderantrag',
      'Formular Reise',
    ]);
    cmp.onValue({ __target: 'type:VS-FIN-KAS-01' });
    expect(keys(cmp)).toEqual(['__target', 'f:place', 'f:recipient.name']);
    expect(cmp.value()).toEqual({ __target: 'type:VS-FIN-KAS-01', 'f:place': 'answers.place', 'f:recipient.name': '{"cat":["a","b"]}' });
    expect(cmp.current()?.id).toBe('m-1');
    cmp.onValue({ ...cmp.value(), 'f:place': 'x' });
    expect(cmp.value()['f:place']).toBe('x');
    cmp.onValue({ __target: 'type:VS-NONE' });
    expect(keys(cmp)).toEqual(['__target']);
    expect(cmp.current()).toBeNull();
    cmp.onValue({ __target: '' });
    expect(cmp.current()).toBeNull();
  });

  it('picks the type of a form, with the stored type first', async () => {
    const { cmp } = await setup();
    cmp.onValue({ __target: 'form:at-1' });
    expect(keys(cmp)).toEqual(['__target', '__type', 'f:place', 'f:recipient.name']);
    expect(cmp.value()).toMatchObject({ __type: 'VS-FIN-KAS-01', 'f:place': 'title' });
    cmp.onValue({ __target: 'form:at-2' });
    expect(cmp.value()).toEqual({ __target: 'form:at-2', __type: '' });
    cmp.onValue({ __target: 'form:at-2', __type: 'VS-FIN-KAS-01' });
    expect(cmp.value()).toMatchObject({ 'f:place': '' });
  });

  it('stores the mapping of a type and of a form', async () => {
    const { cmp, api, toast } = await setup();
    cmp.save({});
    expect(api.putTypeMapping).not.toHaveBeenCalled();
    cmp.onValue({ __target: 'type:VS-FIN-KAS-01' });
    cmp.save({ ...cmp.value(), 'f:recipient.name': '' });
    expect(api.putTypeMapping).toHaveBeenCalledWith({
      type: 'VS-FIN-KAS-01',
      edition: '2026-12.1',
      fields: { place: { var: 'answers.place' } },
    });
    expect(toast.show).toHaveBeenCalledWith('Die Zuordnung ist gespeichert.', 'success');
    cmp.onValue({ __target: 'form:at-1' });
    cmp.save(cmp.value());
    expect(api.putFormMapping).toHaveBeenCalledWith('at-1', {
      type: 'VS-FIN-KAS-01',
      edition: '2026-12.1',
      fields: { place: { var: 'title' } },
    });
    cmp.saving.set(true);
    api.putFormMapping.mockClear();
    cmp.save(cmp.value());
    expect(api.putFormMapping).not.toHaveBeenCalled();
  });

  it('refuses a wrong text and shows the refusals of the server', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onValue({ __target: 'type:VS-FIN-KAS-01' });
    cmp.save({ ...cmp.value(), 'f:place': '{oops' });
    expect(cmp.errors()).toEqual({ 'f:place': 'Kein gültiger Pfad und kein gültiges JSON.' });
    expect(api.putTypeMapping).not.toHaveBeenCalled();
    api.putTypeMapping.mockReturnValueOnce(
      throwError(() => ({ error: { code: 'document_mapping_invalid', errors: [{ field: 'fields.place' }] } })),
    );
    cmp.save(cmp.value());
    expect(cmp.errors()).toEqual({ 'f:place': 'Kein gültiger Pfad und kein gültiges JSON.' });
    api.putTypeMapping.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_mapping_invalid' } })));
    cmp.save(cmp.value());
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
    api.putTypeMapping.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.save(cmp.value());
    expect(cmp.saving()).toBe(false);
  });

  it('deletes a mapping', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onValue({ __target: 'type:VS-FIN-KAS-01' });
    cmp.remove('m-1');
    expect(api.removeMapping).toHaveBeenCalledWith('m-1');
    expect(cmp.current()).toBeNull();
    expect(cmp.value()['f:place']).toBe('');
    expect(toast.show).toHaveBeenCalledWith('Die Zuordnung ist gelöscht.', 'success');
    api.removeMapping.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.remove('m-2');
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gelöscht werden.', 'error');
    cmp.value.set({});
    cmp.remove('m-2');
    cmp.saving.set(true);
    api.removeMapping.mockClear();
    cmp.remove('m-2');
    expect(api.removeMapping).not.toHaveBeenCalled();
  });

  it('says when the catalog cannot be read and leaves out what fails, and goes back', async () => {
    const { cmp, toast, router } = await setup({ failCatalog: true, failTypes: true, failMappings: true });
    expect(toast.show).toHaveBeenCalledWith('Die Dokumenttypen konnten nicht geladen werden.', 'error');
    expect(cmp.form().sections[0].fields[0].options).toEqual([]);
    cmp.close();
    expect(router.navigate).toHaveBeenCalledWith(['/admin']);
  });
});
