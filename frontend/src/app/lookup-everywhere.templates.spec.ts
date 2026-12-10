/**
 * Each search for a record in a form of the app is the lookup field of the kit (spec 003429):
 * no template and no component of the app uses `app-autocomplete` itself. jsdom renders no
 * layout, so this spec reads the files.
 */
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';

const APP = __dirname;

function files(dir: string): readonly string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.(html|ts)$/.test(name) && !name.endsWith('.spec.ts') ? [path] : [];
  });
}

describe('lookup field everywhere (spec 003429)', () => {
  it('finds no app-autocomplete in the app', () => {
    const found = files(APP)
      .filter((path) => /<app-autocomplete\b|\bAutocompleteComponent\b/.test(readFileSync(path, 'utf8')))
      .map((path) => relative(APP, path));
    expect(found).toEqual([]);
  });
});
