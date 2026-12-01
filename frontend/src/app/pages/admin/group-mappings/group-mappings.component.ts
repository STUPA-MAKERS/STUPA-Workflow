import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import type { Observable } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { i18nLabel } from '@shared/forms/i18n-text';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import type { Uuid } from '@core/api/models';
import {
  ButtonGroupComponent,
  ConfirmDialogComponent,
  DialogComponent,
  IconComponent,
  InputComponent,
  RowMenuComponent,
  type RowMenuSection,
  SelectFieldComponent,
  type SelectOption,
  ToastService,
  TruncatedDirective,
  DialogBodyDirective,
  type Action,
  type ListRow,
  type LoadState as ListState,
} from '@stupa-makers/ui-kit';
import {
  RecordSectionComponent,
  ScreenRecordDirective,
  SectionsScreenComponent,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type {
  Gremium,
  GremiumMembershipMapping,
  GremiumRole,
  GremiumRoleMapping,
  GroupMapping,
  Role,
} from '../admin.models';

/** The three separate mapping kinds. Each has its own table and dialog. */
export type MappingKind = 'global' | 'membership' | 'role';

interface GlobalRow {
  readonly id: string;
  readonly oidcGroup: string;
  readonly roleLabel: string;
}

interface MembershipRow {
  readonly id: string;
  readonly oidcGroup: string;
  readonly gremiumLabel: string;
}

interface RoleRow {
  readonly id: string;
  readonly oidcGroup: string;
  readonly gremiumLabel: string;
  readonly roleLabel: string;
}

/** One row of a section: "group → target", for a gremium role "gremium · role". */
export interface MappingRow {
  readonly id: string;
  readonly oidcGroup: string;
  readonly target: string;
  /** The gremium role, set in bold after the gremium. */
  readonly role: string | null;
}

/** One section of the page: its rows by id and the load state of its list (spec github.com/STUPA-MAKERS/ui-kit:002258). */
export interface MappingSection {
  readonly kind: MappingKind;
  readonly byId: ReadonlyMap<string, MappingRow>;
  readonly list: ListState<readonly ListRow[]>;
  readonly actions: readonly Action[];
}

/** The RBAC resolver reserves this group prefix. The backend refuses it with 422. */
const RESERVED_GROUP_PREFIX = 'vote:';

/**
 * OIDC group mappings at `/admin/group-mappings` (P `admin.group_mappings`, board
 * Admin-Gruppen-Zuordnung): three sections of rows "group → target".
 *
 * At each login the platform reads the OIDC groups of the person. Three separate
 * mappings use them, and they do not depend on each other:
 *
 * 1. group → global role,
 * 2. group → gremium membership (default gremium role `member`),
 * 3. group → gremium role. It applies only to members of that gremium (2) and
 *    never gives a membership. If more than one applies in a gremium, the role
 *    with the most permissions wins.
 *
 * Nobody sets a membership or a role by hand. The frontend only gates the UX. The
 * backend stays authoritative.
 */
@Component({
  selector: 'app-group-mappings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DialogBodyDirective,
    RecordSectionComponent,
    ScreenRecordDirective,
    SectionsScreenComponent,
    ConfirmDialogComponent,
    TruncatedDirective,
    FormsModule,
    RouterLink,
    TranslatePipe,
    RowMenuComponent,
    ButtonGroupComponent,
    InputComponent,
    SelectFieldComponent,
    DialogComponent,
    IconComponent,
  ],
  templateUrl: './group-mappings.component.html',
  styleUrl: './group-mappings.component.scss',
})
export class GroupMappingsComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly auth = inject(AuthService);

  /** The link to the gremium roles page needs its own permission. */
  protected readonly canManageGremiumRoles = computed(() => this.auth.can('gremien.gremium_roles'));

  private readonly globalMappings = signal<GroupMapping[]>([]);
  private readonly membershipMappings = signal<GremiumMembershipMapping[]>([]);
  private readonly roleMappings = signal<GremiumRoleMapping[]>([]);
  private readonly roles = signal<Role[]>([]);
  private readonly gremien = signal<Gremium[]>([]);
  /** Gremium roles per gremium id. The page loads them on demand. */
  private readonly gremiumRoles = signal<ReadonlyMap<string, GremiumRole[]>>(new Map());

  /**
   * True until the first answer. Without it a table shows its empty text while the
   * request is still out, which asserts there is nothing when nothing has arrived yet.
   */
  protected readonly loading = signal<Record<MappingKind, boolean>>({
    global: true,
    membership: true,
    role: true,
  });
  /** The sections whose last read failed (spec github.com/STUPA-MAKERS/ui-kit:000576). */
  private readonly failed = signal<Record<MappingKind, boolean>>({
    global: false,
    membership: false,
    role: false,
  });

  /** The open add/edit dialog, or null. */
  readonly dialog = signal<MappingKind | null>(null);
  /** null = the dialog creates a new mapping. */
  readonly editId = signal<string | null>(null);
  readonly oidcGroup = signal('');
  readonly roleId = signal('');
  readonly gremiumId = signal('');
  readonly gremiumRoleId = signal('');
  readonly saving = signal(false);
  /** The mapping to delete, after the confirmation. */
  readonly confirm = signal<{ kind: MappingKind; id: string } | null>(null);

  /** The group name uses the reserved prefix. The dialog says so before the 422. */
  readonly groupReserved = computed(() =>
    this.oidcGroup().trim().startsWith(RESERVED_GROUP_PREFIX),
  );

  /** The error text under the group field. */
  readonly groupError = computed(() =>
    this.groupReserved() ? this.i18n.translate('admin.groupMappings.reserved') : '',
  );

  readonly valid = computed(() => {
    const kind = this.dialog();
    if (!kind || !this.oidcGroup().trim() || this.groupReserved()) return false;
    if (kind === 'global') return !!this.roleId();
    if (kind === 'membership') return !!this.gremiumId();
    return !!this.gremiumRoleId();
  });

  private readonly gremienById = computed(
    () => new Map(this.gremien().map((g) => [g.id, g.name])),
  );

  readonly globalRows = computed<GlobalRow[]>(() => {
    const rolesById = new Map(this.roles().map((r) => [r.id, r]));
    return this.globalMappings().map((m) => {
      const role = rolesById.get(m.roleId);
      return {
        id: m.id,
        oidcGroup: m.oidcGroup,
        roleLabel: role ? this.roleName(role) : this.unknown(),
      };
    });
  });

  readonly membershipRows = computed<MembershipRow[]>(() =>
    this.membershipMappings().map((m) => ({
      id: m.id,
      oidcGroup: m.oidcGroup,
      gremiumLabel: this.gremiumName(m.gremiumId),
    })),
  );

  readonly roleRows = computed<RoleRow[]>(() => {
    const byGremium = this.gremiumRoles();
    return this.roleMappings().map((m) => {
      const role = byGremium.get(m.gremiumId)?.find((r) => r.id === m.gremiumRoleId);
      return {
        id: m.id,
        oidcGroup: m.oidcGroup,
        gremiumLabel: this.gremiumName(m.gremiumId),
        roleLabel: role ? this.gremiumRoleName(role) : this.unknown(),
      };
    });
  });

  /** The three sections in page order. */
  readonly sections = computed<MappingSection[]>(() => [
    this.section(
      'global',
      this.globalRows().map((r) => ({ id: r.id, oidcGroup: r.oidcGroup, target: r.roleLabel, role: null })),
    ),
    this.section(
      'membership',
      this.membershipRows().map((r) => ({ id: r.id, oidcGroup: r.oidcGroup, target: r.gremiumLabel, role: null })),
    ),
    this.section(
      'role',
      this.roleRows().map((r) => ({ id: r.id, oidcGroup: r.oidcGroup, target: r.gremiumLabel, role: r.roleLabel })),
    ),
  ]);

  /** One section: the rows by id, the list state of the record section and its Anlegen button. */
  private section(kind: MappingKind, rows: readonly MappingRow[]): MappingSection {
    const t = (k: TranslationKey): string => this.i18n.translate(k);
    const list: ListState<readonly ListRow[]> = this.loading()[kind]
      ? { state: 'loading' }
      : this.failed()[kind]
        ? { state: 'error', message: t('admin.groupMappings.loadFailed'), retry: () => this.retry(kind) }
        : rows.length
          ? { state: 'ready', data: rows.map((r) => ({ id: r.id, title: r.oidcGroup })) }
          : { state: 'empty', icon: 'users', heading: t(this.key(kind, 'empty')) };
    return {
      kind,
      byId: new Map(rows.map((r) => [r.id, r])),
      list,
      actions: [{ key: 'add', label: t('admin.groupMappings.create'), icon: 'plus' }],
    };
  }

  /** The row of a record in a section. */
  protected rowOf(sec: MappingSection, id: string): MappingRow {
    return sec.byId.get(id) as MappingRow;
  }

  readonly roleOptions = computed<SelectOption[]>(() =>
    this.roles().map((r) => ({ value: r.id, label: this.roleName(r) })),
  );
  readonly gremiumOptions = computed<SelectOption[]>(() =>
    this.gremien().map((g) => ({ value: g.id, label: g.name })),
  );
  /** The roles of the gremium chosen in the role dialog. undefined = still loading. */
  readonly dialogGremiumRoles = computed<GremiumRole[] | undefined>(() => {
    const gid = this.gremiumId();
    return gid ? this.gremiumRoles().get(gid) : [];
  });
  readonly gremiumRoleOptions = computed<SelectOption[]>(() =>
    (this.dialogGremiumRoles() ?? []).map((r) => ({ value: r.id, label: this.gremiumRoleName(r) })),
  );

  constructor() {
    this.api.listRoles().subscribe({
      next: (r) => this.roles.set(r),
      error: () => this.roles.set([]),
    });
    this.api.listGremienOptions().subscribe({
      next: (g) => this.gremien.set(g),
      error: () => this.gremien.set([]),
    });
    this.refresh('global');
    this.refresh('membership');
    this.refresh('role');
  }

  /** The retry of the load error of one section. */
  protected retry(kind: MappingKind): void {
    this.loading.update((l) => ({ ...l, [kind]: true }));
    this.refresh(kind);
  }

  private refresh(kind: MappingKind): void {
    this.failed.update((f) => ({ ...f, [kind]: false }));
    const done = (): void => this.loading.update((l) => ({ ...l, [kind]: false }));
    const fail = (): void => {
      this.failed.update((f) => ({ ...f, [kind]: true }));
      done();
    };
    if (kind === 'global') {
      this.api.listGroupMappings().subscribe({
        next: (m) => {
          this.globalMappings.set(m);
          done();
        },
        error: fail,
      });
    } else if (kind === 'membership') {
      this.api.listMembershipMappings().subscribe({
        next: (m) => {
          this.membershipMappings.set(m);
          done();
        },
        error: fail,
      });
    } else {
      this.api.listRoleMappings().subscribe({
        next: (m) => {
          this.roleMappings.set(m);
          for (const gid of new Set(m.map((x) => x.gremiumId))) this.loadGremiumRoles(gid);
          done();
        },
        error: fail,
      });
    }
  }

  /** Load the roles of one gremium once. A failed load gives an empty list. */
  private loadGremiumRoles(gremiumId: string): void {
    if (this.gremiumRoles().has(gremiumId)) return;
    this.api.listGremiumRoles(gremiumId as Uuid, { quiet: true }).subscribe({
      next: (r) => this.setGremiumRoles(gremiumId, r),
      error: () => this.setGremiumRoles(gremiumId, []),
    });
  }

  private setGremiumRoles(gremiumId: string, roles: GremiumRole[]): void {
    this.gremiumRoles.update((m) => new Map(m).set(gremiumId, roles));
  }

  private unknown(): string {
    return this.i18n.translate('admin.groupMappings.unknown');
  }

  private gremiumName(id: string): string {
    return this.gremienById().get(id) ?? this.unknown();
  }

  private roleName(role: Role): string {
    return i18nLabel(role.label, this.i18n.uiLocale(), role.key);
  }

  private gremiumRoleName(role: GremiumRole): string {
    return i18nLabel(role.name, this.i18n.uiLocale(), role.key);
  }

  /** The i18n key of one text of one section, e.g. `admin.groupMappings.role.create`. */
  protected key(
    kind: MappingKind,
    suffix: 'title' | 'create' | 'empty' | 'editTitle' | 'deleteBody',
  ): TranslationKey {
    return `admin.groupMappings.${kind}.${suffix}` as TranslationKey;
  }

  /** The ⋮ menu of a mapping row. The row itself opens the edit. */
  protected readonly rowMenu = computed<readonly RowMenuSection[]>(() => [
    { items: [{ id: 'delete', label: this.i18n.translate('action.delete'), icon: 'trash', danger: true }] },
  ]);

  protected readonly dialogTitle = computed<TranslationKey>(() => {
    const kind = this.dialog();
    return kind ? this.key(kind, this.editId() ? 'editTitle' : 'create') : 'admin.groupMappings.title';
  });

  protected readonly confirmBody = computed<TranslationKey>(() => {
    const c = this.confirm();
    return c ? this.key(c.kind, 'deleteBody') : 'admin.groupMappings.title';
  });

  openAdd(kind: MappingKind): void {
    this.editId.set(null);
    this.oidcGroup.set('');
    this.roleId.set('');
    this.gremiumId.set('');
    this.gremiumRoleId.set('');
    this.saving.set(false);
    this.dialog.set(kind);
  }

  openEdit(kind: MappingKind, id: string): void {
    const m = this.find(kind, id);
    if (!m) return;
    this.openAdd(kind);
    this.editId.set(id);
    this.oidcGroup.set(m.oidcGroup);
    if ('roleId' in m) this.roleId.set(m.roleId);
    if ('gremiumId' in m) this.gremiumId.set(m.gremiumId);
    if ('gremiumRoleId' in m) {
      this.loadGremiumRoles(m.gremiumId);
      this.gremiumRoleId.set(m.gremiumRoleId);
    }
  }

  private find(
    kind: MappingKind,
    id: string,
  ): GroupMapping | GremiumMembershipMapping | GremiumRoleMapping | undefined {
    const list =
      kind === 'global'
        ? this.globalMappings()
        : kind === 'membership'
          ? this.membershipMappings()
          : this.roleMappings();
    return (list as { id: string }[]).find((x) => x.id === id) as
      | GroupMapping
      | GremiumMembershipMapping
      | GremiumRoleMapping
      | undefined;
  }

  /** The gremium select of the role dialog only filters the role list. */
  onDialogGremium(gremiumId: string): void {
    if (gremiumId === this.gremiumId()) return;
    this.gremiumId.set(gremiumId);
    this.gremiumRoleId.set('');
    if (this.dialog() === 'role' && gremiumId) this.loadGremiumRoles(gremiumId);
  }

  closeDialog(): void {
    this.dialog.set(null);
  }

  /** The create or update call of the open dialog. */
  private saveRequest(kind: MappingKind, id: Uuid | null, oidcGroup: string): Observable<unknown> {
    switch (kind) {
      case 'global': {
        const body = { oidcGroup, roleId: this.roleId() as Uuid };
        return id ? this.api.updateGroupMapping(id, body) : this.api.createGroupMapping(body);
      }
      case 'membership': {
        const body = { oidcGroup, gremiumId: this.gremiumId() as Uuid };
        return id
          ? this.api.updateMembershipMapping(id, body)
          : this.api.createMembershipMapping(body);
      }
      case 'role': {
        const body = { oidcGroup, gremiumRoleId: this.gremiumRoleId() as Uuid };
        return id ? this.api.updateRoleMapping(id, body) : this.api.createRoleMapping(body);
      }
    }
  }

  save(): void {
    const kind = this.dialog();
    if (!kind || !this.valid() || this.saving()) return;
    const req = this.saveRequest(kind, this.editId() as Uuid | null, this.oidcGroup().trim());
    this.saving.set(true);
    req.subscribe({
      next: () => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate('admin.groupMappings.saved'), 'success');
        this.dialog.set(null);
        this.refresh(kind);
      },
      error: (err: { status?: number }) => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate(this.errorKey(err?.status)), 'error');
      },
    });
  }

  private errorKey(status: number | undefined): TranslationKey {
    if (status === 409) return 'admin.groupMappings.conflict';
    if (status === 422) return 'admin.groupMappings.invalid';
    if (status === 404) return 'admin.groupMappings.notFound';
    return 'admin.groupMappings.failed';
  }

  askDelete(kind: MappingKind, id: string): void {
    this.confirm.set({ kind, id });
  }

  remove(): void {
    const c = this.confirm();
    if (!c) return;
    const id = c.id as Uuid;
    const req =
      c.kind === 'global'
        ? this.api.deleteGroupMapping(id)
        : c.kind === 'membership'
          ? this.api.deleteMembershipMapping(id)
          : this.api.deleteRoleMapping(id);
    req.subscribe({
      next: () => {
        this.toast.show(this.i18n.translate('admin.groupMappings.deleted'), 'success');
        this.confirm.set(null);
        this.refresh(c.kind);
      },
      error: () => this.toast.show(this.i18n.translate('admin.groupMappings.failed'), 'error'),
    });
  }
}
