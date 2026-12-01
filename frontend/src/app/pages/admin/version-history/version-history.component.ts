import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { ButtonComponent, ButtonGroupComponent, ConfigDiffComponent, ConfirmDialogComponent, IconComponent, MetaLineComponent, SkeletonComponent, StatusTextComponent, ToastService, TruncatedDirective, type ListRow, type LoadState as ListState } from '@stupa-makers/ui-kit';
import { RecordSectionComponent, ScreenRecordDirective } from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { ConfigRevision, ConfigRevisionDiff } from '../admin.models';
import type { LoadState } from '@shared/forms/settings-form';
import { LoadStateComponent } from '@shared/ui/load-state/load-state.component';

/**
 * Version sidebar for the immutable config snapshots of an entity.
 *
 * An entity is a form, the flow, or the branding. The sidebar shows the field diff of
 * each snapshot. A restore writes an earlier state forward as a new active version.
 * The sidebar has no delete control on purpose. A version is never removable.
 *
 * `entityType` and `entityId` select the history to load.
 */
@Component({
  selector: 'app-version-history',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    MetaLineComponent,
    LoadStateComponent,
    RecordSectionComponent,
    ScreenRecordDirective,
    TruncatedDirective,
    SkeletonComponent,
    StatusTextComponent,
    TranslatePipe,
    LocalizedDatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    ConfigDiffComponent,
    ConfirmDialogComponent,
    IconComponent,
  ],
  templateUrl: './version-history.component.html',
  styleUrl: './version-history.component.scss',
})
export class VersionHistoryComponent {
  private readonly api = inject(AdminApiService);
  private readonly toast = inject(ToastService);
  private readonly i18n = inject(I18nService);

  readonly entityType = input.required<string>();
  readonly entityId = input.required<string>();
  /** Emits after a successful restore. The editor then reloads its state. */
  readonly restored = output<void>();
  /**
   * Emits the number of the current version after each load, or `null` when no version
   * is current. The flow editor shows it as a chip beside its title ("v12").
   */
  readonly current = output<number | null>();

  protected readonly revisions = signal<ConfigRevision[]>([]);
  protected readonly loading = signal(false);
  /** The read of the versions failed (spec github.com/STUPA-MAKERS/ui-kit:000576). */
  protected readonly loadError = signal(false);
  /** The versions as the list state of the record section (spec github.com/STUPA-MAKERS/ui-kit:002258). */
  protected readonly rows = computed<ListState<readonly ListRow[]>>(() => {
    const t = (k: 'admin.config.history.loadFailed' | 'admin.config.history.empty'): string => this.i18n.translate(k);
    if (this.loading()) return { state: 'loading' };
    if (this.loadError()) return { state: 'error', message: t('admin.config.history.loadFailed'), retry: () => this.reload() };
    const rows = this.revisions().map((r) => ({ id: r.id, title: String(r.version) }));
    return rows.length ? { state: 'ready', data: rows } : { state: 'empty', icon: 'history', heading: t('admin.config.history.empty') };
  });
  private readonly byId = computed(() => new Map(this.revisions().map((r) => [r.id, r])));
  /** The read of the open diff failed. */
  protected readonly diffFailed = signal(false);
  protected readonly diffState = computed<LoadState>(() => (this.diff() ? 'ok' : this.diffFailed() ? 'error' : 'loading'));
  protected readonly openDiffId = signal<string | null>(null);
  protected readonly diff = signal<ConfigRevisionDiff | null>(null);
  protected readonly confirmRestore = signal<ConfigRevision | null>(null);
  protected readonly restoring = signal(false);

  constructor() {
    effect(() => {
      const type = this.entityType();
      const id = this.entityId();
      if (type && id) this.load(type, id);
    });
  }

  /** Reload the list. The editor calls this after a save. */
  reload(): void {
    this.load(this.entityType(), this.entityId());
  }

  private load(type: string, id: string): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.openDiffId.set(null);
    this.api.listConfigRevisions(type, id).subscribe({
      next: (rows) => {
        this.revisions.set(rows);
        this.loading.set(false);
        this.current.emit(rows.find((r) => r.isCurrent)?.version ?? null);
      },
      error: () => {
        this.revisions.set([]);
        this.loadError.set(true);
        this.loading.set(false);
      },
    });
  }

  /** The version of a record row. */
  protected revOf(id: string): ConfigRevision {
    return this.byId().get(id) as ConfigRevision;
  }

  protected toggleDiff(rev: ConfigRevision): void {
    if (this.openDiffId() === rev.id) {
      this.openDiffId.set(null);
      return;
    }
    this.openDiffId.set(rev.id);
    this.loadDiff(rev.id);
  }

  /** Read the diff of the open version; also the retry of its load error. */
  protected loadDiff(id: string): void {
    this.diff.set(null);
    this.diffFailed.set(false);
    this.api.getConfigRevisionDiff(id).subscribe({
      next: (d) => this.diff.set(d),
      error: () => this.diffFailed.set(true),
    });
  }

  protected askRestore(rev: ConfigRevision): void {
    this.confirmRestore.set(rev);
  }

  protected doRestore(): void {
    const rev = this.confirmRestore();
    if (!rev) return;
    this.confirmRestore.set(null);
    this.restoring.set(true);
    this.api.restoreConfigRevision(rev.id).subscribe({
      next: () => {
        this.restoring.set(false);
        this.toast.show(
          this.i18n.translate('admin.config.restore.success', { version: rev.version }),
          'success',
        );
        this.reload();
        this.restored.emit();
      },
      error: () => {
        this.restoring.set(false);
        this.toast.show(this.i18n.translate('admin.config.restore.error'), 'error');
      },
    });
  }

  /** The name of the person; never the raw id. A missing person reads "System". */
  protected actor(rev: ConfigRevision): string {
    if (rev.createdByName) return rev.createdByName;
    return this.i18n.translate(rev.createdBy ? 'admin.config.history.unknownActor' : 'admin.audit.system');
  }
}
