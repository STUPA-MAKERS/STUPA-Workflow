import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { KEYS } from './kit-core';
import { kitNamesInterceptor } from './kit-names.interceptor';

describe('kitNamesInterceptor', () => {
  let http: HttpClient;
  let ctl: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([kitNamesInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    ctl = TestBed.inject(HttpTestingController);
  });

  afterEach(() => ctl.verify());

  it('adds the kit name next to the app name of a JSON answer', () => {
    let got: Record<string, unknown> | undefined;
    http.get<Record<string, unknown>>('/api/x').subscribe((b) => (got = b));
    ctl.expectOne('/api/x').flush({ teamId: 't-1', other: 1 });
    expect(got).toEqual({ teamId: 't-1', [KEYS['teamId']]: 't-1', other: 1 });
  });

  it('sends no name of the kit in a request body (spec 003702)', () => {
    const state = { key: 'v', config: { teamId: 'B', [KEYS['teamId']!]: 'A' } };
    http.post('/api/x', { states: [state], [KEYS['teamName']!]: 'old' }).subscribe();
    const req = ctl.expectOne('/api/x');
    expect(req.request.body).toEqual({ states: [{ key: 'v', config: { teamId: 'B' } }] });
    req.flush(null);
  });

  it('leaves a body that is no JSON object as it is', () => {
    const form = new FormData();
    http.post('/api/upload', form).subscribe();
    const req = ctl.expectOne('/api/upload');
    expect(req.request.body).toBe(form);
    req.flush(null);
  });

  it('leaves an empty and a text answer as they are', () => {
    let empty: unknown = 'unset';
    http.delete('/api/y').subscribe((b) => (empty = b));
    ctl.expectOne('/api/y').flush(null);
    expect(empty).toBeNull();
    let text: unknown;
    http.get('/api/z', { responseType: 'text' }).subscribe((b) => (text = b));
    ctl.expectOne('/api/z').flush('plain');
    expect(text).toBe('plain');
  });
});
