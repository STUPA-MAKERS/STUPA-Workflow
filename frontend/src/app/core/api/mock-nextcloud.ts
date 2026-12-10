import type { HttpRequest } from '@angular/common/http';
import type { NextcloudAccount } from './nextcloud.service';
import type { LinkRow, LinksOut, TodoLinkTarget } from './todos.service';

/** The clouds of the mock: one linked, one not linked, one that wants a new connection. */
export const MOCK_NEXTCLOUD_ACCOUNTS: readonly NextcloudAccount[] = [
  {
    cloudKey: 'stupa',
    cloudName: 'StuPa-Cloud',
    cloudUrl: 'https://cloud.example.org',
    linked: true,
    userId: 'mmuster',
    displayName: 'Max Muster',
    reconnect: false,
  },
  {
    cloudKey: 'asta',
    cloudName: 'AStA-Cloud',
    cloudUrl: 'https://asta.example.org',
    linked: false,
    userId: null,
    displayName: null,
    reconnect: false,
  },
  {
    cloudKey: 'hs',
    cloudName: 'Hochschul-Cloud',
    cloudUrl: 'https://hs.example.org',
    linked: true,
    userId: 'mmuster',
    displayName: 'Max Muster',
    reconnect: true,
  },
];

const FILES: readonly TodoLinkTarget[] = [
  { kind: 'nextcloud', targetId: 'nc000000-0000-0000-0000-000000000001', title: 'Angebot Bühnentechnik.pdf', detail: { contentType: 'application/pdf', folder: false } },
  { kind: 'nextcloud', targetId: 'nc000000-0000-0000-0000-000000000002', title: 'Kostenplan Sommerfest.xlsx', detail: { contentType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', folder: false } },
  { kind: 'nextcloud', targetId: 'nc000000-0000-0000-0000-000000000003', title: 'Sommerfest 2026', detail: { contentType: null, folder: true } },
];

function row(file: TodoLinkTarget, extra: Partial<LinkRow> = {}): LinkRow {
  return {
    id: `l-${file.targetId}`,
    kind: 'nextcloud',
    targetId: file.targetId,
    accessible: true,
    title: file.title,
    url: `https://cloud.example.org/f/${file.targetId.slice(-4)}`,
    detail: file.detail,
    card: null,
    removable: true,
    createdAt: '2026-12-01T10:00:00Z',
    ...extra,
  };
}

/** The links of a demo Antrag: two Nextcloud files, one of a cloud that does not answer, and a web link. */
const MOCK_LINKS_OUT: LinksOut = {
  canLink: true,
  links: [
    row(FILES[0]),
    row(FILES[2], { id: 'l-nc-down', targetId: 'nc000000-0000-0000-0000-000000000009', accessible: false, title: null, url: null, detail: null, unavailable: true }),
    row(FILES[0], {
      id: 'l-web-1',
      kind: 'url',
      targetId: 'we000000-0000-0000-0000-000000000001',
      title: 'Angebotsseite Bühnentechnik',
      url: 'https://shop.example.org/buehne/angebot',
      detail: { address: 'https://shop.example.org/buehne/angebot' },
    }),
  ],
};

/** The answers of the Nextcloud integration and of the link search of the kind `nextcloud`. */
export function mockNextcloudBody(req: HttpRequest<unknown>, p: string): unknown {
  if (req.method !== 'GET') return undefined;
  if (p.endsWith('/nextcloud/accounts')) return MOCK_NEXTCLOUD_ACCOUNTS;
  if (p.endsWith('/api/links/targets') && req.params.get('kind') === 'nextcloud') {
    const q = (req.params.get('q') ?? '').toLocaleLowerCase();
    return FILES.filter((f) => f.title.toLocaleLowerCase().includes(q));
  }
  if (p.endsWith('/api/links') && req.params.get('kind') === 'application') return MOCK_LINKS_OUT;
  return undefined;
}
