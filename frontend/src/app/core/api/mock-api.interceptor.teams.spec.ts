import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { USE_MOCK_API } from './api.config';
import { mockApiInterceptor, mockPaperlessCopy, mockPaperlessSearch } from './mock-api.interceptor';
import { resetMockTeams } from './mock-teams';

describe('mockApiInterceptor — teams and lazy routes', () => {
  let http: HttpClient;

  beforeEach(() => {
    resetMockTeams();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([mockApiInterceptor])),
        provideHttpClientTesting(),
        { provide: USE_MOCK_API, useValue: true },
      ],
    });
    http = TestBed.inject(HttpClient);
  });

  it('answers a refused team route as problem+json', async () => {
    await expect(firstValueFrom(http.get('/api/teams/unknown'))).rejects.toMatchObject({
      status: 404,
      error: { type: 'app://error/team_not_found', code: 'team_not_found', status: 404 },
    });
    await expect(
      firstValueFrom(http.delete('/api/teams/g0000000-0000-0000-0000-000000000000')),
    ).rejects.toMatchObject({ status: 409, error: { code: 'team_is_root' } });
  });

  it('answers 404 for a method that the account and calendar mocks do not serve', async () => {
    await expect(firstValueFrom(http.delete('/api/mcp/config'))).rejects.toMatchObject({
      status: 404,
    });
    await expect(firstValueFrom(http.delete('/api/calendar/search'))).rejects.toMatchObject({
      status: 404,
    });
  });

  it('searches and copies the mock Paperless documents', () => {
    expect(mockPaperlessSearch('  MIETVERTRAG ').map((h) => h.documentId)).toEqual([415]);
    expect(mockPaperlessCopy({ documentId: 415 }).name).toBe('Mietvertrag Lastenrad.pdf');
    expect(mockPaperlessCopy(null).name).toBe('Dokument.pdf');
  });
});
