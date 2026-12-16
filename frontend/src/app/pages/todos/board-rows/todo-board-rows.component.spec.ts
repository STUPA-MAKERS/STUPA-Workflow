import { HttpErrorResponse } from '@angular/common/http';
import { ScrollDispatcher } from '@angular/cdk/scrolling';
import { CdkDrag, CdkDropList, type CdkDragDrop } from '@angular/cdk/drag-drop';
import { By } from '@angular/platform-browser';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { Subject, of, throwError, type Observable } from 'rxjs';
import {
  TodosApiService,
  type TodoAssignedBoard,
  type TodoAssignedPoll,
  type TodoCardDetail,
  type TodoCardTile,
} from '@core/api/todos.service';
import { LONG_PRESS_MS, ToastService } from '@stupa-makers/ui-kit';
import { NO_FILTER } from '../../../features/todos/todos.util';
import { TODAY, assignedBoard, board, detail, tile, type TeamAssignedBoard } from '../../../../testing/todo-fixtures';
import { type FakeTodoLive, provideFakeTodoLive } from '../../../../testing/todo-live';
import { TodoLiveService } from '@core/ws/todo-live.service';
import { DONE_PREVIEW } from '@stupa-makers/ui-kit/views/board';
import {
  COLLAPSED_KEY,
  TodoBoardRowsComponent,
  boardRows,
  rowDropId,
  type RowLead,
} from './todo-board-rows.component';
import { toastMock } from '../../../../testing/toast';

const ME = { principalId: 'me', displayName: 'Mara Keller' };

function row(over: Partial<TeamAssignedBoard> = {}): TodoAssignedBoard {
  const b = board({
    cards: [
      tile({ id: 'k-1', columnId: 'c-1', title: 'Raum buchen', assignees: [ME] }),
      tile({ id: 'k-2', columnId: 'c-1', title: 'Haushalt Kapitel 3', labelIds: ['l-1'], assignees: [ME], dueDate: '2026-10-01' }),
      tile({ id: 'k-3', columnId: 'c-4', title: 'Bus anfragen', assignees: [ME] }),
    ],
  });
  const { id, name, kind, teamId, canWrite, columns, labels, cards } = b;
  return assignedBoard({ id, name, kind, teamId, canWrite, columns, labels, cards, ...over });
}

function team(over: Partial<TeamAssignedBoard> = {}): TodoAssignedBoard {
  return assignedBoard({
    id: 'b-9',
    name: 'Plattform',
    kind: 'free',
    teamId: null,
    canWrite: false,
    columns: [
      { id: 't-1', name: 'Neu', position: 0, isDone: false, cardCount: 1 },
      { id: 't-2', name: 'Fertig', position: 1, isDone: true, cardCount: 0 },
    ],
    labels: [],
    cards: [tile({ id: 'k-9', boardId: 'b-9', columnId: 't-1', title: 'Fehler prüfen', assignees: [ME] })],
    ...over,
  });
}

interface Opts {
  boards?: TodoAssignedBoard[];
  poll?: () => Observable<TodoAssignedPoll>;
  move?: () => Observable<TodoCardTile>;
  transfer?: () => Observable<TodoCardDetail>;
  cardTile?: (id: string) => Observable<TodoCardTile>;
  phone?: boolean;
  inputs?: Record<string, unknown>;
}

async function setup(opts: Opts = {}) {
  TestBed.resetTestingModule();
  const boards = opts.boards ?? [row(), team()];
  const api = {
    pollMineBoards: jest.fn(opts.poll ?? ((): Observable<TodoAssignedPoll> => of({ boards, etag: 'W/"r"' }))),
    pollAllBoards: jest.fn((): Observable<TodoAssignedPoll> => of({ boards, etag: 'W/"a"' })),
    moveCard: jest.fn(opts.move ?? (() => of(tile({ id: 'k-1', columnId: 'c-2', title: 'Raum buchen', assignees: [ME] })))),
    cardTile: jest.fn(opts.cardTile ?? ((): Observable<TodoCardTile> => throwError(() => new Error('no tile')))),
    transferCard: jest.fn(
      opts.transfer ??
        (() => of(detail({ id: 'k-1', boardId: 'b-9', columnId: 't-1', rank: '0', title: 'Raum buchen', assignees: [ME] }))),
    ),
  };
  const toast = toastMock();
  const on = {
    openCard: jest.fn(),
    matches: jest.fn(),
    dropIn: jest.fn(),
    transferred: jest.fn(),
    menu: jest.fn(),
  };
  const view = await render(TodoBoardRowsComponent, {
    inputs: { filter: NO_FILTER, today: TODAY, phone: opts.phone ?? false, ...opts.inputs },
    on,
    providers: [
      provideRouter([]),
      { provide: TodosApiService, useValue: api },
      { provide: ToastService, useValue: toast },
      provideFakeTodoLive(),
    ],
  });
  const cmp = view.fixture.componentInstance;
  const live = TestBed.inject(TodoLiveService) as unknown as FakeTodoLive;
  const settle = async () => {
    view.fixture.detectChanges();
    await view.fixture.whenStable();
  };
  await settle();
  const item = (title: string) => screen.getByRole('button', { name: title }).closest('.br__item') as HTMLElement;
  const key = async (title: string, k: string) => {
    fireEvent.keyDown(item(title), { key: k });
    await settle();
  };
  return { ...view, api, toast, on, cmp, settle, item, key, live };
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

describe('boardRows', () => {
  it('drops a row without a card that passes the filters and keeps the column order', () => {
    const shuffled = row({ columns: [...row().columns].reverse() });
    const all = boardRows([shuffled, team()], NO_FILTER, TODAY);
    expect(all.map((r) => r.count)).toEqual([3, 1]);
    expect(all[0].columns.map((c) => c.name)).toEqual(['Offen', 'In Arbeit', 'Wartet', 'Erledigt']);
    expect(boardRows([row()], { ...NO_FILTER, assignee: 'me' }, TODAY)[0].count).toBe(3);
    expect(boardRows([row()], { ...NO_FILTER, assignee: 'none' }, TODAY)).toEqual([]);
    expect(boardRows([row()], { ...NO_FILTER, due: 'overdue' }, TODAY)[0].count).toBe(1);
    expect(boardRows([row(), team()], { ...NO_FILTER, q: 'haushalt' }, TODAY).map((r) => r.board.id)).toEqual(['b-1']);
    const stray = row({ cards: [tile({ id: 'x', columnId: 'gone', assignees: [ME] })] });
    expect(boardRows([stray], NO_FILTER, TODAY)).toEqual([]);
  });
});

describe('boardRows of "Alle"', () => {
  const other = { principalId: 'p-7', displayName: 'Olaf' };
  const all = (cards: TodoCardTile[]) => row({ cards });

  it('keeps every board as a row while no filter is on and some board has a card', () => {
    const empty = team({ cards: [] });
    expect(boardRows([all([tile({ id: 'k-1' })]), empty], NO_FILTER, TODAY, { all: true }).map((r) => r.count)).toEqual([1, 0]);
    expect(boardRows([all([]), empty], NO_FILTER, TODAY, { all: true })).toEqual([]);
    const filtered = boardRows([all([tile({ id: 'k-1', title: 'A' })]), empty], { ...NO_FILTER, q: 'a' }, TODAY, { all: true });
    expect(filtered.map((r) => r.board.id)).toEqual(['b-1']);
  });

  it('filters "Ich" by the assignee', () => {
    const cards = [tile({ id: 'k-1', assignees: [ME] }), tile({ id: 'k-2', assignees: [other] }), tile({ id: 'k-3' })];
    const mine = { ...NO_FILTER, assignee: 'me' };
    expect(boardRows([all(cards)], mine, TODAY, { all: true, me: 'me' })[0].count).toBe(1);
    expect(boardRows([all(cards)], mine, TODAY, { all: true, me: null })).toEqual([]);
    expect(boardRows([all(cards)], mine, TODAY)[0].count).toBe(3);
  });

  /** An id that the filter does not know matches nothing; without the map the ids compare. */
  it('matches a label filter by the label name on every board', () => {
    const urgent = { id: 'l-1', name: 'Eilig', color: 'red' as const };
    const theirs = { id: 't-l', name: 'eilig', color: 'blue' as const };
    const a = row({ labels: [urgent], cards: [tile({ id: 'k-1', labelIds: ['l-1'] }), tile({ id: 'k-2' })] });
    const b = team({ labels: [theirs], cards: [tile({ id: 'k-9', boardId: 'b-9', columnId: 't-1', labelIds: ['t-l'] })] });
    const c = team({ id: 'b-8', labels: [], cards: [tile({ id: 'k-8', boardId: 'b-8', columnId: 't-1' })] });
    const f = { ...NO_FILTER, labels: ['l-1'] };
    const rows = boardRows([a, b, c], f, TODAY, { all: true, filterLabels: new Map([['l-1', urgent]]) });
    expect(rows.map((r) => [r.board.id, r.count])).toEqual([
      ['b-1', 1],
      ['b-9', 1],
    ]);
    expect(boardRows([a], { ...NO_FILTER, labels: ['x'] }, TODAY, { filterLabels: new Map() })).toEqual([]);
    expect(boardRows([a, b], f, TODAY).map((r) => r.board.id)).toEqual(['b-1']);
  });
});

describe('TodoBoardRowsComponent', () => {
  beforeEach(() => {
    localStorage.setItem('ap.locale', 'de');
    localStorage.removeItem(COLLAPSED_KEY);
  });
  afterEach(() => jest.restoreAllMocks());

  it('shows one region per board with its heading (no count), columns and my cards', async () => {
    const { on, api } = await setup();
    expect(api.pollMineBoards).toHaveBeenCalledWith(null);
    const region = screen.getByRole('region', { name: /Studierendenparlament/ });
    expect(within(region).getByRole('heading', { level: 2 })).not.toHaveTextContent(/\d/);
    expect(within(region).getByRole('list', { name: 'Studierendenparlament · Offen' }).children).toHaveLength(2);
    expect(within(region).getByRole('list', { name: 'Studierendenparlament · In Arbeit' }).children).toHaveLength(0);
    expect(within(region).getByRole('link', { name: 'Board „Studierendenparlament“ öffnen' })).toHaveAttribute('href', '/todos/b-1');
    const readOnly = screen.getByRole('region', { name: /Plattform/ });
    expect(within(readOnly).getByText('Nur lesen')).toBeInTheDocument();
    expect(on.matches).toHaveBeenLastCalledWith(4);
    fireEvent.click(screen.getByRole('button', { name: 'Fehler prüfen' }));
    expect(on.openCard).toHaveBeenCalledWith('k-9');
  });

  it('registers the sideways scroller of each row with the CDK, so a drag scrolls it', async () => {
    const { container } = await setup();
    const scrollers = [...TestBed.inject(ScrollDispatcher).scrollContainers.keys()].map(
      (s) => s.getElementRef().nativeElement,
    );
    const rows = [...container.querySelectorAll('.br__cols')];
    expect(rows.length).toBeGreaterThan(0);
    for (const el of rows) expect(scrollers).toContain(el);
  });

  it('shows nothing when no other board holds my cards, and keeps the rows on a failed read', async () => {
    const empty = await setup({ boards: [] });
    expect(screen.queryByRole('region')).toBeNull();
    expect(empty.on.matches).toHaveBeenLastCalledWith(0);
    empty.fixture.destroy();
    const failing = await setup({ poll: () => throwError(() => new Error('x')) });
    expect(failing.cmp.boards()).toEqual([]);
  });

  it('collapses a row and remembers it per browser', async () => {
    const { settle } = await setup();
    const toggle = screen.getByRole('button', { name: /Studierendenparlament/ });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(toggle).toHaveAttribute('aria-controls', 'br-c-b-1');
    fireEvent.click(toggle);
    await settle();
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).not.toHaveAttribute('aria-controls');
    expect(screen.queryByRole('button', { name: 'Raum buchen' })).toBeNull();
    expect(JSON.parse(localStorage.getItem(COLLAPSED_KEY) ?? '[]')).toEqual(['b-1']);
    fireEvent.click(toggle);
    await settle();
    expect(screen.getByRole('button', { name: 'Raum buchen' })).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem(COLLAPSED_KEY) ?? '[]')).toEqual([]);
  });

  it('reads the collapsed rows back and survives a broken or blocked storage', async () => {
    localStorage.setItem(COLLAPSED_KEY, JSON.stringify(['b-9', 7]));
    const first = await setup();
    expect(first.cmp.view()!.collapsed()).toEqual(new Set(['b-9']));
    first.fixture.destroy();
    localStorage.setItem(COLLAPSED_KEY, '{');
    const broken = await setup();
    expect(broken.cmp.view()!.collapsed().size).toBe(0);
    broken.fixture.destroy();
    localStorage.setItem(COLLAPSED_KEY, '{"a":1}');
    const odd = await setup();
    expect(odd.cmp.view()!.collapsed().size).toBe(0);
    jest.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('full');
    });
    fireEvent.click(screen.getByRole('button', { name: /Plattform/ }));
    expect(odd.cmp.view()!.collapsed()).toEqual(new Set(['b-9']));
  });

  it('shows the newest done cards and opens the rest', async () => {
    const done = Array.from({ length: DONE_PREVIEW + 1 }, (_, i) =>
      tile({ id: `d-${i}`, columnId: 'c-4', title: `Fertig ${i}`, assignees: [ME] }),
    );
    const { settle, cmp } = await setup({ boards: [row({ cards: done })] });
    const list = () => screen.getByRole('list', { name: 'Studierendenparlament · Erledigt' });
    expect(list().children).toHaveLength(DONE_PREVIEW);
    fireEvent.click(screen.getByRole('button', { name: '1 weitere' }));
    await settle();
    expect(list().children).toHaveLength(DONE_PREVIEW + 1);
    const r = cmp.rows()[0];
    expect(cmp.view()!.more(r, r.columns[3])).toBe(0);
  });

  it('moves a card by pointer inside its row through the move route', async () => {
    const { cmp, api, settle } = await setup();
    const r = cmp.rows()[0];
    cmp.view()!.drop(r, dropEvent('k-1', 'c-1', 'c-1', 0, 0));
    expect(api.moveCard).not.toHaveBeenCalled();
    cmp.view()!.drop(r, dropEvent('k-1', 'c-1', 'c-2', 0, 0));
    expect(api.moveCard).toHaveBeenCalledWith('k-1', { columnId: 'c-2' });
    await settle();
    expect(cmp.boards()[0].cards.find((c) => c.id === 'k-1')?.columnId).toBe('c-2');
    cmp.view()!.drop(r, dropEvent('k-2', 'c-1', 'c-9', 0, 0));
    cmp.view()!.drop(r, dropEvent('k-77', 'c-1', 'c-2', 0, 0));
    expect(api.moveCard).toHaveBeenCalledTimes(1);
  });

  it('gives a short pulse when a card lifts for a pointer drag', async () => {
    const { cmp } = await setup();
    const vibrate = jest.fn(() => true);
    Object.defineProperty(navigator, 'vibrate', { value: vibrate, configurable: true });
    try {
      cmp.view()!.onDragStart(cmp.rows()[0].columns[0]);
      expect(vibrate).toHaveBeenCalledWith(15);
    } finally {
      delete (navigator as { vibrate?: unknown }).vibrate;
    }
  });

  it('hides "n weitere" of the done column while a card of the row is held', async () => {
    const done = Array.from({ length: DONE_PREVIEW + 1 }, (_, i) =>
      tile({ id: `d-${i}`, columnId: 'c-4', title: `Fertig ${i}`, assignees: [ME] }),
    );
    const { cmp } = await setup({ boards: [row({ cards: [tile({ id: 'k-1', columnId: 'c-1', title: 'A', assignees: [ME] }), ...done] })] });
    const r = cmp.rows()[0];
    expect(cmp.view()!.more(r, r.columns[3])).toBe(1);
    expect(cmp.view()!.more(r, r.columns[0])).toBe(0);
    cmp.view()!.kb.set({ boardId: 'b-1', cardId: 'k-1', col: 1, index: 0, fromCol: 0, fromIndex: 0 });
    expect(cmp.view()!.more(r, r.columns[0])).toBe(0);
    expect(cmp.view()!.more(r, r.columns[3])).toBe(0);
  });

  it('rolls a refused move back, says so and reads the rows again', async () => {
    const { cmp, api, toast } = await setup({ move: () => throwError(() => new Error('409')) });
    const before = cmp.boards()[0];
    cmp.view()!.drop(cmp.rows()[0], dropEvent('k-2', 'c-1', 'c-1', 1, 0));
    expect(api.moveCard).toHaveBeenCalledWith('k-2', { columnId: 'c-1', beforeId: 'k-1' });
    expect(toast.error).toHaveBeenCalledWith('Die Karte konnte nicht verschoben werden.');
    expect(cmp.boards()[0]).toEqual(before);
    expect(api.pollMineBoards).toHaveBeenLastCalledWith(null);
  });

  it('keeps a newer row when a refused move answers late', async () => {
    const answer = new Subject<TodoCardTile>();
    const { cmp, api } = await setup({ move: () => answer });
    api.pollMineBoards.mockImplementation(() => new Subject<TodoAssignedPoll>());
    cmp.view()!.drop(cmp.rows()[0], dropEvent('k-2', 'c-1', 'c-1', 1, 0));
    cmp.commentsChanged({ id: 'k-1', commentCount: 4 });
    const newer = cmp.boards()[0];
    answer.error(new Error('x'));
    expect(cmp.boards()[0]).toBe(newer);
  });

  it('does not move a card of a read-only row or on a phone', async () => {
    const { cmp, api, key } = await setup();
    const ro = cmp.rows()[1];
    expect(cmp.view()!.canDrag(ro)).toBe(false);
    cmp.view()!.drop(ro, dropEvent('k-9', 't-1', 't-2', 0, 0));
    await key('Fehler prüfen', ' ');
    expect(cmp.view()!.kb()).toBeNull();
    expect(api.moveCard).not.toHaveBeenCalled();
    const phone = await setup({ phone: true });
    expect(phone.cmp.view()!.canDrag(phone.cmp.rows()[0])).toBe(false);
  });

  /** A reader moves an own card inside its read-only row (spec 003294). */
  it('moves a card with canEdit inside a read-only row', async () => {
    const mine = team({ cards: [tile({ id: 'k-9', boardId: 'b-9', columnId: 't-1', title: 'Fehler prüfen', assignees: [ME], canEdit: true })] });
    const { cmp, api, fixture, key } = await setup({
      boards: [row(), mine],
      move: () => of(tile({ id: 'k-9', boardId: 'b-9', columnId: 't-2', title: 'Fehler prüfen', assignees: [ME], canEdit: true })),
    });
    const ro = cmp.rows()[1];
    expect(cmp.view()!.canDrag(ro)).toBe(false);
    expect(cmp.view()!.canDrop(ro)).toBe(true);
    const lists = fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    const byId = new Map(lists.map((l) => [l.id, l]));
    expect(byId.get(rowDropId('t-1'))?.connectedTo).toEqual(mine.columns.map((c) => rowDropId(c.id)));
    expect(byId.get(rowDropId('c-1'))?.connectedTo).not.toContain(rowDropId('t-1'));
    await key('Fehler prüfen', ' ');
    expect(cmp.view()!.kb()).toMatchObject({ cardId: 'k-9' });
    await key('Fehler prüfen', 'Escape');
    cmp.view()!.drop(ro, dropEvent('k-9', 't-1', 't-2', 0, 0));
    expect(api.moveCard).toHaveBeenCalledWith('k-9', expect.objectContaining({ columnId: 't-2' }));
  });

  /** Without a drag, Space still opens the card of a read-only row. */
  it('lifts and puts down a card with Space without opening it, as Firefox clicks on keyup', async () => {
    const { cmp, on, api, settle } = await setup();
    firefoxSpace('Raum buchen');
    await settle();
    expect(cmp.view()!.kb()).toMatchObject({ cardId: 'k-1' });
    expect(on.openCard).not.toHaveBeenCalled();
    fireEvent.keyDown(screen.getByRole('button', { name: 'Raum buchen' }), { key: 'ArrowRight' });
    await settle();
    firefoxSpace('Raum buchen');
    await settle();
    expect(cmp.view()!.kb()).toBeNull();
    expect(api.moveCard).toHaveBeenCalledWith('k-1', { columnId: 'c-2' });
    expect(on.openCard).not.toHaveBeenCalled();
    firefoxSpace('Fehler prüfen');
    expect(on.openCard).toHaveBeenCalledWith('k-9');
  });

  it('lifts a card by touch only after a long press, so a swipe over the rows scrolls', async () => {
    const { fixture } = await setup();
    const drags = fixture.debugElement.queryAll(By.directive(CdkDrag));
    expect(drags.length).toBeGreaterThan(0);
    for (const d of drags) expect(d.injector.get(CdkDrag).dragStartDelay).toEqual({ touch: 400, mouse: 0 });
  });

  it('moves a card with the keyboard inside its row and names each step', async () => {
    const { cmp, api, key, item } = await setup();
    await key('Raum buchen', 'x');
    expect(cmp.view()!.kb()).toBeNull();
    await key('Raum buchen', ' ');
    expect(cmp.view()!.kb()).toMatchObject({ boardId: 'b-1', cardId: 'k-1', col: 0, index: 0 });
    expect(cmp.view()!.announce()).toContain('aufgenommen');
    await key('Raum buchen', 'ArrowDown');
    expect(cmp.view()!.kb()?.index).toBe(1);
    await key('Raum buchen', 'ArrowUp');
    await key('Raum buchen', 'ArrowUp');
    expect(cmp.view()!.kb()?.index).toBe(0);
    await key('Raum buchen', 'ArrowLeft');
    expect(cmp.view()!.kb()?.col).toBe(0);
    await key('Raum buchen', 'ArrowRight');
    await key('Raum buchen', 'ArrowLeft');
    expect(cmp.view()!.kb()?.col).toBe(0);
    await key('Raum buchen', 'ArrowRight');
    expect(cmp.view()!.kb()?.col).toBe(1);
    await key('Raum buchen', 'a');
    fireEvent.keyDown(item('Haushalt Kapitel 3'), { key: 'ArrowDown' });
    await key('Raum buchen', 'Enter');
    expect(api.moveCard).toHaveBeenCalledWith('k-1', { columnId: 'c-2' });
    expect(cmp.view()!.announce()).toBe('„Raum buchen“ abgelegt in In Arbeit.');
  });

  it('puts a lifted card back with Escape, Tab, the same place or a click elsewhere', async () => {
    const { cmp, api, key, settle } = await setup();
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'Escape');
    expect(cmp.view()!.kb()).toBeNull();
    expect(cmp.view()!.announce()).toContain('abgebrochen');
    await key('Raum buchen', ' ');
    await key('Raum buchen', 'Tab');
    expect(cmp.view()!.kb()).toBeNull();
    await key('Raum buchen', ' ');
    await key('Raum buchen', ' ');
    expect(api.moveCard).not.toHaveBeenCalled();
    await key('Raum buchen', ' ');
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Raum buchen' }));
    expect(cmp.view()!.kb()).not.toBeNull();
    fireEvent.pointerDown(document.body);
    await settle();
    expect(cmp.view()!.kb()).toBeNull();
    cmp.view()!.leaveDrag(new Event('focusin'));
    await key('Raum buchen', ' ');
    fireEvent.click(screen.getByRole('button', { name: /Studierendenparlament/ }));
    expect(cmp.view()!.kb()).toBeNull();
    await key('Fehler prüfen', 'ArrowDown');
  });

  it('shows a row as it is when the held card or the column is not in it', async () => {
    const { cmp } = await setup();
    const r = cmp.rows()[0];
    cmp.view()!.kb.set({ boardId: 'b-1', cardId: 'k-0', col: 1, index: 0, fromCol: 1, fromIndex: 0 });
    expect(cmp.view()!.list(r, r.columns[0]).map((c) => c.id)).toEqual(['k-1', 'k-2']);
    expect(cmp.view()!.list(r, { id: 'c-x', name: 'X', position: 9, isDone: false, cardCount: 0 })).toEqual([]);
    expect(cmp.view()!.more(r, { id: 'c-x', name: 'X', position: 9, isDone: true, cardCount: 0 })).toBe(0);
    cmp.view()!.kb.set(null);
    expect(cmp.view()!.more(r, { id: 'c-x', name: 'X', position: 9, isDone: true, cardCount: 0 })).toBe(0);
  });

  it('ends a keyboard drag on a row that left the rows without a word', async () => {
    const { cmp } = await setup();
    cmp.view()!.kb.set({ boardId: 'gone', cardId: 'k-0', col: 0, index: 0, fromCol: 0, fromIndex: 0 });
    cmp.view()!.announce.set('');
    cmp.view()!.leaveDrag(new Event('pointerdown'));
    expect(cmp.view()!.kb()).toBeNull();
    expect(cmp.view()!.announce()).toBe('');
  });

  it('polls with the ETag, keeps the rows on a 304 and drops a poll that a change overtook', async () => {
    const answers = new Subject<TodoAssignedPoll>();
    const { cmp, api } = await setup();
    api.pollMineBoards.mockImplementation(() => answers);
    cmp.poll();
    expect(api.pollMineBoards).toHaveBeenLastCalledWith('W/"r"');
    answers.next({ boards: null, etag: 'W/"r"' });
    expect(cmp.boards()).toHaveLength(2);
    cmp.poll();
    cmp.commentsChanged({ id: 'k-1', commentCount: 2 });
    answers.next({ boards: [], etag: 'W/"s"' });
    expect(cmp.boards()).toHaveLength(2);
  });

  /** A card that went to another board leaves the row of its old board. */
  it('follows the changes of the card drawer', async () => {
    const { cmp, api } = await setup();
    cmp.commentsChanged({ id: 'k-1', commentCount: 5 });
    expect(cmp.boards()[0].cards[0].commentCount).toBe(5);
    cmp.commentsChanged({ id: 'nope', commentCount: 1 });
    const calls = api.pollMineBoards.mock.calls.length;
    cmp.cardChanged(detail({ id: 'x', boardId: 'b-0' }));
    expect(api.pollMineBoards.mock.calls.length).toBe(calls);
    api.pollMineBoards.mockImplementation(() => new Subject<TodoAssignedPoll>());
    cmp.cardChanged(detail({ id: 'k-1', boardId: 'b-1', columnId: 'c-3', title: 'Raum buchen', assignees: [ME] }));
    expect(cmp.boards()[0].cards.find((c) => c.id === 'k-1')?.columnId).toBe('c-3');
    cmp.cardChanged(detail({ id: 'k-2', boardId: 'b-1', archivedAt: '2026-10-16T10:00:00Z' }));
    expect(cmp.boards()[0].cards.some((c) => c.id === 'k-2')).toBe(false);
    cmp.cardChanged(detail({ id: 'k-1', boardId: 'b-elsewhere' }));
    expect(cmp.boards()[0].cards.some((c) => c.id === 'k-1')).toBe(false);
    expect(api.pollMineBoards).toHaveBeenLastCalledWith(null);
    cmp.cardRemoved('k-9');
    expect(cmp.boards()[1].cards).toEqual([]);
    cmp.cardRemoved('nope');
    expect(api.pollMineBoards).toHaveBeenLastCalledWith(null);
  });

  it('moves a card from the row of its old board into the row of its new one', async () => {
    const { cmp, api } = await setup();
    api.pollMineBoards.mockImplementation(() => new Subject<TodoAssignedPoll>());
    cmp.cardChanged(detail({ id: 'k-1', boardId: 'b-9', columnId: 't-1', assignees: [ME] }));
    expect(cmp.boards()[0].cards.some((c) => c.id === 'k-1')).toBe(false);
    expect(cmp.boards()[1].cards.map((c) => c.id)).toContain('k-1');
  });
  it('reads every board for "Alle" and filters "Ich" by my id', async () => {
    const mixed = row({ cards: [tile({ id: 'k-1', title: 'Meins', assignees: [ME] }), tile({ id: 'k-2', title: 'Fremd' })] });
    const { api, cmp, fixture, settle } = await setup({ boards: [mixed], inputs: { source: 'all', me: 'me' } });
    expect(api.pollAllBoards).toHaveBeenCalledWith(null);
    expect(api.pollMineBoards).not.toHaveBeenCalled();
    expect(cmp.rows()[0].count).toBe(2);
    expect(cmp.openCount()).toBe(2);
    fixture.componentRef.setInput('filter', { ...NO_FILTER, assignee: 'me' });
    await settle();
    expect(cmp.rows()[0].count).toBe(1);
    cmp.poll();
    expect(api.pollAllBoards).toHaveBeenLastCalledWith('W/"a"');
  });

  /** The read-only row is neither source nor target. */
  it('connects the columns of every writable open row and the personal board', async () => {
    const { cmp, fixture, settle } = await setup({ inputs: { extraDrops: ['bv-list-p-1'] } });
    const own = row().columns.map((c) => rowDropId(c.id));
    expect(cmp.view()!.dropIds()).toEqual(own);
    expect(cmp.view()!.connected()).toEqual([...own, 'bv-list-p-1']);
    const lists = fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    const byId = new Map(lists.map((l) => [l.id, l]));
    expect(byId.get(rowDropId('c-1'))?.connectedTo).toEqual([...own, 'bv-list-p-1']);
    expect(byId.get(rowDropId('t-1'))?.connectedTo).toEqual([]);
    fireEvent.click(screen.getByRole('button', { name: /Studierendenparlament/ }));
    await settle();
    expect(cmp.view()!.dropIds()).toEqual([]);
    fixture.componentRef.setInput('phone', true);
    expect(cmp.view()!.dropIds()).toEqual([]);
  });

  it('transfers a card dropped on another row at once and takes the answer', async () => {
    const answer = new Subject<TodoCardDetail>();
    const third = team({ id: 'b-8', name: 'Dritte', columns: [{ id: 'z-1', name: 'Neu', position: 0, isDone: false, cardCount: 1 }], cards: [tile({ id: 'k-8', boardId: 'b-8', columnId: 'z-1', assignees: [ME] })] });
    const { cmp, api, on } = await setup({ boards: [row(), team({ canWrite: true }), third], transfer: () => answer });
    const [, other] = cmp.rows();
    cmp.view()!.drop(other, dropEvent('k-1', 'c-1', 't-1', 0, 0));
    expect(api.transferCard).toHaveBeenCalledWith('k-1', { boardId: 'b-9', columnId: 't-1', beforeId: 'k-9' });
    expect(cmp.boards()[0].cards.some((c) => c.id === 'k-1')).toBe(false);
    expect(cmp.boards()[1].cards.map((c) => c.id)).toEqual(['k-1', 'k-9']);
    expect(cmp.boards()[1].cards[0].boardId).toBe('b-9');
    answer.next(detail({ id: 'k-1', boardId: 'b-9', columnId: 't-1', title: 'Raum buchen', labelIds: [] }));
    expect(cmp.boards()[1].cards[0].title).toBe('Raum buchen');
    expect(on.transferred).toHaveBeenCalledWith(expect.objectContaining({ id: 'k-1', boardId: 'b-9' }));
    expect(api.moveCard).not.toHaveBeenCalled();
    expect(cmp.boards()[2]).toBe(third);
  });

  it('lets no card of a shared row into the row of the personal board', async () => {
    const personal = row({ id: 'b-0', name: 'Meine To-Dos', kind: 'personal', columns: [{ id: 'p-1', name: 'Offen', position: 0, isDone: false, cardCount: 0 }], cards: [] });
    const { fixture } = await setup({ boards: [personal, row()], inputs: { source: 'all' } });
    const lists = fixture.debugElement.queryAll(By.directive(CdkDropList)).map((d) => d.injector.get(CdkDropList));
    const byId = new Map(lists.map((l) => [l.id, l]));
    const own = byId.get(rowDropId('p-1'))!;
    const shared = byId.get(rowDropId('c-1'))!;
    expect(own.element.nativeElement.dataset['boardKind']).toBe('personal');
    expect(shared.element.nativeElement.dataset['boardKind']).toBe('team');
    const from = (list: CdkDropList) => ({ dropContainer: list }) as unknown as CdkDrag;
    expect(own.enterPredicate(from(shared), own)).toBe(false);
    expect(own.enterPredicate(from(own), own)).toBe(true);
    expect(shared.enterPredicate(from(own), shared)).toBe(true);
  });

  it('names a refused transfer into a personal board and a card moved meanwhile', async () => {
    const refused = (code: string) => () => throwError(() => new HttpErrorResponse({ status: 403, error: { code } }));
    const t = await setup({ boards: [row(), team({ canWrite: true })], transfer: refused('transfer_to_personal') });
    t.cmp.view()!.drop(t.cmp.rows()[1], dropEvent('k-1', 'c-1', 't-1', 0, 0));
    expect(t.toast.error).toHaveBeenCalledWith('Karten aus geteilten Boards können nicht ins persönliche Board verschoben werden.');
    const m = await setup({ move: () => throwError(() => new HttpErrorResponse({ status: 409, error: { code: 'card_moved' } })) });
    m.cmp.view()!.drop(m.cmp.rows()[0], dropEvent('k-2', 'c-1', 'c-2', 1, 0));
    expect(m.toast.error).toHaveBeenCalledWith('Die Karte konnte nicht verschoben werden.');
    expect(m.api.pollMineBoards).toHaveBeenLastCalledWith(null);
  });

  it('reports no count before the first read answers', async () => {
    const { on } = await setup({ poll: () => new Subject<TodoAssignedPoll>() });
    expect(on.matches).not.toHaveBeenCalled();
  });

  it('puts a refused transfer back with a toast and reads the rows again', async () => {
    const { cmp, api, toast } = await setup({
      boards: [row(), team({ canWrite: true })],
      transfer: () => throwError(() => new Error('x')),
    });
    const before = cmp.boards();
    const [, other] = cmp.rows();
    api.pollMineBoards.mockImplementation(() => new Subject<TodoAssignedPoll>());
    cmp.view()!.drop(other, dropEvent('k-2', 'c-1', 't-1', 1, 1));
    expect(api.transferCard).toHaveBeenCalledWith('k-2', { boardId: 'b-9', columnId: 't-1', afterId: 'k-9' });
    expect(toast.error).toHaveBeenCalledWith('Die Karte konnte nicht verschoben werden.');
    expect(cmp.boards()).toBe(before);
    expect(api.pollMineBoards).toHaveBeenLastCalledWith(null);
  });

  it('keeps a newer change when a transfer is refused late', async () => {
    const answer = new Subject<TodoCardDetail>();
    const { cmp, api } = await setup({ boards: [row(), team({ canWrite: true })], transfer: () => answer });
    api.pollMineBoards.mockImplementation(() => new Subject<TodoAssignedPoll>());
    cmp.view()!.drop(cmp.rows()[1], dropEvent('k-1', 'c-1', 't-1', 0, 0));
    cmp.commentsChanged({ id: 'k-9', commentCount: 3 });
    const changed = cmp.boards();
    answer.error(new Error('x'));
    expect(cmp.boards()).toBe(changed);
  });

  it('drops nothing on a read-only row and hands a card of the personal board to the page', async () => {
    const { cmp, api, on } = await setup();
    const [r, readOnly] = cmp.rows();
    cmp.view()!.drop(readOnly, dropEvent('k-1', 'c-1', 't-1', 0, 0));
    expect(api.transferCard).not.toHaveBeenCalled();
    cmp.view()!.drop(r, dropEvent('p-card', 'p-col', 'c-1', 0, 1));
    expect(on.dropIn).toHaveBeenCalledWith({ boardId: 'b-1', cardId: 'p-card', move: { columnId: 'c-1', afterId: 'k-1' } });
  });

  it('takes, receives and accepts a card that the page moves', async () => {
    const { cmp } = await setup();
    expect(cmp.take('nope')).toBeNull();
    const taken = cmp.take('k-9');
    expect(taken?.id).toBe('k-9');
    expect(cmp.boards()[1].cards).toEqual([]);
    const visitor = tile({ id: 'p-1', boardId: 'b-0', columnId: 'p-c', title: 'Privat' });
    cmp.receive(visitor, 'b-1', { columnId: 'c-2' });
    expect(cmp.boards()[0].cards.find((c) => c.id === 'p-1')).toMatchObject({ boardId: 'b-1', columnId: 'c-2' });
    expect(cmp.accept(detail({ id: 'p-1', boardId: 'b-1', columnId: 'c-2', title: 'Privat (neu)' }))).toBe(true);
    expect(cmp.boards()[0].cards.find((c) => c.id === 'p-1')?.title).toBe('Privat (neu)');
  });

  describe('live', () => {
    const notFound = () => throwError(() => new HttpErrorResponse({ status: 404 }));
    const tiles: Record<string, () => Observable<TodoCardTile>> = {
      'k-1': () => of(tile({ id: 'k-1', columnId: 'c-2', title: 'Raum buchen (neu)', assignees: [ME] })),
      'k-2': () => of(tile({ id: 'k-2', columnId: 'c-1', title: 'Haushalt Kapitel 3', assignees: [] })),
      'k-5': () => of(tile({ id: 'k-5', boardId: 'b-5', columnId: 'x-1', title: 'Neu', assignees: [ME] })),
      'k-9': notFound,
      'k-3': () => throwError(() => new Error('offline')),
    };
    const cardTile = (id: string) => tiles[id]();
    const wait = async (settle: () => Promise<void>) => {
      jest.advanceTimersByTime(300);
      await settle();
    };
    const cards = (cmp: TodoBoardRowsComponent) => cmp.boards().flatMap((b) => b.cards.map((c) => `${b.id}/${c.id}/${c.columnId}`));

    beforeEach(() => jest.useFakeTimers({ doNotFake: ['queueMicrotask', 'setImmediate', 'nextTick'] }));
    afterEach(() => jest.useRealTimers());

    /** k-1 moved, k-2 is not mine any more, k-3 failed and stays, and k-9 is gone (404). */
    it('takes the pings of its rows and of liveIds: a tile in place, mine only, removed, 404', async () => {
      const { cmp, api, live, settle } = await setup({ cardTile, inputs: { me: 'me', liveIds: ['b-5'] } });
      expect(live.boards()).toEqual(['b-1', 'b-5', 'b-9']);
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-1' });
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-1' });
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-2' });
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-3' });
      live.emit({ type: 'card_removed', boardId: 'b-1', cardId: 'k-9' });
      live.emit({ type: 'card', boardId: 'b-9', cardId: 'k-9' });
      live.emit({ type: 'card', boardId: 'x', cardId: 'k-1' });
      await wait(settle);
      expect(api.cardTile.mock.calls.map((c) => c[0])).toEqual(['k-1', 'k-2', 'k-3', 'k-9']);
      expect(cards(cmp).sort()).toEqual(['b-1/k-1/c-2', 'b-1/k-3/c-4']);
      live.emit({ type: 'card_removed', boardId: 'b-1', cardId: 'k-3' });
      await wait(settle);
      expect(cards(cmp)).toEqual(['b-1/k-1/c-2']);
      expect(live.boards()).toEqual(['b-1', 'b-5', 'b-9']);
    });

    it('reads the rows on a board ping and on a tile of a board without a row', async () => {
      const { api, live, settle } = await setup({ cardTile, inputs: { me: 'me', liveIds: ['b-5'] } });
      live.emit({ type: 'board', boardId: 'b-9' });
      await wait(settle);
      expect(api.pollMineBoards).toHaveBeenLastCalledWith('W/"r"');
      live.emit({ type: 'card', boardId: 'b-5', cardId: 'k-5' });
      await wait(settle);
      expect(api.pollMineBoards).toHaveBeenLastCalledWith(null);
    });

    it('"Meine To-Dos" without me reads the rows; "Alle" keeps a card of anybody', async () => {
      const mine = await setup({ cardTile });
      mine.live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-2' });
      await wait(mine.settle);
      expect(mine.api.pollMineBoards).toHaveBeenLastCalledWith(null);
      const all = await setup({ cardTile, inputs: { source: 'all', me: 'me' } });
      all.live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-2' });
      await wait(all.settle);
      expect(cards(all.cmp)).toContain('b-1/k-2/c-1');
    });

    it('waits while a card is held, the page holds or a move is in flight', async () => {
      const move = new Subject<TodoCardTile>();
      const { cmp, api, live, settle, fixture } = await setup({ cardTile, move: () => move, inputs: { me: 'me' } });
      cmp.view()!.ptr.set('c-1');
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-1' });
      await wait(settle);
      expect(api.cardTile).not.toHaveBeenCalled();
      cmp.view()!.ptr.set(null);
      fixture.componentRef.setInput('hold', true);
      await wait(settle);
      expect(api.cardTile).not.toHaveBeenCalled();
      fixture.componentRef.setInput('hold', false);
      const [r] = cmp.rows();
      cmp.view()!.drop(r, dropEvent('k-2', 'c-1', 'c-2', 1, 0));
      await wait(settle);
      expect(api.cardTile).not.toHaveBeenCalled();
      move.next(tile({ id: 'k-2', columnId: 'c-2', assignees: [ME] }));
      move.complete();
      await wait(settle);
      expect(api.cardTile).toHaveBeenCalledWith('k-1');
    });

    it('a tile that answers while a card is held goes round again', async () => {
      const answer = new Subject<TodoCardTile>();
      const { cmp, api, live, settle } = await setup({ cardTile: () => answer, inputs: { me: 'me' } });
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-1' });
      await wait(settle);
      cmp.view()!.ptr.set('c-1');
      answer.next(tile({ id: 'k-1', columnId: 'c-2', assignees: [ME] }));
      cmp.view()!.ptr.set(null);
      await wait(settle);
      expect(api.cardTile).toHaveBeenCalledTimes(2);
    });

    it('a transfer answer without me leaves the rows of "Meine To-Dos" with a toast (accept)', async () => {
      const { cmp, toast } = await setup({ inputs: { me: 'me' } });
      const kept = cmp.accept(detail({ id: 'k-1', boardId: 'b-1', boardName: 'AStA', columnId: 'c-2', assignees: [] }));
      expect(kept).toBe(false);
      expect(cards(cmp)).not.toContain('b-1/k-1/c-2');
      expect(cards(cmp).some((c) => c.includes('/k-1/'))).toBe(false);
      expect(toast.success).toHaveBeenCalledWith('Karte nach „AStA“ verschoben');
    });

    it('drops a tile answer that a change of the rows overtook and reads the card again', async () => {
      const answers: Subject<TodoCardTile>[] = [];
      const { cmp, api, live, settle } = await setup({
        cardTile: () => {
          const s = new Subject<TodoCardTile>();
          answers.push(s);
          return s;
        },
        inputs: { me: 'me' },
      });
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-1' });
      await wait(settle);
      expect(api.cardTile).toHaveBeenCalledTimes(1);
      cmp.commentsChanged({ id: 'k-2', commentCount: 4 });
      answers[0].next(tile({ id: 'k-1', columnId: 'c-4', title: 'Alt', assignees: [ME] }));
      expect(cards(cmp)).toContain('b-1/k-1/c-1');
      await wait(settle);
      expect(api.cardTile).toHaveBeenCalledTimes(2);
      answers[1].next(tile({ id: 'k-1', columnId: 'c-4', title: 'Neu', assignees: [ME] }));
      expect(cards(cmp)).toContain('b-1/k-1/c-4');
    });

    it('reads each card of a burst once: a live tile does not make the other answers stale', async () => {
      const answers = new Map<string, Subject<TodoCardTile>>();
      const { cmp, api, live, settle } = await setup({
        cardTile: (id: string) => {
          const s = new Subject<TodoCardTile>();
          answers.set(id, s);
          return s;
        },
        inputs: { me: 'me' },
      });
      for (const cardId of ['k-1', 'k-2', 'k-3']) live.emit({ type: 'card', boardId: 'b-1', cardId });
      await wait(settle);
      for (const id of ['k-1', 'k-2', 'k-3']) {
        answers.get(id)?.next(tile({ id, columnId: 'c-2', title: `${id} neu`, assignees: [ME] }));
      }
      await wait(settle);
      expect(api.cardTile).toHaveBeenCalledTimes(3);
      expect(cards(cmp).filter((c) => c.startsWith('b-1/')).sort()).toEqual(['b-1/k-1/c-2', 'b-1/k-2/c-2', 'b-1/k-3/c-2']);
    });

    it('drops a tile answer that a live removal overtook', async () => {
      const answers: Subject<TodoCardTile>[] = [];
      const { cmp, api, live, settle } = await setup({
        cardTile: () => {
          const s = new Subject<TodoCardTile>();
          answers.push(s);
          return s;
        },
        inputs: { me: 'me' },
      });
      live.emit({ type: 'card', boardId: 'b-1', cardId: 'k-1' });
      await wait(settle);
      live.emit({ type: 'card_removed', boardId: 'b-1', cardId: 'k-1' });
      await wait(settle);
      answers[0].next(tile({ id: 'k-1', columnId: 'c-2', title: 'Alt', assignees: [ME] }));
      expect(cards(cmp).some((c) => c.includes('/k-1/'))).toBe(false);
      await wait(settle);
      expect(api.cardTile).toHaveBeenCalledTimes(2);
    });
  });

  describe('on a phone', () => {
    function lead(over: Partial<TeamAssignedBoard> = {}): RowLead {
      const b = row({ id: 'p-1', name: 'Meine To-Dos', kind: 'personal', teamId: null, ...over });
      const cards = new Map(b.columns.map((c) => [c.id, b.cards.filter((k) => k.columnId === c.id)] as const));
      return { board: b, cards };
    }

    it('shows each row as one list in column order with the column tags, and no drag', async () => {
      const shuffled = row({ columns: [...row().columns].reverse() });
      const { container, fixture } = await setup({ phone: true, boards: [shuffled, team()] });
      expect(container.querySelector('.br__cols')).toBeNull();
      expect(fixture.debugElement.queryAll(By.directive(CdkDrag))).toHaveLength(0);
      expect(fixture.debugElement.queryAll(By.directive(CdkDropList))).toHaveLength(0);
      const list = screen.getByRole('list', { name: 'Studierendenparlament' });
      const items = within(list).getAllByRole('listitem');
      expect(items.map((i) => i.querySelector('.tt__open')?.textContent?.trim())).toEqual([
        'Raum buchen',
        'Haushalt Kapitel 3',
        'Bus anfragen',
      ]);
      expect(items.map((i) => i.querySelector('.tt__col')?.textContent?.trim())).toEqual(['Offen', 'Offen', 'Erledigt']);
      expect(items[2]).toHaveClass('tt--done');
    });

    it('keeps the done preview and its "more" item in the list', async () => {
      const done = Array.from({ length: DONE_PREVIEW + 2 }, (_, i) =>
        tile({ id: `d-${i}`, columnId: 'c-4', title: `Fertig ${i}`, assignees: [ME] }),
      );
      const { settle } = await setup({ phone: true, boards: [row({ cards: done })] });
      const list = screen.getByRole('list', { name: 'Studierendenparlament' });
      expect(list.querySelectorAll('app-todo-card-tile-view')).toHaveLength(DONE_PREVIEW);
      fireEvent.click(within(list).getByRole('button', { name: /2 weitere/ }));
      await settle();
      expect(list.querySelectorAll('app-todo-card-tile-view')).toHaveLength(DONE_PREVIEW + 2);
    });

    /**
     * The page counts the cards of its board, so the matches count only the rows. A row of the same
     * board as the lead is not shown twice.
     */
    it('puts the personal board first, with the empty state when it has no card', async () => {
      const { fixture, settle, on, container } = await setup({ phone: true, inputs: { lead: lead() } });
      const heads = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent?.replace(/\s+/g, ' ').trim());
      expect(heads[0]).toBe('Meine To-Dos');
      expect(heads).toHaveLength(3);
      expect(on.matches).toHaveBeenLastCalledWith(4);
      const empty = lead();
      fixture.componentRef.setInput('lead', { ...empty, cards: new Map() });
      await settle();
      const section = container.querySelector('[data-board-id="p-1"]') as HTMLElement;
      expect(within(section).getByText('Keine Karten').closest('app-empty-state')).toHaveClass('br__empty');
      expect(within(section).queryByRole('list')).toBeNull();
      fixture.componentRef.setInput('lead', lead({ id: 'b-1' }));
      await settle();
      expect(container.querySelectorAll('[data-board-id="b-1"]')).toHaveLength(1);
    });

    it('collapses a section of the list', async () => {
      const { settle } = await setup({ phone: true });
      fireEvent.click(screen.getByRole('button', { name: /Studierendenparlament/ }));
      await settle();
      expect(screen.queryByRole('list', { name: 'Studierendenparlament' })).toBeNull();
    });

    /** The release after the press does not open the card. */
    it('asks for the menu on a long press of a writable tile, not of a read-only one', async () => {
      const { on } = await setup({ phone: true });
      jest.useFakeTimers();
      try {
        const press = (title: string) => {
          const button = screen.getByRole('button', { name: title });
          button.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }));
          jest.advanceTimersByTime(LONG_PRESS_MS);
          button.dispatchEvent(new MouseEvent('pointerup', { bubbles: true }));
          button.click();
        };
        press('Raum buchen');
        expect(on.menu).toHaveBeenCalledTimes(1);
        const req = on.menu.mock.calls[0][0];
        expect(req).toMatchObject({ boardId: 'b-1', boardKind: 'team', card: { id: 'k-1' } });
        expect(req.columns.map((c: { name: string }) => c.name)).toEqual(['Offen', 'In Arbeit', 'Wartet', 'Erledigt']);
        expect(on.openCard).not.toHaveBeenCalled();
        press('Fehler prüfen');
        expect(on.menu).toHaveBeenCalledTimes(1);
        expect(on.openCard).toHaveBeenCalledWith('k-9');
      } finally {
        jest.useRealTimers();
      }
    });

    it('moves a card to the end of a column for the sheet', async () => {
      const { cmp, api } = await setup({ phone: true });
      cmp.moveTo('k-1', 'c-2');
      expect(api.moveCard).toHaveBeenCalledWith('k-1', { columnId: 'c-2' });
      expect(cmp.boards()[0].cards.find((c) => c.id === 'k-1')?.columnId).toBe('c-2');
      cmp.moveTo('nope', 'c-2');
      expect(api.moveCard).toHaveBeenCalledTimes(1);
    });
  });
});
