import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { documentItem } from '../../../testing/document-fixtures';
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

  it('reads the list, one document, its versions and the catalog', () => {
    svc.page('unassigned', 50, 50).subscribe();
    http.expectOne('/api/documents?segment=unassigned&offset=50&limit=50').flush({ items: [], total: 0 });
    svc.page('all').subscribe();
    http.expectOne('/api/documents?segment=all&offset=0&limit=50').flush({ items: [], total: 0 });
    svc.page('all', 0, 50, ' Kasse ').subscribe();
    http.expectOne('/api/documents?segment=all&offset=0&limit=50&q=Kasse').flush({ items: [], total: 0 });
    svc.get('D-1').subscribe();
    http.expectOne('/api/documents/D-1').flush(documentItem());
    svc.versions('d-1').subscribe();
    http.expectOne('/api/documents/d-1/versions').flush([]);
    svc.catalog().subscribe();
    http.expectOne('/api/documents/catalog').flush({ types: [], fallbackSchema: null });
    svc.pdf('d-1', 2).subscribe();
    http.expectOne('/api/documents/d-1/pdf?version=2').flush(new Blob(['x']));
    svc.pdf('d-1').subscribe();
    http.expectOne('/api/documents/d-1/pdf').flush(new Blob(['x']));
  });

  it('builds the address of a PDF', () => {
    expect(svc.pdfUrl('d-1')).toBe('/api/documents/d-1/pdf');
    expect(svc.pdfUrl('d-1', 2, true)).toBe('/api/documents/d-1/pdf?version=2&inline=true');
    expect(svc.pdfUrl('d-1', undefined, true)).toBe('/api/documents/d-1/pdf?inline=true');
  });

  it('makes, uploads, restores, changes and deletes', () => {
    svc.create({ type: 'T', edition: 'E', data: {} }).subscribe();
    const create = http.expectOne('/api/documents');
    expect(create.request.method).toBe('POST');
    create.flush(documentItem());
    const file = new File(['%PDF'], 'scan.pdf', { type: 'application/pdf' });
    svc.upload(file).subscribe();
    const upload = http.expectOne('/api/documents/upload');
    expect((upload.request.body as FormData).get('file')).toBeInstanceOf(File);
    upload.flush({ document: documentItem(), created: false });
    svc.restore('d-1', 1).subscribe();
    expect(http.expectOne('/api/documents/d-1/versions/1/restore').request.method).toBe('POST');
    svc.update('d-1', { title: 'Neu' }).subscribe();
    expect(http.expectOne('/api/documents/d-1').request.method).toBe('PATCH');
    svc.remove('d-1').subscribe();
    expect(http.expectOne('/api/documents/d-1').request.method).toBe('DELETE');
  });

  it('reads the prefill and writes the mappings', () => {
    svc.prefill('a-1', 'T', 'E').subscribe();
    http.expectOne('/api/applications/a-1/documents/prefill?type=T&edition=E').flush({ type: 'T', edition: 'E', data: {} });
    svc.mappings().subscribe();
    http.expectOne('/api/admin/documents/mappings').flush([]);
    svc.putTypeMapping({ type: 'T', edition: 'E', fields: {} }).subscribe();
    const type = http.expectOne('/api/admin/documents/mappings/types');
    expect(type.request.body).toEqual({ type: 'T', edition: 'E', fields: {}, sourceKind: 'application' });
    type.flush({});
    svc.putFormMapping('at-1', { type: 'T', edition: 'E', fields: {} }).subscribe();
    expect(http.expectOne('/api/admin/documents/mappings/forms/at-1').request.method).toBe('PUT');
    svc.removeMapping('m-1').subscribe();
    expect(http.expectOne('/api/admin/documents/mappings/m-1').request.method).toBe('DELETE');
  });
});
