/**
 * API of the to-dos (`/api/todos`): boards, cards and their links.
 *
 * A board is a team board (the members of its team, plus its entries, spec 003067), a
 * free board (its entries: teams and persons with a role, spec 001060-001078), a personal
 * board (the owner) or a permission board (holders of its permission, spec 003073). A board or a card the caller may not read
 * answers 404. The client only binds the data; the server stays authoritative.
 */
import { HttpClient, HttpErrorResponse, HttpHeaders, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { catchError, map, of, switchMap, throwError, type Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { I18nMap, IsoDateTime, MessageAttachment, MessageFiles, Page, PersonRef, Uuid } from '@core/api/models';
import { messageFiles } from '@core/api/mappers';
import { skipLoading } from '@stupa-makers/ui-kit';
import { detailContext } from '@core/cache/cache.interceptor';
import { httpParams } from './http-params';

export type TodoBoardKind = 'team' | 'free' | 'personal';
/** The role of a member entry of a board: read, write, or write and manage. */
export type TodoEntryRole = 'read' | 'edit' | 'manage';
export type TodoLabelColor = 'green' | 'blue' | 'violet' | 'amber' | 'red' | 'gray';
export type TodoLinkKind =
  | 'application'
  | 'meeting'
  | 'agenda_item'
  | 'protocol'
  | 'vote'
  | 'appointment'
  | 'gremium'
  | 'invoice'
  | 'expense'
  | 'order'
  | 'event'
  | 'budget'
  | 'plan_version'
  | 'todo'
  | 'document'
  | 'paperless'
  | 'nextcloud'
  | 'url';
export type TodoVoteStatus = 'draft' | 'open' | 'closed' | 'cancelled';
export type TodoVoteResult = 'passed' | 'rejected' | 'tie' | 'elected' | 'runoff' | 'no_majority';

export interface TodoBoardSummary {
  readonly id: Uuid;
  readonly name: string;
  readonly kind: TodoBoardKind;
  /** The own team of a team board, else null. */
  readonly teamId?: Uuid | null;
  /** The Gremium of the own team when it is inherent, else null. */
  readonly gremiumId: Uuid | null;
  readonly canWrite: boolean;
  readonly canConfigure: boolean;
  /** Not archived, not in the done column. */
  readonly openCount: number;
  /** A free board that its managers archived (spec 001068). */
  readonly archived?: boolean;
  /** The Gremien on whose agenda a card of the board can go (spec 001069). */
  readonly agendaGremiumIds?: readonly Uuid[];
}

export interface TodoColumn {
  readonly id: Uuid;
  readonly name: string;
  readonly position: number;
  readonly isDone: boolean;
  readonly cardCount: number;
}

export interface TodoLabel {
  readonly id: Uuid;
  readonly name: string;
  readonly color: TodoLabelColor;
}

/** The facts of a link target; only the fields of its kind are set. */
export interface TodoLinkDetail {
  readonly stateLabel?: I18nMap | null;
  readonly date?: string | null;
  readonly meetingTitle?: string | null;
  readonly position?: number | null;
  readonly number?: string | null;
  readonly boardName?: string | null;
  readonly columnName?: string | null;
  readonly isDone?: boolean | null;
  /** Invoice (gross) or booking amount, a decimal string in EUR. */
  readonly amount?: string | null;
  /** The supplier of an invoice, the correspondent of a booking. */
  readonly counterparty?: string | null;
  /** The path key of the cost centre of a booking ("VS-800-04"). */
  readonly costCentre?: string | null;
  readonly invoiceStatus?: 'open' | 'paid' | null;
  readonly bookingKind?: 'expense' | 'income' | null;
  readonly voteStatus?: TodoVoteStatus | null;
  readonly voteResult?: TodoVoteResult | null;
  /** A Termin: its last day, its times (`HH:MM:SS`) and its place. `date` is its first day. */
  readonly endDate?: string | null;
  readonly startTime?: string | null;
  readonly endTime?: string | null;
  readonly place?: string | null;
  /** The name of the document type of a Paperless document. */
  readonly documentType?: string | null;
  /** The status of a Bestellung. */
  /** The key of a status of the list of the Bestellungen (spec 003035). */
  readonly orderStatus?: string | null;
  /** The type of a Nextcloud file; a folder has none. */
  readonly contentType?: string | null;
  /** A Nextcloud folder. */
  readonly folder?: boolean | null;
  /** The status key of an Event (`StatusCatalog`, list `event`). */
  readonly eventStatus?: string | null;
  /** The normalised address of a web link (spec 003390). */
  readonly address?: string | null;
}

export interface TodoLink {
  readonly id: Uuid;
  readonly kind: TodoLinkKind;
  readonly targetId: Uuid;
  /** false: title, url and detail are null ("<Kind> (kein Zugriff)"). */
  readonly accessible: boolean;
  readonly title: string | null;
  readonly url: string | null;
  readonly detail: TodoLinkDetail | null;
  /** Readable only through this card (spec 000487): no url, the card opens a read sheet. */
  readonly granted?: boolean;
  /** The cloud of a Nextcloud file did not answer (spec 003257). */
  readonly unavailable?: boolean;
}

/** One fact of a link target in the read sheet; `label` is the label of a form field. */
export interface TodoViewFact {
  readonly key: string;
  readonly label: Readonly<Record<string, string>> | null;
  readonly value: string;
  readonly format: 'text' | 'money' | 'date' | 'markdown';
}

/** A TOP of a meeting, a vote of a TOP (`meta`: result or status) or a checklist item. */
export interface TodoViewRow {
  readonly title: string;
  readonly meta: string | null;
  readonly done: boolean | null;
}

/** A link target as a card reader sees it: read only, without PII and without links. */
export interface TodoLinkView {
  readonly kind: TodoLinkKind;
  readonly title: string;
  readonly detail: TodoLinkDetail;
  readonly facts: readonly TodoViewFact[];
  readonly rows: readonly TodoViewRow[];
}

export interface TodoCardTile {
  readonly id: Uuid;
  readonly boardId: Uuid;
  readonly columnId: Uuid;
  readonly rank: string;
  readonly title: string;
  /** `YYYY-MM-DD`. */
  readonly dueDate: string | null;
  readonly completedAt: IsoDateTime | null;
  readonly labelIds: readonly Uuid[];
  readonly assignees: readonly PersonRef[];
  readonly checklist: { readonly done: number; readonly total: number };
  readonly commentCount: number;
  readonly primaryLink: TodoLink | null;
  readonly linkCount: number;
  readonly version: number;
  readonly createdAt: IsoDateTime;
  readonly updatedAt: IsoDateTime;
  /** The caller changes the fields and the column of the card (spec 003294). */
  readonly canEdit: boolean;
}

export interface TodoBoard {
  readonly id: Uuid;
  readonly name: string;
  readonly kind: TodoBoardKind;
  /** The own team of a team board, else null. */
  readonly teamId?: Uuid | null;
  /** The Gremium of the own team when it is inherent, else null. */
  readonly gremiumId: Uuid | null;
  readonly archiveAfterDays: number | null;
  readonly canWrite: boolean;
  readonly canConfigure: boolean;
  readonly columns: readonly TodoColumn[];
  readonly labels: readonly TodoLabel[];
  readonly cards: readonly TodoCardTile[];
  readonly archivedCount: number;
  readonly archived?: boolean;
  /** The Gremien on whose agenda a card of the board can go (spec 001069). */
  readonly agendaGremiumIds?: readonly Uuid[];
}

export interface TodoCheckItem {
  readonly id: Uuid;
  readonly text: string;
  readonly done: boolean;
  readonly position: number;
}

export type TodoEventKind =
  | 'created'
  | 'moved'
  | 'assigned'
  | 'due'
  | 'linked'
  | 'unlinked'
  | 'checklist'
  | 'renamed'
  | 'archived'
  | 'restored';

export interface TodoEvent {
  readonly id: Uuid;
  readonly kind: TodoEventKind;
  readonly actor: PersonRef | null;
  readonly at: IsoDateTime;
  readonly payload: Readonly<Record<string, unknown>>;
}

export interface TodoComment {
  readonly id: Uuid;
  readonly author: PersonRef;
  readonly body: string;
  readonly mentions: readonly PersonRef[];
  readonly at: IsoDateTime;
  readonly editedAt: IsoDateTime | null;
  readonly isOwn: boolean;
  /** The files of the comment, oldest first. */
  readonly attachments: readonly MessageAttachment[];
}

export interface TodoCardDetail extends TodoCardTile {
  readonly descriptionMd: string | null;
  readonly boardName: string;
  readonly boardKind: TodoBoardKind;
  readonly canWrite: boolean;
  /** A role on the board, `Lesen` included, writes comments (spec 003293). */
  readonly canComment: boolean;
  readonly columns: readonly {
    readonly id: Uuid;
    readonly name: string;
    readonly isDone: boolean;
  }[];
  readonly labels: readonly TodoLabel[];
  readonly boardLabels: readonly TodoLabel[];
  readonly createdBy: PersonRef;
  readonly links: readonly TodoLink[];
  readonly checklistItems: readonly TodoCheckItem[];
  readonly events: readonly TodoEvent[];
  readonly comments: readonly TodoComment[];
  readonly archivedAt: IsoDateTime | null;
}

export interface TodoCardCreate {
  readonly boardId: Uuid;
  /** Default: the first column by position. */
  readonly columnId?: Uuid;
  readonly title: string;
  readonly descriptionMd?: string | null;
  readonly dueDate?: string | null;
  readonly assigneeIds?: readonly Uuid[];
  readonly labelIds?: readonly Uuid[];
  readonly links?: readonly NewLinkIn[];
  /** The checklist, every item open (a duplicate, spec 000554). */
  readonly checklist?: readonly string[];
}

/** Content edits; `version` guards them (409 `card_version_conflict`). */
export interface TodoCardPatch {
  readonly version: number;
  readonly title?: string;
  readonly descriptionMd?: string | null;
  readonly dueDate?: string | null;
}

/** A move: `beforeId` places the card directly above that card, `afterId` directly
 *  below it; neither puts it at the end of the column. */
export interface TodoCardMove {
  readonly columnId: Uuid;
  readonly beforeId?: Uuid | null;
  readonly afterId?: Uuid | null;
}

/**
 * A move to another board: into `columnId` (default: the first column), between
 * `afterId` (above) and `beforeId` (below) as in a move, else at the end.
 */
export interface TodoCardTransfer {
  readonly boardId: Uuid;
  readonly columnId?: Uuid | null;
  readonly beforeId?: Uuid | null;
  readonly afterId?: Uuid | null;
}

export interface TodoMineItem extends TodoCardTile {
  readonly boardName: string;
  readonly boardKind: TodoBoardKind;
  readonly columnName: string;
  readonly labels: readonly TodoLabel[];
}

/** The open cards assigned to the caller over all boards. */
export interface TodoMine {
  readonly items: readonly TodoMineItem[];
  /** Cards due within 7 days, overdue included. */
  readonly dueSoonCount: number;
}

/**
 * A board of `GET /todos/mine/boards` (the rows under "Meine To-Dos") or of
 * `GET /todos/all/boards` (the meta-board "Alle"): all its columns and labels, and its
 * live cards (done ones too): under "mine" only the ones assigned to the caller, under
 * "all" every one. `cardCount` of a column counts those cards.
 */
export interface TodoAssignedBoard {
  readonly id: Uuid;
  readonly name: string;
  readonly kind: TodoBoardKind;
  /** The own team of a team board, else null. */
  readonly teamId?: Uuid | null;
  /** The Gremium of the own team when it is inherent, else null. */
  readonly gremiumId: Uuid | null;
  readonly canWrite: boolean;
  readonly columns: readonly TodoColumn[];
  readonly labels: readonly TodoLabel[];
  readonly cards: readonly TodoCardTile[];
}

/** The answer of a poll of the rows: the boards and their ETag, or `boards: null` for 304. */
export interface TodoAssignedPoll {
  readonly boards: readonly TodoAssignedBoard[] | null;
  readonly etag: string | null;
}

/** A hit of the link picker. */
export interface TodoLinkTarget {
  readonly kind: TodoLinkKind;
  readonly targetId: Uuid;
  readonly title: string;
  readonly detail: TodoLinkDetail;
  /** The title that the person typed for a web link in the picker (spec 003395). */
  readonly typedTitle?: string;
}

/** The board settings a configurer may change. */
export interface TodoBoardPatch {
  readonly name?: string;
  readonly archiveAfterDays?: number | null;
}

/** A member entry of a board: a team or a person with a role (spec 001062, 003068). */
export interface TodoBoardEntry {
  /** Null for the own team of a team board, which has no row. */
  readonly id: Uuid | null;
  readonly kind: 'team' | 'person';
  readonly targetId: Uuid;
  readonly name: string;
  readonly role: TodoEntryRole;
  /** The own team of a team board: it cannot change or go (spec 001077). */
  readonly fixed: boolean;
  /** The Gremium of an inherent team, else null. */
  readonly gremiumId?: Uuid | null;
  readonly logoUrl?: string | null;
}

/** A new member entry: exactly one of `teamId` and `principalId`. */
export interface TodoBoardEntryIn {
  readonly teamId?: Uuid;
  readonly principalId?: Uuid;
  readonly role: TodoEntryRole;
}

/** A team of the shared picker: `gremiumId` and `logoUrl` of an inherent team. */
export interface TodoEntryTeam {
  readonly id: Uuid;
  readonly name: string;
  readonly gremiumId: Uuid | null;
  readonly parentName: string | null;
  readonly logoUrl: string | null;
}

/** The hits of the shared picker (`GET /todos/entry-options`, spec 001074, 003071). */
export interface TodoEntryOptions {
  readonly teams: readonly TodoEntryTeam[];
  readonly persons: readonly { readonly id: Uuid; readonly name: string }[];
}

/** The answer of a poll: a new board and its ETag, or `board: null` for 304. */
export interface TodoBoardPoll {
  readonly board: TodoBoard | null;
  readonly etag: string | null;
}

/** A card that links an application, a meeting or an agenda item. */
export interface TodoLinkedCard {
  readonly id: Uuid;
  readonly boardId: Uuid;
  readonly boardName: string;
  readonly title: string;
  readonly columnName: string;
  readonly isDone: boolean;
  readonly dueDate: string | null;
  readonly assignees: readonly PersonRef[];
}

/** The hits of the link picker and whether Paperless and Nextcloud answered. */
export interface LinkSearch {
  readonly hits: readonly TodoLinkTarget[];
  readonly paperlessDown: boolean;
  /** A configured cloud did not answer (spec 003259). */
  readonly nextcloudDown: boolean;
}

/** One end of a link: the kind and the id of an element (spec 001402). */
export interface LinkEnd {
  readonly kind: TodoLinkKind;
  readonly id: Uuid;
}

/** A web address as the end of a new link: its address and a title (spec 003390). */
export interface UrlLinkEnd {
  readonly kind: 'url';
  readonly url: string;
  readonly title?: string;
}

/** A link of a new card: an element by its id, or a web address. */
export type NewLinkIn =
  | { readonly kind: TodoLinkKind; readonly targetId: Uuid }
  | UrlLinkEnd;

/** The end of a new link to a hit of the picker; a web address goes by its address. */
export function targetEnd(hit: TodoLinkTarget): LinkEnd | UrlLinkEnd {
  if (hit.kind !== 'url') return { kind: hit.kind, id: hit.targetId };
  const title = hit.typedTitle?.trim();
  return { kind: 'url', url: hit.detail.address ?? '', ...(title ? { title } : {}) };
}

/** A link of an element as its reader sees it (`GET /links`, spec 001407). */
export interface LinkRow extends TodoLink {
  /** The card of a card end that the reader reads; null for any other kind. */
  readonly card: TodoLinkedCard | null;
  /** The reader may take the link off (spec 001404). */
  readonly removable: boolean;
  readonly createdAt: string;
}

/** The links of an element: a linked Event first, then by kind, the newest first. */
export interface LinksOut {
  /** The reader may change the element, so the reader may link it. */
  readonly canLink: boolean;
  readonly links: readonly LinkRow[];
}

/** An assignable person of a board; also the @-mention list. */
export interface TodoMember {
  readonly principalId: Uuid;
  readonly displayName: string | null;
}

/** The most cards that one `cards()` read asks for (`CARD_BATCH` of the API). */
export const CARD_BATCH = 50;

@Injectable({ providedIn: 'root' })
export class TodosApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  /** The boards of the caller: personal, the team boards by name, free, permission. */
  boards(gremiumId?: Uuid | null): Observable<TodoBoardSummary[]> {
    const params = httpParams({ gremiumId: gremiumId || undefined });
    return this.http.get<TodoBoardSummary[]>(`${this.base}/todos/boards`, {
      params,
      context: skipLoading(),
    });
  }

  board(boardId: Uuid): Observable<TodoBoard> {
    return this.http.get<TodoBoard>(`${this.base}/todos/boards/${boardId}`, { context: skipLoading() });
  }

  /**
   * Read the board again with `If-None-Match`. A 304 gives `board: null`, so the caller
   * keeps its state.
   */
  pollBoard(boardId: Uuid, etag: string | null): Observable<TodoBoardPoll> {
    const headers = etag ? new HttpHeaders().set('If-None-Match', etag) : new HttpHeaders();
    return this.http
      .get<TodoBoard>(`${this.base}/todos/boards/${boardId}`, {
        headers,
        observe: 'response',
        context: skipLoading(),
      })
      .pipe(
        map((res) => ({ board: res.body, etag: res.headers.get('ETag') })),
        catchError((err: unknown) =>
          err instanceof HttpErrorResponse && err.status === 304
            ? of({ board: null, etag })
            : throwError(() => err),
        ),
      );
  }

  /** The archived free boards that the caller reads (spec 001068). */
  archivedBoards(): Observable<TodoBoardSummary[]> {
    return this.http.get<TodoBoardSummary[]>(`${this.base}/todos/boards`, {
      params: httpParams({ archived: true }),
      context: skipLoading(),
    });
  }

  /** A new free board with its entries; needs `todo.create_board` (spec 001061). */
  createBoard(name: string, entries: readonly TodoBoardEntryIn[]): Observable<TodoBoard> {
    return this.http.post<TodoBoard>(`${this.base}/todos/boards`, { name, entries }, { context: skipLoading() });
  }

  /** Delete an archived free board; admins only (spec 001068). */
  deleteBoard(boardId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/todos/boards/${boardId}`, { context: skipLoading() });
  }

  archiveBoard(boardId: Uuid): Observable<TodoBoardSummary> {
    return this.http.post<TodoBoardSummary>(`${this.base}/todos/boards/${boardId}/archive`, null, {
      context: skipLoading(),
    });
  }

  restoreBoard(boardId: Uuid): Observable<TodoBoardSummary> {
    return this.http.post<TodoBoardSummary>(`${this.base}/todos/boards/${boardId}/restore`, null, {
      context: skipLoading(),
    });
  }

  /** The member entries of a board: the own team first, then teams and persons. */
  entries(boardId: Uuid): Observable<TodoBoardEntry[]> {
    return this.http.get<TodoBoardEntry[]>(`${this.base}/todos/boards/${boardId}/entries`, {
      context: skipLoading(),
    });
  }

  addEntry(boardId: Uuid, body: TodoBoardEntryIn): Observable<TodoBoardEntry[]> {
    return this.http.post<TodoBoardEntry[]>(`${this.base}/todos/boards/${boardId}/entries`, body, {
      context: skipLoading(),
    });
  }

  patchEntry(boardId: Uuid, entryId: Uuid, role: TodoEntryRole): Observable<TodoBoardEntry[]> {
    return this.http.patch<TodoBoardEntry[]>(`${this.base}/todos/boards/${boardId}/entries/${entryId}`, { role }, {
      context: skipLoading(),
    });
  }

  removeEntry(boardId: Uuid, entryId: Uuid): Observable<TodoBoardEntry[]> {
    return this.http.delete<TodoBoardEntry[]>(`${this.base}/todos/boards/${boardId}/entries/${entryId}`, {
      context: skipLoading(),
    });
  }

  /** The teams and persons of the shared picker (spec github.com/STUPA-MAKERS/ui-kit:001074, 003071). */
  entryOptions(q = ''): Observable<TodoEntryOptions> {
    return this.http.get<TodoEntryOptions>(`${this.base}/todos/entry-options`, {
      params: httpParams({ q: q || undefined }),
      context: skipLoading(),
    });
  }

  patchBoard(boardId: Uuid, body: TodoBoardPatch): Observable<TodoBoard> {
    return this.http.patch<TodoBoard>(`${this.base}/todos/boards/${boardId}`, body, {
      context: skipLoading(),
    });
  }

  addColumn(boardId: Uuid, name: string): Observable<TodoBoard> {
    return this.http.post<TodoBoard>(`${this.base}/todos/boards/${boardId}/columns`, { name }, {
      context: skipLoading(),
    });
  }

  patchColumn(boardId: Uuid, columnId: Uuid, body: { name?: string; isDone?: true }): Observable<TodoBoard> {
    return this.http.patch<TodoBoard>(`${this.base}/todos/boards/${boardId}/columns/${columnId}`, body, {
      context: skipLoading(),
    });
  }

  orderColumns(boardId: Uuid, columnIds: Uuid[]): Observable<TodoBoard> {
    return this.http.put<TodoBoard>(
      `${this.base}/todos/boards/${boardId}/columns/order`,
      { columnIds },
      { context: skipLoading() },
    );
  }

  /** Delete a column; `moveTo` takes its cards. */
  deleteColumn(boardId: Uuid, columnId: Uuid, moveTo?: Uuid | null): Observable<TodoBoard> {
    const params = httpParams({ moveTo: moveTo || undefined });
    return this.http.delete<TodoBoard>(`${this.base}/todos/boards/${boardId}/columns/${columnId}`, {
      params,
      context: skipLoading(),
    });
  }

  addLabel(boardId: Uuid, body: { name: string; color: TodoLabelColor }): Observable<TodoLabel> {
    return this.http.post<TodoLabel>(`${this.base}/todos/boards/${boardId}/labels`, body, {
      context: skipLoading(),
    });
  }

  patchLabel(boardId: Uuid, labelId: Uuid, body: { name?: string; color?: TodoLabelColor }): Observable<TodoLabel> {
    return this.http.patch<TodoLabel>(`${this.base}/todos/boards/${boardId}/labels/${labelId}`, body, {
      context: skipLoading(),
    });
  }

  deleteLabel(boardId: Uuid, labelId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/todos/boards/${boardId}/labels/${labelId}`, {
      context: skipLoading(),
    });
  }

  /** The archived cards of a board, newest first. */
  archive(boardId: Uuid, q = '', offset = 0, limit = 50): Observable<Page<TodoCardTile>> {
    const params = httpParams({ limit, offset, q: q || undefined });
    return this.http.get<Page<TodoCardTile>>(`${this.base}/todos/boards/${boardId}/archive`, {
      params,
      context: skipLoading(),
    });
  }

  members(boardId: Uuid, opts: { detail?: boolean } = {}): Observable<TodoMember[]> {
    return this.http.get<TodoMember[]>(`${this.base}/todos/boards/${boardId}/members`, {
      context: opts.detail ? detailContext() : skipLoading(),
    });
  }

  createCard(body: TodoCardCreate): Observable<TodoCardDetail> {
    return this.http.post<TodoCardDetail>(`${this.base}/todos/cards`, body);
  }

  /** `detail` keeps the answer for the read ahead of a list (`prefetchDetails`). */
  card(cardId: Uuid, opts: { detail?: boolean } = {}): Observable<TodoCardDetail> {
    return this.http.get<TodoCardDetail>(`${this.base}/todos/cards/${cardId}`, {
      context: opts.detail ? detailContext() : skipLoading(),
    });
  }

  /**
   * Many whole cards at once (at most `CARD_BATCH`), in the order of `ids`: the read-ahead
   * of the board page. A card the caller cannot read is left out.
   */
  cards(ids: readonly Uuid[]): Observable<TodoCardDetail[]> {
    const params = httpParams({ ids });
    return this.http.get<TodoCardDetail[]>(`${this.base}/todos/cards`, { params, context: skipLoading() });
  }

  /** The tile of a live card, as the board read has it: what a live ping reads (404 when archived). */
  cardTile(cardId: Uuid): Observable<TodoCardTile> {
    return this.http.get<TodoCardTile>(`${this.base}/todos/cards/${cardId}/tile`, { context: skipLoading() });
  }

  /** The read sheet of the other end of a card link (spec 000487). */
  linkView(linkId: Uuid): Observable<TodoLinkView> {
    return this.http.get<TodoLinkView>(`${this.base}/links/${linkId}/view`, {
      context: skipLoading(),
    });
  }

  patchCard(cardId: Uuid, body: TodoCardPatch): Observable<TodoCardDetail> {
    return this.http.patch<TodoCardDetail>(`${this.base}/todos/cards/${cardId}`, body, {
      context: skipLoading(),
    });
  }

  moveCard(cardId: Uuid, body: TodoCardMove): Observable<TodoCardTile> {
    return this.http.post<TodoCardTile>(`${this.base}/todos/cards/${cardId}/move`, body, {
      context: skipLoading(),
    });
  }

  /** Move a card to another board. Labels without a match there and assignees
   *  without access to it are dropped. */
  transferCard(cardId: Uuid, body: TodoCardTransfer): Observable<TodoCardDetail> {
    return this.http.post<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/transfer`, body, {
      context: skipLoading(),
    });
  }

  /** Archive a card (the server keeps it). */
  archiveCard(cardId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/todos/cards/${cardId}`, { context: skipLoading() });
  }

  restoreCard(cardId: Uuid): Observable<TodoCardDetail> {
    return this.http.post<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/restore`, null, {
      context: skipLoading(),
    });
  }

  addAssignee(cardId: Uuid, principalId: Uuid): Observable<TodoCardDetail> {
    return this.http.post<TodoCardDetail>(
      `${this.base}/todos/cards/${cardId}/assignees`,
      { principalId },
      { context: skipLoading() },
    );
  }

  removeAssignee(cardId: Uuid, principalId: Uuid): Observable<TodoCardDetail> {
    return this.http.delete<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/assignees/${principalId}`, {
      context: skipLoading(),
    });
  }

  addCardLabel(cardId: Uuid, labelId: Uuid): Observable<TodoCardDetail> {
    return this.http.post<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/labels`, { labelId }, {
      context: skipLoading(),
    });
  }

  removeCardLabel(cardId: Uuid, labelId: Uuid): Observable<TodoCardDetail> {
    return this.http.delete<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/labels/${labelId}`, {
      context: skipLoading(),
    });
  }

  addCheckItem(cardId: Uuid, text: string): Observable<TodoCardDetail> {
    return this.http.post<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/checklist`, { text }, {
      context: skipLoading(),
    });
  }

  patchCheckItem(
    cardId: Uuid,
    itemId: Uuid,
    body: { text?: string; done?: boolean; position?: number },
  ): Observable<TodoCardDetail> {
    return this.http.patch<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/checklist/${itemId}`, body, {
      context: skipLoading(),
    });
  }

  deleteCheckItem(cardId: Uuid, itemId: Uuid): Observable<TodoCardDetail> {
    return this.http.delete<TodoCardDetail>(`${this.base}/todos/cards/${cardId}/checklist/${itemId}`, {
      context: skipLoading(),
    });
  }

  /** Link a card to an element, then read the card again. */
  addLink(cardId: Uuid, hit: TodoLinkTarget): Observable<TodoCardDetail> {
    return this.link({ kind: 'todo', id: cardId }, targetEnd(hit)).pipe(
      switchMap(() => this.card(cardId)),
    );
  }

  /** Take a link of a card off, then read the card again. */
  removeLink(cardId: Uuid, linkId: Uuid): Observable<TodoCardDetail> {
    return this.unlink(linkId).pipe(switchMap(() => this.card(cardId)));
  }

  /** The links of an element that the caller reads (spec 001407). */
  links(kind: TodoLinkKind, id: Uuid): Observable<LinksOut> {
    const params = new HttpParams().set('kind', kind).set('id', id);
    return this.http.get<LinksOut>(`${this.base}/links`, { params, context: detailContext() });
  }

  /** Link two elements (spec 001400); the answer is the links of `a`. */
  link(a: LinkEnd, b: LinkEnd | UrlLinkEnd): Observable<LinksOut> {
    return this.http.post<LinksOut>(`${this.base}/links`, { a, b }, { context: skipLoading() });
  }

  /** Take a link off both of its elements (spec 001401). */
  unlink(linkId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/links/${linkId}`, { context: skipLoading() });
  }

  /** A comment; `files` binds draft uploads of `POST /apply/attachments` (at most 5). */
  addComment(
    cardId: Uuid,
    body: string,
    mentions: Uuid[] = [],
    files: MessageFiles = {},
  ): Observable<TodoComment> {
    return this.http.post<TodoComment>(
      `${this.base}/todos/cards/${cardId}/comments`,
      { body, mentions, ...messageFiles(files) },
      { context: skipLoading() },
    );
  }

  editComment(cardId: Uuid, commentId: Uuid, body: string, mentions: Uuid[] = []): Observable<TodoComment> {
    return this.http.patch<TodoComment>(
      `${this.base}/todos/cards/${cardId}/comments/${commentId}`,
      { body, mentions },
      { context: skipLoading() },
    );
  }

  deleteComment(cardId: Uuid, commentId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/todos/cards/${cardId}/comments/${commentId}`, {
      context: skipLoading(),
    });
  }

  /** The open cards assigned to the caller, for "Aufgaben" and the rail counter. */
  mine(): Observable<TodoMine> {
    return this.http.get<TodoMine>(`${this.base}/todos/mine`, { context: skipLoading() });
  }

  /**
   * The other boards with the cards assigned to the caller, with `If-None-Match`. A 304
   * gives `boards: null`, so the caller keeps its state.
   */
  pollMineBoards(etag: string | null): Observable<TodoAssignedPoll> {
    return this.pollRows('mine', etag);
  }

  /**
   * Every readable board with all its live cards, the personal one first (the meta-board
   * "Alle"), with `If-None-Match`. A 304 gives `boards: null`.
   */
  pollAllBoards(etag: string | null): Observable<TodoAssignedPoll> {
    return this.pollRows('all', etag);
  }

  private pollRows(source: 'mine' | 'all', etag: string | null): Observable<TodoAssignedPoll> {
    const headers = etag ? new HttpHeaders().set('If-None-Match', etag) : new HttpHeaders();
    return this.http
      .get<TodoAssignedBoard[]>(`${this.base}/todos/${source}/boards`, {
        headers,
        observe: 'response',
        context: skipLoading(),
      })
      .pipe(
        map((res) => ({ boards: res.body, etag: res.headers.get('ETag') })),
        catchError((err: unknown) =>
          err instanceof HttpErrorResponse && err.status === 304
            ? of({ boards: null, etag })
            : throwError(() => err),
        ),
      );
  }

  /**
   * The link picker: what the caller may read, at most five per kind (spec 001408).
   * `exclude` leaves out an element and the elements that it links already.
   */
  linkTargets(q: string, kind: TodoLinkKind | 'all', exclude?: LinkEnd | null): Observable<readonly TodoLinkTarget[]> {
    return this.linkSearch(q, kind, exclude).pipe(map((found) => found.hits));
  }

  /**
   * The link picker with the state of Paperless (spec 002766).
   * `paperlessDown` tells that Paperless did not answer: the search over all kinds then has
   * the hits of the other kinds, and the search of the kind `paperless` has none.
   * `nextcloudDown` tells the same of a cloud (spec 003259).
   */
  linkSearch(q: string, kind: TodoLinkKind | 'all', exclude?: LinkEnd | null): Observable<LinkSearch> {
    const params = httpParams({ q, kind, excludeKind: exclude?.kind, excludeId: exclude?.id });
    return this.http
      .get<TodoLinkTarget[]>(`${this.base}/links/targets`, {
        params,
        context: skipLoading(),
        observe: 'response',
      })
      .pipe(
        map((res) => ({
          hits: res.body ?? [],
          paperlessDown: res.headers.get('X-Paperless-Unavailable') === '1',
          nextcloudDown: res.headers.get('X-Nextcloud-Unavailable') === '1',
        })),
        catchError((err: unknown) =>
          (kind === 'paperless' || kind === 'nextcloud') &&
          err instanceof HttpErrorResponse &&
          err.status === 503
            ? of({ hits: [], paperlessDown: kind === 'paperless', nextcloudDown: kind === 'nextcloud' })
            : throwError(() => err),
        ),
      );
  }

  /** The readable cards that link the element, the newest first. */
  linked(kind: TodoLinkKind, targetId: Uuid): Observable<TodoLinkedCard[]> {
    return this.links(kind, targetId).pipe(
      map((out) => out.links.flatMap((row) => (row.card ? [row.card] : []))),
    );
  }
}
