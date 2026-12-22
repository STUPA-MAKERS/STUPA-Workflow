import { provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { DocumentsApiService } from '@core/api/documents.service';
import { documentAssignment, documentForm } from '../../../../testing/document-fixtures';
import { DocumentsAdminComponent } from './documents-admin.component';

async function setup(fail = false, part: 'forms' | 'assignments' = 'forms') {
  localStorage.setItem('ap.locale', 'de');
  const api = {
    adminForms: jest.fn(() =>
      fail
        ? throwError(() => ({ status: 500 }))
        : of([documentForm(), documentForm({ id: 'f-2', active: false, edition: '' })]),
    ),
    assignments: jest.fn(() =>
      of([
        documentAssignment(),
        documentAssignment({
          typeId: 't-2',
          kind: 'protocol',
          name: null,
          key: null,
          edition: null,
        }),
        documentAssignment({ typeId: 't-3', kind: 'plan', name: null, edition: null, title: null }),
        documentAssignment({ typeId: 't-4', name: null }),
      ]),
    ),
  };
  const view = await render(DocumentsAdminComponent, {
    inputs: { part },
    providers: [provideRouter([]), { provide: DocumentsApiService, useValue: api }],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  const router = view.fixture.debugElement.injector.get(Router);
  jest.spyOn(router, 'navigate').mockResolvedValue(true);
  return { ...view, cmp, api, router };
}

describe('DocumentsAdminComponent (spec 003911)', () => {
  it('lists the forms as link rows without a heading, then the row that adds a form', async () => {
    const { cmp, container } = await setup();
    expect(cmp.state()).toEqual({ state: 'ready' });
    expect(container.querySelector('h1')?.textContent?.trim()).toBe('Formulare');
    const [forms, add, ...rest] = cmp.groups();
    expect(rest).toEqual([]);
    expect(forms.label).toBeUndefined();
    expect(add).toEqual({ key: 'add', rows: [] });
    expect(forms.rows.map((r: { label: string; meta: string }) => [r.label, r.meta])).toEqual([
      ['Ausgabe Handkasse', 'VS-FIN-KAS-01 · 2026-12.1'],
      ['Ausgabe Handkasse', 'VS-FIN-KAS-01 · Inaktiv'],
    ]);
    expect(forms.rows[0].link).toEqual({ commands: ['/admin/documents/forms', 'f-1'] });
  });

  it('shows only the row that adds a form while there is no form', async () => {
    const { cmp } = await setup();
    cmp.forms.set([]);
    expect(cmp.groups()).toEqual([{ key: 'add', rows: [] }]);
  });

  it('lists the assignments as link rows without a heading on their own page', async () => {
    const { cmp, container } = await setup(false, 'assignments');
    expect(container.querySelector('h1')?.textContent?.trim()).toBe('Zuordnungen');
    expect(container.querySelector('[data-testid="da-add"]')).toBeNull();
    const [assignments, ...rest] = cmp.groups();
    expect(rest).toEqual([]);
    expect(assignments.label).toBeUndefined();
    expect(assignments.rows.map((r: { label: string; meta: string }) => [r.label, r.meta])).toEqual(
      [
        ['Förderantrag', 'Förderantrag (VS-ANT-FOE-01) · 2026-12.1'],
        ['Protokoll', 'Nicht zugeordnet'],
        ['Haushaltsplan', 'VS-ANT-FOE-01'],
        ['', 'Förderantrag (VS-ANT-FOE-01) · 2026-12.1'],
      ],
    );
    expect(assignments.rows[1].link).toEqual({ commands: ['/admin/documents/assignments', 't-2'] });
  });

  it('opens a new form', async () => {
    const { cmp, router } = await setup();
    cmp.add();
    expect(router.navigate).toHaveBeenCalledWith(['/admin/documents/forms/new']);
  });

  it('shows the loading and the error state and reads again', async () => {
    const { cmp, api } = await setup(true);
    const state = cmp.state();
    expect(state).toMatchObject({
      state: 'error',
      message: 'Die Dokumentvorlagen konnten nicht geladen werden.',
    });
    api.adminForms.mockReturnValueOnce(of([]));
    state.retry();
    expect(cmp.state()).toEqual({ state: 'ready' });
    cmp.forms.set(null);
    expect(cmp.state()).toEqual({ state: 'loading' });
    expect(cmp.groups()).toEqual([{ key: 'add', rows: [] }]);
  });

  it('reads no assignment rows while they load', async () => {
    const { cmp } = await setup(false, 'assignments');
    cmp.assignments.set(null);
    expect(cmp.groups()[0].rows).toEqual([]);
  });
});
