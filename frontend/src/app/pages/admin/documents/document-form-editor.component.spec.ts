import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { NEVER, of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { FORM_CONTENT, documentForm } from '../../../../testing/document-fixtures';
import { DocumentFormEditorComponent } from './document-form-editor.component';

async function setup(id: string | null = 'f-1', fail: boolean | 'never' = false) {
  localStorage.setItem('ap.locale', 'de');
  jest.spyOn(ToastService.prototype, 'show').mockImplementation(() => undefined as never);
  const api = {
    adminForm: jest.fn(() =>
      fail === 'never'
        ? NEVER
        : fail
          ? throwError(() => ({ status: 404 }))
          : of(documentForm()),
    ),
    createForm: jest.fn(() => of(documentForm({ id: 'f-9' }))),
    saveForm: jest.fn(() => of(documentForm({ title: 'Neu' }))),
    setFormActive: jest.fn(() => of(documentForm({ active: false }))),
    deleteForm: jest.fn(() => of(undefined)),
  };
  const view = await render(DocumentFormEditorComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      { provide: ActivatedRoute, useValue: { snapshot: { paramMap: convertToParamMap(id === null ? {} : { id }) } } },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const router = view.fixture.debugElement.injector.get(Router);
  jest.spyOn(router, 'navigate').mockResolvedValue(true);
  return { ...view, cmp, api, toast, router };
}

describe('DocumentFormEditorComponent', () => {
  it('loads the form with its sections, its signature fields and a delete row', async () => {
    const { cmp, fixture } = await setup();
    expect(cmp.state()).toEqual({ state: 'ready' });
    expect(cmp.heading()).toBe('Ausgabe Handkasse');
    expect(cmp.sectionIndexes()).toEqual([0, 1, 2, 3]);
    expect(cmp.signatureIndexes()).toEqual([0]);
    expect(cmp.dirty()).toBe(false);
    expect(cmp.groups().map((g: { key: string }) => g.key)).toEqual(['form', 'danger']);
    expect(cmp.slots().length).toBeGreaterThan(0);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[data-testid="dfe-add-section"]')).not.toBeNull();
  });

  it('starts a new form empty', async () => {
    const { cmp, api } = await setup('new');
    expect(api.adminForm).not.toHaveBeenCalled();
    expect(cmp.heading()).toBe('Neues Formular');
    expect(cmp.groups().map((g: { key: string }) => g.key)).toEqual(['form']);
    expect(cmp.sectionIndexes()).toEqual([]);
  });

  it('adds, moves and removes sections and signature fields', async () => {
    const { cmp } = await setup();
    cmp.addSection();
    expect(cmp.sectionIndexes()).toEqual([0, 1, 2, 3, 4]);
    expect(cmp.value()['s4.kind']).toBe('fields');
    expect(cmp.dirty()).toBe(true);
    cmp.moveSection(0, 1);
    expect(cmp.value()['s0.kind']).toBe('table');
    expect(cmp.value()['s1.kind']).toBe('fields');
    cmp.removeSection(0);
    expect(cmp.value()['s0.kind']).toBe('fields');
    expect(cmp.sectionIndexes()).toHaveLength(4);
    cmp.addSignature();
    expect(cmp.value()['g1.role']).toBe('');
    cmp.moveSignature(0, 1);
    expect(cmp.value()['g1.role']).toBe('Kassenwart');
    cmp.removeSignature(1);
    expect(cmp.signatureIndexes()).toEqual([0]);
    cmp.discard();
    expect(cmp.dirty()).toBe(false);
  });

  it('takes the value of the form and marks a switch as a change', async () => {
    const { cmp } = await setup();
    cmp.onValue({ ...cmp.value(), active: false });
    expect(cmp.dirty()).toBe(true);
  });

  it('saves a change and switches the form', async () => {
    const { cmp, api, toast } = await setup();
    cmp.onValue({ ...cmp.value(), title: 'Neu' });
    cmp.save();
    expect(api.saveForm).toHaveBeenCalledWith(
      'f-1',
      expect.objectContaining({ title: 'Neu', content: FORM_CONTENT }),
    );
    expect(api.setFormActive).not.toHaveBeenCalled();
    expect(toast.show).toHaveBeenCalledWith('Gespeichert.', 'success');
    expect(cmp.heading()).toBe('Neu');
    cmp.onValue({ ...cmp.value(), active: false });
    cmp.save();
    expect(api.setFormActive).toHaveBeenCalledWith('f-1', false);
    expect(cmp.value()['active']).toBe(false);
    expect(cmp.saving()).toBe(false);
  });

  it('makes a new form and opens its address', async () => {
    const { cmp, api, router } = await setup('new');
    cmp.onValue({ key: 'K', edition: 'E', title: 'T', active: true });
    cmp.save();
    expect(api.createForm).toHaveBeenCalledWith({
      key: 'K',
      edition: 'E',
      title: 'T',
      content: { sections: [], signatures: [] },
    });
    expect(router.navigate).toHaveBeenCalledWith(['/admin/documents/forms', 'f-9'], {
      replaceUrl: true,
    });
    expect(cmp.original().id).toBe('f-9');
  });

  it('shows a refusal at its field, else as a toast, and saves once at a time', async () => {
    const { cmp, api, toast } = await setup();
    api.saveForm.mockReturnValueOnce(
      throwError(() => ({
        error: {
          errors: [
            { field: 'content.sections.1.columns', msg: 'leer' },
            { field: 'key', msg: 'vergeben' },
          ],
        },
      })),
    );
    cmp.save();
    expect(cmp.errors()).toEqual({ 's1.kind': 'leer', key: 'vergeben' });
    api.saveForm.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.save();
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
    api.setFormActive.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.onValue({ ...cmp.value(), active: false });
    cmp.save();
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
    cmp.saving.set(true);
    api.saveForm.mockClear();
    cmp.save();
    expect(api.saveForm).not.toHaveBeenCalled();
  });

  it('deletes the form after the question', async () => {
    const { cmp, api, router, toast } = await setup();
    cmp.act('other');
    expect(cmp.confirming()).toBe(false);
    cmp.act('delete');
    expect(cmp.confirming()).toBe(true);
    api.deleteForm.mockReturnValueOnce(throwError(() => ({ status: 500 })));
    cmp.remove();
    expect(toast.show).toHaveBeenLastCalledWith(
      'Das Formular konnte nicht gelöscht werden.',
      'error',
    );
    cmp.remove();
    expect(api.deleteForm).toHaveBeenCalledWith('f-1');
    expect(cmp.confirming()).toBe(false);
    expect(router.navigate).toHaveBeenCalledWith(['/admin/documents/forms']);
    cmp.saving.set(true);
    api.deleteForm.mockClear();
    cmp.remove();
    expect(api.deleteForm).not.toHaveBeenCalled();
  });

  it('starts a new form without an id in the address', async () => {
    const { cmp, api } = await setup(null);
    expect(api.adminForm).not.toHaveBeenCalled();
    expect(cmp.heading()).toBe('Neues Formular');
  });

  it('shows the loading state while the form loads', async () => {
    const { cmp } = await setup('f-1', 'never');
    expect(cmp.state()).toEqual({ state: 'loading' });
  });

  it('does not delete a new form', async () => {
    const { cmp, api } = await setup('new');
    cmp.remove();
    expect(api.deleteForm).not.toHaveBeenCalled();
  });

  it('shows the error state and reads again', async () => {
    const { cmp, api } = await setup('f-1', true);
    const state = cmp.state();
    expect(state).toMatchObject({ state: 'error' });
    api.adminForm.mockReturnValueOnce(of(documentForm()));
    state.retry();
    expect(cmp.state()).toEqual({ state: 'ready' });
  });
});
