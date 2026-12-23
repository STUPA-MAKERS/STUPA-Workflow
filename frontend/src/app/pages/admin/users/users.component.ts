import { ExpandRowComponent } from '@shared/ui/expand-row/expand-row.component';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { i18nLabel } from '@shared/forms/i18n-text';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  AvatarComponent,
  CapitalizePipe,
  FilterSelectComponent,
  type FilterSelectOption,
  liveSearch,
  RowMenuComponent,
  type IconName,
  type RowMenuItem,
  type RowMenuSection,
  SearchPillComponent,
  StatusTextComponent,
  ToastService,
  type ListRow,
  type LoadState,
  ButtonGroupComponent,
  FactsComponent,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { problemCode } from '@core/api/problem';
import { AdminApiService } from '../admin-api.service';
import type { AdminPrincipal, GroupMapping, PrincipalFilters, Role } from '../admin.models';
import { UserMergeComponent } from './user-merge/user-merge.component';
import { UserRevokeComponent } from './user-revoke/user-revoke.component';
import { personLabel } from '@shared/person-label.util';
import type { TranslationKey } from '@core/i18n/translations';
import { toggled } from '@shared/util/immutable';

/** The choices of the chip "Letzte Anmeldung": older than n days, or never. */
export const LAST_LOGIN_FILTERS = ['', '90', '180', '365', 'never'] as const;
export type LastLoginFilter = (typeof LAST_LOGIN_FILTERS)[number];
/** The choices of the chip "Hat SSO-Gruppen". */
export const GROUP_FILTERS = ['', 'yes', 'no'] as const;
export type GroupFilter = (typeof GROUP_FILTERS)[number];

/** A last login older than this many days shows in the warning colour. */
export const STALE_LOGIN_DAYS = 90;
const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * The server filters of the two chips. "über n Tage" also keeps the people who never
 * logged in: they are stale too. `now` is a parameter for the tests.
 */
export function principalFilters(
  lastLogin: LastLoginFilter,
  groups: GroupFilter,
  now = Date.now(),
): PrincipalFilters | undefined {
  const f: PrincipalFilters = {
    ...lastLoginFilters(lastLogin, now),
    ...(groups ? { hasGroups: groups === 'yes' } : {}),
  };
  return Object.keys(f).length ? f : undefined;
}

/** The server filters of the last-login chip; none for "all". */
function lastLoginFilters(lastLogin: LastLoginFilter, now: number): PrincipalFilters {
  if (lastLogin === 'never') return { includeNever: true };
  return lastLogin
    ? {
        lastLoginBefore: new Date(now - Number(lastLogin) * DAY_MS).toISOString().slice(0, 10),
        includeNever: true,
      }
    : {};
}

/**
 * Users: a search and one row per principal.
 *
 * A row shows the person, the global roles, the OIDC groups and the last login, and
 * "Deaktivieren" or "Aktivieren". The roles are read-only. They come from the OIDC
 * groups through the OIDC mappings (`/admin/roles?tab=mappings`), plus the bootstrap
 * assignments (`admin` from the settings and the implicit `member`). Team membership
 * and team roles have their own mappings on the same page. The frontend only gates
 * the UX. The server stays authoritative.
 */
@Component({
  selector: 'app-admin-users',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FactsComponent,
    ButtonGroupComponent,
    RecordsScreenComponent,
    ScreenFiltersDirective,
    ScreenRecordDirective,
    ScreenSearchDirective,
    ExpandRowComponent,
    TranslatePipe,
    LocalizedDatePipe,
    StatusTextComponent,
    AvatarComponent,
    RowMenuComponent,
    SearchPillComponent,
    FilterSelectComponent,
    UserMergeComponent,
    UserRevokeComponent,
  ],
  templateUrl: './users.component.html',
  styleUrl: './users.component.scss',
})
export class UsersComponent {
  protected readonly openIds = signal<ReadonlySet<string>>(new Set());
  protected toggleOpen(id: string): void {
    this.openIds.update((s) => toggled(s, id));
  }

  private readonly api = inject(AdminApiService);
  private readonly toast = inject(ToastService);
  private readonly i18n = inject(I18nService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly capitalize = new CapitalizePipe();

  /** OIDC `sub` of the logged-in user. The view uses it to block self-deactivation. */
  protected readonly mySub = computed(() => this.auth.principal()?.sub ?? null);

  /**
   * The search runs while the user types (debounced, a new query cancels the old
   * request). Below two characters the list shows every user.
   */
  protected readonly search = liveSearch<AdminPrincipal[]>({
    run: (q) => {
      const filters = principalFilters(this.lastLoginFilter(), this.groupFilter());
      return filters ? this.api.listPrincipals(q, filters) : this.api.listPrincipals(q);
    },
    result: (list) => {
      this.principals.set(list);
      this.loadError.set(false);
      this.loading.set(false);
    },
    error: () => {
      this.loadError.set(true);
      this.loading.set(false);
    },
  });
  protected readonly principals = signal<AdminPrincipal[]>([]);
  protected readonly roles = signal<Role[]>([]);
  /** The global group mappings. Empty without `org.admin.role.manage`. */
  private readonly groupMappings = signal<GroupMapping[]>([]);

  /** Reading the group mappings needs its own permission. Without it the roles column shows
   * the bootstrap roles only. */
  protected readonly canReadMappings = computed(() => this.auth.can('org.admin.role.manage'));

  /** "Mit anderem Konto zusammenführen" needs its own permission (admin only by default). */
  protected readonly canMerge = computed(() => this.auth.can('org.admin.user.merge'));
  /** "Konto löschen (DSGVO)" leads to the privacy page and needs its permission. */
  protected readonly canErase = computed(() => this.auth.can('org.privacy.erase'));
  /** "Rechte entziehen …" needs its own permission (admin only by default). */
  protected readonly canRevoke = computed(() => this.auth.can('org.admin.user.revoke_groups'));
  /** A row has a ⋮ menu when at least one of its actions is allowed. */
  /** The old account of the open merge dialog. Null: the dialog is closed. */
  protected readonly mergeSource = signal<AdminPrincipal | null>(null);
  /** The person of the open revoke dialog. Null: the dialog is closed. */
  protected readonly revokeSource = signal<AdminPrincipal | null>(null);

  /** The chip "Letzte Anmeldung". */
  protected readonly lastLoginFilter = signal<LastLoginFilter>('');
  /** The chip "Hat SSO-Gruppen". */
  protected readonly groupFilter = signal<GroupFilter>('');
  protected readonly lastLoginOptions = computed<FilterSelectOption[]>(() =>
    LAST_LOGIN_FILTERS.map((value) => ({
      value,
      label: this.i18n.translate(`admin.users.filter.lastLogin.${value || 'all'}`),
    })),
  );
  protected readonly groupOptions = computed<FilterSelectOption[]>(() =>
    GROUP_FILTERS.map((value) => ({
      value,
      label: this.i18n.translate(`admin.users.filter.groups.${value || 'all'}`),
    })),
  );
  /** The chip text: "Letzte Anmeldung: über 90 Tage", or only the name while it is off. */
  protected readonly lastLoginText = computed(() => this.chipText('admin.users.filter.lastLogin', this.lastLoginFilter(), this.lastLoginOptions()));
  protected readonly groupText = computed(() => this.chipText('admin.users.filter.groups', this.groupFilter(), this.groupOptions()));

  protected readonly rolesById = computed(() => new Map(this.roles().map((r) => [r.id, r])));

  /**
   * True until the first answer. Without it the table says "Keine Treffer" while the
   * request is still out, which asserts there is nothing when nothing has arrived yet.
   * A later search keeps the rows and turns the magnifier into a spinner instead, so
   * the list does not jump on every key press.
   */
  protected readonly loading = signal(true);
  /** The last read of the list failed (spec github.com/STUPA-MAKERS/ui-kit:000576). */
  protected readonly loadError = signal(false);
  /**
   * The rows of the records screen (spec github.com/STUPA-MAKERS/ui-kit:002257). The first load shows skeleton rows; a later
   * search keeps the rows and only turns the magnifier into a spinner.
   */
  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.loadError())
      return {
        state: 'error',
        message: this.i18n.translate('admin.users.loadFailed'),
        retry: () => this.retryLoad(),
      };
    const rows = this.principals().map((p) => ({ id: p.id, title: p.id }));
    return rows.length
      ? { state: 'ready', data: rows }
      : { state: 'empty', icon: 'searchOff', heading: this.i18n.translate('admin.users.noResults') };
  });

  /** The person of a row of the records screen. */
  protected principalOf(id: string): AdminPrincipal {
    return this.principals().find((p) => p.id === id)!;
  }

  /** The retry of the load error: run the search again. */
  protected retryLoad(): void {
    this.loadError.set(false);
    this.search.refresh();
  }

  /**
   * Without the permission the mappings request answers 403, and the column then shows the
   * bootstrap roles only. The query param map is subscribed, not read once, because the palette can
   * send a global-search hit here while the component is already active and the router keeps it.
   */
  constructor() {
    this.api.listRoles().subscribe((r) => this.roles.set(r));
    if (this.canReadMappings()) {
      this.api.listGroupMappings().subscribe({
        next: (m) => this.groupMappings.set(m),
        error: () => this.groupMappings.set([]),
      });
    }
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((qp) => {
      const q = qp.get('q') ?? '';
      if (q === this.search.text() && this.principals().length) return;
      this.search.sync(q);
      this.search.refresh();
    });
  }

  private chipText(
    key: 'admin.users.filter.lastLogin' | 'admin.users.filter.groups',
    value: string,
    options: readonly FilterSelectOption[],
  ): string {
    const name = this.i18n.translate(key);
    const hit = options.find((o) => o.value === value);
    return value && hit ? `${name}: ${hit.label}` : name;
  }

  protected setLastLoginFilter(value: string): void {
    this.lastLoginFilter.set(value as LastLoginFilter);
    this.search.refresh();
  }

  protected setGroupFilter(value: string): void {
    this.groupFilter.set(value as GroupFilter);
    this.search.refresh();
  }

  /** The last login is older than {@link STALE_LOGIN_DAYS}: it shows in the warning colour. */
  protected isStale(p: AdminPrincipal, now = Date.now()): boolean {
    return !!p.lastLogin && now - new Date(p.lastLogin).getTime() > STALE_LOGIN_DAYS * DAY_MS;
  }

  /**
   * The roles of the organisation of one principal, read-only: the bootstrap assignments
   * plus every such role that a group mapping gives to one of the OIDC groups. The same
   * rule as the RBAC resolver: an exact group match, the reserved `vote:` groups
   * give nothing.
   */
  protected roleIds(p: AdminPrincipal): string[] {
    const groups = new Set(p.oidcGroups.filter((g) => !g.startsWith('vote:')));
    const mapped = this.groupMappings()
      .filter((m) => groups.has(m.oidcGroup))
      .map((m) => m.roleId);
    const held = new Set([...p.assignments.map((a) => a.roleId), ...mapped]);
    return [...held].filter((id) => this.rolesById().has(id));
  }

  protected roleLabel(roleId: string): string {
    const role = this.rolesById().get(roleId)!;
    return i18nLabel(role.label, this.i18n.uiLocale(), role.key);
  }

  /** The global roles of one principal as one line, for example "Administration, Mitglied". */
  protected roleText(p: AdminPrincipal): string {
    return this.roleIds(p)
      .map((id) => this.capitalize.transform(this.roleLabel(id)))
      .join(', ');
  }

  /** The name of an account. Without a name and an e-mail: "Ohne Namen", never the `sub`. */
  protected userLabel(p: AdminPrincipal): string {
    return personLabel(p, this.i18n);
  }

  /** The tooltip of the name: the `sub` of a nameless account, for the admin detail. */
  protected userTitle(p: AdminPrincipal): string {
    return p.displayName || p.email ? this.userLabel(p) : p.sub;
  }

  /** The account of the logged-in user. The view blocks a deactivation of it. */
  protected isSelf(p: AdminPrincipal): boolean {
    return this.mySub() !== null && p.sub === this.mySub();
  }

  /** The row menu of an account that is not merged. */
  protected menuFor(p: AdminPrincipal): RowMenuSection[] {
    const state: RowMenuItem =
      p.active === false
        ? { id: 'activate', label: this.i18n.translate('admin.users.activate'), icon: 'power' }
        : {
            id: 'deactivate',
            label: this.i18n.translate('admin.users.deactivate'),
            icon: 'power',
            disabledReason: this.isSelf(p)
              ? this.i18n.translate('admin.users.cannotDeactivateSelf')
              : null,
          };
    const action = (
      id: string,
      icon: IconName,
      label: TranslationKey,
      notSelf: TranslationKey,
    ): RowMenuItem => ({
      id,
      label: this.i18n.translate(label),
      icon,
      danger: true,
      disabledReason: this.isSelf(p) ? this.i18n.translate(notSelf) : null,
    });
    const items: readonly RowMenuItem[] = [
      ...(this.canMerge()
        ? [action('merge', 'users', 'admin.users.merge.action', 'admin.users.merge.notSelf')]
        : []),
      ...(this.canRevoke() && p.hasAccess
        ? [action('revoke', 'shield', 'admin.users.revoke.action', 'admin.users.revoke.notSelf')]
        : []),
      ...(this.canErase()
        ? [action('erase', 'trash', 'admin.users.erase.action', 'admin.users.erase.notSelf')]
        : []),
    ];
    return [{ items: [state] }, { items }];
  }

  protected onMenu(item: RowMenuItem, p: AdminPrincipal): void {
    switch (item.id) {
      case 'activate':
        return this.setActive(p, true);
      case 'deactivate':
        return this.setActive(p, false);
      case 'merge':
        return this.mergeSource.set(p);
      case 'revoke':
        return this.revokeSource.set(p);
      case 'erase':
        return void this.router.navigate(['/admin/privacy'], { queryParams: { person: p.sub } });
      default:
        return;
    }
  }

  /** The revoke ran: the groups and roles of the row changed. Reload the list. */
  protected onRevoked(): void {
    this.search.refresh();
  }

  /** The merge ran: the old account is now a reference. Reload the list. */
  protected onMerged(): void {
    this.search.refresh();
  }

  protected setActive(principal: AdminPrincipal, active: boolean): void {
    this.api.setPrincipalActive(principal.id, active).subscribe({
      next: () => {
        this.toast.show(
          this.i18n.translate(active ? 'admin.users.activated' : 'admin.users.deactivated'),
          'success',
        );
        this.search.refresh();
      },
      error: (err: unknown) =>
        this.toast.show(
          this.i18n.translate(
            problemCode(err) === 'last_role_admin' ? 'admin.roles.lastAdmin' : 'admin.users.actionFailed',
          ),
          'error',
        ),
    });
  }
}
