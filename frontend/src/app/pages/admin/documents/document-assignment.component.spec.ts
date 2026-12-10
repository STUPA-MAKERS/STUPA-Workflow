import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { documentAssignment } from '../../../../testing/document-fixtures';
import { DocumentAssignmentComponent } from './document-assignment.component';

const ROWS = [
  documentAssignment(),
  documentAssignment({
    typeId: 't-2',
    kind: 'protocol',
    name: null,
    protocol: { sections: [], signatures: [] },
  }),
  documentAssignment({ typeId: 't-3', kind: 'plan', name: null }),
];

async function setup(typeId: string | null = 't-1', fail = false) {
  localStorage.setItem('ap.locale', 'de');
  jest.spyOn(ToastService.prototype, 'show').mockImplementation(() => undefined as never);
  const api = {
    assignments: jest.fn(() => (fail ? throwError(() => ({ status: 500 })) : of(ROWS))),
    saveAssignment: jest.fn(() =>
      of(documentAssignment({ key: null, edition: null, title: null })),
    ),
  };
  const view = await render(DocumentAssignmentComponent, {
    providers: [
      provideRouter([]),
      { provide: DocumentsApiService, useValue: api },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: convertToParamMap(typeId === null ? {} : { typeId }) } },
      },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const toast = view.fixture.debugElement.injector.get(ToastService);
  return { ...view, cmp, api, toast };
}

describe('DocumentAssignmentComponent', () => {
  it('shows the assignment of an Antragsart', async () => {
    const { cmp } = await setup();
    expect(cmp.state()).toEqual({ state: 'ready' });
    expect(cmp.heading()).toBe('Förderantrag');
    expect(cmp.form().sections.map((s: { key: string }) => s.key)).toEqual(['head']);
    expect(cmp.dirty()).toBe(false);
    cmp.row.set(null);
    expect(cmp.state()).toEqual({ state: 'loading' });
  });

  it('shows the protocol with its first page', async () => {
    const { cmp } = await setup('t-2');
    expect(cmp.heading()).toBe('Protokoll');
    expect(cmp.form().sections.map((s: { key: string }) => s.key)).toEqual([
      'head',
      'firstPage',
      'signatures',
    ]);
  });

  it('shows the plan', async () => {
    expect((await setup('t-3')).cmp.heading()).toBe('Haushaltsplan');
  });

  it('asks for all three or none and saves', async () => {
    const { cmp, api, toast } = await setup();
    cmp.value.set({ key: 'K', edition: '', title: '' });
    expect(cmp.dirty()).toBe(true);
    cmp.save();
    expect(api.saveAssignment).not.toHaveBeenCalled();
    expect(Object.keys(cmp.errors())).toEqual(['edition', 'title']);
    cmp.value.set({ key: '', edition: '', title: '' });
    cmp.save();
    expect(api.saveAssignment).toHaveBeenCalledWith('t-1', {
      key: null,
      edition: null,
      title: null,
    });
    expect(toast.show).toHaveBeenCalledWith('Gespeichert.', 'success');
    expect(cmp.dirty()).toBe(false);
  });

  it('saves the first page of the protocol', async () => {
    const { cmp, api } = await setup('t-2');
    cmp.save();
    expect(api.saveAssignment).toHaveBeenCalledWith(
      't-2',
      expect.objectContaining({ protocol: { sections: [], signatures: [] } }),
    );
  });

  it('shows a refusal at its field, else as a toast, and saves once at a time', async () => {
    const { cmp, api, toast } = await setup();
    api.saveAssignment.mockReturnValueOnce(
      throwError(() => ({ error: { errors: [{ field: 'key.pattern', msg: 'ungültig' }] } })),
    );
    cmp.save();
    expect(cmp.errors()).toEqual({ key: 'ungültig' });
    api.saveAssignment.mockReturnValueOnce(throwError(() => ({ error: null })));
    cmp.save();
    expect(toast.show).toHaveBeenLastCalledWith('Das konnte nicht gespeichert werden.', 'error');
    cmp.saving.set(true);
    api.saveAssignment.mockClear();
    cmp.save();
    expect(api.saveAssignment).not.toHaveBeenCalled();
    cmp.value.set({ key: 'X', edition: 'Y', title: 'Z' });
    cmp.discard();
    expect(cmp.value()).toEqual({
      key: 'VS-ANT-FOE-01',
      edition: '2026-12.1',
      title: 'Förderantrag',
    });
  });

  it('shows the error state for an unknown type', async () => {
    const { cmp } = await setup('t-x');
    expect(cmp.state()).toMatchObject({ state: 'error' });
    expect(cmp.heading()).toBe('');
  });

  it('shows the error state without a type in the address', async () => {
    const { cmp } = await setup(null);
    expect(cmp.state()).toMatchObject({ state: 'error' });
  });

  it('shows the error state and reads again', async () => {
    const { cmp, api } = await setup('t-1', true);
    const state = cmp.state();
    expect(state).toMatchObject({ state: 'error' });
    cmp.row.set(null);
    api.assignments.mockReturnValueOnce(of(ROWS));
    state.retry();
    expect(cmp.state()).toEqual({ state: 'ready' });
  });
});
