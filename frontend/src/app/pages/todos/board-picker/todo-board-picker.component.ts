import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import type { Uuid } from '@core/api/models';
import type { TodoBoardKind, TodoBoardSummary } from '@core/api/todos.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  IconComponent,
  type IconName,
  MEDIA,
  mediaQuery,
  SideSheetComponent,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';
import { BOARD_ICON } from '@stupa-makers/ui-kit/views/board';

export { BOARD_ICON } from '@stupa-makers/ui-kit/views/board';

/** The icon of the meta-board "Alle". */
export const ALL_ICON: IconName = 'grid';

let nextId = 0;

interface PickerSection {
  readonly kind: TodoBoardKind;
  readonly label: TranslationKey;
  readonly boards: readonly TodoBoardSummary[];
}

/**
 * The board chip of the to-dos page ("Board: Studierendenparlament") and its
 * list: Persönlich (with the meta-board "Alle" under "Meine To-Dos" when `allId` is set),
 * Teams (spec 003130), Weitere Boards (the free boards, spec 001067) and Nach Berechtigung,
 * without counts. Below
 * them the actions "Neues Board" (with `canCreate`, spec 001061) and "Archivierte Boards"
 * (with `hasArchived`, spec 001068). Desktop: a list under the chip; Escape and a click
 * outside close it. Phone: the bottom sheet.
 */
@Component({
  selector: 'app-todo-board-picker',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [SheetBodyDirective, NgTemplateOutlet, TranslatePipe, IconComponent, SideSheetComponent],
  templateUrl: './todo-board-picker.component.html',
  styleUrl: './todo-board-picker.component.scss',
})
export class TodoBoardPickerComponent {
  private readonly i18n = inject(I18nService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);

  readonly boards = input<readonly TodoBoardSummary[]>([]);
  readonly current = input<Uuid | null>(null);
  /** Phone: the chip names the board only. */
  readonly compact = input(false);
  /**
   * The id of the meta-board "Alle" (every board at once). When set, the list has an entry
   * for it directly under "Meine To-Dos", and `picked` emits this id for it.
   */
  readonly allId = input<string | null>(null);
  readonly picked = output<Uuid>();
  /** The person may create a free board: the action "Neues Board" shows. */
  readonly canCreate = input(false);
  /** The person reads an archived free board: the action "Archivierte Boards" shows. */
  readonly hasArchived = input(false);
  readonly create = output<void>();
  readonly showArchived = output<void>();

  readonly phone = mediaQuery(MEDIA.phone);
  readonly open = signal(false);
  readonly listId = `todo-board-picker-${nextId++}`;
  private readonly chip = viewChild.required<ElementRef<HTMLButtonElement>>('chip');

  readonly currentBoard = computed(() => this.boards().find((b) => b.id === this.current()) ?? null);
  /** The meta-board "Alle" is the current one. */
  readonly onAll = computed(() => this.allId() !== null && this.current() === this.allId());
  readonly chipText = computed(() => {
    const name = this.onAll() ? this.i18n.translate('todos.board.all') : this.currentBoard()?.name;
    if (!name) return this.i18n.translate('todos.board.pick');
    return this.compact() ? name : this.i18n.translate('todos.board.chip', { name });
  });
  readonly chipIcon = computed<IconName>(() => (this.onAll() ? ALL_ICON : BOARD_ICON[this.currentBoard()?.kind ?? 'team']));
  readonly allIcon = ALL_ICON;
  readonly sections = computed<PickerSection[]>(() => {
    const of = (kind: TodoBoardKind) => this.boards().filter((b) => b.kind === kind);
    const all: PickerSection[] = [
      { kind: 'personal', label: 'todos.board.personal', boards: of('personal') },
      { kind: 'team', label: 'todos.board.teams', boards: of('team') },
      { kind: 'free', label: 'todos.board.free', boards: of('free') },
      { kind: 'permission', label: 'todos.board.permission', boards: of('permission') },
    ];
    return all.filter((s) => s.boards.length || (s.kind === 'personal' && this.allId() !== null));
  });

  constructor() {
    const onPointer = (e: Event) => {
      if (!this.open() || this.phone()) return;
      if (e.target instanceof Node && this.host.nativeElement.contains(e.target)) return;
      this.open.set(false);
    };
    document.addEventListener('pointerdown', onPointer, true);
    inject(DestroyRef).onDestroy(() => document.removeEventListener('pointerdown', onPointer, true));
  }

  icon(kind: TodoBoardKind): IconName {
    return BOARD_ICON[kind];
  }

  /** The sub line of a board: who sees it. A picker shows no count (spec github.com/STUPA-MAKERS/ui-kit:000560). */
  sub(board: TodoBoardSummary): string | null {
    if (board.kind === 'personal') return this.i18n.translate('todos.board.onlyYou');
    if (board.kind === 'permission') return this.i18n.translate('todos.board.teamSub');
    return null;
  }

  toggle(): void {
    this.open.update((v) => !v);
    if (this.open() && !this.phone()) {
      afterNextRender(
        () => {
          const root = this.host.nativeElement;
          const row =
            root.querySelector<HTMLElement>('.bp__row[aria-current="true"]') ?? root.querySelector<HTMLElement>('.bp__row');
          row?.focus();
        },
        { injector: this.injector },
      );
    }
  }

  pick(board: TodoBoardSummary): void {
    this.choose(board.id);
  }

  pickAll(): void {
    const id = this.allId();
    if (id !== null) this.choose(id);
  }

  /** An action row below the boards: the list closes first. */
  act(which: 'create' | 'archived'): void {
    this.open.set(false);
    if (which === 'create') this.create.emit();
    else this.showArchived.emit();
  }

  private choose(id: string): void {
    this.open.set(false);
    if (id !== this.current()) this.picked.emit(id);
    if (!this.phone()) this.chip().nativeElement.focus();
  }

  onKey(event: KeyboardEvent): void {
    if (event.key === 'Escape' && this.open()) {
      event.preventDefault();
      this.open.set(false);
      this.chip().nativeElement.focus();
      return;
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    const rows = Array.from(this.host.nativeElement.querySelectorAll<HTMLElement>('.bp__pop .bp__row'));
    if (!rows.length) return;
    event.preventDefault();
    const at = rows.indexOf(document.activeElement as HTMLElement);
    const next = event.key === 'ArrowDown' ? Math.min(rows.length - 1, at + 1) : Math.max(0, at - 1);
    rows[next].focus();
  }
}
