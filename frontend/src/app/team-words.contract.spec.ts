/**
 * (spec 003702): no name and no UI text of the frontend says the old words of a team. The
 * test reads every file below `frontend/src`, the two catalogue files of the UI texts
 * (`backend/app/modules/translations/catalog`) and every path, and finds the words only in the exceptions.
 *
 * Exceptions:
 * - the table of the old page addresses and its test (specs 000592, 003573);
 * - the bridge to the ui-kit (`KIT_BRIDGE`, `core/kit/kit-core.ts` and `kit-names.ts`): the views of the ui-kit still use the old
 *   names in their fields, values, text keys and inputs and outputs, and the ui-kit
 *   changes in its own repository first (spec github.com/STUPA-MAKERS/ui-kit:000056).
 *   The bridge goes once the ui-kit uses the new names.
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const SRC = join(__dirname, '..');
const WORDS = /gremi|committee/i;

/** The table of the old page addresses (spec 000592) and its test. */
const ROUTING = ['app/core/routing/legacy-url.serializer.ts', 'app/core/routing/legacy-url.serializer.spec.ts'];

/** The bridge to the old names of the ui-kit: the file and the bindings to its views. */
const KIT_BRIDGE = [
  'app/core/kit/kit-core.ts',
  'app/core/kit/kit-names.ts',
  'app/pages/admin/flow/flow-editor.component.html',
  'app/pages/admin/flow/transition-detail.component.html',
];

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

describe('the old words of a team (spec 003702)', () => {
  const all = files(SRC).map((p) => relative(SRC, p).split('\\').join('/'));

  it('are in no path', () => {
    expect(all.filter((p) => WORDS.test(p))).toEqual([]);
  });

  it('are in no file but the exceptions', () => {
    const hits = all.filter((p) => !p.endsWith('team-words.contract.spec.ts') && WORDS.test(readFileSync(join(SRC, p), 'latin1')));
    expect(hits.sort()).toEqual([...ROUTING, ...KIT_BRIDGE].sort());
  });

  it('are in the bridge only as names of the ui-kit', () => {
    const html = KIT_BRIDGE.filter((p) => p.endsWith('.html'))
      .map((p) => readFileSync(join(SRC, p), 'utf8'))
      .join('\n');
    const names = new Set(html.match(/[\w-]*(?:gremi|committee)[\w-]*/gi) ?? []);
    expect([...names].sort()).toEqual(['gremiumChange', 'gremiumOptions', 'gremiumSourceChange']);
  });

  it('are in no text and no key of the UI catalogue', () => {
    for (const lang of ['de', 'en']) {
      const text = readFileSync(join(SRC, `../../backend/app/modules/translations/catalog/${lang}.json`), 'utf8');
      expect(text.match(new RegExp(WORDS.source, 'gi')) ?? []).toEqual([]);
    }
  });
});
