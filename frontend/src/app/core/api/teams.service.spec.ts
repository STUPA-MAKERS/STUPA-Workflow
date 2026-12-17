import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SKIP_LOADING } from '@stupa-makers/ui-kit';
import { USE_MOCK_API } from './api.config';
import { TeamsApiService } from './teams.service';

describe('TeamsApiService', () => {
  let api: TeamsApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: false },
      ],
    });
    api = TestBed.inject(TeamsApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists the teams without the global overlay', () => {
    let rows: unknown;
    api.list().subscribe((r) => (rows = r));
    const req = http.expectOne('/api/teams');
    expect(req.request.context.get(SKIP_LOADING)).toBe(true);
    req.flush([]);
    expect(rows).toEqual([]);
  });

  it('lists the archived teams', () => {
    api.list(true).subscribe();
    http.expectOne('/api/teams?archived=true').flush([]);
  });

  it('reads one team', () => {
    api.detail('t-1').subscribe();
    const req = http.expectOne('/api/teams/t-1');
    expect(req.request.method).toBe('GET');
    req.flush({ team: {}, members: [], subTeams: [] });
  });

  it('sends the writes of a team', () => {
    api.create({ name: 'Ersti', parentId: null }).subscribe();
    expect(http.expectOne({ method: 'POST', url: '/api/teams' }).request.body).toEqual({
      name: 'Ersti',
      parentId: null,
    });
    api.patch('t-1', { name: 'Neu' }).subscribe();
    expect(http.expectOne({ method: 'PATCH', url: '/api/teams/t-1' }).request.body).toEqual({
      name: 'Neu',
    });
    api.remove('t-1').subscribe();
    http.expectOne({ method: 'DELETE', url: '/api/teams/t-1' }).flush(null);
  });

  it('archives and restores a team', () => {
    api.archive('t-1').subscribe();
    expect(http.expectOne({ method: 'POST', url: '/api/teams/t-1/archive' }).request.body).toEqual(
      {},
    );
    api.unarchive('t-1').subscribe();
    http.expectOne({ method: 'DELETE', url: '/api/teams/t-1/archive' }).flush({});
  });

  it('reads and writes the meeting settings without the global overlay on reads', () => {
    api.meetingSettings('t-1').subscribe();
    const read = http.expectOne({ method: 'GET', url: '/api/teams/t-1/meeting-settings' });
    expect(read.request.context.get(SKIP_LOADING)).toBe(true);
    read.flush({});
    api.patchMeetingSettings('t-1', { quorumPercent: 50 }).subscribe();
    expect(
      http.expectOne({ method: 'PATCH', url: '/api/teams/t-1/meeting-settings' }).request.body,
    ).toEqual({
      quorumPercent: 50,
    });
  });

  it('reads the public preview and the extra protocol recipients', () => {
    api.publicPreview('t-1').subscribe();
    const preview = http.expectOne({ method: 'GET', url: '/api/teams/t-1/public-preview' });
    expect(preview.request.context.get(SKIP_LOADING)).toBe(true);
    preview.flush({ finalCount: 0, missingCount: 0 });
    api.mailRecipients('t-1').subscribe();
    const recipients = http.expectOne({ method: 'GET', url: '/api/teams/t-1/mail-recipients' });
    expect(recipients.request.context.get(SKIP_LOADING)).toBe(true);
    recipients.flush({ recipients: [] });
    api.saveMailRecipients('t-1', { recipients: ['a@example.org'] }).subscribe();
    expect(
      http.expectOne({ method: 'PUT', url: '/api/teams/t-1/mail-recipients' }).request.body,
    ).toEqual({
      recipients: ['a@example.org'],
    });
  });
});
