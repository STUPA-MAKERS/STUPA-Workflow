import { CdkDrag, CdkDropList, type CdkDragDrop } from '@angular/cdk/drag-drop';
import { By } from '@angular/platform-browser';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import type { TodoBoard } from '@core/api/todos.service';
import { DROP_ENTER, cardsOf } from '../../../features/todos/todos.util';
import { TODAY, board, tile } from '../../../../testing/todo-fixtures';
import { DONE_PREVIEW, TodoBoardViewComponent } from '@stupa-makers/ui-kit/views/board';
import { LONG_PRESS_MS } from '@stupa-makers/ui-kit';

const OUTPUTS = ['openCard', 'menu', 'moveCard', 'dropIn', 'quickAdd', 'addIn', 'settings', 'archive'] as const;

function mapOf(b: TodoBoard) {
  return new Map(b.columns.map((c) => [c.id, cardsOf(b, c.id)]));
}

async function setup(b: TodoBoard = board(), extra: { phone?: boolean; connectTo?: string[] } = {}) {
  const on = Object.fromEntries(OUTPUTS.map((n) => [n, jest.fn()])) as Record<(typeof OUTPUTS)[number], jest.Mock>;
  const view = await render(TodoBoardViewComponent, {
    inputs: { board: b, cards: mapOf(b), labels: new Map(b.labels.map((l) => [l.id, l])), today: TODAY, ...extra },
    on,
  });
  const cmp = view.fixture.componentInstance;
  const item = (title: string) => screen.getByRole('button', { name: title }).closest('.bv__item') as HTMLElement;
  const key = async (title: string, k: string, opts: Record<string, unknown> = {}) => {
    fireEvent.keyDown(item(title), { key: k, ...opts });
    view.fixture.detectChanges();
    await view.fixture.whenStable();
  };
  return { ...view, on, cmp, item, key };
}

function dropEvent(cardId: string, from: string, to: string, previousIndex: number, currentIndex: number) {
  return {
    item: { data: cardId },
    container: { data: to },
    previousContainer: { data: from },
    previousIndex,
    currentIndex,
  } as unknown as CdkDragDrop<string>;
}

/**
 * Space on a tile as Firefox does it: the keydown on the focused button, then the keyup,
 * and the keyup clicks the button unless a handler prevented it.
 */
function firefoxSpace(title: string): void {
  const button = screen.getByRole('button', { name: title });
  fireEvent.keyDown(button, { key: ' ' });
  const target = screen.getByRole('button', { name: title });
  const up = new KeyboardEvent('keyup', { key: ' ', bubbles: true, cancelable: true });
  target.dispatchEvent(up);
  if (!up.defaultPrevented) target.click();
}

describe('TodoBoardViewComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows the columns by name without a count (spec github.com/STUPA-MAKERS/ui-kit:000560), the done tag and the cards', async () => {
    const { on } = await setup();
    expect(screen.getByRole('heading', { name: 'Offen' })).toHaveTextContent(/^\s*Offen\s*$/);
    expect(screen.getByText('Erledigt-Spalte')).toBeInTheDocument();
    expect(within(screen.getByRole('list', { name: 'Offen' })).getAllByRole('listitem')).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', { name: 'Raum buchen' }));
    expect(on.openCard).toHaveBeenCalledWith('k-1');
  });

  it('shows the newest done cards and opens the rest and the archive', async () => {
    const done = Array.from({ length: DONE_PREVIEW + 2 }, (_, i) => tile({ id: `d-${i}`, columnId: 'c-4', title: `Fertig ${i}` }));
    const { on, cmp, fixture } = await setup(board({ cards: done, archivedCount: 4 }));
    expect(within(screen.getByRole('list', { name: 'Erledigt' })).getAllByRole('listitem')).toHaveLength(DONE_PREVIEW);
    fireEvent.click(screen.getByRole('button', { name: 'Archiv' }));
    expect(on.archive).toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: '2 weitere' }));
    fixture.detectChanges();
    expect(within(screen.getByRole('list', { name: 'Erledigt' })).getAllByRole('listitem')).toHaveLength(5);
    expect(cmp.more(cmp.columns()[3])).toBe(0);
    expect(screen.queryByRole('button', { name: /weitere/ })).toBeNull();
  });

  it('offers the column menu by right and runs its items', async () => {
    const { cmp, on } = await setup(board({ archivedCount: 2 }));
    const [first, , , done] = cmp.columns();
    expect(cmp.columnMenu(first)[0].items.map((i) => i.id)).toEqual(['add', 'settings']);
    expect(cmp.columnMenu(done)[0].items.map((i) => i.id)).toEqual(['add', 'settings', 'archive']);
    cmp.onColumnMenu(first, { id: 'add', label: '' });
    expect(on.addIn).toHaveBeenCalledWith('c-1');
    cmp.onColumnMenu(first, { id: 'settings', label: '' });
    expect(on.settings).toHaveBeenCalled();
    cmp.onColumnMenu(done, { id: 'archive', label: '' });
    expect(on.archive).toHaveBeenCalled();
    cmp.onColumnMenu(done, { id: 'odd', label: '' });
    expect(screen.getAllByRole('button', { name: /^Aktionen der Spalte/ })).toHaveLength(4);
  });

  it('reads only without the write right', async () => {
    const { cmp } = await setup(board({ canWrite: false, canConfigure: false }));
    expect(cmp.columnMenu(cmp.columns()[0])).toEqual([]);
    expect(screen.queryByRole('button', { name: /To-Do anlegen/ })).toBeNull();
    const { item } = { item: screen.getByRole('button', { name: 'Raum buchen' }).closest('.bv__item') as HTMLElement };
    fireEvent.keyDown(item, { key: ' ' });
    expect(cmp.kb()).toBeNull();
  });

  /** A reader drags only the card that names it as assignee, inside the board (spec github.com/STUPA-MAKERS/ui-kit:003295). */
  it('moves a card with canEdit on a read-only board', async () => {
    const b = board({ canWrite: false, canConfigure: false });
    const own = b.cards.map((c) => (c.id === 'k-1' ? { ...c, canEdit: true } : c));
    const { cmp, fixture, item } = await setup({ ...b, cards: own }, { connectTo: ['br-list-x-1'] });
    const drags = fixture.debugElement.queryAll(By.directive(CdkDrag)).map((d) => d.injector.get(CdkDrag));
    expect(drags.filter((d) => !d.disabled).map((d) => d.data)).toEqual(['k-1']);
    const lists = fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    expect(lists.every((l) => !l.disabled && (l.connectedTo as string[]).length === 0)).toBe(true);
    expect(screen.queryByRole('button', { name: /To-Do anlegen/ })).toBeNull();
    fireEvent.keyDown(item('Raum buchen'), { key: ' ' });
    expect(cmp.kb()?.cardId).toBe('k-1');
  });

  it('adds a card with a quick title: Enter, Escape and the buttons', async () => {
    const { cmp, on, fixture } = await setup();
    fireEvent.click(screen.getAllByRole('button', { name: /To-Do anlegen/ })[0]);
    fixture.detectChanges();
    await fixture.whenStable();
    const field = screen.getByRole('textbox', { name: 'Titel der neuen Karte in Offen' });
    expect(document.activeElement).toBe(field);
    const col = cmp.columns()[0];
    cmp.submitAdd(col);
    expect(on.quickAdd).not.toHaveBeenCalled();
    cmp.draft.set('  Bus  ');
    fireEvent.keyDown(field, { key: 'Enter', shiftKey: true });
    expect(on.quickAdd).not.toHaveBeenCalled();
    fireEvent.keyDown(field, { key: 'a' });
    fireEvent.keyDown(field, { key: 'Enter' });
    expect(on.quickAdd).toHaveBeenCalledWith({ columnId: 'c-1', title: 'Bus' });
    expect(cmp.draft()).toBe('');
    fireEvent.keyDown(field, { key: 'Escape' });
    expect(cmp.adding()).toBeNull();
  });

  it('has no quick field in the done column', async () => {
    await setup();
    expect(screen.getAllByRole('button', { name: /To-Do anlegen/ })).toHaveLength(3);
  });

  it('turns a pointer drop into a move with one neighbour', async () => {
    const { cmp, on } = await setup();
    cmp.drop(dropEvent('k-1', 'c-1', 'c-1', 0, 0));
    expect(on.moveCard).not.toHaveBeenCalled();
    cmp.drop(dropEvent('k-3', 'c-4', 'c-1', 0, 1));
    expect(on.moveCard).toHaveBeenLastCalledWith({ cardId: 'k-3', move: { columnId: 'c-1', afterId: 'k-1' } });
    cmp.drop(dropEvent('k-2', 'c-1', 'c-1', 1, 0));
    expect(on.moveCard).toHaveBeenLastCalledWith({ cardId: 'k-2', move: { columnId: 'c-1', beforeId: 'k-1' } });
    cmp.drop(dropEvent('k-1', 'c-1', 'c-2', 0, 0));
    expect(on.moveCard).toHaveBeenLastCalledWith({ cardId: 'k-1', move: { columnId: 'c-2' } });
    const calls = on.moveCard.mock.calls.length;
    cmp.drop(dropEvent('k-1', 'c-1', 'nope', 0, 0));
    cmp.drop(dropEvent('ghost', 'x-1', 'nope', 0, 0));
    expect(on.moveCard).toHaveBeenCalledTimes(calls);
    expect(on.dropIn).not.toHaveBeenCalled();
  });

  /** Every list of a writable board reaches the rows; a read-only board reaches none. */
  it('hands a card of another board to the page with the neighbours of its place', async () => {
    const { cmp, on, fixture } = await setup(board(), { connectTo: ['br-list-x-1'] });
    cmp.drop(dropEvent('ghost', 'x-1', 'c-1', 0, 1));
    expect(on.dropIn).toHaveBeenLastCalledWith({ cardId: 'ghost', move: { columnId: 'c-1', afterId: 'k-1' } });
    cmp.drop(dropEvent('ghost', 'x-1', 'c-2', 0, 0));
    expect(on.dropIn).toHaveBeenLastCalledWith({ cardId: 'ghost', move: { columnId: 'c-2' } });
    expect(on.moveCard).not.toHaveBeenCalled();
    const lists = fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    expect(lists.every((l) => (l.connectedTo as string[]).includes('br-list-x-1'))).toBe(true);
    fixture.componentRef.setInput('board', board({ canWrite: false }));
    fixture.detectChanges();
    const ro = fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    expect(ro.every((l) => (l.connectedTo as string[]).length === 0)).toBe(true);
  });

  /** A gremium board lets a card of the personal board in. */
  it('lets no card of a shared board into a column of the personal board', async () => {
    const lists = async (b: TodoBoard) => {
      const { fixture } = await setup(b, { connectTo: ['br-list-x-1'] });
      return fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    };
    const from = (kind: string) => {
      const el = document.createElement('div');
      el.dataset['boardKind'] = kind;
      return { dropContainer: { element: { nativeElement: el } } } as unknown as CdkDrag;
    };
    const personal = await lists(board({ kind: 'personal', gremiumId: null }));
    expect(personal.every((l) => l.element.nativeElement.dataset['boardKind'] === 'personal')).toBe(true);
    expect(personal[0].enterPredicate(from('team'), personal[0])).toBe(false);
    expect(personal[0].enterPredicate(from('permission'), personal[0])).toBe(false);
    expect(personal[0].enterPredicate(from('personal'), personal[0])).toBe(true);
    const gremium = DROP_ENTER.team;
    expect(gremium(from('personal'))).toBe(true);
  });

  /** Another card ignores the keys while one is held. */
  it('drags with the keyboard inside and between columns and announces each step', async () => {
    const { cmp, on, key, container } = await setup();
    await key('Raum buchen', 'a');
    expect(cmp.kb()).toBeNull();
    await key('Raum buchen', ' ');
    expect(cmp.kb()).toMatchObject({ cardId: 'k-1', col: 0, index: 0 });
    expect(container.querySelector('[aria-live]')).toHaveTextContent('„Raum buchen“ aufgenommen, Spalte Offen, Position 1 von 2.');
    expect(screen.getByRole('button', { name: 'Raum buchen' }).closest('app-todo-card-tile-view')).toHaveClass('tt--lifted');
    await key('Haushalt Kapitel 3', 'ArrowDown');
    expect(cmp.kb()?.index).toBe(0);
    await key('Raum buchen', 'ArrowDown');
    expect(cmp.kb()?.index).toBe(1);
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Raum buchen' }));
    await key('Raum buchen', 'ArrowDown');
    expect(cmp.kb()?.index).toBe(1);
    await key('Raum buchen', 'ArrowUp');
    await key('Raum buchen', 'ArrowUp');
    expect(cmp.kb()?.index).toBe(0);
    await key('Raum buchen', 'ArrowLeft');
    expect(cmp.kb()?.col).toBe(0);
    await key('Raum buchen', 'ArrowRight');
    expect(cmp.kb()).toMatchObject({ col: 1, index: 0 });
    expect(container.querySelector('[aria-live]')).toHaveTextContent('Spalte In Arbeit, Position 1 von 1.');
    await key('Raum buchen', 'x');
    await key('Raum buchen', 'Enter');
    expect(on.moveCard).toHaveBeenCalledWith({ cardId: 'k-1', move: { columnId: 'c-2' } });
    expect(container.querySelector('[aria-live]')).toHaveTextContent('„Raum buchen“ abgelegt in In Arbeit.');
    expect(cmp.kb()).toBeNull();
  });

  /** A Space keyup without a drag still clicks the tile. */
  it('lifts and puts down a card with Space without opening it, as Firefox clicks on keyup', async () => {
    const { cmp, on, fixture } = await setup();
    firefoxSpace('Raum buchen');
    fixture.detectChanges();
    expect(cmp.kb()).toMatchObject({ cardId: 'k-1' });
    expect(on.openCard).not.toHaveBeenCalled();
    fireEvent.keyDown(screen.getByRole('button', { name: 'Raum buchen' }), { key: 'ArrowDown' });
    fixture.detectChanges();
    firefoxSpace('Raum buchen');
    fixture.detectChanges();
    expect(cmp.kb()).toBeNull();
    expect(on.moveCard).toHaveBeenCalled();
    expect(on.openCard).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Raum buchen' }));
    expect(on.openCard).toHaveBeenCalledWith('k-1');
  });

  it('lifts a card by touch only after a long press, so a swipe over the board scrolls', async () => {
    const { fixture } = await setup();
    const drags = fixture.debugElement.queryAll(By.directive(CdkDrag));
    expect(drags.length).toBeGreaterThan(0);
    for (const d of drags) expect(d.injector.get(CdkDrag).dragStartDelay).toEqual({ touch: 400, mouse: 0 });
  });

  /** The browser moves the focus on before the drag ends. */
  it('lets Tab leave a held card: the drag ends and the focus is not pulled back', async () => {
    const { cmp, key } = await setup();
    await key('Raum buchen', ' ');
    const elsewhere = document.createElement('button');
    document.body.appendChild(elsewhere);
    const card = screen.getByRole('button', { name: 'Raum buchen' });
    const tab = new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true });
    card.dispatchEvent(tab);
    elsewhere.focus();
    await key('Haushalt Kapitel 3', 'a');
    expect(cmp.kb()).toBeNull();
    expect(tab.defaultPrevented).toBe(false);
    expect(document.activeElement).toBe(elsewhere);
    elsewhere.remove();
  });

  /**
   * The refocus after the step lands in the held card and keeps the drag. A pointer on the held
   * card keeps the drag, and one on another card ends it. Without a drag a pointer or a focus
   * changes nothing.
   */
  it('ends a keyboard drag on a pointer whose target is no element', async () => {
    const { cmp, key } = await setup();
    await key('Raum buchen', ' ');
    expect(cmp.kb()).not.toBeNull();
    cmp.leaveDrag({ target: null } as unknown as Event);
    expect(cmp.kb()).toBeNull();
  });

  it('ends a keyboard drag when the focus or a pointer goes elsewhere', async () => {
    const { cmp, on, key, fixture, container } = await setup();
    const elsewhere = document.createElement('button');
    document.body.appendChild(elsewhere);
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'ArrowRight');
    expect(cmp.kb()?.col).toBe(1);
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Raum buchen' }));
    expect(cmp.kb()).not.toBeNull();
    elsewhere.focus();
    fixture.detectChanges();
    expect(cmp.kb()).toBeNull();
    expect(container.querySelector('[aria-live]')).toHaveTextContent('Verschieben von „Raum buchen“ abgebrochen.');

    await key('Raum buchen', ' ');
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Raum buchen' }));
    expect(cmp.kb()).not.toBeNull();
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Haushalt Kapitel 3' }));
    expect(cmp.kb()).toBeNull();
    fireEvent.pointerDown(document.body);
    expect(on.moveCard).not.toHaveBeenCalled();
    elsewhere.remove();
  });

  /** A held card that the board no longer holds ends without an announcement. */
  it('ends a keyboard drag when a pointer drag starts', async () => {
    const { cmp, key } = await setup();
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'ArrowDown');
    cmp.onDragStart(cmp.columns()[0]);
    expect(cmp.kb()).toBeNull();
    expect(cmp.list(cmp.columns()[0]).map((c) => c.id)).toEqual(['k-1', 'k-2']);
    cmp.kb.set({ cardId: 'gone', col: 0, index: 0, fromCol: 0, fromIndex: 0 });
    cmp.onDragStart(cmp.columns()[0]);
    expect(cmp.kb()).toBeNull();
  });

  it('gives a short pulse when a card lifts for a pointer drag', async () => {
    const { cmp } = await setup();
    const vibrate = jest.fn(() => true);
    Object.defineProperty(navigator, 'vibrate', { value: vibrate, configurable: true });
    try {
      cmp.onDragStart(cmp.columns()[0]);
      expect(vibrate).toHaveBeenCalledWith(15);
    } finally {
      delete (navigator as { vibrate?: unknown }).vibrate;
    }
  });

  it('marks the board as a scroll container for the drag', async () => {
    const { container } = await setup();
    expect(container.querySelector('.bv')).toHaveAttribute('cdkScrollable');
  });

  it('fills the page by default and takes its natural height when fill is off', async () => {
    const { fixture } = await setup();
    const host = fixture.nativeElement as HTMLElement;
    expect(host).not.toHaveClass('bv-host--natural');
    fixture.componentRef.setInput('fill', false);
    fixture.detectChanges();
    expect(host).toHaveClass('bv-host--natural');
  });

  /** Into the done column the whole column shows while the card is held. */
  it('puts the card back when it ends where it started, on Escape and on Tab', async () => {
    const { cmp, on, key, container } = await setup();
    await key('Raum buchen', ' ');
    await key('Raum buchen', ' ');
    expect(on.moveCard).not.toHaveBeenCalled();
    expect(container.querySelector('[aria-live]')).toHaveTextContent('Verschieben von „Raum buchen“ abgebrochen.');
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'Escape');
    expect(cmp.kb()).toBeNull();
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'Tab');
    expect(cmp.kb()).toBeNull();
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'ArrowRight');
    await key('Raum buchen', 'ArrowRight');
    await key('Raum buchen', 'ArrowRight');
    await key('Raum buchen', 'ArrowRight');
    expect(cmp.kb()?.col).toBe(3);
    await key('Raum buchen', 'ArrowDown');
    await key('Raum buchen', ' ');
    expect(on.moveCard).toHaveBeenCalledWith({ cardId: 'k-1', move: { columnId: 'c-4', afterId: 'k-3' } });
  });

  it('moves into a column that the filters left out of the map', async () => {
    const b = board();
    const { cmp, fixture, key } = await setup(b);
    fixture.componentRef.setInput('cards', new Map([['c-1', cardsOf(b, 'c-1')]]));
    fixture.detectChanges();
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'ArrowRight');
    expect(cmp.kb()).toMatchObject({ col: 1, index: 0 });
  });

  it('ignores a held card that the filters removed', async () => {
    const { cmp, fixture } = await setup();
    cmp.kb.set({ cardId: 'gone', col: 0, index: 0, fromCol: 0, fromIndex: 0 });
    fixture.detectChanges();
    expect(cmp.list(cmp.columns()[0]).map((c) => c.id)).toEqual(['k-1', 'k-2']);
    expect((cmp as unknown as { commit(c: unknown): void }).commit).toBeDefined();
    cmp.kb.set(null);
    (cmp as unknown as { commit(c: unknown): void }).commit(tile());
    expect(cmp.kb()).toBeNull();
  });

  it('treats a column without cards in the map as empty, and its tab shows no count', async () => {
    const b = board();
    const { cmp, fixture } = await setup(b);
    fixture.componentRef.setInput('cards', new Map());
    fixture.detectChanges();
    expect(cmp.list(cmp.columns()[0])).toEqual([]);
    expect('count' in cmp.tabs()[0]).toBe(false);
    expect(cmp.list({ id: 'nope', name: '', position: 9, isDone: false, cardCount: 0 })).toEqual([]);
    expect(cmp.more({ id: 'nope', name: '', position: 9, isDone: false, cardCount: 0 })).toBe(0);
  });

  describe('phone', () => {
    function press(title: string): void {
      const button = screen.getByRole('button', { name: title });
      button.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }));
      jest.advanceTimersByTime(LONG_PRESS_MS);
      button.dispatchEvent(new MouseEvent('pointerup', { bubbles: true }));
      button.click();
    }

    /** A swipe over the tile is no long press. */
    it('asks for the "Verschieben" sheet on a long press and does not open the card', async () => {
      const { on, container } = await setup(board(), { phone: true });
      expect(container.querySelector('.tp__page')).not.toHaveAttribute('appScrollFade');
      jest.useFakeTimers();
      try {
        press('Raum buchen');
        expect(on.menu).toHaveBeenCalledWith(
          expect.objectContaining({ boardId: 'b-1', boardKind: 'team', card: expect.objectContaining({ id: 'k-1' }) }),
        );
        expect(on.menu.mock.calls[0][0].columns.map((c: { id: string }) => c.id)).toEqual(['c-1', 'c-2', 'c-3', 'c-4']);
        expect(on.openCard).not.toHaveBeenCalled();
        const button = screen.getByRole('button', { name: 'Raum buchen' });
        button.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true, clientX: 0 }));
        button.dispatchEvent(new MouseEvent('pointermove', { bubbles: true, clientX: 40 }));
        jest.advanceTimersByTime(LONG_PRESS_MS);
        expect(on.menu).toHaveBeenCalledTimes(1);
      } finally {
        jest.useRealTimers();
      }
    });

    it('has no long press on a read-only board', async () => {
      const { on } = await setup(board({ canWrite: false }), { phone: true });
      jest.useFakeTimers();
      try {
        press('Raum buchen');
        expect(on.menu).not.toHaveBeenCalled();
        expect(on.openCard).toHaveBeenCalledWith('k-1');
      } finally {
        jest.useRealTimers();
      }
    });

    /**
     * Every column is a page of the pager, and an empty one says so. The phone has no keyboard
     * drag.
     */
    it('shows one column behind tabs with the ink, and its cards', async () => {
      const { cmp, on, fixture, container } = await setup(board(), { phone: true });
      expect(screen.getAllByRole('tab').map((t) => t.textContent?.replace(/\s+/g, '').trim())).toEqual([
        'Offen',
        'InArbeit',
        'Wartet',
        'Erledigt',
      ]);
      expect(within(screen.getByRole('list', { name: 'Offen' })).getAllByRole('listitem')).toHaveLength(2);
      expect(container.querySelector('.tp__ink')).not.toBeNull();
      expect(container.querySelector('.bv__dots')).toBeNull();
      fireEvent.click(screen.getByRole('button', { name: 'Haushalt Kapitel 3' }));
      expect(on.openCard).toHaveBeenCalledWith('k-2');
      expect(container.querySelectorAll('.tp__page')).toHaveLength(4);
      expect(container.querySelectorAll('.bv__phoneCards--empty')).toHaveLength(2);
      expect(screen.getAllByText('Keine Karten')).toHaveLength(2);
      cmp.selectPhoneColumn('c-2');
      fixture.detectChanges();
      expect(screen.getByRole('tab', { name: /In Arbeit/ })).toHaveAttribute('aria-selected', 'true');
      cmp.selectPhoneColumn('nope');
      cmp.selectPhoneColumn(null);
      expect(cmp.phoneCol()?.id).toBe('c-2');
      cmp.onTileKey(new KeyboardEvent('keydown', { key: ' ' }), tile(), 0, 0);
      expect(cmp.kb()).toBeNull();
    });

    it('opens the rest of the done column', async () => {
      const done = Array.from({ length: 5 }, (_, i) => tile({ id: `d-${i}`, columnId: 'c-4', title: `Fertig ${i}` }));
      const one = board({
        cards: done,
        columns: [{ id: 'c-4', name: 'Erledigt', position: 0, isDone: true, cardCount: 0 }],
      });
      const { fixture } = await setup(one, { phone: true });
      fireEvent.click(screen.getByRole('button', { name: '2 weitere' }));
      fixture.detectChanges();
      expect(within(screen.getByRole('list', { name: 'Erledigt' })).getAllByRole('listitem')).toHaveLength(5);
    });

    it('pages the columns with the tab pager of the kit, a swipe sets the column', async () => {
      const { cmp, fixture, container } = await setup(board(), { phone: true });
      const pager = container.querySelector('.tp__pager') as HTMLElement;
      Object.defineProperty(pager, 'clientWidth', { configurable: true, value: 390 });
      pager.scrollLeft = 800;
      fireEvent.scroll(pager);
      expect(cmp.phoneCol()?.id).toBe('c-3');
      fixture.detectChanges();
      expect(screen.getByRole('tab', { name: /Wartet/ })).toHaveAttribute('aria-selected', 'true');
      expect(cmp.column('c-3')?.name).toBe('Wartet');
      expect(cmp.column('nope')).toBeNull();
    });

    it('shows nothing for a board without columns', async () => {
      const { cmp, container } = await setup(board({ columns: [], cards: [] }), { phone: true });
      expect(cmp.phoneCol()).toBeNull();
      expect(container.querySelector('.bv__phoneCards')).toBeNull();
    });
  });
});
