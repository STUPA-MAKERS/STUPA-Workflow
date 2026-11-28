import { render, screen, within } from '@testing-library/angular';
import type { TransitionLists } from './flow-editor.models';
import { TransitionListsViewComponent as TransitionListsComponent } from '@stupa-makers/ui-kit/views/flow-editor';

const LISTS: TransitionLists = {
  incoming: [{ index: 0, from: 'a', to: 'b', label: 'Einreichen', guard: 'Kein Guard (Catch-all)', automatic: false, branch: null }],
  outgoing: [
    { index: 1, from: 'b', to: 'c', label: '', guard: 'Frist abgelaufen', automatic: true, branch: null },
    { index: 2, from: 'b', to: 'd', label: 'Ablehnen', guard: 'Kein Guard (Catch-all)', automatic: false, branch: 'fail' },
  ],
};

describe('TransitionListsComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * Without a label the row names the states, and an automatic row says so. The branch shows
   * between the states and the guard.
   */
  it('lists incoming then outgoing transitions without counts and selects one on click', async () => {
    const view = await render(TransitionListsComponent, { inputs: { lists: LISTS } });
    const picked: number[] = [];
    view.fixture.componentInstance.selectTransition.subscribe((i) => picked.push(i));
    const headings = screen.getAllByRole('heading').map((h) => h.textContent?.trim());
    expect(headings).toEqual(['Eingehend', 'Ausgehend']);
    const auto = screen.getByRole('button', { name: 'b → c' });
    expect(within(auto.closest('[role="listitem"]') as HTMLElement).getByRole('img', { name: 'Automatisch' })).toBeTruthy();
    auto.click();
    screen.getByRole('button', { name: /^Ablehnen/ }).click();
    expect(picked).toEqual([1, 2]);
    expect(screen.getByRole('button', { name: /^Ablehnen/ }).closest('[role="listitem"]')?.textContent).toContain('fail');
  });

  it('says so when a list is empty', async () => {
    await render(TransitionListsComponent, {
      inputs: { lists: { incoming: [], outgoing: [] } },
    });
    expect(screen.getAllByText('Keine Übergänge.')).toHaveLength(2);
  });
});
