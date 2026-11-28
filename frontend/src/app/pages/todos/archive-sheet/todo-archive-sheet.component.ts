import { ChangeDetectionStrategy, Component, effect, inject, input, model, output, signal, untracked, computed } from '@angular/core';
import type { Page, Uuid } from '@core/api/models';
import { TodosApiService, type TodoCardDetail, type TodoCardTile } from '@core/api/todos.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonComponent,
  ButtonGroupComponent,
  EmptyStateComponent,
  IconComponent,
  liveSearch,
  MEDIA,
  mediaQuery,
  SearchPillComponent,
  SideSheetComponent,
  ToastService,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';
import { isoDay, shortDay } from '@shared/date-format';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';

/** One page of the archive. */
export const ARCHIVE_PAGE = 50;

/**
 * "Archiv": the archived cards of a board, newest first, with a search. A row opens the
 * card; "Wiederherstellen" puts it back on the board.
 */
@Component({
  selector: 'app-todo-archive-sheet',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SheetBodyDirective,
    LoadErrorComponent,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    EmptyStateComponent,
    IconComponent,
    SearchPillComponent,
    SideSheetComponent,
  ],
  templateUrl: './todo-archive-sheet.component.html',
  styleUrl: './todo-archive-sheet.component.scss',
})
export class TodoArchiveSheetComponent {
  private readonly api = inject(TodosApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  readonly open = model(false);
  readonly boardId = input.required<Uuid>();
  readonly openCard = output<Uuid>();
  readonly restored = output<TodoCardDetail>();

  readonly phone = mediaQuery(MEDIA.phone);
  readonly items = signal<readonly TodoCardTile[]>([]);
  readonly total = signal(0);
  readonly loading = signal(false);
  readonly failed = signal(false);
  private readonly today = isoDay(new Date());

  readonly search = liveSearch<Page<TodoCardTile>>({
    run: (q) => {
      this.loading.set(true);
      return this.api.archive(this.boardId(), q, 0, ARCHIVE_PAGE);
    },
    result: (page) => this.take(page, false),
    reset: () => this.load(),
    error: () => this.fail(),
  });

  protected readonly listState = computed<'loading' | 'error' | 'empty' | null>(() =>
    this.loading() && !this.items().length
      ? 'loading'
      : !this.items().length && this.failed()
      ? 'error'
      : !this.items().length
      ? 'empty'
      : null,
  );

  constructor() {
    effect(() => {
      if (!this.open()) return;
      untracked(() => {
        this.search.sync('');
        this.load();
      });
    });
  }

  protected load(offset = 0): void {
    this.loading.set(true);
    this.failed.set(false);
    this.api.archive(this.boardId(), this.search.applied(), offset, ARCHIVE_PAGE).subscribe({
      next: (page) => this.take(page, offset > 0),
      error: () => this.fail(),
    });
  }

  private take(page: Page<TodoCardTile>, append: boolean): void {
    this.loading.set(false);
    this.failed.set(false);
    this.items.set(append ? [...this.items(), ...page.items] : page.items);
    this.total.set(page.total);
  }

  private fail(): void {
    this.loading.set(false);
    this.failed.set(true);
  }

  more(): void {
    this.load(this.items().length);
  }

  doneOn(card: TodoCardTile): string {
    if (!card.completedAt) return '';
    const d = new Date(card.completedAt);
    if (Number.isNaN(d.getTime())) return '';
    return this.i18n.translate('todos.archive.doneOn', {
      date: shortDay(d, this.i18n.formatLocale(), this.today),
    });
  }

  restore(card: TodoCardTile): void {
    this.api.restoreCard(card.id).subscribe({
      next: (detail) => {
        this.items.update((list) => list.filter((c) => c.id !== card.id));
        this.total.update((n) => Math.max(0, n - 1));
        this.restored.emit(detail);
      },
      error: () => this.toast.show(this.i18n.translate('todos.error.save'), 'error'),
    });
  }

  pick(card: TodoCardTile): void {
    this.open.set(false);
    this.openCard.emit(card.id);
  }
}
