import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal } from '@angular/core';
import { Router } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { i18nLabel } from '@shared/forms/i18n-text';
import {
  type Action,
  ButtonGroupComponent,
  CapitalizePipe,
  ConfirmDialogComponent,
  EditButtonComponent,
  ListItemComponent,
  type ListRow,
  type LoadState,
  RowMenuComponent,
  type RowMenuSection,
  SearchPillComponent,
  StatusTextComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenHeadToolsDirective,
  ScreenIntroDirective,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { switchMap } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import { NO_ROLE_TERMS, type RoleTeam, type TeamRole } from '../admin.models';
import { hitCount, listSearch, searchedRows } from '../list-search';
import { RoleHoldersComponent } from './role-holders.component';
import { RolesTabsComponent } from './roles-tabs.component';
import { RolesTeamFilterComponent } from './roles-team-filter.component';

/** The roles of the root team that the server never deletes (spec 003539). */
const FIXED_ROOT = new Set(['admin', 'member']);

/**
 * The tab "Rollen" (spec 003902): the roles of the chosen team, the same way for the root
 * team and for each other team. A row has the name of the role, a button that opens the page
 * of the role (spec 003903) and the row menu with "Inhaber" (spec 003549) and the delete. A
 * person who only gives offices (`office`) sees the roles with the source `manual` and of
 * each only the name and "Inhaber".
 */
@Component({
  selector: 'app-roles-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonGroupComponent,
    CapitalizePipe,
    ConfirmDialogComponent,
    EditButtonComponent,
    ListItemComponent,
    RecordsScreenComponent,
    RoleHoldersComponent,
    RolesTabsComponent,
    RolesTeamFilterComponent,
    RowMenuComponent,
    ScreenFiltersDirective,
    ScreenHeadToolsDirective,
    ScreenIntroDirective,
    ScreenRecordDirective,
    ScreenSearchDirective,
    SearchPillComponent,
    StatusTextComponent,
    TranslatePipe,
  ],
  templateUrl: './roles-list.component.html',
})
export class RolesListComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);

  /** The teams of the filter by team. */
  readonly teams = input<readonly RoleTeam[]>([]);
  /** The id of the chosen team; empty for the root team. */
  readonly teamId = input('');
  /** The person gives offices and does not change roles. */
  readonly office = input(false);

  private readonly roles = signal<readonly TeamRole[]>([]);
  /** The id of the root team once it is known. */
  private readonly rootId = signal<Uuid | null>(null);
  private readonly loading = signal(true);
  private readonly loadError = signal(false);
  protected readonly search = listSearch();
  protected readonly hits = computed(() => hitCount(this.rows(), this.search));
  /** The role that waits for a delete confirmation. */
  protected readonly confirmRole = signal<TeamRole | null>(null);
  /** The role of the open dialog "Inhaber". */
  protected readonly holdersOf = signal<TeamRole | null>(null);
  protected readonly noTerms = NO_ROLE_TERMS;

  private readonly shown = computed(() =>
    this.office() ? this.roles().filter((r) => r.terms?.source === 'manual') : this.roles(),
  );

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.loadError())
      return { state: 'error', message: this.i18n.translate('admin.roles.error'), retry: () => this.load(this.teamId()) };
    const rows = this.search
      .filter(this.shown(), (r) => [this.label(r), r.key])
      .map((r) => ({ id: r.id, title: r.key }));
    return searchedRows(
      rows.length
        ? { state: 'ready', data: rows }
        : { state: 'empty', icon: 'shield', heading: this.i18n.translate(this.office() ? 'admin.holders.noRoles' : 'admin.roles.empty') },
      this.search,
      this.i18n.translate('admin.list.noHits'),
    );
  });

  protected readonly actions = computed<readonly Action[]>(() =>
    this.office() ? [] : [{ key: 'add', label: this.i18n.translate('fab.role'), priority: 'fab' }],
  );

  private readonly menus = computed(() => {
    const holders = { id: 'holders', label: this.i18n.translate('admin.holders.action'), icon: 'users' } as const;
    const remove = { id: 'delete', label: this.i18n.translate('admin.roles.deleteRole'), icon: 'trash', danger: true } as const;
    return {
      holders: [{ items: [holders] }] as readonly RowMenuSection[],
      remove: [{ items: [remove] }] as readonly RowMenuSection[],
      both: [{ items: [holders, remove] }] as readonly RowMenuSection[],
    };
  });

  constructor() {
    effect(() => this.load(this.teamId()));
  }

  /** Read the roles of the team; also the retry of the load error. */
  private load(teamId: string): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.api
      .rootTeamId()
      .pipe(
        switchMap((rootId) => {
          this.rootId.set(rootId);
          return this.api.listTeamRoles(teamId || rootId, { quiet: true });
        }),
      )
      .subscribe({
        next: (roles) => {
          this.roles.set(roles);
          this.loading.set(false);
        },
        error: () => {
          this.loadError.set(true);
          this.loading.set(false);
        },
      });
  }

  protected roleOf(id: string): TeamRole {
    return this.roles().find((r) => r.id === id)!;
  }

  protected label(role: TeamRole): string {
    return i18nLabel(role.name, this.i18n.uiLocale(), role.key);
  }

  private isRoot(role: TeamRole): boolean {
    return role.teamId === this.rootId();
  }

  /** A protected role cannot be deleted. */
  protected isFixed(role: TeamRole): boolean {
    return !!role.forced || (this.isRoot(role) && FIXED_ROOT.has(role.key));
  }

  /**
   * The row menu of a role. The role `member` of the root team has no memberships and so no
   * "Inhaber" (spec 003562); a protected role and the view of a person who gives offices have
   * no delete.
   */
  protected menuOf(role: TeamRole): readonly RowMenuSection[] | null {
    const holders = !(this.isRoot(role) && role.key === 'member');
    const remove = !this.office() && !this.isFixed(role);
    if (holders) return remove ? this.menus().both : this.menus().holders;
    return remove ? this.menus().remove : null;
  }

  /** Only `org.admin.role.manage` assigns a role with a permission of the admin area (spec 003547). */
  protected assignable(role: TeamRole): boolean {
    return !this.office() || !(role.permissions ?? []).some((p) => p.startsWith('org.admin.'));
  }

  protected edit(role: TeamRole): void {
    void this.router.navigate(['/admin/roles', role.id]);
  }

  protected add(): void {
    void this.router.navigate(['/admin/roles/new'], { queryParams: this.teamId() ? { team: this.teamId() } : {} });
  }

  protected confirmDelete(): void {
    const role = this.confirmRole();
    if (!role) return;
    this.confirmRole.set(null);
    this.api.deleteTeamRole(role.id).subscribe({
      next: () => {
        this.roles.update((list) => list.filter((r) => r.id !== role.id));
        this.toast.show(this.i18n.translate('admin.roles.deleted'), 'success');
      },
      error: (err: { status?: number }) =>
        this.toast.show(
          this.i18n.translate(err?.status === 409 ? 'admin.teamRoles.inUse' : 'admin.teamRoles.deleteFailed'),
          'error',
        ),
    });
  }
}
