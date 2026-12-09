import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { runAxe } from '../../../testing/a11y';
import { ConditionsEditorComponent } from './conditions-editor.component';

/** A model signal is its own output. */
async function setup(conditions: readonly string[]) {
  localStorage.setItem('ap.locale', 'de');
  const changes: (readonly string[])[] = [];
  const view = await render(ConditionsEditorComponent, { inputs: { conditions } });
  const cmp = view.fixture.componentInstance;
  cmp.conditions.subscribe((c) => changes.push(c));
  return { ...view, cmp, changes, last: () => changes[changes.length - 1] };
}

describe('ConditionsEditorComponent', () => {
  it('edits, adds, moves and removes the conditions', async () => {
    const { cmp, container, last } = await setup(['A', 'B']);
    expect(await runAxe(container)).toHaveNoViolations();
    await userEvent.click(screen.getByRole('button', { name: 'Auflage hinzufügen' }));
    expect(last()).toEqual(['A', 'B', '']);
    cmp.conditions.set(['A', 'B']);
    cmp.moveCondition(0, -1);
    expect(last()).toEqual(['A', 'B']);
    cmp.moveCondition(0, 1);
    expect(last()).toEqual(['B', 'A']);
    cmp.removeCondition(1);
    expect(last()).toEqual(['B']);
    cmp.setCondition(0, 'C');
    expect(last()).toEqual(['C']);
  });

  it('shows the error of a too long condition', async () => {
    const { cmp } = await setup(['x'.repeat(1001)]);
    expect(cmp.listError()).toContain('höchstens 1000 Zeichen');
  });

  it('stops adding at twenty conditions', async () => {
    const twenty = Array.from({ length: 20 }, (_, i) => `c${i}`);
    const { cmp, changes } = await setup(twenty);
    expect(cmp.canAdd()).toBe(false);
    cmp.addCondition();
    expect(changes).toEqual([]);
  });
});
