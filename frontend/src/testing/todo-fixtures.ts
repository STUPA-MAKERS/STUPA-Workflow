/**
 * Test data of the to-do specs: a team board with four columns (the last is done), two
 * labels and three cards, a card detail and the board list.
 */
import type { Provider } from '@angular/core';
import { of } from 'rxjs';
import {
  TodosApiService,
  type TodoAssignedBoard,
  type TodoBoard,
  type TodoBoardSummary,
  type TodoCardDetail,
  type TodoCardTile,
  type LinkRow,
  type LinksOut,
  type TodoLink,
  type TodoLinkedCard,
  type TodoMember,
} from '../app/core/api/todos.service';
import type { Uuid } from '../app/core/api/models';
import { asKit, kitView, type OLD } from '../app/core/kit/kit-names';
import type { TodoLink as KitTodoLink } from '@stupa-makers/ui-kit/views/board';

export const TODAY = '2026-10-16';

/**
 * A to-do API without linked cards and without boards, for pages that show the
 * back-references "Verknüpft", the due cards of the start page or the tab of a Team.
 */
export const NO_LINKED_TODOS: Provider = {
  provide: TodosApiService,
  useValue: {
    linked: () => of([]),
    links: () => of({ canLink: false, links: [] }),
    boards: () => of([]),
    mine: () => of({ items: [], dueSoonCount: 0 }),
  },
};

/** A link row of `GET /links`; a card end carries its card. */
export function linkRow(over: Partial<LinkRow> = {}): LinkRow {
  return {
    id: 'l-1',
    kind: 'invoice',
    targetId: 'i-1',
    accessible: true,
    title: 'RE-2026-17',
    url: '/invoices?id=i-1',
    detail: null,
    granted: false,
    card: null,
    removable: false,
    createdAt: '2026-10-01T10:00:00Z',
    ...over,
  };
}

/** The answer of `GET /links` with the cards first and then `rows`. */
export function linksOf(
  cards: readonly Partial<TodoLinkedCard>[] = [],
  rows: readonly LinkRow[] = [],
  canLink = false,
): LinksOut {
  const cardRows = cards.map((card, i) =>
    linkRow({
      id: `l-card-${i}`,
      kind: 'todo',
      targetId: card.id ?? `k-${i}`,
      title: card.title ?? null,
      url: null,
      card: card as TodoLinkedCard,
    }),
  );
  return { canLink, links: [...cardRows, ...rows] };
}

/** A link that fits the link of the app and of the kit (spec 003702). */
export function link(over: Partial<TodoLink> = {}): TodoLink & KitTodoLink {
  return asKit<TodoLink & KitTodoLink>({
    id: 'li-1',
    kind: 'application',
    targetId: 'a-1',
    accessible: true,
    title: 'Lerncafé',
    url: '/applications/a-1',
    detail: null,
    ...over,
  });
}

export function tile(over: Partial<TodoCardTile> = {}): TodoCardTile {
  return {
    id: 'k-1',
    boardId: 'b-1',
    columnId: 'c-1',
    rank: 'a',
    title: 'Protokoll gegenlesen',
    dueDate: null,
    completedAt: null,
    labelIds: [],
    assignees: [],
    checklist: { done: 0, total: 0 },
    commentCount: 0,
    primaryLink: null,
    linkCount: 0,
    version: 1,
    createdAt: '2026-10-01T10:00:00Z',
    updatedAt: '2026-10-01T10:00:00Z',
    canEdit: false,
    ...over,
  };
}

/** A board of the kit that also carries the field name of the app for its team (spec 003702). */
export type TeamBoard = TodoBoard & { readonly teamId: Uuid | null };

/** A row of "Alle" with the field name of the app for its team; `assignedBoard` adds the kit name. */
export type TeamAssignedBoard = Omit<TodoAssignedBoard, `${typeof OLD}Id`> & { readonly teamId: Uuid | null };

/** A row of "Alle" of the kit from a row with the field names of the app (spec 003702). */
export function assignedBoard(row: TeamAssignedBoard): TodoAssignedBoard & { readonly teamId: Uuid | null } {
  return kitView<TodoAssignedBoard & { readonly teamId: Uuid | null }>(row);
}

export function board(over: Partial<TeamBoard> = {}): TeamBoard {
  const cards = over.cards ?? [
    tile({ id: 'k-1', columnId: 'c-1', title: 'Raum buchen' }),
    tile({ id: 'k-2', columnId: 'c-1', title: 'Haushalt Kapitel 3', labelIds: ['l-1'] }),
    tile({ id: 'k-3', columnId: 'c-4', title: 'Bus anfragen', completedAt: '2026-10-10T10:00:00Z' }),
  ];
  const columns = (over.columns ?? [
    { id: 'c-1', name: 'Offen', position: 0, isDone: false, cardCount: 0 },
    { id: 'c-2', name: 'In Arbeit', position: 1, isDone: false, cardCount: 0 },
    { id: 'c-3', name: 'Wartet', position: 2, isDone: false, cardCount: 0 },
    { id: 'c-4', name: 'Erledigt', position: 3, isDone: true, cardCount: 0 },
  ]).map((c) => ({ ...c, cardCount: cards.filter((k) => k.columnId === c.id).length }));
  return kitView<TeamBoard>({
    id: 'b-1',
    name: 'Studierendenparlament',
    kind: 'team',
    teamId: 'g-1',
    archiveAfterDays: 30,
    canWrite: true,
    canConfigure: true,
    labels: [
      { id: 'l-1', name: 'Haushalt', color: 'amber' },
      { id: 'l-2', name: 'Sitzung', color: 'blue' },
    ],
    archivedCount: 0,
    ...over,
    columns,
    cards,
  });
}

export function summary(over: Partial<TodoBoardSummary> = {}): TodoBoardSummary {
  return {
    id: 'b-1',
    name: 'Studierendenparlament',
    kind: 'team',
    teamId: 'g-1',
    canWrite: true,
    canConfigure: true,
    openCount: 2,
    ...over,
  };
}

export const BOARDS: TodoBoardSummary[] = [
  summary({ id: 'b-0', name: 'Meine To-Dos', kind: 'personal', teamId: null, canConfigure: true, openCount: 1 }),
  summary(),
  summary({ id: 'b-2', name: 'Fachschaft Informatik', teamId: 'g-2', canConfigure: false, openCount: 4 }),
  summary({ id: 'b-3', name: 'Plattform', kind: 'team', teamId: null, canConfigure: false, openCount: 6 }),
];

export const MEMBERS: TodoMember[] = [
  { principalId: 'p-1', displayName: 'Selin Yıldız' },
  { principalId: 'p-2', displayName: 'Jonas Weber' },
  { principalId: 'p-3', displayName: null },
];

export function detail(over: Partial<TodoCardDetail> = {}): TodoCardDetail {
  return {
    ...tile({ id: 'k-1', title: 'Raum buchen', dueDate: '2026-10-23' }),
    descriptionMd: 'Raum **A 101**',
    boardName: 'Studierendenparlament',
    boardKind: 'team',
    canWrite: true,
    canComment: true,
    columns: [
      { id: 'c-1', name: 'Offen', isDone: false },
      { id: 'c-2', name: 'In Arbeit', isDone: false },
      { id: 'c-4', name: 'Erledigt', isDone: true },
    ],
    labels: [{ id: 'l-1', name: 'Haushalt', color: 'amber' }],
    boardLabels: [
      { id: 'l-1', name: 'Haushalt', color: 'amber' },
      { id: 'l-2', name: 'Sitzung', color: 'blue' },
    ],
    createdBy: { principalId: 'p-1', displayName: 'Selin Yıldız' },
    links: [link()],
    checklistItems: [
      { id: 'i-1', text: 'Termin klären', done: true, position: 0 },
      { id: 'i-2', text: 'Raum anfragen', done: false, position: 1 },
    ],
    events: [],
    comments: [],
    archivedAt: null,
    // A reader edits only an own card (spec 003294): follow `canWrite` unless given.
    canEdit: over.canWrite ?? true,
    ...over,
  };
}

/** Let `mediaQuery(MEDIA.phone)` match (restore with `jest.restoreAllMocks()`). */
export function asPhone(phoneQuery: string): void {
  jest.spyOn(window, 'matchMedia').mockImplementation(
    (query: string) =>
      ({
        matches: query === phoneQuery,
        media: query,
        onchange: null,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        addListener: () => undefined,
        removeListener: () => undefined,
        dispatchEvent: () => false,
      }) as MediaQueryList,
  );
}
