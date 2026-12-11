import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { NO_ORDER_LIST, order } from '../../../testing/order-fixtures';
import { USE_MOCK_API } from './api.config';
import { OrdersApiService } from './orders.service';

describe('OrdersApiService', () => {
  let svc: OrdersApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: USE_MOCK_API, useValue: false }],
    });
    svc = TestBed.inject(OrdersApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('reads the Bestellungen of an Antrag', () => {
    const got = jest.fn();
    svc.list('a-1').subscribe(got);
    const req = http.expectOne('/api/applications/a-1/orders');
    expect(req.request.method).toBe('GET');
    req.flush(NO_ORDER_LIST);
    expect(got).toHaveBeenCalledWith(NO_ORDER_LIST);
  });

  it('creates, changes with the version, sets the status and deletes', () => {
    svc.create('a-1', { title: 'Beamer' }).subscribe();
    const create = http.expectOne('/api/applications/a-1/orders');
    expect(create.request.method).toBe('POST');
    expect(create.request.body).toEqual({ title: 'Beamer' });
    create.flush(order());

    svc.create(null, { title: 'Altkauf' }).subscribe();
    const free = http.expectOne('/api/orders');
    expect(free.request.method).toBe('POST');
    free.flush(order());

    svc.update('o-1', 3, { note: 'x' }).subscribe();
    const update = http.expectOne('/api/orders/o-1');
    expect(update.request.method).toBe('PATCH');
    expect(update.request.body).toEqual({ note: 'x', version: 3 });
    update.flush(order());

    svc.setStatus('o-1', 'ordered', 3).subscribe();
    const status = http.expectOne('/api/orders/o-1/status');
    expect(status.request.body).toEqual({ status: 'ordered', version: 3 });
    status.flush(order());

    svc.remove('o-1').subscribe();
    const remove = http.expectOne('/api/orders/o-1');
    expect(remove.request.method).toBe('DELETE');
    remove.flush(null);
  });

  /** (spec 002871) */
  it('reads, uploads and deletes the files of a Bestellung', () => {
    const wire = { id: 'f-1', filename: 'a.pdf', mime: 'application/pdf', size: 10, scanned: true, scanResult: 'clean' };
    const listed = jest.fn();
    svc.files('o-1').subscribe(listed);
    http.expectOne('/api/orders/o-1/attachments').flush([wire]);
    expect(listed.mock.calls[0][0][0]).toMatchObject({ id: 'f-1', filename: 'a.pdf' });

    const uploaded = jest.fn();
    svc.uploadFile('o-1', new File(['x'], 'a.pdf')).subscribe(uploaded);
    const upload = http.expectOne('/api/orders/o-1/attachments');
    expect(upload.request.method).toBe('POST');
    expect((upload.request.body as FormData).get('file')).toBeInstanceOf(File);
    upload.flush(wire);
    expect(uploaded.mock.calls[0][0]).toMatchObject({ id: 'f-1' });

    svc.removeFile('o-1', 'f-1').subscribe();
    const remove = http.expectOne('/api/orders/o-1/attachments/f-1');
    expect(remove.request.method).toBe('DELETE');
    remove.flush(null);
  });

  /** (spec 002873) + (spec 002877) */
  it('reads one Bestellung, sets its invoice and reads the Bestellungen of an invoice', () => {
    svc.get('o-1').subscribe();
    const one = http.expectOne('/api/orders/o-1');
    expect(one.request.method).toBe('GET');
    one.flush(order());

    svc.setInvoice('o-1', null, 2).subscribe();
    const put = http.expectOne('/api/orders/o-1/invoice');
    expect(put.request.method).toBe('PUT');
    expect(put.request.body).toEqual({ invoiceId: null, version: 2 });
    put.flush(order());

    const got = jest.fn();
    svc.ofInvoice('i-1').subscribe(got);
    http.expectOne('/api/invoices/i-1/orders').flush({ items: [], total: '0' });
    expect(got).toHaveBeenCalledWith({ items: [], total: '0' });
  });

  /** (spec 002883), 003440, 003441, 002937, 002886: the list, the Anträge of the form, the export. */
  it('reads a page of the Bestellungen, the Anträge of the form, the export and the bookings', () => {
    svc.page({ status: ['planned', 'ordered'], billing: 'unbooked', q: 'Beamer', limit: 50, offset: 0 }).subscribe();
    const page = http.expectOne((r) => r.url === '/api/orders');
    expect(page.request.params.getAll('status')).toEqual(['planned', 'ordered']);
    expect(page.request.params.get('billing')).toBe('unbooked');
    expect(page.request.params.get('q')).toBe('Beamer');
    expect(page.request.params.get('limit')).toBe('50');
    page.flush({ items: [], total: 0 });
    svc.page().subscribe();
    http.expectOne('/api/orders').flush({ items: [], total: 0 });

    svc.applications({ gremium: 'g-1', status: ['planned'], billing: 'booked' }).subscribe();
    const offered = http.expectOne((r) => r.url === '/api/orders/applications');
    expect(offered.request.params.get('gremium')).toBe('g-1');
    expect(offered.request.params.has('status')).toBe(false);
    expect(offered.request.params.has('billing')).toBe(false);
    offered.flush({ items: [], total: 0 });

    const got = jest.fn();
    svc.exportXlsx({ kind: 'outlay', limit: 50, offset: 50 }).subscribe(got);
    const file = http.expectOne((r) => r.url === '/api/orders/export.xlsx');
    expect(file.request.responseType).toBe('blob');
    expect(file.request.params.get('kind')).toBe('outlay');
    expect(file.request.params.has('limit')).toBe(false);
    expect(file.request.params.has('offset')).toBe(false);
    file.flush(new Blob(['x']));
    expect(got.mock.calls[0][0]).toBeInstanceOf(Blob);
    svc.exportXlsx().subscribe();
    http.expectOne('/api/orders/export.xlsx').flush(new Blob(['x']));

    svc.bookings('o-1').subscribe();
    http.expectOne('/api/orders/o-1/bookings').flush([]);
  });
});
