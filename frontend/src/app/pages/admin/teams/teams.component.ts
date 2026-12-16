import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { type Team, TeamsApiService } from '@core/api/teams.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  type Action,
  ButtonComponent,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  FilterSelectComponent,
  filterChipText,
  IconComponent,
  type ListRow,
  ListItemComponent,
  type LoadState,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  SearchPillComponent,
  StatusTextComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenHeadToolsDirective,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { type Observable } from 'rxjs';
import { hitCount, listSearch, searchedRows } from '../list-search';
import { TeamDefaultsDialogComponent } from './team-defaults-dialog/team-defaults-dialog.component';
import { teamCause } from './team-settings/team-cause';
import { treeOrder } from './team-settings/team-settings.util';

/** An action of the ⋮ menu that waits for its confirmation. */
interface Asking {
  readonly kind: 'archive' | 'delete';
  readonly team: Team;
}

/**
 * The page Teams of the Verwaltung (`/admin/teams`, spec 003597): each team by name, a child
 * below its parent, the archived teams under the filter "Archiviert" (spec 003568). A press on
 * a row opens the own page of the team (spec 003598). "Team anlegen" opens the page of a new
 * team; the ⋮ menu archives, undoes the archive and deletes (spec 003599). The server keeps
 * the rules; a refusal shows its cause and the list keeps the team.
 */
@Component({
  selector: 'app-admin-teams',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonComponent,
    ButtonGroupComponent,
    ConfirmDialogComponent,
    FilterSelectComponent,
    IconComponent,
    ListItemComponent,
    RecordsScreenComponent,
    RowMenuComponent,
    ScreenFiltersDirective,
    ScreenHeadToolsDirective,
    ScreenRecordDirective,
    ScreenSearchDirective,
    SearchPillComponent,
    StatusTextComponent,
    TeamDefaultsDialogComponent,
    TranslatePipe,
  ],
  templateUrl: './teams.component.html',
  styleUrl: './teams.component.scss',
})
export class AdminTeamsComponent {
  private readonly api = inject(TeamsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  readonly teams = signal<readonly Team[]>([]);
  private readonly loading = signal(true);
  private readonly loadError = signal(false);
  /** The filter "Archiviert": the list shows the archived teams instead (spec 003568). */
  protected readonly archived = signal(false);
  protected readonly search = listSearch();
  protected readonly defaultsOpen = signal(false);
  protected readonly asking = signal<Asking | null>(null);
  protected readonly busy = signal(false);

  private readonly t = (key: TranslationKey, params?: Record<string, string | number>): string =>
    this.i18n.translate(key, params);

  /** The teams in tree order, each with its depth below the top. */
  private readonly ordered = computed(() => treeOrder(this.teams()));

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.loadError()) {
      return { state: 'error', message: this.t('admin.teams.error'), retry: () => this.reload() };
    }
    const rows = this.ordered()
      .filter(({ team }) => this.search.matches([team.name]))
      .map(({ team }) => ({ id: team.id, title: team.name }));
    const empty = this.t(this.archived() ? 'admin.teams.archivedEmpty' : 'admin.teams.empty');
    return searchedRows(
      rows.length ? { state: 'ready', data: rows } : { state: 'empty', icon: 'landmark', heading: empty },
      this.search,
      this.t('admin.list.noHits'),
    );
  });

  protected readonly hits = computed(() => hitCount(this.rows(), this.search));

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'create', label: this.t('fab.team'), icon: 'plus', priority: 'fab' },
  ]);

  protected readonly archivedOptions = computed(() => [
    { value: 'false', label: this.t('admin.teams.filter.active') },
    { value: 'true', label: this.t('admin.teams.filter.archivedOnly') },
  ]);

  protected readonly archivedText = computed(() =>
    this.archived()
      ? filterChipText(this.t('admin.teams.filter.archived'), this.t('admin.teams.filter.archivedOnly'))
      : this.t('admin.teams.filter.archived'),
  );

  constructor() {
    const open = this.route.snapshot.queryParamMap.get('open');
    if (open) {
      void this.router.navigate(['/admin/teams', open], { replaceUrl: true });
      return;
    }
    this.reload();
  }

  protected teamOf(id: string): Team {
    return this.teams().find((g) => g.id === id)!;
  }

  protected depthOf(id: Uuid): number {
    return this.ordered().find((o) => o.team.id === id)?.depth ?? 0;
  }

  protected reload(): void {
    this.loading.set(this.teams().length === 0);
    this.loadError.set(false);
    this.api.list(this.archived()).subscribe({
      next: (teams) => {
        this.teams.set(teams);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.loadError.set(true);
      },
    });
  }

  protected setArchived(on: boolean): void {
    if (on === this.archived()) return;
    this.archived.set(on);
    this.teams.set([]);
    this.reload();
  }

  protected onAction(key: string): void {
    if (key === 'create') void this.router.navigate(['/admin/teams', 'new']);
  }

  /** The ⋮ menu of a row: the root team is neither archived nor deleted (spec 003599). */
  protected menuFor(g: Team): readonly RowMenuSection[] {
    if (g.isRoot) return [];
    const archive: RowMenuItem = g.archived
      ? { id: 'unarchive', label: this.t('admin.teams.unarchiveAction'), icon: 'undo' }
      : { id: 'archive', label: this.t('admin.teams.archiveAction'), icon: 'archive' };
    return [
      { items: [archive] },
      { items: [{ id: 'delete', label: this.t('admin.teams.deleteTeam'), icon: 'trash', danger: true }] },
    ];
  }

  protected onRowMenu(item: RowMenuItem, g: Team): void {
    switch (item.id) {
      case 'archive':
        this.asking.set({ kind: 'archive', team: g });
        break;
      case 'delete':
        this.asking.set({ kind: 'delete', team: g });
        break;
      case 'unarchive':
        this.run(this.api.unarchive(g.id), 'admin.teams.toast.unarchived', 'admin.teams.toast.failed');
        break;
    }
  }

  protected confirm(a: Asking): void {
    if (a.kind === 'archive') {
      this.run(this.api.archive(a.team.id), 'admin.teams.toast.archived', 'admin.teams.toast.failed');
    } else {
      this.run(this.api.remove(a.team.id), 'admin.teams.toast.deleted', 'admin.teams.deleteFailed');
    }
  }

  /** Run an action of the menu; afterwards the list shows the new state, a refusal its cause. */
  private run(request: Observable<unknown>, done: TranslationKey, failed: TranslationKey): void {
    this.busy.set(true);
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.asking.set(null);
        this.toast.show(this.t(done), 'success');
        this.reload();
      },
      error: (err: unknown) => {
        this.busy.set(false);
        this.asking.set(null);
        this.toast.show(teamCause(err, this.t, failed), 'error');
        this.reload();
      },
    });
  }
}
