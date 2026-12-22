import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { routes } from '../../../app.routes';
import staffRoutes from '../staff/staff-admin.routes';
import { ADMIN_PAGES } from './admin-pages';

/**
 * The paths below `/admin` in `app.routes.ts`: the children of the list page and any page
 * beside it. The pages of the section "Personal" load as one part of their own (spec 003905).
 */
function adminChildPaths(): readonly string[] {
  const shell = routes.find((r) => r.children?.some((c) => c.path === 'admin'));
  const siblings = shell?.children ?? routes;
  const admin = siblings.find((r) => r.path === 'admin');
  const editors = siblings
    .map((r) => r.path ?? '')
    .filter((p) => p.startsWith('admin/'))
    .map((p) => p.slice('admin/'.length));
  return [
    ...(admin?.children ?? []).map((c) => c.path ?? ''),
    ...staffRoutes.map((c) => c.path ?? ''),
    ...editors,
  ];
}

/**
 * Routes that show the component of another admin page, or a part that several pages share.
 * `texts` shows the branding editor. The pages of the section "Personal" share the folder `staff`.
 */
const SHARED_FOLDERS: Readonly<Record<string, readonly string[]>> = {
  admin: ['admin-list'],
  texts: ['branding'],
  'order-statuses': ['statuses'],
  'event-statuses': ['statuses'],
  employments: ['staff'],
};

describe('adminEditors', () => {
  it('opens the form editor and the flow editor in the pane of the list page (spec 003170)', () => {
    const shell = routes.find((r) => r.children?.some((c) => c.path === 'admin'));
    const siblings = shell?.children ?? routes;
    const admin = siblings.find((r) => r.path === 'admin');
    const children = (admin?.children ?? []).map((c) => c.path);
    expect(children).toEqual(expect.arrayContaining(['forms/:id', 'flow']));
    expect(siblings.map((r) => r.path).filter((p) => p?.startsWith('admin/'))).toEqual([]);
  });
});

describe('ADMIN_PAGES', () => {
  it('links every entry to a route below /admin, so no menu entry opens an empty page', () => {
    const paths = adminChildPaths();
    expect(paths.length).toBeGreaterThan(0);
    for (const page of ADMIN_PAGES) {
      expect([page.link, paths.includes(page.link)]).toEqual([page.link, true]);
    }
  });

  it('has no route and no entry for the group mappings and for the roles page of a team (spec 003528)', () => {
    const paths = adminChildPaths();
    expect(paths).not.toContain('group-mappings');
    expect(paths.filter((p) => /^teams\/[^/]+\/roles$/.test(p))).toEqual([]);
    expect(ADMIN_PAGES.map((p) => p.link)).not.toContain('group-mappings');
    expect(paths).toEqual(expect.arrayContaining(['roles', 'delegations']));
    expect(ADMIN_PAGES.map((p) => p.link)).toContain('delegations');
  });

  it('links the teams page with the English path (spec 000591)', () => {
    expect(ADMIN_PAGES.map((p) => p.link)).toContain('teams');
  });

  it('gives every entry its own icon (spec 000638)', () => {
    const icons = ADMIN_PAGES.map((p) => p.icon);
    expect(icons.filter((icon, i) => icons.indexOf(icon) !== i)).toEqual([]);
  });

  it('keeps the component of an admin route in the folder of its route segment (spec 000639)', () => {
    const source = readFileSync(join(__dirname, '../../../app.routes.ts'), 'utf8');
    const admin = source.slice(source.indexOf("path: 'admin',"), source.indexOf("path: 'oauth/consent'"));
    // Each child route: its path, then the first lazy import after it.
    const pairs = [...admin.matchAll(/path: '([a-z-]+)[^']*',(?:(?!path: ')[\s\S])*?import\('\.\/pages\/admin\/([a-z-]+)\//g)].map(
      (m) => [m[1], m[2]],
    );
    expect(pairs.length).toBeGreaterThan(15);
    expect(pairs.filter(([segment, folder]) => segment !== folder && !SHARED_FOLDERS[segment]?.includes(folder))).toEqual([]);
  });
});
