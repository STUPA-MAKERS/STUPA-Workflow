import { ExpandRowComponent } from '@shared/ui/expand-row/expand-row.component';
import { ChangeDetectionStrategy, Component, computed, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { forkJoin, type Observable, of, switchMap } from 'rxjs';
import { I18nService } from '@core/i18n/i18n.service';
import type { I18nMap } from '@core/api/models';
import { i18nLabel, sameI18n, trimI18n } from '@shared/forms/i18n-text';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  type Action,
  ButtonGroupComponent,
  CapitalizePipe,
  CheckboxComponent,
  ConfirmDialogComponent,
  ContentLangState,
  ContentLangSwitchComponent,
  DialogBodyDirective,
  DialogComponent,
  I18nInputComponent,
  InputComponent,
  keyParts,
  type ListRow,
  type LoadState,
  NoteComponent,
  RowMenuComponent,
  type RowMenuSection,
  SectionComponent,
  StatusTextComponent,
  ToastService,
  UnsavedChanges,
  SearchPillComponent,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenHeadToolsDirective,
  ScreenIntroDirective,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { AdminApiService } from '../admin-api.service';
import { NO_ROLE_TERMS, ROLE_KEY_PATTERN, type Role, type RoleTeam, type RoleTerms } from '../admin.models';
import { RoleHoldersComponent } from './role-holders.component';
import { RoleTermsComponent } from './role-terms.component';
import { roleError, sameTerms, termsComplete } from './role-terms';
import { RolesTabsComponent } from './roles-tabs.component';
import { RolesTeamFilterComponent } from './roles-team-filter.component';
import { permissionSections } from './permission-sections';
import { expandSet } from '@shared/expand-set';
import { hitCount, listSearch, searchedRows } from '../list-search';

/** Draft for a new global role. */
interface RoleDraft {
  readonly key: string;
  readonly label: I18nMap;
}

/** The fixed global roles: the server refuses to delete them (409). */
const FIXED_ROLES = new Set(['admin', 'member']);

/**
 * Roles and rights. One expandable row per
 * global role.
 *
 * The head of a row shows the name, "fest" for the fixed roles `admin` and `member`
 * (N40), the key and "n / total" of the catalogue. An open row renames the role (the
 * key never changes) and edits its rights in sections. The sections come from the
 * catalogue of the API (`GET /admin/permissions`), so a removed key never shows. While a
 * name or the rights of a role differ from the server, the floating button is
 * "Speichern" instead of "Rolle anlegen"; it saves every changed role. The
 * admin role always holds every right and is read-only here; the rights of `member`
 * can change. A dialog creates a role; the key must match `ROLE_KEY_PATTERN`, and
 * the server answers 422 for any other key. This screen lists the roles of the root team; the
 * filter by team of the area "Rollen" opens the roles of a different team (spec 003528).
 */
@Component({
  selector: 'app-admin-roles',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [ContentLangState],
  imports: [
    SearchPillComponent,
    ScreenSearchDirective,
    DialogBodyDirective,
    SectionComponent,
    ContentLangSwitchComponent,
    ExpandRowComponent,
    I18nInputComponent,
    ConfirmDialogComponent,
    FormsModule,
    TranslatePipe,
    CapitalizePipe,
    ButtonGroupComponent,
    CheckboxComponent,
    DialogComponent,
    InputComponent,
    NoteComponent,
    RowMenuComponent,
    StatusTextComponent,
    RecordsScreenComponent,
    RolesTabsComponent,
    RoleHoldersComponent,
    RoleTermsComponent,
    RolesTeamFilterComponent,
    ScreenFiltersDirective,
    ScreenHeadToolsDirective,
    ScreenIntroDirective,
    ScreenRecordDirective,
  ],
  templateUrl: './roles.component.html',
  styleUrl: './roles.component.scss',
})
export class AdminRolesComponent {
  protected readonly contentLang = inject(ContentLangState);
  private readonly api = inject(AdminApiService);
  private readonly toast = inject(ToastService);
  private readonly i18n = inject(I18nService);
  private readonly unsaved = inject(UnsavedChanges);

  /** The teams of the filter by team (spec 003528). */
  readonly teams = input<readonly RoleTeam[]>([]);

  protected readonly roles = signal<Role[]>([]);
  /** The roles as the server has them, by id. The dirty check compares against them. */
  private readonly savedRoles = signal<ReadonlyMap<string, Role>>(new Map());
  protected readonly savingRoles = signal(false);
  protected readonly permissions = signal<string[]>([]);
  protected readonly expanded = expandSet<string>();
  protected readonly addOpen = signal(false);
  protected readonly draft = signal<RoleDraft>({ key: '', label: {} });
  /** The trimmed draft key matches ROLE_KEY_PATTERN. The server refuses other keys with 422. */
  protected readonly keyValid = computed(() => ROLE_KEY_PATTERN.test(this.draft().key.trim()));
  /** The error text under the key input. Empty for a blank key or a valid key. */
  protected readonly keyError = computed(() => {
    if (this.serverKeyError()) return this.serverKeyError();
    return this.draft().key.trim() && !this.keyValid()
      ? this.i18n.translate('admin.common.roleKeyInvalid')
      : '';
  });
  /** The answer of the server to the last create, shown under the key (409, 422). */
  private readonly serverKeyError = signal('');
  protected readonly creating = signal(false);
  /** The role that waits for a delete confirmation. */
  protected readonly confirmRole = signal<Role | null>(null);

  /** True until the first answer, so the table does not claim there are no roles. */
  protected readonly loading = signal(true);

  /** The read of the roles failed (spec github.com/STUPA-MAKERS/ui-kit:000576). */
  protected readonly loadError = signal(false);
  /** The search of the list (spec 002690, 002691). */
  protected readonly search = listSearch();
  /** The hits of the search for the pill. */
  protected readonly hits = computed(() => hitCount(this.rows(), this.search));

  /** The rows of the records screen (spec github.com/STUPA-MAKERS/ui-kit:002257). */
  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.loadError())
      return {
        state: 'error',
        message: this.i18n.translate('admin.roles.error'),
        retry: () => this.load(),
      };
    const rows = this.search
      .filter(this.roles(), (r) => [this.roleLabel(r), r.key])
      .map((r) => ({ id: r.id, title: r.key }));
    return searchedRows(
      rows.length
        ? { state: 'ready', data: rows }
        : { state: 'empty', icon: 'shield', heading: this.i18n.translate('admin.roles.empty') },
      this.search,
      this.i18n.translate('admin.list.noHits'),
    );
  });
  /**
   * With unsaved changes: "Verwerfen" in the head and "Speichern" as the FAB; else "Rolle
   * anlegen" as the FAB.
   */
  protected readonly actions = computed<readonly Action[]>(() =>
    this.rolesDirty()
      ? [
          {
            key: 'discard',
            label: this.i18n.translate('action.discard'),
            priority: 'head',
            disabled: this.savingRoles(),
          },
          {
            key: 'save',
            label: this.i18n.translate('action.save'),
            icon: 'check',
            priority: 'fab',
            busy: this.savingRoles(),
            disabled: !this.permissions().length || !this.termsValid(),
          },
        ]
      : [{ key: 'add', label: this.i18n.translate('fab.role'), priority: 'fab' }],
  );

  /** The role of a row of the records screen. */
  protected roleOf(id: string): Role {
    return this.roles().find((r) => r.id === id)!;
  }

  /** The head and FAB actions of the records screen. */
  protected onAction(key: string): void {
    if (key === 'discard') this.discardRoles();
    else if (key === 'save') this.saveRoles();
    else this.openAdd();
  }

  /** The answer of the open question "Änderungen verwerfen?"; `null` while nobody asks. */
  protected readonly leaveAnswer = signal<((leave: boolean) => void) | null>(null);

  /** Answer the question: "Verwerfen" drops the changes and lets the filter or the tab change. */
  protected answerLeave(leave: boolean): void {
    const answer = this.leaveAnswer();
    this.leaveAnswer.set(null);
    if (leave) this.discardRoles();
    answer?.(leave);
  }

  constructor() {
    // While a role has a change that is not saved, a change of the filter or of the tab asks
    // first (spec 003528).
    effect((onCleanup) => {
      if (!this.rolesDirty()) return;
      onCleanup(this.unsaved.hold(() => new Promise<boolean>((resolve) => this.leaveAnswer.set(resolve))));
    });
    this.load();
    this.api.listPermissions().subscribe((p) => this.permissions.set(p));
  }

  /** Read the roles; also the retry of the load error. */
  protected load(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.api.listRoles().subscribe({
      next: (r) => {
        this.roles.set(r);
        this.keepSaved(r);
        this.loading.set(false);
      },
      error: () => {
        this.loadError.set(true);
        this.loading.set(false);
      },
    });
  }

  protected roleLabel(role: Role): string {
    return i18nLabel(role.label, this.i18n.uiLocale(), role.key);
  }

  /** The admin role holds every right; its rights are read-only here. */
  protected isLocked(role: Role): boolean {
    return role.key === 'admin';
  }

  /** A fixed role (`admin`, `member`) cannot be deleted. */
  protected isFixed(role: Role): boolean {
    return FIXED_ROLES.has(role.key);
  }

  /** The rights of the catalogue in sections. */
  protected readonly sections = computed(() => permissionSections(this.permissions()));

  /** The number of catalogue rights the role holds. The admin role holds them all. */
  protected count(role: Role): number {
    if (this.isLocked(role)) return this.permissions().length;
    const catalogue = new Set(this.permissions());
    return role.permissions.filter((p) => catalogue.has(p)).length;
  }

  protected isOpen(role: Role): boolean {
    return this.expanded.has(role.id);
  }

  /** The ⋮ menu of a role: its holders (spec 003549), and the delete of a role that is not fixed. */
  private readonly menus = computed(() => {
    const holders = { id: 'holders', label: this.i18n.translate('admin.holders.action'), icon: 'users' } as const;
    const remove = { id: 'delete', label: this.i18n.translate('admin.roles.deleteRole'), icon: 'trash', danger: true } as const;
    return {
      fixed: [{ items: [holders] }] as readonly RowMenuSection[],
      free: [{ items: [holders, remove] }] as readonly RowMenuSection[],
    };
  });

  /** The role `member` has no memberships and so no menu (spec 003562). */
  protected menuOf(role: Role): readonly RowMenuSection[] | null {
    if (role.key === 'member') return null;
    return this.isFixed(role) ? this.menus().fixed : this.menus().free;
  }

  /** The role of the open dialog "Inhaber". */
  protected readonly holdersOf = signal<Role | null>(null);
  protected readonly noTerms = NO_ROLE_TERMS;

  protected termsOf(role: Role): RoleTerms {
    return role.terms ?? NO_ROLE_TERMS;
  }

  /** The fields of the role as the server has them: the dialog "Inhaber" follows them. */
  protected savedTerms(role: Role): RoleTerms {
    return this.termsOf(this.savedRoles().get(role.id) ?? role);
  }

  protected patchTerms(role: Role, terms: RoleTerms): void {
    this.roles.update((list) => list.map((r) => (r.id === role.id ? { ...r, terms } : r)));
  }

  /** The source, the holder limit or the default end of the role differ from the server. */
  private termsChanged(role: Role): boolean {
    const saved = this.savedRoles().get(role.id);
    return !!saved && !sameTerms(this.termsOf(role), this.termsOf(saved));
  }

  /** A permission key in parts that may break after a "." or a "_". */
  protected readonly permParts = keyParts;

  /**
   * The name of a permission in the UI language (`admin.perm.<key>`, F/administration/admin/003017).
   * A key without a name gives null, so the checkbox shows the key itself (spec 003018).
   */
  protected permName(perm: string): string | null {
    const key = `admin.perm.${perm}` as TranslationKey;
    const name = this.i18n.translate(key);
    return name === key ? null : name;
  }

  protected askDelete(role: Role): void {
    this.confirmRole.set(role);
  }

  protected confirmDelete(): void {
    const role = this.confirmRole();
    if (!role) return;
    this.confirmRole.set(null);
    this.api.deleteRole(role.id).subscribe({
      next: () => {
        this.roles.update((list) => list.filter((r) => r.id !== role.id));
        this.toast.show(this.i18n.translate('admin.roles.deleted'), 'success');
      },
      error: () => this.toast.show(this.i18n.translate('admin.common.saveFailed'), 'error'),
    });
  }

  protected toggle(id: string): void {
    this.expanded.toggle(id);
  }

  protected togglePerm(role: Role, perm: string, on: boolean): void {
    const permissions = on
      ? [...role.permissions, perm]
      : role.permissions.filter((p) => p !== perm);
    this.roles.update((list) => list.map((r) => (r.id === role.id ? { ...r, permissions } : r)));
  }

  /** The name drafts per role. A rename changes the display name only; the key never changes. */
  private readonly nameDrafts = signal<Record<string, I18nMap>>({});

  /** The rights of the role differ from the server. */
  private permsChanged(role: Role): boolean {
    const saved = this.savedRoles().get(role.id);
    if (!saved || this.isLocked(role)) return false;
    const now = new Set(role.permissions);
    return now.size !== new Set(saved.permissions).size || saved.permissions.some((p) => !now.has(p));
  }

  /** The name draft of the role differs from the server. */
  private nameChanged(role: Role): boolean {
    const draft = this.nameDrafts()[role.id];
    const saved = this.savedRoles().get(role.id);
    if (!draft || !saved) return false;
    return !sameI18n(draft, saved.label);
  }

  /** The roles with a name or rights that are not saved. */
  private readonly dirtyRoles = computed(() =>
    this.roles().filter((r) => this.permsChanged(r) || this.nameChanged(r) || this.termsChanged(r)),
  );
  protected readonly rolesDirty = computed(() => this.dirtyRoles().length > 0);
  /** A default end of the term needs its day and its month (spec 003512). */
  private readonly termsValid = computed(() => this.dirtyRoles().every((r) => termsComplete(this.termsOf(r))));

  /** "Verwerfen": every role goes back to its stored name and rights (spec github.com/STUPA-MAKERS/ui-kit:000635). */
  protected discardRoles(): void {
    const saved = this.savedRoles();
    this.roles.update((list) => list.map((r) => saved.get(r.id) ?? r));
    this.nameDrafts.set({});
  }

  private keepSaved(roles: Role[]): void {
    this.savedRoles.update((m) => new Map([...m, ...roles.map((r) => [r.id, r] as const)]));
  }

  /**
   * "Speichern": send the rights and the name of every changed role. Only keys of the
   * catalogue go out, because a key the server removed would make it refuse the whole
   * list. Without a catalogue the button is disabled.
   */
  protected saveRoles(): void {
    const dirty = this.dirtyRoles();
    if (!dirty.length || this.savingRoles() || !this.permissions().length || !this.termsValid()) return;
    const catalogue = new Set(this.permissions());
    const jobs = dirty.map((role) => {
      const perms$: Observable<Role> = this.permsChanged(role)
        ? this.api.saveRolePermissions(
            role.id,
            role.permissions.filter((p) => catalogue.has(p)),
          )
        : of(role);
      const terms$ = this.termsChanged(role)
        ? perms$.pipe(switchMap(() => this.api.saveRoleTerms(role.id, this.termsOf(role))))
        : perms$;
      if (!this.nameChanged(role)) return terms$;
      const label = this.nameDraft(role);
      return terms$.pipe(switchMap(() => this.api.renameRole(role.id, label)));
    });
    this.savingRoles.set(true);
    forkJoin(jobs).subscribe({
      next: (saved) => {
        this.savingRoles.set(false);
        const byId = new Map(saved.map((r) => [r.id, r]));
        this.roles.update((list) => list.map((r) => byId.get(r.id) ?? r));
        this.keepSaved(saved);
        const savedIds = new Set(saved.map((r) => r.id));
        this.nameDrafts.update((m) =>
          Object.fromEntries(Object.entries(m).filter(([id]) => !savedIds.has(id))),
        );
        this.toast.show(this.i18n.translate('admin.common.saved'), 'success');
      },
      error: (err: unknown) => {
        this.savingRoles.set(false);
        this.toast.show(this.i18n.translate(roleError(err)), 'error');
      },
    });
  }
  /** The current name draft. It starts from the current label. */
  protected nameDraft(role: Role): I18nMap {
    return this.nameDrafts()[role.id] ?? { de: '', en: '', ...role.label };
  }
  protected patchName(role: Role, label: I18nMap): void {
    this.nameDrafts.update((m) => ({ ...m, [role.id]: label }));
  }

  protected openAdd(): void {
    this.draft.set({ key: '', label: {} });
    this.serverKeyError.set('');
    this.addOpen.set(true);
  }

  protected patchDraft<K extends keyof RoleDraft>(key: K, value: RoleDraft[K]): void {
    this.draft.update((d) => ({ ...d, [key]: value }));
    if (key === 'key') this.serverKeyError.set('');
  }

  /** Create the role and open its row, where the rights are set next. */
  protected createRole(): void {
    const d = this.draft();
    if (!this.keyValid() || this.creating()) return;
    const label = trimI18n(d.label);
    this.creating.set(true);
    this.api.createRole({ key: d.key.trim(), label, permissions: [] }).subscribe({
      next: (role) => {
        this.creating.set(false);
        this.roles.update((list) => [...list, role]);
        this.keepSaved([role]);
        this.expanded.open(role.id);
        this.addOpen.set(false);
        this.toast.show(this.i18n.translate('admin.roles.created'), 'success');
      },
      error: (err: { status?: number }) => {
        this.creating.set(false);
        if (err?.status === 422) {
          this.serverKeyError.set(this.i18n.translate('admin.common.roleKeyInvalid'));
        } else if (err?.status === 409) {
          this.serverKeyError.set(this.i18n.translate('admin.roles.keyTaken'));
        } else {
          this.toast.show(this.i18n.translate('admin.common.saveFailed'), 'error');
        }
      },
    });
  }
}
