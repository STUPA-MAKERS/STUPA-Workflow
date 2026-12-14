import { ChangeDetectionStrategy, Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of, throwError } from 'rxjs';
import { screen, within } from '@testing-library/angular';
import { ApiClient } from '@core/api/api-client.service';
import { TodosApiService, type TodoMineItem } from '@core/api/todos.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { ApplicationListItem } from '@core/api/models';
import { ApplicationsPageService } from '../applications/applications-page.service';
import { TasksComponent } from './tasks.component';
import { TasksNoneComponent } from './tasks-none.component';
import { loadErrorToast, retryLoadError } from '../../../testing/load-error';

/** The detail of the outlet. The detail has its own spec; here only the route matters. */
@Component({
  changeDetection: ChangeDetectionStrategy.Eager,
  standalone: true, template: '<p>detail</p>'
})
class DetailStub {}

const DAY = 86_400_000;
/** A fixed local "now" (4 Oct 2026, 09:00), so that no case depends on the time of the run. */
const NOW = new Date(2026, 9, 4, 9, 0).getTime();

function task(id: string, extra: Partial<ApplicationListItem> = {}): ApplicationListItem {
  return {
    id,
    typeId: 't1',
    typeName: 'Förderantrag',
    title: 'Mein Antrag',
    state: { id: 's1', key: 's', label: 'In Prüfung', color: '#e8a33d', editAllowed: false, kind: 'vote' },
    gremiumId: null,
    amount: '1250.00',
    currency: 'EUR',
    createdAt: '2026-09-01T10:00:00Z',
    updatedAt: '2026-09-01T10:00:00Z',
    archivedAt: null,
    ...extra,
  };
}

const THREE = [
  task('a1', { title: 'Erster' }),
  task('a2', { title: 'Zweiter' }),
  task('a3', { title: 'Dritter', createdAt: '2026-08-10T10:00:00Z' }),
];

interface Opts {
  tasksError?: boolean;
  typesError?: boolean;
  todos?: TodoMineItem[];
  todosError?: boolean;
}

function todo(id: string, extra: Partial<TodoMineItem> = {}): TodoMineItem {
  return {
    id,
    boardId: 'b-1',
    columnId: 'c-1',
    rank: 'a',
    title: `To-Do ${id}`,
    dueDate: null,
    completedAt: null,
    labelIds: [],
    assignees: [],
    checklist: { done: 0, total: 0 },
    commentCount: 0,
    primaryLink: null,
    linkCount: 0,
    version: 1,
    createdAt: '2026-09-01T10:00:00Z',
    updatedAt: '2026-09-01T10:00:00Z',
    canEdit: true,
    boardName: 'Studierendenparlament',
    boardKind: 'team',
    columnName: 'Offen',
    labels: [],
    ...extra,
  };
}

/**
 * Start the page at `url`. `answers` holds the answers of the task requests in order;
 * the last one repeats.
 */
async function start(url: string, answers: ApplicationListItem[][], opts: Opts = {}) {
  let call = 0;
  const listTasks = jest.fn(() => {
    if (opts.tasksError) return throwError(() => new Error('boom'));
    const answer = answers[Math.min(call, answers.length - 1)];
    call++;
    return of(answer);
  });
  const applicationTypes = opts.typesError
    ? jest.fn(() => throwError(() => new Error('boom')))
    : jest.fn(() => of([{ id: 't1', name: 'Förderantrag' }]));
  const mine = jest.fn(() =>
    opts.todosError
      ? throwError(() => new Error('boom'))
      : of({ items: opts.todos ?? [], dueSoonCount: 0 }),
  );
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'tasks',
          component: TasksComponent,
          children: [
            { path: '', component: TasksNoneComponent },
            { path: 'todo/:cardId', component: DetailStub },
            { path: ':id', component: DetailStub },
          ],
        },
      ]),
      { provide: ApiClient, useValue: { listTasks, applicationTypes } },
      { provide: TodosApiService, useValue: { mine } },
    ],
  });
  const harness = await RouterTestingHarness.create();
  const cmp = await harness.navigateByUrl(url, TasksComponent);
  harness.detectChanges();
  const router = TestBed.inject(Router);
  const pageService = harness.routeDebugElement!.injector.get(ApplicationsPageService);
  const settle = async () => {
    await harness.fixture.whenStable();
    harness.detectChanges();
  };
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return { harness, cmp: cmp as any, router, pageService, listTasks, applicationTypes, settle, mine };
}

describe('TasksComponent', () => {
  beforeEach(() => {
    localStorage.setItem('ap.locale', 'de');
    jest.spyOn(Date, 'now').mockReturnValue(NOW);
  });
  afterEach(() => jest.restoreAllMocks());

  /** The status is coloured text, not a badge: a yellow flow colour reads as "warn". */
  /** The one-tap way to the pull to refresh (app spec 000514). */
  it('reloads the list from "Aktualisieren" in the phone menu', async () => {
    const { cmp } = await start('/tasks', [[]]);
    expect(cmp.phoneMenu()[0].items.map((i: { id: string }) => i.id)).toEqual(['refresh']);
    const refresh = jest.spyOn(cmp, 'refreshAll');
    cmp.onPhoneMenu({ id: 'other', label: '' });
    expect(refresh).not.toHaveBeenCalled();
    cmp.onPhoneMenu({ id: 'refresh', label: 'Aktualisieren' });
    expect(refresh).toHaveBeenCalled();
  });

  it('fills a row: title, status as text, type, amount and waiting time', async () => {
    const since = new Date(Date.now() - 4 * DAY - 3_600_000).toISOString();
    await start('/tasks', [[task('a1', { stateSince: since })]]);
    const link = screen.getByRole('link', { name: 'Mein Antrag' });
    expect(link).toHaveAttribute('href', '/tasks/a1');
    expect(screen.getByText('Förderantrag')).toBeInTheDocument();
    expect(screen.getByText('In Prüfung').closest('app-status-text')).toHaveClass('st--warn');
    expect(screen.getByText('1.250,00 €')).toHaveClass('mono');
    const waiting = screen.getByText('seit 4 Tagen');
    expect(waiting.getAttribute('title')).toMatch(/^Status seit /);
  });

  it('groups the tasks by month of submission, in server order', async () => {
    await start('/tasks', [THREE]);
    const groups = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent?.trim());
    expect(groups).toEqual(['September 2026', 'August 2026']);
    const lists = screen.getAllByRole('list');
    expect(within(lists[0]).getAllByRole('link').map((a) => a.textContent?.trim())).toEqual([
      'Erster',
      'Zweiter',
    ]);
  });

  it('shows no count next to the title (the navigation badge counts the tasks)', async () => {
    await start('/tasks', [[task('a1'), task('a2')]]);
    expect(screen.queryByText('2 offen')).not.toBeInTheDocument();
    expect(document.querySelector('.ph__meta')).toBeNull();
  });

  it('sets the list path of the shared detail to /tasks', async () => {
    const { pageService } = await start('/tasks', [THREE]);
    expect(pageService.listPath()).toEqual(['/tasks']);
  });

  /**
   * An application sheet keeps its own height; only a to-do sheet is bounded. In the one-pane
   * layout of the test the list is hidden while the detail is open.
   */
  it('opens a deep link /tasks/:id in the detail pane and marks the row', async () => {
    const { cmp } = await start('/tasks/a2', [THREE]);
    expect(cmp.selectedId()).toBe('a2');
    expect(screen.getByText('detail')).toBeInTheDocument();
    expect(document.querySelector('.tasks__detail--todo')).toBeNull();
    const link = (name: string) => screen.getByRole('link', { name, hidden: true });
    expect(link('Zweiter')).toHaveAttribute('aria-current', 'true');
    expect(link('Erster')).not.toHaveAttribute('aria-current');
  });

  it('a click on a row opens it under /tasks/:id', async () => {
    const { router, settle, cmp } = await start('/tasks', [THREE]);
    screen.getByRole('link', { name: 'Dritter' }).click();
    await settle();
    expect(router.url).toBe('/tasks/a3');
    expect(cmp.selectedId()).toBe('a3');
  });

  it('loads the tasks and the to-dos again on a pull to refresh', async () => {
    const { cmp, listTasks, mine, settle } = await start('/tasks', [THREE]);
    cmp.refreshAll();
    await settle();
    expect(listTasks).toHaveBeenCalledTimes(2);
    expect(mine).toHaveBeenCalledTimes(2);
  });

  it('keeps the open application when a transition takes it out of the list', async () => {
    const { router, pageService, settle, listTasks } = await start('/tasks/a2', [
      THREE,
      [THREE[0], THREE[2]],
    ]);
    pageService.notify({ id: 'a2', kind: 'updated', source: 'detail' });
    await settle();
    expect(listTasks).toHaveBeenCalledTimes(2);
    expect(router.url).toBe('/tasks/a2');
    expect(screen.queryByRole('link', { name: 'Zweiter', hidden: true })).not.toBeInTheDocument();
  });

  it('keeps the last open application when no task is left', async () => {
    const { router, pageService, settle } = await start('/tasks/a1', [[THREE[0]], []]);
    pageService.notify({ id: 'a1', kind: 'updated', source: 'detail' });
    await settle();
    expect(router.url).toBe('/tasks/a1');
  });

  it('keeps the open task when it stays in the list after a change', async () => {
    const { router, pageService, settle } = await start('/tasks/a2', [THREE, THREE]);
    pageService.notify({ id: 'a2', kind: 'updated', source: 'detail' });
    await settle();
    expect(router.url).toBe('/tasks/a2');
  });

  it('keeps an open application that was never a task (deep link)', async () => {
    const { router, pageService, settle } = await start('/tasks/zz', [THREE, THREE]);
    pageService.notify({ id: 'zz', kind: 'updated', source: 'detail' });
    await settle();
    expect(router.url).toBe('/tasks/zz');
  });

  /** Only the rows of the list pane count, not a link of the detail or the frame. */
  it('removes a deleted task from the list without a request', async () => {
    const { pageService, settle, listTasks } = await start('/tasks/a1', [THREE]);
    pageService.notify({ id: 'a1', kind: 'deleted', source: 'detail' });
    await settle();
    expect(listTasks).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('link', { name: 'Erster', hidden: true })).not.toBeInTheDocument();
    const list = document.querySelector<HTMLElement>('.tasks__scroll')!;
    expect(
      within(list).getAllByRole('link', { hidden: true }).map((a) => a.textContent?.trim()),
    ).toEqual(['Zweiter', 'Dritter']);
  });

  it('ignores the notices of the list pane', async () => {
    const { pageService, settle, listTasks } = await start('/tasks', [THREE]);
    pageService.notify({ id: 'a1', kind: 'updated', source: 'list' });
    await settle();
    expect(listTasks).toHaveBeenCalledTimes(1);
  });

  it('"Zur Liste" goes back to /tasks', async () => {
    const { cmp, router, settle } = await start('/tasks/a1', [THREE]);
    cmp.closeDetail();
    await settle();
    expect(router.url).toBe('/tasks');
  });

  /** The list pane (one pane at a time in the test) and the none pane both say it. */
  it('shows the empty state when there are no tasks', async () => {
    await start('/tasks', [[]]);
    expect(screen.getAllByText('Keine offenen Aufgaben.').length).toBeGreaterThan(0);
    expect(document.querySelector('app-empty-state')).not.toBeNull();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('the none pane asks to open a task while tasks exist', async () => {
    await start('/tasks', [THREE]);
    expect(screen.getByText('Keine Aufgabe geöffnet')).toBeInTheDocument();
  });

  /** "Erneut versuchen" sends the request again. */
  it('shows an error toast and the face with the error text when the request fails', async () => {
    const { cmp, listTasks, harness } = await start('/tasks', [[]], { tasksError: true });
    expect(cmp.tasks()).toEqual([]);
    expect(cmp.loading()).toBe(false);
    expect(cmp.error()).toBe(true);
    expect(loadErrorToast()).toContain('Aufgaben konnten nicht geladen werden.');
    expect(document.querySelector('app-empty-state')?.textContent).toContain('Aufgaben konnten nicht geladen werden.');
    expect(screen.queryByText('Keine offenen Aufgaben.')).toBeNull();
    const calls = listTasks.mock.calls.length;
    retryLoadError();
    harness.detectChanges();
    expect(listTasks).toHaveBeenCalledTimes(calls + 1);
    expect(cmp.error()).toBe(true);
  });

  it('tolerates a failing type load and an untitled task without a state', async () => {
    await start('/tasks', [[task('a1', { title: '', state: null, amount: null })]], {
      typesError: true,
    });
    expect(screen.getByRole('link', { name: 'Ohne Titel' })).toBeInTheDocument();
    expect(screen.queryByText('·')).not.toBeInTheDocument();
  });

  it('counts "Wartet seit" from stateSince, else from updatedAt', async () => {
    const { cmp: c } = await start('/tasks', [[]]);
    const stateSince = new Date(Date.now() - 2 * DAY).toISOString();
    const updatedAt = new Date(Date.now() - 9 * DAY).toISOString();
    expect(c.waitingSince(c.since(task('x', { stateSince, updatedAt })))).toBe('seit 2 Tagen');
    expect(c.waitingSince(c.since(task('x', { stateSince: null, updatedAt })))).toBe(
      'seit 9 Tagen',
    );
    expect(c.waitingSince(c.since(task('x', { stateSince: undefined, updatedAt })))).toBe(
      'seit 9 Tagen',
    );
  });

  /** A clock a little ahead of the server is still today, not a negative age. */
  it('says "seit heute", "seit 1 Tag" and a dash for a missing or invalid time', async () => {
    const { cmp: c } = await start('/tasks', [[]]);
    expect(c.waitingSince(new Date().toISOString())).toBe('seit heute');
    expect(c.waitingSince(new Date(Date.now() + 60_000).toISOString())).toBe('seit heute');
    expect(c.waitingSince(new Date(Date.now() - DAY - 60_000).toISOString())).toBe(
      'seit 1 Tag',
    );
    expect(c.waitingSince(null)).toBe('—');
    expect(c.waitingSince('kein Datum')).toBe('—');
    expect(c.sinceTitle(null)).toBeNull();
    expect(c.sinceTitle('kein Datum')).toBeNull();
  });

  /**
   * Now is 4 Oct, 09:00. Yesterday late in the evening is one day, not "today". Two days ago in the
   * evening is two days, not one. Earlier the same day is today.
   */
  it('counts local calendar days, not blocks of 24 hours', async () => {
    const { cmp: c } = await start('/tasks', [[]]);
    expect(c.waitingSince(new Date(2026, 9, 3, 23, 0).toISOString())).toBe('seit 1 Tag');
    expect(c.waitingSince(new Date(2026, 9, 2, 20, 0).toISOString())).toBe('seit 2 Tagen');
    expect(c.waitingSince(new Date(2026, 9, 4, 0, 5).toISOString())).toBe('seit heute');
  });

  /** In a zone with DST, 25 or 23 hours lie between these local midnights. */
  it('counts a day across a DST change as one day', async () => {
    const { cmp: c } = await start('/tasks', [[]]);
    jest.spyOn(Date, 'now').mockReturnValue(new Date(2026, 9, 26, 0, 30).getTime());
    expect(c.waitingSince(new Date(2026, 9, 25, 0, 30).toISOString())).toBe('seit 1 Tag');
    jest.spyOn(Date, 'now').mockReturnValue(new Date(2026, 2, 30, 0, 30).getTime());
    expect(c.waitingSince(new Date(2026, 2, 28, 23, 30).toISOString())).toBe('seit 2 Tagen');
  });

  it('uses the English wording in English', async () => {
    const { cmp: c } = await start('/tasks', [[]]);
    TestBed.inject(I18nService).setLocale('en');
    expect(c.waitingSince(new Date(Date.now() - 3 * DAY).toISOString())).toBe('for 3 days');
    expect(c.waitingSince(new Date(Date.now() - DAY - 60_000).toISOString())).toBe(
      'for 1 day',
    );
    expect(c.waitingSince(new Date().toISOString())).toBe('since today');
  });

  /** Without a currency the amount is in euro. Intl puts a no-break space before the sign. */
  it('formats a missing, odd or foreign-currency amount', async () => {
    const { cmp: c } = await start('/tasks', [[]]);
    expect(c.money(task('x', { amount: null }))).toBeNull();
    expect(c.money(task('x', { amount: '' }))).toBeNull();
    expect(c.money(task('x', { amount: 'abc' }))).toBe('abc');
    expect(c.money(task('x', { amount: '10', currency: null }))).toBe('10,00 €');
  });

  describe('To-Dos', () => {
    const TODOS = [
      todo('k-1', { title: 'Protokoll gegenlesen', dueDate: '2026-10-03' }),
      todo('k-2', { title: 'Raum buchen', dueDate: '2026-10-05' }),
      todo('k-3', { title: 'Bus anfragen', dueDate: '2026-10-20', boardName: 'Fachschaft Informatik' }),
      todo('k-4', { title: 'Steuer abholen', boardName: 'Meine To-Dos' }),
    ];

    it('lists my To-Dos below the applications, with plain group headings and due dates', async () => {
      await start('/tasks', [THREE], { todos: TODOS });
      expect(screen.getByTestId('tasks-apps-head')).toHaveTextContent(/^\s*Anträge\s*$/);
      expect(screen.getByRole('heading', { name: /^To-Dos/ })).toHaveTextContent(/^\s*To-Dos\s*$/);
      const link = screen.getByRole('link', { name: 'Raum buchen' });
      expect(link).toHaveAttribute('href', '/tasks/todo/k-2');
      expect(screen.getByText('Fachschaft Informatik')).toBeInTheDocument();
      expect(screen.getByText('03.10. · überfällig')).toHaveAttribute('data-tone', 'overdue');
      expect(screen.getByText('05.10. · morgen')).toHaveAttribute('data-tone', 'soon');
      expect(screen.getByText('20.10.')).toHaveAttribute('data-tone', 'normal');
      expect(screen.getByText('ohne Datum')).toBeInTheDocument();
    });

    it('filters the applications and the To-Dos by the search, a board name included', async () => {
      const { cmp, harness } = await start('/tasks', [THREE], { todos: TODOS });
      expect(screen.getByRole('searchbox', { name: /Aufgaben durchsuchen$/ })).toBeInTheDocument();
      cmp.search.set('informatik');
      cmp.search.flush();
      harness.detectChanges();
      expect(screen.queryByRole('link', { name: 'Erster' })).toBeNull();
      expect(screen.getByRole('link', { name: 'Bus anfragen' })).toBeInTheDocument();
      expect(screen.queryByRole('link', { name: 'Raum buchen' })).toBeNull();
      cmp.search.set('nichts davon');
      cmp.search.flush();
      harness.detectChanges();
      expect(screen.getByText('Keine Aufgabe passt zur Suche.')).toBeInTheDocument();
    });

    /** THREE spans September and August; beside the To-Dos they form one row group. */
    it('puts the applications of all months in one list without month headings', async () => {
      const { harness } = await start('/tasks', [THREE], { todos: TODOS });
      const container = harness.fixture.nativeElement as HTMLElement;
      const lists = container.querySelectorAll('app-list-group .tasks__rows');
      expect(lists).toHaveLength(1);
      expect(within(lists[0] as HTMLElement).getAllByRole('link').map((l) => l.textContent)).toEqual([
        expect.stringContaining('Erster'),
        expect.stringContaining('Zweiter'),
        expect.stringContaining('Dritter'),
      ]);
      expect(container.querySelector('app-list-group h2')).toBeNull();
    });

    it('shows one group with the "Art" chip and filters the To-Dos by due date', async () => {
      const { cmp, harness } = await start('/tasks', [THREE], { todos: TODOS });
      expect(cmp.showText()).toBe('Art');
      cmp.setShow('todos');
      harness.detectChanges();
      expect(screen.queryByTestId('tasks-apps-head')).toBeNull();
      expect(screen.queryByRole('link', { name: 'Erster' })).toBeNull();
      cmp.setShow('applications');
      harness.detectChanges();
      expect(screen.queryByRole('heading', { name: /^To-Dos/ })).toBeNull();
      expect(screen.getByRole('link', { name: 'Erster' })).toBeInTheDocument();
      cmp.setShow('odd');
      expect(cmp.show()).toBe('all');
      expect(cmp.dueText()).toBe('Fällig');
      cmp.setDue('overdue');
      harness.detectChanges();
      expect(cmp.dueText()).toBe('Fällig: Überfällig');
      expect(cmp.todoRows().map((r: { item: TodoMineItem }) => r.item.id)).toEqual(['k-1']);
      cmp.setDue('none');
      expect(cmp.todoRows().map((r: { item: TodoMineItem }) => r.item.id)).toEqual(['k-4']);
      cmp.setDue('week');
      expect(cmp.todoRows()).toHaveLength(2);
      cmp.setDue('odd');
      expect(cmp.due()).toBe('');
      cmp.todos.set([todo('k-9', { dueDate: '2026-12-24' })]);
      cmp.setDue('overdue');
      harness.detectChanges();
      expect(screen.getByText('Keine To-Dos passen zu den Filtern.')).toBeInTheDocument();
    });

    it('shows the applications again when the last To-Do goes away under "Anzeigen: To-Dos"', async () => {
      const { cmp, harness, mine } = await start('/tasks', [THREE], { todos: [TODOS[0]!] });
      cmp.setShow('todos');
      harness.detectChanges();
      expect(screen.queryByRole('link', { name: 'Erster' })).toBeNull();
      mine.mockReturnValueOnce(of({ items: [], dueSoonCount: 0 }) as never);
      cmp.loadTodos();
      harness.detectChanges();
      expect(cmp.hasTodos()).toBe(false);
      expect(cmp.showApplications()).toBe(true);
      expect(screen.getByRole('link', { name: 'Erster' })).toBeInTheDocument();
    });

    it('shows the To-Dos without applications and the none pane asks to pick', async () => {
      await start('/tasks', [[]], { todos: TODOS });
      expect(screen.getByTestId('tasks-apps-head')).toHaveTextContent(/^\s*Anträge\s*$/);
      expect(screen.getAllByText('Keine offenen Aufgaben.').length).toBeGreaterThan(0);
      expect(screen.getByText('Keine Aufgabe geöffnet')).toBeInTheDocument();
    });

    /** The pane bounds a to-do sheet, so its thread fills the pane height. */
    it('opens a To-Do in the right pane and marks its row', async () => {
      const { cmp } = await start('/tasks/todo/k-2', [THREE], { todos: TODOS });
      expect(cmp.selectedTodo()).toBe('k-2');
      expect(cmp.selectedId()).toBeNull();
      expect(cmp.detailOpen()).toBe(true);
      expect(screen.getByText('detail')).toBeInTheDocument();
      expect(document.querySelector('.tasks__detail--todo')).not.toBeNull();
    });

    it('leaves the group out when the To-Dos fail and drops a late answer', async () => {
      const { cmp, mine } = await start('/tasks', [THREE], { todosError: true });
      expect(cmp.hasTodos()).toBe(false);
      expect(screen.queryByTestId('tasks-apps-head')).toBeNull();
      const { Subject } = await import('rxjs');
      const late = new Subject<{ items: TodoMineItem[]; dueSoonCount: number }>();
      mine.mockReturnValueOnce(late as never);
      cmp.loadTodos();
      mine.mockReturnValueOnce(of({ items: TODOS, dueSoonCount: 0 }) as never);
      cmp.loadTodos();
      late.next({ items: [], dueSoonCount: 0 });
      late.error(new Error('x'));
      expect(cmp.todos()).toHaveLength(4);
    });
  });
});

