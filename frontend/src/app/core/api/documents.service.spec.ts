import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  FORM_CONTENT,
  documentAssignment,
  documentForm,
  documentItem,
} from '../../../testing/document-fixtures';
import { USE_MOCK_API } from './api.config';
import { DocumentsApiService } from './documents.service';

describe('DocumentsApiService', () => {
  let svc: DocumentsApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: USE_MOCK_API, useValue: false }],
    });
    svc = TestBed.inject(DocumentsApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('reads the list, one document, its versions and the forms', () => {
    svc.page('forms', 50, 50).subscribe();
    http.expectOne('/api/documents?segment=forms&offset=50&limit=50').flush({ items: [], total: 0 });
    svc.page('all').subscribe();
    http.expectOne('/api/documents?segment=all&offset=0&limit=50').flush({ items: [], total: 0 });
    svc.page('all', 0, 50, ' Kasse ').subscribe();
    http.expectOne('/api/documents?segment=all&offset=0&limit=50&q=Kasse').flush({ items: [], total: 0 });
    svc.get('d-1').subscribe();
    http.expectOne('/api/documents/d-1').flush(documentItem());
    svc.versions('d-1').subscribe();
    http.expectOne('/api/documents/d-1/versions').flush([]);
    svc.forms().subscribe();
    http.expectOne('/api/documents/forms').flush([documentForm()]);
  });

  it('builds the address of a PDF', () => {
    expect(svc.pdfUrl('d-1')).toBe('/api/documents/d-1/pdf');
    expect(svc.pdfUrl('d-1', 2)).toBe('/api/documents/d-1/pdf?version=2');
    expect(svc.pdfUrl('d-1', undefined, true)).toBe('/api/documents/d-1/pdf?inline=true');
    expect(svc.pdfUrl('d-1', 2, true)).toBe('/api/documents/d-1/pdf?version=2&inline=true');
  });

  it('makes, prints, uploads, restores, renames and deletes', () => {
    const values = { sections: [], signatures: [] };
    svc.create('f-1', values).subscribe();
    const create = http.expectOne('/api/documents');
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({ formId: 'f-1', values });
    create.flush(documentItem());

    svc.printForHand('f-1', { sections: [], signatures: [] }).subscribe();
    const print = http.expectOne('/api/documents/forms/f-1/print');
    expect(print.request.method).toBe('POST');
    expect(print.request.responseType).toBe('blob');
    expect(print.request.body).toEqual({ values: { sections: [], signatures: [] } });
    print.flush(new Blob(['%PDF']));

    svc.upload([new File(['a'], 'a.png'), new File(['b'], 'b.png')]).subscribe();
    const upload = http.expectOne('/api/documents/upload');
    expect((upload.request.body as FormData).getAll('file')).toHaveLength(2);
    upload.flush({ document: documentItem(), created: true });

    svc.restore('d-1', 1).subscribe();
    expect(http.expectOne('/api/documents/d-1/versions/1/restore').request.method).toBe('POST');
    svc.rename('d-1', 'Neu').subscribe();
    const rename = http.expectOne('/api/documents/d-1');
    expect(rename.request.method).toBe('PATCH');
    expect(rename.request.body).toEqual({ title: 'Neu' });
    rename.flush(documentItem());
    svc.remove('d-1').subscribe();
    expect(http.expectOne('/api/documents/d-1').request.method).toBe('DELETE');
  });

  it('reads and saves the forms and the assignments of the Verwaltung', () => {
    const change = { key: 'K', edition: 'E', title: 'T', content: FORM_CONTENT };
    svc.adminForms().subscribe();
    http.expectOne('/api/admin/documents/forms').flush([documentForm()]);
    svc.adminForm('f-1').subscribe();
    http.expectOne('/api/admin/documents/forms/f-1').flush(documentForm());
    svc.createForm(change).subscribe();
    const create = http.expectOne('/api/admin/documents/forms');
    expect(create.request.method).toBe('POST');
    create.flush(documentForm());
    svc.saveForm('f-1', change).subscribe();
    const save = http.expectOne('/api/admin/documents/forms/f-1');
    expect(save.request.method).toBe('PUT');
    save.flush(documentForm());
    svc.setFormActive('f-1', false).subscribe();
    const active = http.expectOne('/api/admin/documents/forms/f-1/active');
    expect(active.request.body).toEqual({ active: false });
    active.flush(documentForm({ active: false }));
    svc.deleteForm('f-1').subscribe();
    expect(http.expectOne('/api/admin/documents/forms/f-1').request.method).toBe('DELETE');
    svc.assignments().subscribe();
    http.expectOne('/api/admin/documents/assignments').flush([documentAssignment()]);
    svc.saveAssignment('t-1', { key: null, edition: null, title: null }).subscribe();
    const assign = http.expectOne('/api/admin/documents/assignments/t-1');
    expect(assign.request.method).toBe('PUT');
    assign.flush(documentAssignment());
  });
});
