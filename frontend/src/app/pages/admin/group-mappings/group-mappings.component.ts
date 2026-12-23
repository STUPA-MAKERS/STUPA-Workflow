import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorStatus, problemCode } from '@core/api/problem';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { i18nLabel } from '@shared/forms/i18n-text';
import {
  type Action,
  ButtonComponent,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  DialogBodyDirective,
  DialogComponent,
  FieldGroupComponent,
  FieldRowComponent,
  IconComponent,
  InputComponent,
  type ListRow,
  type LoadState,
  SectionComponent,
  SelectFieldComponent,
  type SelectOption,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenHeadToolsDirective,
  ScreenIntroDirective,
  ScreenListFootDirective,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { OidcMapping, TeamRoleOption } from '../admin.models';
import { RolesTabsComponent } from '../roles/roles-tabs.component';

/** The page refuses a group name with this reserved prefix. */
const RESERVED_GROUP_PREFIX = 'vote:';

/** One OIDC group with the mappings that it has. */
interface GroupEntry {
  readonly group: string;
  readonly mappings: readonly OidcMapping[];
}

/**
 * The tab "Zuordnungen" of the admin area "Rollen" (`/admin/roles?tab=mappings`, P
 * `org.admin.role.manage`, spec 003528, 003704): one entry for each OIDC group, and below the group each
 * role that it gives, with the team of the role. At each login the platform reads the OIDC
 * groups of the person and gives each mapped role; a role with the source `manual` takes no
 * mapping. A person adds a role to a group and removes one in the entry. A mapping holds only
 * its group and its role. The backend stays authoritative.
 */
@Component({
  selector: 'app-group-mappings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonComponent,
    ButtonGroupComponent,
    ConfirmDialogComponent,
    DialogBodyDirective,
    DialogComponent,
    FieldGroupComponent,
    FieldRowComponent,
    FormsModule,
    IconComponent,
    InputComponent,
    RecordsScreenComponent,
    RolesTabsComponent,
    ScreenHeadToolsDirective,
    ScreenIntroDirective,
    ScreenListFootDirective,
    SectionComponent,
    SelectFieldComponent,
    TranslatePipe,
  ],
  templateUrl: './group-mappings.component.html',
  styleUrl: './group-mappings.component.scss',
})
export class GroupMappingsComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  private readonly mappings = signal<readonly OidcMapping[]>([]);
  private readonly roles = signal<readonly TeamRoleOption[]>([]);
  private readonly loading = signal(true);
  private readonly failed = signal(false);

  readonly dialogOpen = signal(false);
  readonly oidcGroup = signal('');
  readonly roleId = signal('');
  readonly saving = signal(false);
  /** The group that gets a role in the dialog; `null` while the dialog makes a new entry. */
  readonly forGroup = signal<string | null>(null);
  /** The mapping to delete, after the confirmation. */
  readonly confirm = signal<OidcMapping | null>(null);

  private readonly t = (key: TranslationKey): string => this.i18n.translate(key);

  /** The group name uses the reserved prefix. The dialog says so and does not send it. */
  readonly groupError = computed(() =>
    this.oidcGroup().trim().startsWith(RESERVED_GROUP_PREFIX) ? this.t('admin.groupMappings.reserved') : '',
  );

  readonly valid = computed(() => !!this.oidcGroup().trim() && !this.groupError() && !!this.roleId());

  /** The entries of the tab: the groups by name, each with its mappings by team and role. */
  protected readonly groups = computed<readonly GroupEntry[]>(() =>
    [...new Set(this.mappings().map((m) => m.oidcGroup))]
      .sort((a, b) => a.localeCompare(b))
      .map((group) => ({
        group,
        mappings: this.mappings()
          .filter((m) => m.oidcGroup === group)
          .sort((a, b) => this.targetOf(a).localeCompare(this.targetOf(b))),
      })),
  );

  protected readonly dialogHeading = computed(() =>
    this.t(this.forGroup() ? 'admin.groupMappings.addRole' : 'admin.groupMappings.create'),
  );

  /**
   * The roles that take an OIDC mapping: those with the source `oidc`, by team, without the
   * roles that the group of the dialog already gives.
   */
  readonly roleOptions = computed<readonly SelectOption[]>(() =>
    this.roles()
      .filter((r) => r.source === 'oidc' && !this.given().has(r.id))
      .map((r) => ({ value: r.id, label: `${r.teamName} · ${this.roleName(r.id, r.key)}` }))
      .sort((a, b) => a.label.localeCompare(b.label)),
  );

  /** The roles that the group of the dialog already gives. */
  private readonly given = computed<ReadonlySet<string>>(() => {
    const group = this.forGroup();
    return new Set(this.mappings().filter((m) => m.oidcGroup === group).map((m) => m.roleId));
  });

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.failed()) return { state: 'error', message: this.t('admin.groupMappings.loadFailed'), retry: () => this.load() };
    return this.mappings().length
      ? { state: 'ready', data: [] }
      : { state: 'empty', icon: 'link', heading: this.t('admin.groupMappings.empty') };
  });

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'create', label: this.t('admin.groupMappings.create'), icon: 'plus', priority: 'fab' },
  ]);

  constructor() {
    this.load();
    this.api.listAllRoles().subscribe({
      next: (r) => this.roles.set(r),
      error: () => this.roles.set([]),
    });
  }

  protected load(): void {
    this.failed.set(false);
    this.api.listOidcMappings().subscribe({
      next: (m) => {
        this.mappings.set(m);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.failed.set(true);
      },
    });
  }

  protected teamOf(m: OidcMapping): string {
    return m.teamName || this.t('admin.groupMappings.unknown');
  }

  protected roleOf(m: OidcMapping): string {
    return this.roleName(m.roleId, m.roleKey);
  }

  private targetOf(m: OidcMapping): string {
    return `${this.teamOf(m)} · ${this.roleOf(m)}`;
  }

  private roleName(id: string, key: string): string {
    const role = this.roles().find((r) => r.id === id);
    return role ? i18nLabel(role.name, this.i18n.uiLocale(), role.key) : key;
  }

  /** Open the dialog for a new entry, or for one more role of `group`. */
  openAdd(group: string | null): void {
    this.forGroup.set(group);
    this.oidcGroup.set(group ?? '');
    this.roleId.set('');
    this.saving.set(false);
    this.dialogOpen.set(true);
  }

  closeDialog(): void {
    this.dialogOpen.set(false);
  }

  save(): void {
    if (!this.valid() || this.saving()) return;
    this.saving.set(true);
    this.api.createOidcMapping({ oidcGroup: this.oidcGroup().trim(), roleId: this.roleId() }).subscribe({
      next: () => {
        this.saving.set(false);
        this.dialogOpen.set(false);
        this.toast.show(this.t('admin.groupMappings.saved'), 'success');
        this.load();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        this.toast.show(this.t(this.failureKey(err)), 'error');
      },
    });
  }

  remove(): void {
    const m = this.confirm();
    if (!m) return;
    this.confirm.set(null);
    this.api.deleteOidcMapping(m.id).subscribe({
      next: () => {
        this.toast.show(this.t('admin.groupMappings.deleted'), 'success');
        this.load();
      },
      error: (err: unknown) => this.toast.show(this.t(this.failureKey(err)), 'error'),
    });
  }

  private failureKey(err: unknown): TranslationKey {
    if (problemCode(err) === 'last_role_admin') return 'admin.roles.lastAdmin';
    switch (errorStatus(err)) {
      case 409:
        return 'admin.groupMappings.conflict';
      case 404:
        return 'admin.groupMappings.notFound';
      case 422:
        return 'admin.groupMappings.invalid';
      default:
        return 'admin.groupMappings.failed';
    }
  }
}
