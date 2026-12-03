import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { FeatureService } from '@core/features/feature.service';
import { NEXTCLOUD_CONFIGURED, NextcloudService, type NextcloudAccount } from './nextcloud.service';

const ROW: NextcloudAccount = {
  cloudKey: 'stupa',
  cloudName: 'StuPa-Cloud',
  cloudUrl: 'https://cloud.example.org',
  linked: true,
  userId: 'bea',
  displayName: 'Bea',
  reconnect: false,
};

describe('NextcloudService', () => {
  let http: HttpTestingController;
  let on: boolean;

  beforeEach(() => {
    on = true;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: FeatureService, useValue: { isOn: () => on } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  const flushMicrotasks = () => new Promise<void>((r) => queueMicrotask(r));

  it('reads the clouds once and tells a linked account and an allowed cloud (spec 003254, 003259)', async () => {
    const s = TestBed.inject(NextcloudService);
    expect(s.linked()).toBe(false);
    await flushMicrotasks();
    http.expectOne({ method: 'GET', url: '/api/nextcloud/accounts' }).flush([ROW]);
    expect(s.linked()).toBe(true);
    expect(TestBed.inject(NEXTCLOUD_CONFIGURED)()).toBe(true);
    expect(s.configured()).toBe(true);
  });

  it('counts an account that needs a new connection as not linked', async () => {
    const s = TestBed.inject(NextcloudService);
    s.load().subscribe();
    http.expectOne('/api/nextcloud/accounts').flush([{ ...ROW, reconnect: true }]);
    expect(s.linked()).toBe(false);
    expect(s.configured()).toBe(true);
  });

  it('asks nothing while the feature is off (spec 003253)', async () => {
    on = false;
    const s = TestBed.inject(NextcloudService);
    expect(s.configured()).toBe(false);
    await flushMicrotasks();
    http.expectNone('/api/nextcloud/accounts');
  });

  it('gives no cloud when the list fails', () => {
    const s = TestBed.inject(NextcloudService);
    let rows: readonly NextcloudAccount[] | undefined;
    s.load().subscribe((r) => (rows = r));
    http.expectOne('/api/nextcloud/accounts').flush(null, { status: 500, statusText: 'x' });
    expect(rows).toEqual([]);
  });

  it('starts the grant and unlinks an account', () => {
    const s = TestBed.inject(NextcloudService);
    let url = '';
    s.connect('stupa').subscribe((u) => (url = u));
    http
      .expectOne({ method: 'POST', url: '/api/nextcloud/accounts/stupa/connect' })
      .flush({ authorizeUrl: 'https://cloud.example.org/x' });
    expect(url).toBe('https://cloud.example.org/x');
    s.unlink('stupa').subscribe();
    http.expectOne({ method: 'DELETE', url: '/api/nextcloud/accounts/stupa' }).flush(null);
  });
});
