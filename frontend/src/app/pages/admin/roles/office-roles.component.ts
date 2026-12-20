import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { i18nLabel } from '@shared/forms/i18n-text';
import {
  ButtonGroupComponent,
  CapitalizePipe,
  ListItemComponent,
  type ListRow,
  type LoadState,
  RowMenuComponent,
  type RowMenuSection,
  SearchPillComponent,
} from '@stupa-makers/ui-kit';
import { RecordsScreenComponent, ScreenRecordDirective, ScreenSearchDirective } from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import { NO_ROLE_TERMS, type TeamRoleOption } from '../admin.models';
import { hitCount, listSearch, searchedRows } from '../list-search';
import { RoleHoldersComponent } from './role-holders.component';

/**
 * The area "Rollen" for a person with `org.admin.office.assign` and without
 * `org.admin.role.manage` (spec 003549): each role with the source `manual`, of each team,
 * with its name, its team and the action "Inhaber". It shows no permission.
 */
@Component({
  selector: 'app-office-roles',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    ButtonGroupComponent,
    CapitalizePipe,
    ListItemComponent,
    RecordsScreenComponent,
    RoleHoldersComponent,
    RowMenuComponent,
    ScreenRecordDirective,
    ScreenSearchDirective,
    SearchPillComponent,
    TranslatePipe,
  ],
  templateUrl: './office-roles.component.html',
})
export class OfficeRolesComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);

  private readonly roles = signal<readonly TeamRoleOption[]>([]);
  private readonly loading = signal(true);
  private readonly loadError = signal(false);
  protected readonly search = listSearch();
  protected readonly hits = computed(() => hitCount(this.rows(), this.search));
  protected readonly holdersOf = signal<TeamRoleOption | null>(null);
  protected readonly noTerms = NO_ROLE_TERMS;

  protected readonly menu = computed<readonly RowMenuSection[]>(() => [
    { items: [{ id: 'holders', label: this.i18n.translate('admin.holders.action'), icon: 'users' }] },
  ]);

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.loadError())
      return { state: 'error', message: this.i18n.translate('admin.roles.error'), retry: () => this.load() };
    const rows = this.search
      .filter(this.roles(), (r) => [this.label(r), r.key, r.teamName])
      .map((r) => ({ id: r.id, title: r.key }));
    return searchedRows(
      rows.length
        ? { state: 'ready', data: rows }
        : { state: 'empty', icon: 'shield', heading: this.i18n.translate('admin.holders.noRoles') },
      this.search,
      this.i18n.translate('admin.list.noHits'),
    );
  });

  constructor() {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.api.listAllRoles().subscribe({
      next: (roles) => {
        this.roles.set(
          roles
            .filter((r) => r.source === 'manual')
            .sort((a, b) => a.teamName.localeCompare(b.teamName) || this.label(a).localeCompare(this.label(b))),
        );
        this.loading.set(false);
      },
      error: () => {
        this.loadError.set(true);
        this.loading.set(false);
      },
    });
  }

  protected roleOf(id: string): TeamRoleOption {
    return this.roles().find((r) => r.id === id)!;
  }

  protected label(role: TeamRoleOption): string {
    return i18nLabel(role.name, this.i18n.uiLocale(), role.key);
  }

  /** Only `org.admin.role.manage` assigns a role with a permission of the admin area (spec 003547). */
  protected assignable(role: TeamRoleOption): boolean {
    return !(role.permissions ?? []).some((p) => p.startsWith('org.admin.'));
  }
}
