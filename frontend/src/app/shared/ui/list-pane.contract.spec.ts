/**
 * One set of rules for the list pane pages (the ui-kit partial `_list-pane.scss`). The rows
 * cut at the edge of their surface, without a fade (spec github.com/STUPA-MAKERS/ui-kit:000193).
 *
 * The lists of applications, bookings, invoices, tasks, votes, tickets, meetings and
 * gremien each had a copy of the column, the chips, the scroll area, the
 * groups and the row menu. jsdom applies no styles, so this spec reads the sources.
 */
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const APP = join(__dirname, '../..');
const read = (path: string) => readFileSync(join(APP, path), 'utf8');

const PAGES: [scss: string, block: string][] = [
  ['pages/applications/applications-list.component.scss', 'apps'],
  ['pages/expenses/expenses.component.scss', 'exp'],
  ['pages/invoices/invoices.component.scss', 'inv'],
  ['pages/tasks/tasks.component.scss', 'tasks'],
  ['features/voting/voting-page/voting.component.scss', 'vl'],
  ['pages/tickets/tickets.component.scss', 'tk'],
  ['features/meetings/meetings-list/meetings-list.component.scss', 'mtl'],
  ['features/gremien/gremien-page/gremien.component.scss', 'grl'],
];

/** The meetings list has no detail pane on any screen, so it never takes the split scroll. */
const SINGLE_COLUMN = new Set(['mtl']);

describe('the list pane pages', () => {
  it.each(PAGES)('%s takes the scroll area and the groups from the list pane', (scss, block) => {
    const src = read(scss);
    expect(src).toMatch(/@use 'list-pane' as lp;/);
    expect(src).toContain(`@include lp.scroll(--${block}-fade);`);
    if (!SINGLE_COLUMN.has(block)) expect(src).toContain(`@include lp.split-scroll(--${block}-fade);`);
    expect(src).toContain('@include lp.stack;');
  });

  /** The rows cut at the edge of their surface, never with a fade (spec github.com/STUPA-MAKERS/ui-kit:000193). */
  it.each(PAGES)('%s fades no end of the rows', (scss, block) => {
    const src = read(scss);
    expect(src).not.toContain(`.${block}__scroll.is-fade-start`);
    expect(src).not.toContain('fade.fade-y');
  });

  /** The ⋮ of a row sits in the menu slot of the list item, which hides it at rest (spec github.com/STUPA-MAKERS/ui-kit:001920). */
  it('shares the row menu of the applications, the bookings and the invoices', () => {
    for (const [scss, block] of PAGES.slice(0, 3)) {
      expect(read(scss)).toContain(`@include lp.hover-menu(${block});`);
      expect(read(scss)).not.toContain(`.${block}__menuSlot {`);
      const html = read(scss.replace(/\.scss$/, '.html'));
      expect(html).not.toContain('__menuSlot');
      expect(html).toMatch(/<app-button-group menu>|<app-row-transitions-menu\s+menu\b/);
    }
  });

  /** The app keeps no copy of the list pane, and the list pane draws no fade (spec github.com/STUPA-MAKERS/ui-kit:000193). */
  it('keeps the list pane in the kit, without a fade', () => {
    const kitFade = join(APP, '../../vendor/ui-kit/src/styles/_scroll-fade.scss');
    const fade = readFileSync(kitFade, 'utf8');
    expect(fade).toContain('@mixin fade-y($size');
    expect(fade).toContain('@mixin fade-x($size');
    expect(existsSync(join(APP, 'shared/ui/_scroll-fade.scss'))).toBe(false);
    expect(existsSync(join(APP, 'shared/ui/_list-pane.scss'))).toBe(false);
    const pane = read('../../vendor/ui-kit/src/styles/_list-pane.scss');
    expect(pane).not.toContain("@use 'scroll-fade'");
  });

  it('cuts the phone chips at the screen edges, not with a fade', () => {
    const pane = read('../../vendor/ui-kit/src/styles/_list-pane.scss');
    expect(pane).not.toContain('fade.fade-x');
    expect(pane).toMatch(/@mixin phone-chips \{[^}]*margin-inline: calc\(-1 \* var\(--space-4\)\);/);
  });
});
