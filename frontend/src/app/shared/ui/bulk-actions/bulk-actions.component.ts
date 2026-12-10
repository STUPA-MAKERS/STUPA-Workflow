import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { type StatusListKind, StatusCatalog } from '@core/api/statuses.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import {
  type Action,
  ConfirmDialogComponent,
  DialogBodyDirective,
  DialogComponent,
  SelectFieldComponent,
  type SelectFieldOption,
  ToastService,
} from '@stupa-makers/ui-kit';
import { type Observable, concatMap, from } from 'rxjs';

/** Most rows one bulk delete may take, as for the Buchungen (spec 003284). */
export const BULK_DELETE_MAX = 5;

/** The keys of the two actions of the selection bar. */
export type BulkKey = 'bulkStatus' | 'bulkDelete';

/** What the page gives for each selected id: set its status, or delete it. */
export interface BulkCalls {
  /** Absent for a list without a status list, such as the Dokumente. */
  readonly setStatus?: (id: string, status: string) => Observable<unknown>;
  readonly remove: (id: string) => Observable<unknown>;
}

/** The two actions of the selection bar, for `ScreenSelection.actions`. */
export function bulkActions(t: Translate): readonly Action[] {
  return [
    { key: 'bulkStatus', label: t('bulk.setStatus'), icon: 'tag' },
    { key: 'bulkDelete', label: t('action.delete'), icon: 'trash', kind: 'danger' },
  ];
}

/**
 * The bulk actions of a list with a status list (spec 003284): "Status setzen" sets one
 * status of the list for every selected row, "Löschen" deletes them after a confirm.
 *
 * The delete takes at most five rows and refuses once every loaded row is selected, as the
 * bulk delete of the Buchungen. Each id runs after the other; the first failure stops the
 * rest. The page reloads its list on `done`.
 */
@Component({
  selector: 'app-bulk-actions',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, DialogComponent, DialogBodyDirective, SelectFieldComponent, ConfirmDialogComponent],
  templateUrl: './bulk-actions.component.html',
})
export class BulkActionsComponent {
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly catalog = inject(StatusCatalog);

  /** The status list of `Status setzen`; null for a list that only deletes. */
  readonly kind = input<StatusListKind | null>(null);
  readonly calls = input.required<BulkCalls>();
  /** The list or the request answered: the page reads its rows again. */
  readonly done = output<void>();

  protected readonly mode = signal<BulkKey | null>(null);
  protected readonly ids = signal<readonly string[]>([]);
  protected readonly busy = signal(false);
  protected readonly status = signal('');

  protected readonly statusOptions = computed<readonly SelectFieldOption[]>(() => {
    const kind = this.kind();
    return kind ? this.catalog.list(kind)().map((s) => ({ value: s.key, label: this.catalog.name(s) })) : [];
  });
  protected readonly count = computed(() => String(this.ids().length));

  /**
   * An action of the selection bar. `selectable` is the number of loaded rows that can join
   * the selection. Answers false for a key that is no bulk action.
   */
  open(key: string, ids: readonly string[] | undefined, selectable: number): boolean {
    if (key !== 'bulkStatus' && key !== 'bulkDelete') return false;
    if (!ids?.length) return true;
    if (key === 'bulkDelete') {
      if (ids.length > BULK_DELETE_MAX) {
        this.toast.show(this.i18n.translate('bulk.deleteMax', { max: String(BULK_DELETE_MAX) }), 'error');
        return true;
      }
      if (ids.length > 1 && ids.length >= selectable) {
        this.toast.show(this.i18n.translate('bulk.deleteAll'), 'error');
        return true;
      }
    }
    this.ids.set(ids);
    this.status.set('');
    this.mode.set(key);
    return true;
  }

  protected close(): void {
    if (!this.busy()) this.mode.set(null);
  }

  protected applyStatus(): void {
    const status = this.status();
    const setStatus = this.calls().setStatus;
    if (!status || !setStatus) return;
    this.run((id) => setStatus(id, status), 'bulk.statusDone');
  }

  protected applyDelete(): void {
    this.run((id) => this.calls().remove(id), 'bulk.deleteDone');
  }

  private run(call: (id: string) => Observable<unknown>, doneKey: TranslationKey): void {
    const ids = this.ids();
    if (!ids.length || this.busy()) return;
    this.busy.set(true);
    const finish = (failed: boolean): void => {
      this.busy.set(false);
      this.mode.set(null);
      this.done.emit();
      if (failed) this.toast.show(this.i18n.translate('bulk.failed'), 'error');
      else this.toast.show(this.i18n.translate(doneKey, { count: String(ids.length) }), 'success');
    };
    from(ids)
      .pipe(concatMap((id) => call(id)))
      .subscribe({ error: () => finish(true), complete: () => finish(false) });
  }
}
