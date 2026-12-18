import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SKIP_LOADING } from '@stupa-makers/ui-kit';
import { USE_MOCK_API } from './api.config';
import { TodosApiService } from './todos.service';

describe('TodosApiService', () => {
  let api: TodosApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: USE_MOCK_API, useValue: false }],
    });
    api = TestBed.inject(TodosApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists the boards, with the team filter only when given', () => {
    api.boards().subscribe();
    const all = http.expectOne((r) => r.url === '/api/todos/boards');
    expect(all.request.params.keys()).toEqual([]);
    expect(all.request.context.get(SKIP_LOADING)).toBe(true);
    all.flush([]);

    api.boards('g-1').subscribe();
    const one = http.expectOne((r) => r.url === '/api/todos/boards');
    expect(one.request.params.get('teamId')).toBe('g-1');
    one.flush([]);
  });

  /** The shared picker of teams and persons (spec github.com/STUPA-MAKERS/ui-kit:001074). */
  it('reads the options of the shared picker, with and without a search', () => {
    api.entryOptions().subscribe();
    const all = http.expectOne((r) => r.url === '/api/todos/entry-options');
    expect(all.request.params.has('q')).toBe(false);
    all.flush({ teams: [], persons: [] });
    api.entryOptions('as').subscribe();
    http.expectOne((r) => r.url === '/api/todos/entry-options' && r.params.get('q') === 'as').flush({ teams: [], persons: [] });
  });

  it('reads cards in a batch, a tile and the sheet of a link', () => {
    api.cards(['k-1', 'k-2']).subscribe();
    expect(http.expectOne((r) => r.url === '/api/todos/cards').request.params.getAll('ids')).toEqual(['k-1', 'k-2']);
    api.cardTile('k-1').subscribe();
    http.expectOne('/api/todos/cards/k-1/tile').flush({});
    api.linkView('l-1').subscribe();
    http.expectOne('/api/links/l-1/view').flush({});
    api.card('k-1').subscribe();
    expect(http.expectOne('/api/todos/cards/k-1').request.context.get(SKIP_LOADING)).toBe(true);
    api.card('k-1', { detail: true }).subscribe();
    http.expectOne('/api/todos/cards/k-1').flush({});
  });

  it('reads a board and its members', () => {
    api.board('b-1').subscribe();
    http.expectOne('/api/todos/boards/b-1').flush({});
    api.members('b-1').subscribe();
    http.expectOne('/api/todos/boards/b-1/members').flush([]);
  });

  it('creates a card', () => {
    api.createCard({ boardId: 'b-1', title: 'x', links: [{ kind: 'order', targetId: 'o-1' }] }).subscribe();
    const req = http.expectOne('/api/todos/cards');
    expect(req.request.method).toBe('POST');
    expect(req.request.body.links).toEqual([{ kind: 'order', targetId: 'o-1' }]);
    req.flush({});
  });

  it('reads the links of an element and the cards among them', () => {
    let cards: unknown = null;
    api.linked('order', 'o-1').subscribe((c) => (cards = c));
    const req = http.expectOne((r) => r.url === '/api/links');
    expect(req.request.params.get('kind')).toBe('order');
    expect(req.request.params.get('id')).toBe('o-1');
    req.flush({ canLink: true, links: [{ id: 'l-1', card: { id: 'k-1' } }, { id: 'l-2', card: null }] });
    expect(cards).toEqual([{ id: 'k-1' }]);
  });

  it('links two elements and takes a link off', () => {
    api.link({ kind: 'invoice', id: 'i-1' }, { kind: 'application', id: 'a-1' }).subscribe();
    const add = http.expectOne('/api/links');
    expect(add.request.method).toBe('POST');
    expect(add.request.body).toEqual({ a: { kind: 'invoice', id: 'i-1' }, b: { kind: 'application', id: 'a-1' } });
    add.flush({ canLink: true, links: [] });
    api.unlink('l-1').subscribe();
    const del = http.expectOne('/api/links/l-1');
    expect(del.request.method).toBe('DELETE');
    del.flush(null);
  });

  it('links a card and reads the card again', () => {
    api.addLink('k', { kind: 'order', targetId: 'o', title: 'Beamer', detail: {} }).subscribe();
    const add = http.expectOne('/api/links');
    expect(add.request.body).toEqual({ a: { kind: 'todo', id: 'k' }, b: { kind: 'order', id: 'o' } });
    add.flush({ canLink: true, links: [] });
    http.expectOne('/api/todos/cards/k').flush({});
    // (spec 003390): a web address goes by its address and the typed title.
    const web = { kind: 'url', targetId: 'u', title: 'x', detail: { address: 'https://wiki.example.org/' } } as const;
    api.addLink('k', { ...web, typedTitle: ' Wiki ' }).subscribe();
    expect(http.expectOne('/api/links').request.body.b).toEqual({ kind: 'url', url: 'https://wiki.example.org/', title: 'Wiki' });
    api.addLink('k', web).subscribe();
    expect(http.expectOne('/api/links').request.body.b).toEqual({ kind: 'url', url: 'https://wiki.example.org/' });
    api.removeLink('k', 'li').subscribe();
    http.expectOne('/api/links/li').flush(null);
    http.expectOne('/api/todos/cards/k').flush({});
  });

  it('polls a board with If-None-Match and keeps the state on a 304', () => {
    const got: unknown[] = [];
    api.pollBoard('b-1', null).subscribe((r) => got.push(r));
    const first = http.expectOne('/api/todos/boards/b-1');
    expect(first.request.headers.has('If-None-Match')).toBe(false);
    first.flush({ id: 'b-1' }, { headers: { ETag: 'W/"1"' } });
    expect(got[0]).toEqual({ board: { id: 'b-1' }, etag: 'W/"1"' });

    api.pollBoard('b-1', 'W/"1"').subscribe((r) => got.push(r));
    const second = http.expectOne('/api/todos/boards/b-1');
    expect(second.request.headers.get('If-None-Match')).toBe('W/"1"');
    second.flush(null, { status: 304, statusText: 'Not Modified' });
    expect(got[1]).toEqual({ board: null, etag: 'W/"1"' });
  });

  it('polls the assigned boards with If-None-Match and keeps the state on a 304', () => {
    const got: unknown[] = [];
    api.pollMineBoards(null).subscribe((r) => got.push(r));
    const first = http.expectOne('/api/todos/mine/boards');
    expect(first.request.headers.has('If-None-Match')).toBe(false);
    expect(first.request.context.get(SKIP_LOADING)).toBe(true);
    first.flush([{ id: 'b-1' }], { headers: { ETag: 'W/"2"' } });
    expect(got[0]).toEqual({ boards: [{ id: 'b-1' }], etag: 'W/"2"' });

    api.pollMineBoards('W/"2"').subscribe((r) => got.push(r));
    const second = http.expectOne('/api/todos/mine/boards');
    expect(second.request.headers.get('If-None-Match')).toBe('W/"2"');
    second.flush(null, { status: 304, statusText: 'Not Modified' });
    expect(got[1]).toEqual({ boards: null, etag: 'W/"2"' });

    const errors: unknown[] = [];
    api.pollMineBoards(null).subscribe({ error: (e: unknown) => errors.push(e) });
    http.expectOne('/api/todos/mine/boards').flush(null, { status: 403, statusText: 'Forbidden' });
    expect(errors).toHaveLength(1);
  });

  it('polls every board for "Alle" with If-None-Match', () => {
    const got: unknown[] = [];
    api.pollAllBoards(null).subscribe((r) => got.push(r));
    const first = http.expectOne('/api/todos/all/boards');
    expect(first.request.headers.has('If-None-Match')).toBe(false);
    first.flush([{ id: 'b-0' }], { headers: { ETag: 'W/"3"' } });
    expect(got[0]).toEqual({ boards: [{ id: 'b-0' }], etag: 'W/"3"' });
    api.pollAllBoards('W/"3"').subscribe((r) => got.push(r));
    const second = http.expectOne('/api/todos/all/boards');
    expect(second.request.headers.get('If-None-Match')).toBe('W/"3"');
    second.flush(null, { status: 304, statusText: 'Not Modified' });
    expect(got[1]).toEqual({ boards: null, etag: 'W/"3"' });
  });

  it('passes any other error of a poll on', () => {
    const errors: unknown[] = [];
    api.pollBoard('b-1', null).subscribe({ error: (e: unknown) => errors.push(e) });
    http.expectOne('/api/todos/boards/b-1').flush(null, { status: 404, statusText: 'Not Found' });
    expect(errors).toHaveLength(1);
  });

  it('changes the board, its columns and its labels', () => {
    const cases: [() => unknown, string, string, unknown][] = [
      [() => api.patchBoard('b', { archiveAfterDays: 14 }).subscribe(), 'PATCH', '/api/todos/boards/b', { archiveAfterDays: 14 }],
      [() => api.addColumn('b', 'C').subscribe(), 'POST', '/api/todos/boards/b/columns', { name: 'C' }],
      [() => api.patchColumn('b', 'c', { isDone: true }).subscribe(), 'PATCH', '/api/todos/boards/b/columns/c', { isDone: true }],
      [() => api.orderColumns('b', ['c2', 'c1']).subscribe(), 'PUT', '/api/todos/boards/b/columns/order', { columnIds: ['c2', 'c1'] }],
      [() => api.addLabel('b', { name: 'L', color: 'red' }).subscribe(), 'POST', '/api/todos/boards/b/labels', { name: 'L', color: 'red' }],
      [() => api.patchLabel('b', 'l', { color: 'blue' }).subscribe(), 'PATCH', '/api/todos/boards/b/labels/l', { color: 'blue' }],
      [() => api.deleteLabel('b', 'l').subscribe(), 'DELETE', '/api/todos/boards/b/labels/l', null],
    ];
    for (const [call, method, url, body] of cases) {
      call();
      const req = http.expectOne(url);
      expect(req.request.method).toBe(method);
      expect(req.request.body).toEqual(body);
      expect(req.request.context.get(SKIP_LOADING)).toBe(true);
      req.flush({});
    }
  });

  it('deletes a column, with moveTo only when given', () => {
    api.deleteColumn('b', 'c').subscribe();
    const plain = http.expectOne((r) => r.url === '/api/todos/boards/b/columns/c');
    expect(plain.request.method).toBe('DELETE');
    expect(plain.request.params.has('moveTo')).toBe(false);
    plain.flush({});
    api.deleteColumn('b', 'c', 'c2').subscribe();
    const moved = http.expectOne((r) => r.url === '/api/todos/boards/b/columns/c');
    expect(moved.request.params.get('moveTo')).toBe('c2');
    moved.flush({});
  });

  it('pages the archive, with the search only when given', () => {
    api.archive('b').subscribe();
    const first = http.expectOne((r) => r.url === '/api/todos/boards/b/archive');
    expect(first.request.params.get('limit')).toBe('50');
    expect(first.request.params.get('offset')).toBe('0');
    expect(first.request.params.has('q')).toBe(false);
    first.flush({ items: [], total: 0 });
    api.archive('b', 'Haus', 50, 10).subscribe();
    const next = http.expectOne((r) => r.url === '/api/todos/boards/b/archive');
    expect(next.request.params.get('q')).toBe('Haus');
    expect(next.request.params.get('offset')).toBe('50');
    expect(next.request.params.get('limit')).toBe('10');
    next.flush({ items: [], total: 0 });
  });

  it('reads and changes a card and its parts', () => {
    const cases: [() => unknown, string, string, unknown][] = [
      [() => api.card('k').subscribe(), 'GET', '/api/todos/cards/k', null],
      [() => api.cardTile('k').subscribe(), 'GET', '/api/todos/cards/k/tile', null],
      [() => api.patchCard('k', { version: 2, title: 'T' }).subscribe(), 'PATCH', '/api/todos/cards/k', { version: 2, title: 'T' }],
      [() => api.moveCard('k', { columnId: 'c', afterId: 'x' }).subscribe(), 'POST', '/api/todos/cards/k/move', { columnId: 'c', afterId: 'x' }],
      [() => api.transferCard('k', { boardId: 'b' }).subscribe(), 'POST', '/api/todos/cards/k/transfer', { boardId: 'b' }],
      [() => api.archiveCard('k').subscribe(), 'DELETE', '/api/todos/cards/k', null],
      [() => api.restoreCard('k').subscribe(), 'POST', '/api/todos/cards/k/restore', null],
      [() => api.addAssignee('k', 'p').subscribe(), 'POST', '/api/todos/cards/k/assignees', { principalId: 'p' }],
      [() => api.removeAssignee('k', 'p').subscribe(), 'DELETE', '/api/todos/cards/k/assignees/p', null],
      [() => api.addCardLabel('k', 'l').subscribe(), 'POST', '/api/todos/cards/k/labels', { labelId: 'l' }],
      [() => api.removeCardLabel('k', 'l').subscribe(), 'DELETE', '/api/todos/cards/k/labels/l', null],
      [() => api.addCheckItem('k', 'Punkt').subscribe(), 'POST', '/api/todos/cards/k/checklist', { text: 'Punkt' }],
      [() => api.patchCheckItem('k', 'i', { done: true }).subscribe(), 'PATCH', '/api/todos/cards/k/checklist/i', { done: true }],
      [() => api.deleteCheckItem('k', 'i').subscribe(), 'DELETE', '/api/todos/cards/k/checklist/i', null],
      [() => api.addComment('k', 'Hallo', ['p']).subscribe(), 'POST', '/api/todos/cards/k/comments', { body: 'Hallo', mentions: ['p'] }],
      [() => api.addComment('k', 'Hallo').subscribe(), 'POST', '/api/todos/cards/k/comments', { body: 'Hallo', mentions: [] }],
      [
        () => api.addComment('k', '', [], { attachmentIds: ['d'], draftToken: 't' }).subscribe(),
        'POST',
        '/api/todos/cards/k/comments',
        { body: '', mentions: [], attachmentIds: ['d'], draftToken: 't' },
      ],
      [() => api.editComment('k', 'm', 'Neu').subscribe(), 'PATCH', '/api/todos/cards/k/comments/m', { body: 'Neu', mentions: [] }],
      [() => api.editComment('k', 'm', 'Neu', ['p']).subscribe(), 'PATCH', '/api/todos/cards/k/comments/m', { body: 'Neu', mentions: ['p'] }],
      [() => api.deleteComment('k', 'm').subscribe(), 'DELETE', '/api/todos/cards/k/comments/m', null],
      [() => api.mine().subscribe(), 'GET', '/api/todos/mine', null],
    ];
    for (const [call, method, url, body] of cases) {
      call();
      const req = http.expectOne(url);
      expect(req.request.method).toBe(method);
      expect(req.request.body).toEqual(body);
      expect(req.request.context.get(SKIP_LOADING)).toBe(true);
      req.flush({});
    }
  });

  it('searches the link targets, without an element only when one is given', () => {
    api.linkTargets('Haus', 'all').subscribe();
    const all = http.expectOne((r) => r.url === '/api/links/targets');
    expect(all.request.params.get('q')).toBe('Haus');
    expect(all.request.params.get('kind')).toBe('all');
    expect(all.request.params.has('excludeKind')).toBe(false);
    all.flush([]);
    api.linkTargets('Haus', 'todo', { kind: 'invoice', id: 'i' }).subscribe();
    const own = http.expectOne((r) => r.url === '/api/links/targets');
    expect(own.request.params.get('excludeKind')).toBe('invoice');
    expect(own.request.params.get('excludeId')).toBe('i');
    own.flush([]);
  });

  /** A service that does not answer gives no hits and a mark (spec 003259). */
  it('names a Paperless or a cloud that does not answer, and passes each other error on', () => {
    const seen: unknown[] = [];
    api.linkSearch('Haus', 'all').subscribe((r) => seen.push(r));
    http
      .expectOne((r) => r.url === '/api/links/targets')
      .flush([], { headers: { 'X-Paperless-Unavailable': '1' } });
    api.linkSearch('Haus', 'paperless').subscribe((r) => seen.push(r));
    http
      .expectOne((r) => r.url === '/api/links/targets')
      .flush(null, { status: 503, statusText: 'Service Unavailable' });
    api.linkSearch('Haus', 'nextcloud').subscribe((r) => seen.push(r));
    http
      .expectOne((r) => r.url === '/api/links/targets')
      .flush(null, { status: 503, statusText: 'Service Unavailable' });
    expect(seen).toEqual([
      { hits: [], paperlessDown: true, nextcloudDown: false },
      { hits: [], paperlessDown: true, nextcloudDown: false },
      { hits: [], paperlessDown: false, nextcloudDown: true },
    ]);

    const errors: number[] = [];
    api.linkSearch('Haus', 'todo').subscribe({ error: (e: { status: number }) => errors.push(e.status) });
    http
      .expectOne((r) => r.url === '/api/links/targets')
      .flush(null, { status: 503, statusText: 'Service Unavailable' });
    api.linkSearch('Haus', 'paperless').subscribe({ error: (e: { status: number }) => errors.push(e.status) });
    http
      .expectOne((r) => r.url === '/api/links/targets')
      .flush(null, { status: 500, statusText: 'Server Error' });
    expect(errors).toEqual([503, 500]);
  });
});
