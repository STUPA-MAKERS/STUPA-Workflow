import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorStatus } from '@core/api/problem';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { i18nLabel } from '@shared/forms/i18n-text';
import {
  type Action,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  DialogBodyDirective,
  DialogComponent,
  IconComponent,
  InputComponent,
  type ListRow,
  type LoadState,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  SelectFieldComponent,
  type SelectOption,
  ToastService,
  TruncatedDirective,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenHeadToolsDirective,
  ScreenRecordDirective,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import type { OidcMapping, TeamRoleOption } from '../admin.models';
import { RolesTabsComponent } from '../roles/roles-tabs.component';

/** The groups of a text with commas, without the empty parts and without a group twice. */
function groupList(text: string): readonly string[] {
  return [...new Set(text.split(',').map((g) => g.trim()).filter(Boolean))];
}

/** The RBAC resolver reserves this group prefix. The backend refuses it with 422. */
const RESERVED_GROUP_PREFIX = 'vote:';

/**
 * The tab "Zuordnungen" of the admin area "Rollen" (`/admin/roles?tab=mappings`, P
 * `org.admin.role.manage`, spec 003528, 003704): one list of rows "group → team · role". At each
 * login the platform reads the OIDC groups of the person and gives each mapped role; a role with
 * the source `manual` takes no mapping. A row shows the required and the excluded groups of its
 * mapping below it, and "Bearbeiten" in its menu changes these two lists (spec 003710). The
 * group and the role of a mapping never change. The backend stays authoritative.
 */
@Component({
  selector: 'app-group-mappings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonGroupComponent,
    ConfirmDialogComponent,
    DialogBodyDirective,
    DialogComponent,
    FormsModule,
    IconComponent,
    InputComponent,
    RecordsScreenComponent,
    RolesTabsComponent,
    RowMenuComponent,
    ScreenHeadToolsDirective,
    ScreenRecordDirective,
    SelectFieldComponent,
      TranslatePipe,
    TruncatedDirective,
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
  /** The required and the excluded groups in the dialog, as text with commas. */
  readonly requiredGroups = signal('');
  readonly excludedGroups = signal('');
  /** The mapping whose lists the dialog changes; `null` while it makes a mapping. */
  readonly editing = signal<OidcMapping | null>(null);
  /** The mapping to delete, after the confirmation. */
  readonly confirm = signal<OidcMapping | null>(null);

  private readonly t = (key: TranslationKey): string => this.i18n.translate(key);

  /** The group name uses the reserved prefix. The dialog says so before the 422. */
  readonly groupError = computed(() =>
    this.oidcGroup().trim().startsWith(RESERVED_GROUP_PREFIX) ? this.t('admin.groupMappings.reserved') : '',
  );

  readonly valid = computed(() => !!this.oidcGroup().trim() && !this.groupError() && !!this.roleId());

  /** The roles that take an OIDC mapping: those with the source `oidc`, by team. */
  readonly roleOptions = computed<readonly SelectOption[]>(() =>
    this.roles()
      .filter((r) => r.source === 'oidc')
      .map((r) => ({ value: r.id, label: `${r.teamName} · ${this.roleName(r.id, r.key)}` }))
      .sort((a, b) => a.label.localeCompare(b.label)),
  );

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.failed()) return { state: 'error', message: this.t('admin.groupMappings.loadFailed'), retry: () => this.load() };
    const rows = this.mappings().map((m) => ({ id: m.id, title: m.oidcGroup }));
    return rows.length
      ? { state: 'ready', data: rows }
      : { state: 'empty', icon: 'link', heading: this.t('admin.groupMappings.empty') };
  });

  protected readonly actions = computed<readonly Action[]>(() => [
    { key: 'create', label: this.t('admin.groupMappings.create'), icon: 'plus', priority: 'fab' },
  ]);

  protected readonly rowMenu = computed<readonly RowMenuSection[]>(() => [
    {
      items: [
        { id: 'edit', label: this.t('action.edit'), icon: 'edit' },
        { id: 'delete', label: this.t('action.delete'), icon: 'trash', danger: true },
      ],
    },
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

  protected mappingOf(id: string): OidcMapping {
    return this.mappings().find((m) => m.id === id)!;
  }

  /** The target of a row: the team and the name of the role. */
  protected targetOf(m: OidcMapping): string {
    return `${m.teamName || this.t('admin.groupMappings.unknown')} · ${this.roleName(m.roleId, m.roleKey)}`;
  }

  /** The line below a row: the required and the excluded groups, or nothing. */
  protected conditionsOf(m: OidcMapping): string {
    return [
      m.requiredGroups.length
        ? this.i18n.translate('admin.groupMappings.onlyWith', { groups: m.requiredGroups.join(', ') })
        : '',
      m.excludedGroups.length
        ? this.i18n.translate('admin.groupMappings.notWith', { groups: m.excludedGroups.join(', ') })
        : '',
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected onMenu(m: OidcMapping, item: RowMenuItem): void {
    if (item.id === 'edit') this.openEdit(m);
    else this.confirm.set(m);
  }

  private roleName(id: string, key: string): string {
    const role = this.roles().find((r) => r.id === id);
    return role ? i18nLabel(role.name, this.i18n.uiLocale(), role.key) : key;
  }

  openAdd(): void {
    this.editing.set(null);
    this.oidcGroup.set('');
    this.roleId.set('');
    this.requiredGroups.set('');
    this.excludedGroups.set('');
    this.saving.set(false);
    this.dialogOpen.set(true);
  }

  openEdit(m: OidcMapping): void {
    this.editing.set(m);
    this.oidcGroup.set(m.oidcGroup);
    this.roleId.set(m.roleId);
    this.requiredGroups.set(m.requiredGroups.join(', '));
    this.excludedGroups.set(m.excludedGroups.join(', '));
    this.saving.set(false);
    this.dialogOpen.set(true);
  }

  closeDialog(): void {
    this.dialogOpen.set(false);
  }

  save(): void {
    if (!this.valid() || this.saving()) return;
    this.saving.set(true);
    const conditions = {
      requiredGroups: groupList(this.requiredGroups()),
      excludedGroups: groupList(this.excludedGroups()),
    };
    const editing = this.editing();
    const request = editing
      ? this.api.updateOidcMapping(editing.id, conditions)
      : this.api.createOidcMapping({ oidcGroup: this.oidcGroup().trim(), roleId: this.roleId(), ...conditions });
    request.subscribe({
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
