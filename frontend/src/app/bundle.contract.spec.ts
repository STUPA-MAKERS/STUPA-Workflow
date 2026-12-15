/**
 * The split of the bundles (spec 002003). jsdom builds nothing, so this spec reads the
 * sources: the Markdown editor (tiptap, KaTeX) stays behind the `@defer` of the TOP sheet,
 * no UI text is in the bundle (spec 003700), and the build budgets hold both sizes.
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const FRONTEND = join(__dirname, '..', '..');
const APP = join(FRONTEND, 'src', 'app');
const read = (path: string): string => readFileSync(path, 'utf8');

function tsFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return tsFiles(path);
    return name.endsWith('.ts') && !name.endsWith('.spec.ts') ? [path] : [];
  });
}

/** The import statements of a source that bring values, not only types. */
function valueImports(source: string, from: string): string[] {
  const statements = source.match(/import\s[^;]*?from\s+'[^']+';/g) ?? [];
  return statements.filter((s) => s.endsWith(`'${from}';`) && !/^import\s+type\s/.test(s));
}

describe('bundleContract', () => {
  it('imports values of the Markdown editor only in the TOP sheet of the kit, which defers it', () => {
    const offenders = tsFiles(APP)
      .filter((file) => valueImports(read(file), '@stupa-makers/ui-kit/markdown-editor').length > 0)
      .map((file) => relative(APP, file));
    expect(offenders).toEqual([]);
    const kitSheet = join(FRONTEND, 'vendor', 'ui-kit', 'views', 'protocol', 'src', 'top-sheet-view.component');
    expect(valueImports(read(`${kitSheet}.ts`), '@stupa-makers/ui-kit/markdown-editor')).toHaveLength(1);
    expect(read(`${kitSheet}.html`)).toContain('@defer (on immediate)');
  });

  it('holds no UI text: no app source imports a value of the catalog (spec 003700)', () => {
    const offenders = tsFiles(join(FRONTEND, 'src'))
      .filter((file) => !file.includes(`${join('src', 'testing')}`))
      .filter((file) => /import\s+(?!type\s)[^;]*?from\s+'[^']*catalog\/[a-z]+\.json';/.test(read(file)))
      .map((file) => relative(FRONTEND, file));
    expect(offenders).toEqual([]);
    expect(readdirSync(join(APP, 'core', 'i18n')).filter((name) => name.endsWith('.json') || name === 'catalog')).toEqual([]);
    const translations = read(join(APP, 'core', 'i18n', 'translations.ts'));
    expect(translations).toContain("import type deCatalog from '@catalog/de.json';");
  });

  it('holds the meeting chunk and the start bundle under their budgets', () => {
    const angular = JSON.parse(read(join(FRONTEND, 'angular.json'))) as {
      projects: Record<
        string,
        { architect: { build: { configurations: Record<string, { budgets?: { type: string; name?: string; maximumError: string }[] }> } } }
      >;
    };
    const budgets = Object.values(angular.projects).flatMap((p) => p.architect.build.configurations['production']?.budgets ?? []);
    expect(budgets).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ type: 'initial', maximumError: '1MB' }),
        expect.objectContaining({ type: 'bundle', name: 'meetings-component', maximumError: '700kB' }),
      ]),
    );
  });
});
