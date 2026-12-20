import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import type { Uuid } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { i18nLabel } from '@shared/forms/i18n-text';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ButtonGroupComponent,
  CapitalizePipe,
  ConfirmDialogComponent,
  EmptyStateComponent,
  IconComponent,
  RowMenuComponent,
  type RowMenuSection,
  SkeletonComponent,
  StatusTextComponent,
  ToastService,
  FabComponent,
  SectionComponent,
} from '@stupa-makers/ui-kit';
import { forkJoin } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import {
  type TeamMembershipMapping,
  type TeamRole,
  type TeamRoleMapping,
  MEMBER_TEAM_ROLE_KEY,
  sortTeamRoles,
  NO_ROLE_TERMS,
} from '../admin.models';
import { TeamRoleDialogComponent } from './team-role-dialog.component';
import { LoadStateComponent, loadStateOf } from '@shared/ui/load-state/load-state.component';

let nextId = 0;

/**
 * The roles of one team and their rights as a matrix.
 *
 * One row per role: the name, "Pflichtrolle" for a forced role, the OIDC groups that give
 * the role (from the team role mappings; for `member` the membership groups), one box
 * per key of the scope `team` of the permission catalogue of the API (spec 003537) and
 * the actions. A box saves at once and changes only its own key: each other key of the
 * role stays, also one that the catalogue does not list. In a narrow container the header
 * goes away and the boxes become chips with their names under the role.
 *
 * - Edit and delete need `teams.team_roles`; without it the matrix is read-only.
 * - The group lines need `org.admin.role.manage`; without it they do not show.
 * - A forced role cannot be deleted (the server answers 409); a role that a membership or
 *   a group mapping uses cannot be deleted either (409, named in the toast).
 */
import { RoleHoldersComponent } from '../roles/role-holders.component';
@Component({
  selector: 'app-team-role-matrix',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    RoleHoldersComponent,
    LoadStateComponent,
    SectionComponent,
    ConfirmDialogComponent,
    EmptyStateComponent,
    FabComponent,
    TranslatePipe,
    CapitalizePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    RowMenuComponent,
    SkeletonComponent,
    StatusTextComponent,
    TeamRoleDialogComponent,
  ],
  templateUrl: './team-role-matrix.component.html',
  styleUrl: './team-role-matrix.component.scss',
})
export class TeamRoleMatrixComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  readonly teamId = input.required<Uuid>();
  readonly teamName = input('');
  /** Show the section heading (the teams page). The roles page has its own title. */
  readonly heading = input(true);
  /** The add action is the floating button of the page (the roles page), not a header button. */
  readonly fab = input(false);
  /** The row surface: 2 on a page, 3 inside a team row on surface 2. */
  readonly surface = input<2 | 3>(2);
  /** The number of roles after a create or a delete. */
  readonly countChange = output<number>();

  protected readonly uid = `rm-${nextId++}`;
  /** The keys of the scope `team` of the catalogue, in its order. */
  protected readonly permissions = signal<readonly string[]>([]);
  protected readonly canEdit = computed(() => this.auth.can('org.admin.role.manage'));
  protected readonly canGroups = computed(() => this.auth.can('org.admin.role.manage'));

  protected readonly loading = signal(true);
  protected readonly failed = signal(false);
  protected readonly loadState = loadStateOf(this.loading, this.failed);
  private readonly roles = signal<TeamRole[]>([]);
  private readonly roleMappings = signal<TeamRoleMapping[]>([]);
  private readonly membershipMappings = signal<TeamMembershipMapping[]>([]);
  /** The ids of the roles with a save in flight: their boxes wait. */
  protected readonly busy = signal<ReadonlySet<string>>(new Set());

  /** The dialog: `undefined` = closed, `null` = a new role, else the role to edit. */
  protected readonly dialogRole = signal<TeamRole | null | undefined>(undefined);
  /** The last role of the dialog. It stays while the dialog closes. */
  protected readonly lastDialogRole = signal<TeamRole | null>(null);
  protected readonly confirmDelete = signal<TeamRole | null>(null);
  protected readonly deleting = signal(false);

  protected readonly sorted = computed(() => sortTeamRoles(this.roles(), (r) => this.label(r)));

  constructor() {
    effect(() => {
      this.teamId();
      untracked(() => this.open());
    });
  }

  /** Show the roles of the team of `teamId`; a change of the team closes each dialog. */
  private open(): void {
    this.roles.set([]);
    this.roleMappings.set([]);
    this.membershipMappings.set([]);
    this.dialogRole.set(undefined);
    this.confirmDelete.set(null);
    this.load();
  }

  protected load(): void {
    const id = this.teamId();
    this.loading.set(true);
    this.failed.set(false);
    forkJoin({
      roles: this.api.listTeamRoles(id, { quiet: true }),
      permissions: this.api.listTeamPermissions(),
    }).subscribe({
      next: ({ roles, permissions }) => {
        if (id !== this.teamId()) return;
        this.roles.set(roles);
        this.permissions.set(permissions);
        this.loading.set(false);
      },
      error: () => {
        if (id !== this.teamId()) return;
        this.failed.set(true);
        this.loading.set(false);
      },
    });
    if (this.canGroups()) {
      this.api.listRoleMappings().subscribe({
        next: (m) => this.roleMappings.set(m.filter((x) => x.teamId === id)),
        error: () => this.roleMappings.set([]),
      });
      this.api.listMembershipMappings().subscribe({
        next: (m) => this.membershipMappings.set(m.filter((x) => x.teamId === id)),
        error: () => this.membershipMappings.set([]),
      });
    }
  }

  protected label(r: TeamRole): string {
    return i18nLabel(r.name, this.i18n.uiLocale(), r.key);
  }

  protected permLabel(p: string): TranslationKey {
    return `admin.perm.${p}` as TranslationKey;
  }

  /** The part of a permission key before its dot (`protocol` of `team.protocol.finalize`). */
  protected keyHead(p: string): string {
    return p.split('.')[0];
  }

  /** The part of a permission key after its dot (`finalize` of `team.protocol.finalize`). */
  protected keyTail(p: string): string {
    return p.split('.').slice(1).join('.');
  }

  protected has(r: TeamRole, p: string): boolean {
    return (r.permissions ?? []).includes(p);
  }

  protected isMember(r: TeamRole): boolean {
    return r.key === MEMBER_TEAM_ROLE_KEY;
  }

  /** The OIDC groups that give the role. For `member`: the groups that give membership. */
  protected groupsOf(r: TeamRole | null): string[] {
    if (!r) return [];
    if (this.isMember(r)) return this.membershipMappings().map((m) => m.oidcGroup);
    return this.roleMappings()
      .filter((m) => m.teamRoleId === r.id)
      .map((m) => m.oidcGroup);
  }

  /**
   * A box saves the new rights of its role at once; a failure puts the box back.
   *
   * The box shows the old state again, also when the binding did not change.
   */
  protected toggle(r: TeamRole, p: string, event: Event): void {
    const box = event.target as HTMLInputElement;
    const on = box.checked;
    if (!this.canEdit() || this.busy().has(r.id)) return;
    const before = [...(r.permissions ?? [])];
    const permissions = on ? [...before.filter((x) => x !== p), p] : before.filter((x) => x !== p);
    this.replace({ ...r, permissions });
    this.busy.update((b) => new Set(b).add(r.id));
    this.api.updateTeamRole(r.id, { permissions }).subscribe({
      next: (saved) => {
        this.done(r.id);
        this.replace(saved);
      },
      error: () => {
        this.done(r.id);
        this.replace({ ...r, permissions: before });
        box.checked = !on;
        this.toast.show(this.i18n.translate('admin.common.saveFailed'), 'error');
      },
    });
  }

  private done(id: string): void {
    this.busy.update((b) => new Set([...b].filter((x) => x !== id)));
  }

  private replace(role: TeamRole): void {
    this.roles.update((list) => list.map((x) => (x.id === role.id ? role : x)));
  }

  protected openAdd(): void {
    this.lastDialogRole.set(null);
    this.dialogRole.set(null);
  }

  protected openEdit(r: TeamRole): void {
    this.lastDialogRole.set(r);
    this.dialogRole.set(r);
  }

  protected closeDialog(): void {
    this.dialogRole.set(undefined);
  }

  protected onSaved(saved: TeamRole): void {
    const isNew = !this.roles().some((r) => r.id === saved.id);
    if (isNew) {
      this.roles.update((list) => [...list, saved]);
      this.countChange.emit(this.roles().length);
    } else {
      this.replace(saved);
    }
    this.dialogRole.set(undefined);
    this.toast.show(this.i18n.translate('admin.teamRoles.saved'), 'success');
  }

  /**
   * The ⋮ menu of a role: its holders and the delete. The row itself opens the edit. A
   * required role (`forced`) cannot be deleted, and the item says why.
   */
  protected rowMenu(r: TeamRole): RowMenuSection[] {
    return [
      {
        items: [
          { id: 'holders', label: this.i18n.translate('admin.holders.action'), icon: 'users' },
          {
            id: 'delete',
            label: this.i18n.translate('admin.teamRoles.delete'),
            icon: 'trash',
            danger: true,
            disabledReason: r.forced ? this.i18n.translate('admin.teamRoles.forced') : null,
          },
        ],
      },
    ];
  }

  /** The role of the open dialog "Inhaber" (spec 003549). */
  protected readonly holdersOf = signal<TeamRole | null>(null);
  protected readonly noTerms = NO_ROLE_TERMS;

  protected askDelete(r: TeamRole): void {
    if (r.forced) return;
    this.dialogRole.set(undefined);
    this.confirmDelete.set(r);
  }

  protected doDelete(): void {
    const r = this.confirmDelete();
    if (!r || this.deleting()) return;
    this.deleting.set(true);
    this.api.deleteTeamRole(r.id).subscribe({
      next: () => {
        this.deleting.set(false);
        this.confirmDelete.set(null);
        this.roles.update((list) => list.filter((x) => x.id !== r.id));
        this.countChange.emit(this.roles().length);
        this.toast.show(this.i18n.translate('admin.teamRoles.deleted'), 'success');
      },
      error: (err: { status?: number }) => {
        this.deleting.set(false);
        this.toast.show(
          this.i18n.translate(
            err.status === 409 ? 'admin.teamRoles.inUse' : 'admin.teamRoles.deleteFailed',
          ),
          'error',
        );
      },
    });
  }
}
