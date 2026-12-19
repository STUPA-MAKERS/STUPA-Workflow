/**
 * The frontend calls only routes that the backend has (spec 003074, 003585). The mock API
 * and the unit tests answer any path, so a route that the backend removed stays unseen
 * until a page fails in production. jsdom sends nothing, so this spec reads the sources:
 *
 * - the routes of the backend from the routers below `backend/app` (the path of each
 *   `@<router>.<method>(...)` behind the `prefix` of its `APIRouter`, without the mount
 *   `/api`);
 * - the calls of the frontend from each template text that starts with the API base
 *   (`${this.base}/...`), with the method when the text is the first argument of
 *   `.get(`, `.post(`, `.put(`, `.patch(` or `.delete(`.
 *
 * A `{parameter}` and a `${value}` both read as `{}`. A call with a method must be a route
 * with that method. A text without a method (a base of a service, a helper that builds an
 * address) must be a route or the start of one. The mock files and the specs are not read.
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { MOCK_PERMISSIONS } from './pages/admin/admin.mock';

const APP = __dirname;
const BACKEND = join(APP, '..', '..', '..', 'backend', 'app');

function files(dir: string, ext: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === '__pycache__' ? [] : files(path, ext);
    return name.endsWith(ext) ? [path] : [];
  });
}

const norm = (path: string): string => path.replace(/\{[^}]*\}/g, '{}').replace(/\/$/, '');

/** Every `METHOD /path` that a router of the backend declares. */
function backendRoutes(): ReadonlySet<string> {
  return new Set(
    files(BACKEND, '.py').flatMap((file) => {
      const source = readFileSync(file, 'utf8');
      const prefixes = new Map(
        [...source.matchAll(/^(\w+)\s*=\s*APIRouter\(([\s\S]*?)\)\s*$/gm)].map(
          (m) => [m[1], /prefix\s*=\s*"([^"]*)"/.exec(m[2])?.[1] ?? ''] as const,
        ),
      );
      return [...source.matchAll(/^@(\w+)\.(get|post|put|patch|delete)\(\s*f?"([^"]*)"/gm)]
        .filter((m) => prefixes.has(m[1]))
        .map((m) => `${m[2].toUpperCase()} ${norm(prefixes.get(m[1]) + m[3]).replace(/^\/api(?=\/)/, '')}`);
    }),
  );
}

/** A template text with each `${...}` as `{}`, also one with braces inside. */
function holes(text: string): string {
  const step = (rest: string, depth: number, out: string): string => {
    if (!rest) return out;
    if (rest.startsWith('${')) return step(rest.slice(2), depth + 1, depth === 0 ? `${out}{}` : out);
    if (depth > 0 && rest[0] === '{') return step(rest.slice(1), depth + 1, out);
    if (depth > 0 && rest[0] === '}') return step(rest.slice(1), depth - 1, out);
    return step(rest.slice(1), depth, depth === 0 ? out + rest[0] : out);
  };
  return step(text, 0, '');
}

interface Call {
  readonly file: string;
  readonly line: number;
  readonly method: string | null;
  readonly path: string;
}

const API_BASE = String.raw`\$\{(?:inject\(API_BASE_URL\)|apiBase|this\.api)\}`;
/** A field of a service that holds the API base with a path behind it: `base = `${...}/teams``. */
const SERVICE_BASE = new RegExp(String.raw`(\w+)\s*=\s*\`${API_BASE}(\/[^\`$]*)\``, 'g');
const TEXT = new RegExp(
  String.raw`\`(?:\$\{inject\(API_BASE_URL\)\}|\$\{(?:this\.)?(\w+)\})((?:\/[^\`]*)?)\``,
  'g',
);
const BASE_NAMES = new Set(['base', 'api', 'apiBase', 'baseUrl']);

/** Every API address that a source of the frontend builds. */
function frontendCalls(): readonly Call[] {
  return files(APP, '.ts')
    .filter((file) => !file.endsWith('.spec.ts') && !/[/\\]mock-|\.mock\.ts$/.test(file))
    .flatMap((file) => {
      const source = readFileSync(file, 'utf8');
      const bases = [...source.matchAll(SERVICE_BASE)].map((m) => ({
        name: m[1],
        at: m.index,
        path: m[2],
      }));
      return [...source.matchAll(TEXT)].flatMap((m) => {
        const name = m[1] as string | undefined;
        if (name !== undefined && !BASE_NAMES.has(name)) return [];
        const own = bases.filter((b) => b.name === name && b.at < m.index).at(-1);
        const path = norm(((own?.path ?? '') + holes(m[2])).split('?')[0]);
        if (!path) return [];
        const before = source.slice(Math.max(0, m.index - 80), m.index);
        const method = /\.(get|post|put|patch|delete)(?:<[^()]*>)?\(\s*$/.exec(before)?.[1];
        return [
          {
            file: relative(APP, file),
            line: source.slice(0, m.index).split('\n').length,
            method: method?.toUpperCase() ?? null,
            path,
          },
        ];
      });
    });
}

/**
 * The addresses whose last part is a value, so the text alone names no route. Each one
 * says which routes it stands for.
 */
const VALUE_TAILS: Readonly<Record<string, readonly string[]>> = {
  'POST /meetings/{}/guests/{}/{}': [
    'POST /meetings/{}/guests/{}/admit',
    'POST /meetings/{}/guests/{}/reject',
    'POST /meetings/{}/guests/{}/remove',
    'POST /meetings/{}/guests/{}/rename',
  ],
  'GET /todos/{}/boards': ['GET /todos/mine/boards', 'GET /todos/all/boards'],
  'POST /budgets/{}/fiscal-years/{}/{}': [
    'POST /budgets/{}/fiscal-years/{}/close',
    'POST /budgets/{}/fiscal-years/{}/reopen',
  ],
  '/documents/{}/pdf{}': ['GET /documents/{}/pdf'],
};

describe('apiRoutesContract', () => {
  const routes = backendRoutes();
  const paths = [...routes].map((r) => r.split(' ')[1]);
  const calls = frontendCalls();
  const key = (c: Call): string => (c.method ? `${c.method} ${c.path}` : c.path);

  it('finds the routers of the backend and the calls of the frontend', () => {
    expect(routes.size).toBeGreaterThan(400);
    expect(routes).toContain('GET /todos/boards');
    expect(routes).toContain('POST /roles/{}/memberships');
    expect(calls.length).toBeGreaterThan(400);
    expect(calls.filter((c) => c.method).length).toBeGreaterThan(400);
    expect(calls.map(key)).toContain('GET /teams/{}/meeting-settings');
  });

  it('calls no path that the backend does not have', () => {
    const known = (c: Call): boolean =>
      c.method
        ? routes.has(key(c))
        : paths.some((p) => p === c.path || p.startsWith(`${c.path}/`));
    const dead = calls
      .filter((c) => !(key(c) in VALUE_TAILS) && !known(c))
      .map((c) => `${key(c)}  (${c.file}:${c.line})`);
    expect(dead).toEqual([]);
  });

  it('names for each address with a value at its end routes that the backend has', () => {
    const built = new Set(calls.map(key));
    for (const [text, stands] of Object.entries(VALUE_TAILS)) {
      expect(built).toContain(text);
      for (const route of stands) expect(routes).toContain(route);
    }
  });

  /** The routes that this branch removed (spec 003585, 003524): a caller of one is a dead page. */
  it.each([
    'GET /admin/roles',
    'POST /admin/roles',
    'POST /delegations/substitutes',
    'DELETE /delegations/substitutes/{}',
    'GET /todos/boards/{}/entries',
    'POST /todos/boards/{}/archive',
    'POST /todos/boards/{}/restore',
    'DELETE /todos/boards/{}',
    'POST /todos/boards',
  ])('the backend has no route %s, and no source calls it', (route) => {
    expect(routes.has(route)).toBe(false);
    expect(calls.map(key)).not.toContain(route);
  });
});

/**
 * The mock catalogue of the permissions has the keys of the server (spec 003537). The
 * matrix of the team roles reads its columns from the catalogue, so a key that the mock
 * lacks is a column that the preview does not show.
 */
describe('permission catalogue', () => {
  const source = readFileSync(join(BACKEND, 'shared', 'permissions.py'), 'utf8');
  const tuple = (name: string): string[] =>
    [...(new RegExp(`^${name}: tuple\\[str, \\.\\.\\.\\] = \\(\\n([\\s\\S]*?)^\\)`, 'm').exec(source)?.[1] ?? '').matchAll(/"([a-z_.]+)"/g)].map((m) => m[1]);
  const team = tuple('TEAM_PERMISSIONS');
  const organisation = tuple('ORGANISATION_PERMISSIONS');

  it('reads both scopes from the server source', () => {
    expect(team).toContain('team.vote.substitute');
    expect(team).not.toContain('team.manage');
    expect(organisation).toContain('org.admin.role.manage');
  });

  it('is the mock catalogue, key for key', () => {
    expect([...MOCK_PERMISSIONS].sort()).toEqual([...team, ...organisation].sort());
  });
});
