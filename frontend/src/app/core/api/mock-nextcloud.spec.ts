import { HttpParams, HttpRequest } from '@angular/common/http';
import { MOCK_NEXTCLOUD_ACCOUNTS, mockNextcloudBody } from './mock-nextcloud';

function get(url: string, params: Record<string, string> = {}): HttpRequest<unknown> {
  return new HttpRequest('GET', url, { params: new HttpParams({ fromObject: params }) });
}

describe('mockNextcloudBody', () => {
  it('answers the accounts, the file search and the links of a demo Antrag', () => {
    expect(mockNextcloudBody(get('/api/nextcloud/accounts'), '/api/nextcloud/accounts')).toBe(MOCK_NEXTCLOUD_ACCOUNTS);
    const all = mockNextcloudBody(get('/api/links/targets', { kind: 'nextcloud' }), '/api/links/targets');
    expect(all).toHaveLength(3);
    const found = mockNextcloudBody(get('/api/links/targets', { kind: 'nextcloud', q: 'KOSTEN' }), '/api/links/targets');
    expect(found).toEqual([expect.objectContaining({ title: 'Kostenplan Sommerfest.xlsx' })]);
    const links = mockNextcloudBody(get('/api/links', { kind: 'application' }), '/api/links') as { links: unknown[] };
    expect(links.links).toHaveLength(2);
  });

  it('leaves every other call to the rest of the mock', () => {
    const post = new HttpRequest('POST', '/api/nextcloud/accounts', null);
    expect(mockNextcloudBody(post, '/api/nextcloud/accounts')).toBeUndefined();
    expect(mockNextcloudBody(get('/api/links/targets', { kind: 'todo' }), '/api/links/targets')).toBeUndefined();
    expect(mockNextcloudBody(get('/api/links', { kind: 'todo' }), '/api/links')).toBeUndefined();
    expect(mockNextcloudBody(get('/api/events'), '/api/events')).toBeUndefined();
  });
});
