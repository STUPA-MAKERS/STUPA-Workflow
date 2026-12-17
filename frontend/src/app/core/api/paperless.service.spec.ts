import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SKIP_LOADING } from '@stupa-makers/ui-kit';
import { AuthService } from '@core/auth/auth.service';
import { FeatureService } from '@core/features/feature.service';
import { PaperlessService } from './paperless.service';

/** (spec 002512, 002762): the state of the insert and of the links. */
describe('PaperlessService', () => {
  let http: HttpTestingController;
  let allowed: boolean;

  beforeEach(() => {
    allowed = true;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: { can: (p: string) => allowed && p === 'org.integration.paperless.use' } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('reads the state without the loading bar, and the links follow the server', () => {
    const api = TestBed.inject(PaperlessService);
    let links: boolean | undefined;
    api.linksOn().subscribe((v) => (links = v));
    const req = http.expectOne({ method: 'GET', url: '/api/paperless/insert' });
    expect(req.request.context.get(SKIP_LOADING)).toBe(true);
    req.flush({ enabled: false, linkEnabled: true });
    expect(links).toBe(true);
  });

  /** (spec 002762): the feature switch. */
  it('asks nothing while the feature is off', () => {
    TestBed.inject(FeatureService).apply({ paperless: false });
    const api = TestBed.inject(PaperlessService);
    let insert: boolean | undefined;
    let links: boolean | undefined;
    api.insertOn().subscribe((v) => (insert = v));
    api.linksOn().subscribe((v) => (links = v));
    expect([api.canUse(), insert, links]).toEqual([false, false, false]);
    TestBed.inject(FeatureService).apply({});
    expect(api.canUse()).toBe(true);
  });

  /** (spec 002512), 002527: the state of the insert, read once. */
  it('reads once whether the insert is on, and not at all without the right', () => {
    const api = TestBed.inject(PaperlessService);
    const seen: boolean[] = [];
    api.insertOn().subscribe((v) => seen.push(v));
    api.insertOn().subscribe((v) => seen.push(v));
    http.expectOne('/api/paperless/insert').flush({ enabled: true });
    expect(seen).toEqual([true, true]);

    allowed = false;
    api.insertOn().subscribe((v) => seen.push(v));
    expect(seen).toEqual([true, true, false]);
  });

  it('counts the insert as off after an error', () => {
    let on: boolean | undefined;
    TestBed.inject(PaperlessService)
      .insertOn()
      .subscribe((v) => (on = v));
    http.expectOne('/api/paperless/insert').flush(null, { status: 500, statusText: 'x' });
    expect(on).toBe(false);
  });

  /** (spec 002534), 002528: the search and the copy. */
  it('searches Paperless and copies a document into the protocol of a Sitzung', () => {
    const api = TestBed.inject(PaperlessService);
    api.search('beamer').subscribe();
    const search = http.expectOne((r) => r.url === '/api/paperless/search');
    expect(search.request.params.get('q')).toBe('beamer');
    search.flush([]);

    let name: string | undefined;
    api.insert('m1', 418).subscribe((copy) => (name = copy.name));
    const insert = http.expectOne({ method: 'POST', url: '/api/meetings/m1/documents/paperless' });
    expect(insert.request.body).toEqual({ documentId: 418 });
    insert.flush({ name: 'Angebot.pdf', url: '/api/media/documents/d1' });
    expect(name).toBe('Angebot.pdf');
  });
});
