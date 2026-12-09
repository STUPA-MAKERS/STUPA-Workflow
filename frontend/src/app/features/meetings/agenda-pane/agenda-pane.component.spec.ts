import { CdkDrag, CdkDropList } from '@angular/cdk/drag-drop';
import { TestBed, type ComponentFixture } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { of } from 'rxjs';
import type { AgendaItem, Meeting } from '@core/api/models';
import { TodosApiService } from '@core/api/todos.service';
import { AuthService } from '@core/auth/auth.service';
import { BOARDS, MEMBERS, board, detail, link } from '../../../../testing/todo-fixtures';
import { AGENDA, item, meeting, vote } from '../../../../testing/meeting-fixtures';
import { TodoLinkedRefresh } from '../../todos/linked-list/todo-linked-refresh';
import { TodoLinkPickerComponent } from '../../todos/link-picker/todo-link-picker.component';
import { TodoNewDialogComponent } from '../../todos/new-dialog/todo-new-dialog.component';
import { AgendaPaneComponent } from './agenda-pane.component';

const OUTPUTS = [
  'pick',
  'add',
  'startRename',
  'cancelRename',
  'renameTop',
  'setNonPublic',
  'move',
  'remove',
  'setDone',
  'setDuration',
] as const;

/** Whether each row may be lifted, in agenda order. */
function draggable(fixture: ComponentFixture<AgendaPaneComponent>): boolean[] {
  return fixture.debugElement
    .queryAll(By.directive(CdkDrag))
    .map((d) => !d.injector.get(CdkDrag).disabled);
}

/** Drop the row at `from` at `to`, as the drop list reports it. */
function drop(fixture: ComponentFixture<AgendaPaneComponent>, from: number, to: number): void {
  fixture.debugElement
    .query(By.directive(CdkDropList))
    .triggerEventHandler('cdkDropListDropped', { previousIndex: from, currentIndex: to });
}

interface Inputs {
  meeting: Meeting;
  agenda: AgendaItem[];
  selectedId: string | null;
  locked: boolean;
  savingAgenda: boolean;
  renamingTopId: string | null;
  renameDraft: string;
  canTick: boolean;
}

async function setup(over: Partial<Inputs> = {}, canTodo?: boolean) {
  const on = Object.fromEntries(OUTPUTS.map((name) => [name, jest.fn()])) as Record<
    (typeof OUTPUTS)[number],
    jest.Mock
  >;
  const view = await render(AgendaPaneComponent, {
    inputs: {
      meeting: meeting(),
      agenda: AGENDA,
      selectedId: 't-1',
      locked: false,
      savingAgenda: false,
      renamingTopId: null,
      renameDraft: '',
      ...over,
    },
    on,
    providers:
      canTodo === undefined
        ? [{ provide: TodosApiService, useValue: {} }]
        : [
            {
              provide: AuthService,
              useValue: { can: () => false, canInGremium: jest.fn(() => canTodo) },
            },
            {
              provide: TodosApiService,
              useValue: {
                boards: jest.fn(() => of(BOARDS)),
                board: jest.fn(() => of(board())),
                members: jest.fn(() => of(MEMBERS)),
                linkTargets: jest.fn(() => of([])),
                mine: jest.fn(() => of({ items: [] })),
                linked: jest.fn(() => of([{ id: 'k-1' }])),
                links: jest.fn(() => of({ canLink: false, links: [] })),
                link: jest.fn(() => of({ canLink: true, links: [] })),
              },
            },
          ],
  });
  return { ...view, on };
}

/** Open the row menu of the agenda item at `index` and give the menu. */
async function openMenu(index: number): Promise<HTMLElement> {
  const rows = screen.getAllByRole('listitem');
  await userEvent.click(within(rows[index]).getByRole('button', { name: /Aktionen für/ }));
  return screen.findByRole('menu');
}

describe('AgendaPaneComponent', () => {
  /** The number badge names the TOP; a free-text item has no sub line at all. */
  it('shows the heading without a count, the kind the kind of an application, an open vote and the NÖ tag', async () => {
    await setup({ meeting: meeting({ votes: [vote({ agendaItemId: 't-3' })] }) });
    expect(screen.getByRole('heading', { name: 'Tagesordnung' })).toBeInTheDocument();
    const rows = screen.getAllByRole('listitem');
    expect(rows[0].querySelector('.li__subText')).toBeNull();
    expect(screen.queryByText(/Freitext|TOP 1/)).toBeNull();
    expect(screen.getByText('Antrag · Abstimmung offen')).toBeInTheDocument();
    const noe = screen.getByText('NÖ');
    expect(noe.closest('li')).toHaveTextContent('Antrag Kulturfestival');
  });

  it('shows the empty agenda hint', async () => {
    await setup({ agenda: [] });
    expect(screen.getByText('Noch keine Punkte auf der Tagesordnung.')).toBeInTheDocument();
  });

  /** An item before "now" without a tick is not done. */
  it('marks the item that runs now and only the ticked items as done', async () => {
    const agenda = [AGENDA[0], AGENDA[1], { ...AGENDA[2], doneAt: '2026-10-15T16:30:00Z' }];
    const { container } = await setup({ meeting: meeting({ currentAgendaItemId: 't-2' }), agenda });
    const rows = screen.getAllByRole('listitem');
    expect(rows[0]).not.toHaveClass('ap__row--done');
    expect(within(rows[0]).queryByText('behandelt')).toBeNull();
    expect(within(rows[1]).getByText('jetzt')).toBeInTheDocument();
    expect(rows[2]).toHaveClass('ap__row--done');
    expect(within(rows[2]).getByText('behandelt')).toBeInTheDocument();
    expect(container.querySelector('app-top-badge-view.tb--now')?.closest('li')).toBe(rows[1]);
    expect(container.querySelector('app-top-badge-view.tb--done')?.closest('li')).toBe(rows[2]);
  });

  it('shows the tick of the item that runs now as done', async () => {
    const agenda = [AGENDA[0], { ...AGENDA[1], doneAt: '2026-10-15T16:30:00Z' }, AGENDA[2]];
    const { container } = await setup({ meeting: meeting({ currentAgendaItemId: 't-2' }), agenda });
    const rows = screen.getAllByRole('listitem');
    expect(rows[1]).toHaveClass('ap__row--done');
    expect(within(rows[1]).getByText('behandelt')).toBeInTheDocument();
    expect(container.querySelector('app-top-badge-view.tb--now')).toBeNull();
  });

  it.each(['planned', 'closed'] as const)('shows a tick in a %s meeting', async (status) => {
    const agenda = [{ ...AGENDA[0], doneAt: '2026-10-15T16:30:00Z' }, AGENDA[1], AGENDA[2]];
    await setup({ meeting: meeting({ status }), agenda });
    expect(screen.getAllByRole('listitem')[0]).toHaveClass('ap__row--done');
  });

  it('marks no item as handled or now in a planned meeting, also with a stale id', async () => {
    const { container } = await setup({
      meeting: meeting({ status: 'planned', currentAgendaItemId: 't-3' }),
    });
    const rows = screen.getAllByRole('listitem');
    rows.forEach((row) => expect(row).not.toHaveClass('ap__row--done'));
    expect(screen.queryByText('behandelt')).toBeNull();
    expect(screen.queryByText('jetzt')).toBeNull();
    expect(container.querySelector('app-top-badge-view.tb--now')).toBeNull();
  });

  it('marks nothing as handled while no item runs', async () => {
    await setup({ meeting: meeting({ currentAgendaItemId: null }) });
    expect(screen.queryByText('behandelt')).toBeNull();
  });

  it('opens an item, marks the selected one and adds through the dialog', async () => {
    const { on } = await setup();
    expect(screen.getByRole('button', { name: 'Begrüßung' })).toHaveAttribute(
      'aria-current',
      'true',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Bericht des Finanzreferats' }));
    expect(on.pick).toHaveBeenCalledWith('t-2');
    await userEvent.click(screen.getByRole('button', { name: 'TOP hinzufügen' }));
    expect(on.add).toHaveBeenCalled();
  });

  it('names an untitled item', async () => {
    await setup({ agenda: [item({ title: null })] });
    expect(screen.getByRole('button', { name: 'Unbenannter TOP' })).toBeInTheDocument();
  });

  describe('row menu', () => {
    it('renames a freetext item, moves it and switches NÖ', async () => {
      const { on } = await setup();
      let menu = await openMenu(1);
      expect(within(menu).getByRole('menuitem', { name: 'Nach oben' })).toBeInTheDocument();
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'TOP umbenennen' }));
      expect(on.startRename).toHaveBeenCalledWith(AGENDA[1]);

      menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Nach oben' }));
      expect(on.move).toHaveBeenCalledWith({ from: 1, to: 0 });
      menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Nach unten' }));
      expect(on.move).toHaveBeenCalledWith({ from: 1, to: 2 });

      menu = await openMenu(1);
      const np = within(menu).getByRole('menuitemcheckbox', { name: 'Nicht öffentlich (NÖ)' });
      expect(np).toHaveAttribute('aria-checked', 'false');
      await userEvent.click(np);
      expect(on.setNonPublic).toHaveBeenCalledWith({ item: AGENDA[1], nonPublic: true });

      menu = await openMenu(2);
      await userEvent.click(
        within(menu).getByRole('menuitemcheckbox', { name: 'Nicht öffentlich (NÖ)' }),
      );
      expect(on.setNonPublic).toHaveBeenCalledWith({ item: AGENDA[2], nonPublic: false });
    });

    it('offers no move beyond the edges and a rename for an application item', async () => {
      await setup();
      let menu = await openMenu(0);
      expect(within(menu).queryByRole('menuitem', { name: 'Nach oben' })).toBeNull();
      await userEvent.keyboard('{Escape}');
      menu = await openMenu(2);
      expect(within(menu).queryByRole('menuitem', { name: 'Nach unten' })).toBeNull();
      expect(within(menu).getByRole('menuitem', { name: 'TOP umbenennen' })).toBeInTheDocument();
    });

    it('removes an item without votes after "TOP entfernen?"', async () => {
      const { on, fixture } = await setup();
      const menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'TOP entfernen' }));
      fixture.detectChanges();
      const dialog = screen.getByRole('dialog', { name: 'TOP entfernen?' });
      expect(dialog).toHaveTextContent(
        `„${AGENDA[1].title}“ wird mit seinem Text von der Tagesordnung entfernt. Das lässt sich nicht rückgängig machen.`,
      );
      expect(on.remove).not.toHaveBeenCalled();
      await userEvent.click(within(dialog).getByRole('button', { name: 'Entfernen' }));
      expect(on.remove).toHaveBeenCalledWith('t-2');
      expect(screen.queryByRole('dialog')).toBeNull();
    });

    it('keeps the item when "TOP entfernen?" is cancelled', async () => {
      const { on, fixture } = await setup();
      const menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'TOP entfernen' }));
      fixture.detectChanges();
      await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
      expect(screen.queryByRole('dialog')).toBeNull();
      expect(on.remove).not.toHaveBeenCalled();
    });

    it('names an untitled item in "TOP entfernen?"', async () => {
      const { fixture } = await setup({ agenda: [item({ id: 't-9', title: '' })] });
      const menu = await openMenu(0);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'TOP entfernen' }));
      fixture.detectChanges();
      expect(screen.getByRole('dialog', { name: 'TOP entfernen?' })).toHaveTextContent(
        '„Unbenannter TOP“',
      );
    });

    /** A cancelled vote goes with its item. */
    it('disables the remove of an item with an open or closed vote and says why', async () => {
      const votes = [
        vote({ agendaItemId: 't-1', status: 'closed', result: 'passed' }),
        vote({ id: 'v-2', agendaItemId: 't-2', status: 'cancelled' }),
        vote({ id: 'v-3', agendaItemId: 't-3', status: 'open' }),
      ];
      const { on } = await setup({ meeting: meeting({ votes }) });
      let menu = await openMenu(0);
      const blocked = within(menu).getByRole('menuitem', { name: 'TOP entfernen' });
      expect(blocked).toHaveAttribute('aria-disabled', 'true');
      expect(blocked.getAttribute('title')).toMatch(/bleibt auf der Tagesordnung/);
      await userEvent.click(blocked);
      expect(on.remove).not.toHaveBeenCalled();
      await userEvent.keyboard('{Escape}');
      menu = await openMenu(1);
      expect(within(menu).getByRole('menuitem', { name: 'TOP entfernen' })).not.toHaveAttribute(
        'aria-disabled',
      );
      await userEvent.keyboard('{Escape}');
      menu = await openMenu(2);
      expect(within(menu).getByRole('menuitem', { name: 'TOP entfernen' })).toHaveAttribute(
        'aria-disabled',
        'true',
      );
    });

    it('disables the remove of an item with votes without the vote right', async () => {
      const votes = [vote({ id: 'v-2', agendaItemId: 't-2', status: 'cancelled' })];
      await setup({ meeting: meeting({ votes, canManageVotes: false }) });
      const menu = await openMenu(1);
      const remove = within(menu).getByRole('menuitem', { name: 'TOP entfernen' });
      expect(remove).toHaveAttribute('aria-disabled', 'true');
      expect(remove.getAttribute('title')).toMatch(/Nur wer die Abstimmungen/);
    });

    it('ignores a choice while the agenda saves', async () => {
      const { on, fixture } = await setup();
      const menu = await openMenu(1);
      fixture.componentRef.setInput('savingAgenda', true);
      fixture.detectChanges();
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'TOP entfernen' }));
      expect(on.remove).not.toHaveBeenCalled();
    });

    /** (spec 000982) (canEditTop) */
    it('keeps the rename and the NÖ switch once the meeting is closed', async () => {
      const { container, fixture, on } = await setup({ meeting: meeting({ status: 'closed' }) });
      expect(screen.queryByRole('button', { name: 'TOP hinzufügen' })).toBeNull();
      expect(container.querySelector('.ap__grip')).toBeNull();
      expect(draggable(fixture)).toEqual([false, false, false]);
      expect(
        fixture.debugElement.query(By.directive(CdkDropList)).injector.get(CdkDropList).disabled,
      ).toBe(true);
      const menu = await openMenu(0);
      expect(within(menu).getAllByRole('menuitemcheckbox')).toHaveLength(1);
      const items = within(menu).getAllByRole('menuitem');
      expect(items.map((i) => i.textContent?.trim())).toEqual(['TOP umbenennen']);
      await userEvent.click(items[0]);
      expect(on.startRename).toHaveBeenCalledWith(AGENDA[0]);
    });

    it('has no menu once the protocol is locked or without write access', async () => {
      await setup({ locked: true });
      expect(screen.queryByRole('button', { name: /Aktionen für/ })).toBeNull();
    });

    it('ticks an item with the first entry of the menu, and removes the tick', async () => {
      const agenda = [AGENDA[0], { ...AGENDA[1], doneAt: '2026-10-15T16:30:00Z' }, AGENDA[2]];
      const { on } = await setup({ agenda, canTick: true }, true);
      let menu = await openMenu(0);
      const first = within(menu).getAllByRole('menuitem')[0];
      expect(first).toHaveAccessibleName('Als erledigt markieren');
      expect(first.querySelector('svg[data-icon="check"]')).not.toBeNull();
      await userEvent.click(first);
      expect(on.setDone).toHaveBeenCalledWith({ item: agenda[0], done: true });
      menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Nicht mehr erledigt' }));
      expect(on.setDone).toHaveBeenCalledWith({ item: agenda[1], done: false });
    });

    it('offers no tick without the right to write the minutes', async () => {
      await setup({ canTick: false });
      const menu = await openMenu(0);
      expect(within(menu).queryByRole('menuitem', { name: 'Als erledigt markieren' })).toBeNull();
    });

    /** (spec 003318) (editAll) */
    it('opens the menu and the add for a person who edits every meeting', async () => {
      await setup({ meeting: meeting({ canWrite: false, canEdit: true }) });
      expect(screen.getByRole('button', { name: 'TOP hinzufügen' })).toBeTruthy();
      const menu = await openMenu(0);
      expect(within(menu).getByRole('menuitem', { name: 'TOP umbenennen' })).toBeTruthy();
    });

    it('has no menu for a reader', async () => {
      await setup({ meeting: meeting({ canWrite: false }) });
      expect(screen.queryByRole('button', { name: /Aktionen für/ })).toBeNull();
      expect(screen.queryByRole('button', { name: 'TOP hinzufügen' })).toBeNull();
    });
  });

  /** A row in rename is no drag source. */
  it('renames inline: enter saves, escape cancels, blur saves', async () => {
    const { on, fixture } = await setup({ renameDraft: 'Begrüßung neu' });
    await userEvent.click(
      within(await openMenu(0)).getByRole('menuitem', { name: 'TOP umbenennen' }),
    );
    fixture.componentRef.setInput('renamingTopId', 't-1');
    fixture.detectChanges();
    const input = screen.getByRole('textbox', { name: 'TOP umbenennen' });
    expect(input).toHaveValue('Begrüßung neu');
    expect(input).toHaveFocus();
    await userEvent.type(input, '!');
    fireEvent.keyUp(input, { key: 'Enter' });
    expect(on.renameTop).toHaveBeenCalledWith(AGENDA[0]);
    fireEvent.keyUp(input, { key: 'Escape' });
    expect(on.cancelRename).toHaveBeenCalled();
    fireEvent.blur(input);
    expect(on.renameTop).toHaveBeenCalledTimes(2);
    expect(draggable(fixture)).toEqual([false, true, true]);
  });

  /** A drop at the same place moves nothing. */
  it('reorders by drag and drop on the whole row, without a drag handle (frame 7)', async () => {
    const { on, fixture } = await setup();
    expect(draggable(fixture)).toEqual([true, true, true]);
    expect(fixture.nativeElement.querySelector('.ap__grip')).toBeNull();
    const row = fixture.debugElement.queryAll(By.directive(CdkDrag))[0].injector.get(CdkDrag);
    expect(row.previewClass).toBe('ap__preview');
    expect(row.dragStartDelay).toEqual({ touch: 400, mouse: 0 });
    drop(fixture, 2, 0);
    expect(on.move).toHaveBeenCalledWith({ from: 2, to: 0 });
    drop(fixture, 1, 1);
    expect(on.move).toHaveBeenCalledTimes(1);
  });

  /** A rename from the heading of the TOP opens the field there, not in the agenda as well. */
  it('shows no rename field for a rename that started elsewhere', async () => {
    await setup({ renamingTopId: 't-1', renameDraft: 'Begrüßung neu' });
    expect(screen.queryByRole('textbox', { name: 'TOP umbenennen' })).not.toBeInTheDocument();
  });

  it('lifts no row and drops nothing while the agenda saves', async () => {
    const { on, fixture } = await setup({ savingAgenda: true });
    expect(draggable(fixture)).toEqual([false, false, false]);
    drop(fixture, 0, 1);
    expect(on.move).not.toHaveBeenCalled();
  });

  describe('time plan', () => {
    const TIMED = [
      item({ id: 't-1', title: 'Begrüßung', estimatedMinutes: 5 }),
      item({ id: 't-2', title: 'Bericht', position: 1, estimatedMinutes: 30 }),
      item({ id: 't-3', title: 'Verschiedenes', position: 2 }),
    ];

    it('planRows: shows the planned start and the duration in the sub line and no end line (spec 001141, 001144)', async () => {
      const { container } = await setup({
        meeting: meeting({ status: 'planned', startTime: '18:00' }),
        agenda: TIMED,
      });
      expect(screen.getByText('ca. 18:00 · 5 Min.')).toBeInTheDocument();
      expect(screen.getByText('ca. 18:05 · 30 Min.')).toBeInTheDocument();
      expect(screen.getByText('ca. 18:35')).toBeInTheDocument();
      expect(screen.queryByText(/Ende ca\./)).toBeNull();
      expect(container.querySelector('.ap__over')).toBeNull();
    });

    it('planRowsOverrun: marks no overrun of the end time of the meeting (spec 001144)', async () => {
      const { container } = await setup({
        meeting: meeting({ status: 'planned', startTime: '18:00', endTime: '18:30' }),
        agenda: TIMED,
      });
      expect(screen.getByText('ca. 18:35')).toBeInTheDocument();
      expect(container.querySelector('.ap__over')).toBeNull();
      expect(screen.queryByText(/Ende ca\./)).toBeNull();
    });

    it('planRowsNoStart: shows only the durations without a start time (spec 001142)', async () => {
      await setup({ meeting: meeting({ status: 'planned', startTime: null }), agenda: TIMED });
      expect(screen.getByText('5 Min.')).toBeInTheDocument();
      expect(screen.queryByText(/ca\. \d\d:\d\d/)).toBeNull();
      expect(screen.queryByText(/Dauer ca\./)).toBeNull();
    });

    it('planRowsLive: shows the recorded time of a reached item without "ca." (spec 001143)', async () => {
      await setup({
        meeting: meeting({
          status: 'live',
          date: '2026-06-12',
          startTime: '18:00',
          currentAgendaItemId: 't-2',
        }),
        agenda: [
          { ...TIMED[0], startedAt: '2026-06-12T16:04:00Z' },
          { ...TIMED[1], startedAt: '2026-06-12T16:09:00Z' },
          TIMED[2],
        ],
      });
      expect(screen.getByText('18:04 · 5 Min.')).toBeInTheDocument();
      expect(screen.getByText('18:09 · 30 Min.')).toBeInTheDocument();
    });

    it('planRowsNone: shows no plan without any duration (spec 001141)', async () => {
      const { container } = await setup({ meeting: meeting({ status: 'planned' }) });
      expect(container.querySelector('.ap__over')).toBeNull();
      expect(screen.queryByText(/ca\. \d\d:\d\d/)).toBeNull();
    });

    it('durationMenu: changes and clears the duration from the row menu (spec 001140)', async () => {
      const { on, fixture } = await setup({
        meeting: meeting({ status: 'planned' }),
        agenda: TIMED,
      });
      let menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Dauer ändern' }));
      fixture.detectChanges();
      let dialog = screen.getByRole('dialog', { name: 'Dauer ändern' });
      const field = within(dialog).getByLabelText(/Dauer/);
      expect(field).toHaveValue(30);
      await userEvent.clear(field);
      await userEvent.type(field, '45');
      await userEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
      expect(on.setDuration).toHaveBeenCalledWith({ item: TIMED[1], minutes: 45 });

      menu = await openMenu(0);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Dauer ändern' }));
      fixture.detectChanges();
      dialog = screen.getByRole('dialog', { name: 'Dauer ändern' });
      await userEvent.clear(within(dialog).getByLabelText(/Dauer/));
      await userEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
      expect(on.setDuration).toHaveBeenCalledWith({ item: TIMED[0], minutes: null });
    });

    it('durationMenuRange: keeps the save off for a duration outside 1 to 480 (spec 001140)', async () => {
      const { on, fixture } = await setup({
        meeting: meeting({ status: 'planned' }),
        agenda: TIMED,
      });
      const menu = await openMenu(1);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Dauer ändern' }));
      fixture.detectChanges();
      const dialog = screen.getByRole('dialog', { name: 'Dauer ändern' });
      const field = within(dialog).getByLabelText(/Dauer/);
      await userEvent.clear(field);
      await userEvent.type(field, '500');
      expect(within(dialog).getByRole('button', { name: 'Speichern' })).toBeDisabled();
      expect(on.setDuration).not.toHaveBeenCalled();
    });
  });

  it('names a to-do item in the sub line', async () => {
    await setup({ agenda: [item({ id: 't-7', title: 'Raum buchen', todoId: 'k-1' })] });
    expect(screen.getByText('To-Do')).toBeInTheDocument();
  });

  describe('To-Do anlegen', () => {
    it('opens "To-Do anlegen" linked to the TOP and its application', async () => {
      const view = await setup({ locked: true }, true);
      const menu = await openMenu(2);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'To-Do anlegen' }));
      view.fixture.detectChanges();
      expect(screen.getByRole('dialog', { name: 'To-Do anlegen' })).toBeInTheDocument();
      const chips = [...document.querySelectorAll('.tn__chipText')].map((c) =>
        c.textContent?.trim(),
      );
      expect(chips).toEqual(['Antrag · Antrag Kulturfestival', `${meeting().title} · TOP 3`]);
      expect(view.on.remove).not.toHaveBeenCalled();
    });

    it('tells the back-references on screen about the new card', async () => {
      const view = await setup({ locked: true }, true);
      const menu = await openMenu(2);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'To-Do anlegen' }));
      view.fixture.detectChanges();
      const dialog = view.fixture.debugElement.query(By.directive(TodoNewDialogComponent));
      const card = detail({ links: [link({ kind: 'agenda_item', targetId: 't-3' })] });
      (dialog.componentInstance as TodoNewDialogComponent).created.emit(card);
      expect(TestBed.inject(TodoLinkedRefresh).last()?.keys).toEqual(new Set(['agenda_item:t-3']));
    });

    it('links a free-text TOP only, also while the agenda saves', async () => {
      const view = await setup({ savingAgenda: true }, true);
      const menu = await openMenu(0);
      const items = within(menu)
        .getAllByRole('menuitem')
        .map((i) => i.textContent?.trim());
      expect(items[0]).toBe('To-Do anlegen');
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'To-Do anlegen' }));
      view.fixture.detectChanges();
      expect(document.querySelectorAll('.tn__chip')).toHaveLength(1);
    });

    it('(spec 001408): opens the one picker for the TOP and links the pick', async () => {
      const view = await setup({ savingAgenda: true }, true);
      const menu = await openMenu(2);
      await userEvent.click(within(menu).getByRole('menuitem', { name: 'Verknüpfen' }));
      view.fixture.detectChanges();
      const picker = view.fixture.debugElement.query(By.directive(TodoLinkPickerComponent));
      const cmp = picker.componentInstance as TodoLinkPickerComponent;
      expect(cmp.open()).toBe(true);
      expect(cmp.exclude()).toEqual({ kind: 'agenda_item', id: 't-3' });
      const touch = jest.spyOn(TestBed.inject(TodoLinkedRefresh), 'touch');
      cmp.picked.emit({ kind: 'invoice', targetId: 'i-1', title: 'RE-1', detail: {} });
      expect(TestBed.inject(TodosApiService).link).toHaveBeenCalledWith(
        { kind: 'agenda_item', id: 't-3' },
        { kind: 'invoice', id: 'i-1' },
      );
      expect(touch).toHaveBeenCalledWith([
        { kind: 'agenda_item', targetId: 't-3' },
        { kind: 'invoice', targetId: 'i-1' },
      ]);
      view.fixture.detectChanges();
      expect(cmp.open()).toBe(false);
    });

    it('is not offered without todo.write or without a gremium', async () => {
      await setup({ locked: true }, false);
      expect(screen.queryAllByRole('button', { name: /Aktionen für/ })).toHaveLength(0);
    });

    it('is not offered for a meeting without a gremium', async () => {
      await setup({ locked: true, meeting: meeting({ gremiumId: null }) }, true);
      expect(screen.queryAllByRole('button', { name: /Aktionen für/ })).toHaveLength(0);
    });
  });
});
