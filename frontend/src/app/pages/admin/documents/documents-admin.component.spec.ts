import { provideRouter } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import {
  type DocumentCatalog,
  type DocumentMapping,
  DocumentsApiService,
  type RecommendedForm,
} from '@core/api/documents.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { DocumentsAdminComponent } from './documents-admin.component';

const FORM: RecommendedForm = {
  sections: [
    { kind: 'fields', title: 'Angaben', fields: [{ label: 'Ort', kind: 'text' }], columns: [], total: null, rows: [] },
    {
      kind: 'table',
      title: 'Positionen',
      fields: [],
      columns: [{ key: 'n', label: 'Nr.' }],
      total: null,
      rows: [],
    },
  ],
  signatures: [{ role: 'Empfang', statement: null }],
  slots: ['s0.f0', 's1.rows', 's1.c.n', 'g0.name'],
};

const CATALOG: DocumentCatalog = {
  types: [
    { type: 'VS-FIN-KAS-01', title: 'Ausgabe', newest: '2026-12.1', editions: [{ version: '2026-12.1', schema: {}, form: FORM }] },
    { type: 'VS-GRE-PRO-01', title: 'Protokoll', newest: '1', editions: [{ version: '1', schema: {}, form: null }] },
  ],
  fallbackSchema: null,
};

const TYPE_MAPPING: DocumentMapping = {
  id: 'm-1',
  type: 'VS-FIN-KAS-01',
  edition: '2026-12.1',
  sourceKind: 'application',
  applicationTypeId: null,
  fields: { 's0.f0': { var: 'application.title' }, 's1.rows': { var: 'answers.rows' }, 's1.c.n': { var: 'n' }, 'g0.name': { cat: ['a', 'b'] } },
  updatedAt: '2026-12-01T10:00:00Z',
};

const FORM_MAPPING: DocumentMapping = {
  ...TYPE_MAPPING,
  id: 'm-2',
  applicationTypeId: 'at-1',
  fields: { 's0.f0': { var: 'answers.place' } },
};

const EFFECTIVE = {
  applicationTypeId: 'at-1',
  formVersionId: 'f-1',
  hasBudget: false,
  sections: [{ key: 'main', label: { de: 'Antrag' }, fields: [{ key: 'place', type: 'text', label: { de: 'Ort' } }] }],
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
    effectiveForm: jest.fn((id: string) => (id === 'at-2' ? fail() : of(EFFECTIVE))),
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
  return { ...view, cmp, api, client, toast };
}

describe('DocumentsAdminComponent', () => {
  it('offers each type with a recommended content and each form, and shows a stored mapping', async () => {
    const { cmp } = await setup();
    expect(cmp.state()).toEqual({ state: 'ready' });
    expect(cmp.targetOptions().map((o: { label: string }) => o.label)).toEqual([
      'Dokumenttyp Ausgabe (VS-FIN-KAS-01)',
      'Formular Förderantrag',
      'Formular Reise',
    ]);
    expect(cmp.groups().map((g: { key: string }) => g.key)).toEqual(['target']);
    cmp.pickTarget('type:VS-FIN-KAS-01');
    expect(cmp.slots().map((s: { label: string; kind: string }) => [s.label, s.kind])).toEqual([
      ['Angaben › Ort', 'value'],
      ['Positionen › Zeilen (Liste)', 'rows'],
      ['Positionen › Spalte Nr.: Feld im Eintrag', 'column'],
      ['Unterschrift Empfang: Name', 'value'],
    ]);
    expect(cmp.groups().map((g: { key: string }) => g.key)).toEqual(['target', 'fields', 'remove']);
    expect(cmp.field('s0.f0')).toEqual({ source: 'application.title', expr: '' });
    expect(cmp.field('s1.c.n')).toEqual({ source: '__expr', expr: 'n' });
    expect(cmp.field('g0.name')).toEqual({ source: '__expr', expr: '{"cat":["a","b"]}' });
    expect(cmp.field('nope')).toEqual({ source: '', expr: '' });
    expect(cmp.dirty()).toBe(false);
    cmp.pickSource('s0.f0', null);
    expect(cmp.dirty()).toBe(true);
    cmp.discard();
    expect(cmp.dirty()).toBe(false);
    cmp.pickTarget(null);
    expect(cmp.slots()).toEqual([]);
  });

  it('reads the answers of a form and picks its type, the stored one first', async () => {
    const { cmp, client } = await setup();
    cmp.pickTarget('form:at-1');
    expect(client.effectiveForm).toHaveBeenCalledWith('at-1');
    expect(cmp.isForm()).toBe(true);
    expect(cmp.formType()).toBe('VS-FIN-KAS-01');
    const options = cmp.sourceOptions();
    expect(options.find((o: { value: string }) => o.value === 'answers.place')).toMatchObject({
      label: 'Ort',
      group: 'Antworten des Formulars',
    });
    expect(cmp.field('s0.f0')).toEqual({ source: 'answers.place', expr: '' });
    expect(cmp.typeOptions().map((o: { value: string }) => o.value)).toEqual(['VS-FIN-KAS-01']);
    cmp.pickTarget('form:at-2');
    expect(cmp.formType()).toBe('');
    expect(cmp.slots()).toEqual([]);
    cmp.pickType('VS-FIN-KAS-01');
    expect(cmp.dirty()).toBe(true);
    cmp.pickType(null);
    expect(cmp.formType()).toBe('');
  });

  it('stores the mapping of a type and of a form', async () => {
    const { cmp, api, toast } = await setup();
    cmp.save();
    expect(api.putTypeMapping).not.toHaveBeenCalled();
    cmp.pickTarget('type:VS-FIN-KAS-01');
    cmp.pickSource('g0.name', '');
    cmp.setExpression('s1.c.n', '');
    cmp.save();
    expect(api.putTypeMapping).toHaveBeenCalledWith({
      type: 'VS-FIN-KAS-01',
      edition: '2026-12.1',
      fields: { 's0.f0': { var: 'application.title' }, 's1.rows': { var: 'answers.rows' } },
    });
    expect(toast.show).toHaveBeenCalledWith('Die Zuordnung ist gespeichert.', 'success');
    cmp.pickTarget('form:at-1');
    cmp.save();
    expect(api.putFormMapping).toHaveBeenCalledWith('at-1', {
      type: 'VS-FIN-KAS-01',
      edition: '2026-12.1',
      fields: { 's0.f0': { var: 'answers.place' } },
    });
    cmp.saving.set(true);
    api.putFormMapping.mockClear();
    cmp.save();
    expect(api.putFormMapping).not.toHaveBeenCalled();
  });

  it('refuses a wrong expression and shows the refusals of the server', async () => {
    const { cmp, api, toast } = await setup();
    cmp.pickTarget('type:VS-FIN-KAS-01');
    cmp.pickSource('s0.f0', '__expr');
    cmp.setExpression('s0.f0', '{oops');
    cmp.save();
    expect(cmp.errors()).toEqual({ 's0.f0': 'Kein gültiger Ausdruck.' });
    expect(api.putTypeMapping).not.toHaveBeenCalled();
    cmp.pickSource('s0.f0', 'application.title');
    expect(cmp.errors()).toEqual({});
    api.putTypeMapping.mockReturnValueOnce(
      throwError(() => ({ error: { code: 'document_mapping_invalid', errors: [{ field: 'fields.s0.f0' }] } })),
    );
    cmp.save();
    expect(cmp.errors()).toEqual({ 's0.f0': 'Kein gültiger Ausdruck.' });
    api.putTypeMapping.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_mapping_invalid' } })));
    cmp.save();
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
    api.putTypeMapping.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.save();
    expect(cmp.saving()).toBe(false);
  });

  it('deletes a mapping through the action of its group', async () => {
    const { cmp, api, toast } = await setup();
    cmp.act('remove');
    expect(api.removeMapping).not.toHaveBeenCalled();
    cmp.pickTarget('type:VS-FIN-KAS-01');
    cmp.act('other');
    cmp.act('remove');
    expect(api.removeMapping).toHaveBeenCalledWith('m-1');
    expect(cmp.field('s0.f0')).toEqual({ source: '', expr: '' });
    expect(toast.show).toHaveBeenCalledWith('Die Zuordnung ist gelöscht.', 'success');
    cmp.pickTarget('form:at-1');
    api.removeMapping.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.act('remove');
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gelöscht werden.', 'error');
    cmp.saving.set(true);
    api.removeMapping.mockClear();
    cmp.act('remove');
    expect(api.removeMapping).not.toHaveBeenCalled();
  });

  it('shows the load and error states and reads again', async () => {
    const { cmp, api } = await setup({ failCatalog: true, failTypes: true, failMappings: true });
    expect(cmp.state()).toMatchObject({ state: 'error', message: 'Die Dokumenttypen konnten nicht geladen werden.' });
    expect(cmp.targetOptions()).toEqual([]);
    api.catalog.mockReturnValueOnce({ subscribe: () => undefined } as never);
    cmp.state().retry();
    expect(cmp.state()).toMatchObject({ state: 'loading' });
  });
});
