import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { render, waitFor } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { TodosApiService } from '@core/api/todos.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { documentForm, documentItem } from '../../../testing/document-fixtures';
import { DocumentFormComponent } from './document-form.component';
import { DocumentsRefresh } from './documents-refresh';

interface Setup {
  readonly query?: Record<string, string>;
  readonly failForms?: boolean;
}

async function setup({ query = {}, failForms = false }: Setup = {}) {
  localStorage.setItem('ap.locale', 'de');
  jest.spyOn(ToastService.prototype, 'show').mockImplementation(() => undefined as never);
  const api = {
    forms: jest.fn(() =>
      failForms
        ? throwError(() => ({ status: 503 }))
        : of([documentForm(), documentForm({ id: 'f-2', key: 'VS-X', title: 'Leer', content: { sections: [], signatures: [] } })]),
    ),
    create: jest.fn(() => of(documentItem({ id: 'd-5' }))),
    printForHand: jest.fn(() => of(new Blob(['%PDF-1.7']))),
  };
  const todos = {
    linkTargets: jest.fn((q: string, kind: string) =>
      of([{ kind, targetId: `${kind}-1`, title: `${q} Tisch`, detail: { number: 'A-1' } }]),
    ),
  };
  const view = await render(DocumentFormComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: TodosApiService, useValue: todos },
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
  return { ...view, cmp, api, todos, toast, router, refresh };
}

const keys = (cmp: { form: () => { sections: readonly { key: string }[] } }): string[] =>
  cmp.form().sections.map((s) => s.key);

describe('DocumentFormComponent', () => {
  beforeEach(() => {
    Object.assign(URL, { createObjectURL: jest.fn(() => 'blob:x'), revokeObjectURL: jest.fn() });
  });

  it('offers the active forms and builds the dialog of the picked form', async () => {
    const { cmp } = await setup();
    expect(keys(cmp)).toEqual(['form']);
    expect(cmp.form().sections[0].fields[0].options).toEqual([
      { value: 'f-1', label: 'Ausgabe Handkasse (VS-FIN-KAS-01)' },
      { value: 'f-2', label: 'Leer (VS-X)' },
    ]);
    cmp.onValue({ __form: 'f-1' });
    expect(keys(cmp)).toEqual(['form', 's0', 's1', 's2', 'g']);
    expect(cmp.form().sections[0].fields.map((f: { key: string }) => f.key)).toEqual(['__form']);
  });

  it('picks the form of the address and clears the values on another form', async () => {
    const { cmp } = await setup({ query: { form: 'f-1' } });
    expect(keys(cmp)).toContain('s0');
    cmp.onValue({ __form: 'f-1', 's0.f0': 'Ada' });
    expect(cmp.value()['s0.f0']).toBe('Ada');
    cmp.errors.set({ 's0.f0': 'x' });
    cmp.onValue({ __form: 'f-2', 's0.f0': 'Ada' });
    expect(cmp.value()).toEqual({ __form: 'f-2' });
    expect(cmp.errors()).toEqual({});
  });

  it('makes the document and opens it', async () => {
    const { cmp, api, router, refresh } = await setup({ query: { form: 'f-1' } });
    cmp.save({ __form: 'f-1', 's0.f0': 'Ada', g0: 'Bert' });
    expect(api.create).toHaveBeenCalledWith(
      'f-1',
      expect.objectContaining({ signatures: ['Bert'] }),
    );
    expect(refresh.touch).toHaveBeenCalled();
    expect(router.navigate).toHaveBeenCalledWith(['/documents', 'd-5']);
  });

  it('does nothing without a form or while it saves', async () => {
    const { cmp, api } = await setup();
    cmp.save({});
    cmp.print();
    expect(api.create).not.toHaveBeenCalled();
    expect(api.printForHand).not.toHaveBeenCalled();
    cmp.onValue({});
    expect(cmp.value()).toEqual({});
    cmp.onValue({ __form: 'f-1' });
    cmp.saving.set(true);
    cmp.save({});
    expect(api.create).not.toHaveBeenCalled();
  });

  it('shows a refusal of the service at its field, else as a toast', async () => {
    const { cmp, api, toast } = await setup({ query: { form: 'f-1' } });
    api.create.mockReturnValueOnce(
      throwError(() => ({
        error: {
          code: 'document_data_invalid',
          errors: [
            { field: 'sections.0.fields.1.value', msg: 'zu groß' },
            { field: 'title', msg: 'zu lang' },
          ],
        },
      })),
    );
    cmp.save({ __form: 'f-1' });
    expect(cmp.errors()).toEqual({ 's0.f1': 'zu groß', __form: 'zu lang' });
    expect(cmp.saving()).toBe(false);
    api.create.mockReturnValueOnce(throwError(() => ({ error: { code: 'documents_service_unavailable' } })));
    cmp.save({ __form: 'f-1' });
    expect(toast.show).toHaveBeenLastCalledWith(expect.stringContaining('Dokumentdienst'), 'error');
    api.create.mockReturnValueOnce(throwError(() => ({ error: { code: 'document_data_invalid' } })));
    cmp.save({ __form: 'f-1' });
    expect(toast.show).toHaveBeenCalledTimes(2);
    api.create.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.save({ __form: 'f-1' });
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
  });

  it('(spec 003444) offers the print as a FAB once a form is picked', async () => {
    const { cmp, fixture } = await setup();
    expect(cmp.printAction()).toBeNull();
    cmp.onValue({ __form: 'f-1' });
    fixture.detectChanges();
    expect(cmp.printAction()).toEqual({ label: 'Zum Ausfüllen drucken', icon: 'printer', busy: false });
    const fab = Array.from(document.querySelectorAll('app-fab')).map((f) => f.textContent?.trim());
    expect(fab).toContain('Zum Ausfüllen drucken');
  });

  it('(spec 003444) prints the picked form with the typed values into the file viewer', async () => {
    const { cmp, api, toast } = await setup({ query: { form: 'f-1' } });
    const files = TestBed.inject(FileOpenService);
    jest.spyOn(files, 'openPdf');
    (toast.show as jest.Mock).mockClear();
    cmp.print();
    expect(api.printForHand).toHaveBeenCalledWith('f-1', expect.objectContaining({}));
    await waitFor(() => expect(files.openPdf).toHaveBeenCalledWith('VS-FIN-KAS-01.pdf', expect.any(Blob)));
    expect(cmp.printing()).toBe(false);
    api.printForHand.mockReturnValueOnce(of(new Blob(['<html>'])));
    cmp.print();
    await waitFor(() => expect(toast.show).toHaveBeenCalledWith('Das konnte nicht gespeichert werden.', 'error'));
    expect(files.openPdf).toHaveBeenCalledTimes(1);
    expect(cmp.printing()).toBe(false);
    api.printForHand.mockReturnValueOnce(throwError(() => ({ error: { code: 'documents_not_configured' } })));
    cmp.print();
    expect(toast.show).toHaveBeenLastCalledWith(expect.stringContaining('Dokumentdienst'), 'error');
    cmp.printing.set(true);
    cmp.print();
    expect(api.printForHand).toHaveBeenCalledTimes(3);
  });

  it('tells when the forms do not load and goes back on cancel', async () => {
    const { cmp, toast, router } = await setup({ failForms: true });
    expect(toast.show).toHaveBeenCalledWith('Die Formulare konnten nicht geladen werden.', 'error');
    cmp.close();
    expect(router.navigate).toHaveBeenCalledWith(['/documents']);
  });

  it('searches the link targets of the kinds of a row element (spec 003426)', async () => {
    const { cmp, todos } = await setup();
    let found: readonly unknown[] = [];
    cmp.search(['application', 'order'])('Kauf').subscribe((o: readonly unknown[]) => (found = o));
    expect(todos.linkTargets).toHaveBeenCalledWith('Kauf', 'application');
    expect(todos.linkTargets).toHaveBeenCalledWith('Kauf', 'order');
    expect(found).toEqual([
      { value: 'application:application-1', label: 'A-1 Kauf Tisch', detail: 'Antrag' },
      { value: 'order:order-1', label: 'A-1 Kauf Tisch', detail: 'Bestellung' },
    ]);
    cmp.search([])('x').subscribe((o: readonly unknown[]) => (found = o));
    expect(found).toEqual([]);
  });

  it('does not send a Markdown value over the limit (spec 003422)', async () => {
    const { cmp, api } = await setup();
    cmp.forms.set([
      {
        ...cmp.forms()[0],
        id: 'f-9',
        content: { sections: [{ kind: 'fields', rows: [{ label: 'Text', value: { kind: 'markdown' } }] }], signatures: [] },
      },
    ]);
    cmp.onValue({ __form: 'f-9' });
    cmp.save({ __form: 'f-9', 's0.f0': 'x'.repeat(20001) });
    expect(api.create).not.toHaveBeenCalled();
    expect(cmp.errors()).toEqual({ 's0.f0': 'Höchstens 20000 Zeichen.' });
  });
});
