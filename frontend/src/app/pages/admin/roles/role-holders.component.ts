import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { catchError, forkJoin, map, type Observable, of } from 'rxjs';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { dayMonthYear, localToday } from '@shared/date-format';
import { i18nLabel } from '@shared/forms/i18n-text';
import {
  type Action,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  DatepickerComponent,
  DialogBodyDirective,
  DialogComponent,
  EditButtonComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  filterChipText,
  ListItemComponent,
  type ListRow,
  type LoadState,
  type LookupOption,
  LookupComponent,
  type LookupSearch,
  NoteComponent,
  RowMenuComponent,
  type RowMenuSection,
  SearchPillComponent,
  SectionComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenFiltersDirective,
  ScreenIntroDirective,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { BreadcrumbsComponent } from '../../../layout/breadcrumbs.component';
import { AdminApiService } from '../admin-api.service';
import { NO_ROLE_TERMS, type RoleMembership, type TeamRoleOption } from '../admin.models';
import { hitCount, listSearch, searchedRows } from '../list-search';
import { RoleRepresentsDialogComponent } from './role-represents-dialog.component';
import { defaultTermEnd, hasSensitive, holderLists, holdsVote, roleError, termKey } from './role-terms';

/** The form of a new membership (`id` null) or of the term of a membership. */
interface TermForm {
  readonly id: string | null;
  readonly name: string;
  readonly person: LookupOption | null;
  readonly from: string;
  readonly until: string;
}

const SEARCH_MIN = 2;

/**
 * The page "Inhaber" of a role (spec 003549): the memberships that are valid today or start
 * later, or the ended ones. A person who can assign the role adds a membership, changes its
 * term and removes it; a role with the source `oidc` is read-only. A person who gives offices
 * sets the members that a substitute represents (spec 003563), for a role of each source.
 */
@Component({
  selector: 'app-role-holders',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    FormsModule,
    TranslatePipe,
    BreadcrumbsComponent,
    ButtonGroupComponent,
    ConfirmDialogComponent,
    DatepickerComponent,
    DialogBodyDirective,
    DialogComponent,
    EditButtonComponent,
    FilterSelectComponent,
    ListItemComponent,
    LookupComponent,
    NoteComponent,
    RecordsScreenComponent,
    RowMenuComponent,
    ScreenFiltersDirective,
    ScreenIntroDirective,
    ScreenRecordDirective,
    ScreenSearchDirective,
    SearchPillComponent,
    RoleRepresentsDialogComponent,
    SectionComponent,
  ],
  templateUrl: './role-holders.component.html',
})
export class RoleHoldersComponent {
  private readonly api = inject(AdminApiService);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly roleId = inject(ActivatedRoute).snapshot.paramMap.get('id') ?? '';

  private readonly role = signal<TeamRoleOption | null>(null);
  private readonly memberships = signal<readonly RoleMembership[]>([]);
  private readonly loading = signal(true);
  private readonly failed = signal(false);
  private readonly today = localToday();
  private readonly lists = computed(() => holderLists(this.memberships(), this.today));
  private readonly terms = computed(() => this.role()?.terms ?? NO_ROLE_TERMS);
  protected readonly roleName = computed(() => {
    const role = this.role();
    return role ? i18nLabel(role.name, this.i18n.uiLocale(), role.key) : '';
  });
  protected readonly manual = computed(() => this.terms().source === 'manual');
  private readonly admin = this.auth.can('org.admin.role.manage');
  private readonly office = this.auth.can('org.admin.office.assign');
  /**
   * The person assigns the role (specs 003506, 003547): only `org.admin.role.manage` a role
   * with a sensitive permission, `team.role.manage` a role of its team without a vote.
   */
  private readonly editable = computed(() => {
    const role = this.role();
    if (!role || !this.manual()) return false;
    const perms = role.permissions ?? [];
    if (this.admin) return true;
    if (hasSensitive(perms)) return false;
    return this.office || (this.auth.canInTeam(role.teamId, 'team.role.manage') && !holdsVote(perms));
  });

  protected readonly search = listSearch();
  /** The chip "Zeitraum": the memberships of today and later, or the ended ones. */
  protected readonly period = signal<'current' | 'former'>('current');
  protected readonly periodOptions = computed<FilterSelectOption[]>(() => [
    { value: 'current', label: this.i18n.translate('admin.holders.current') },
    { value: 'former', label: this.i18n.translate('admin.holders.former') },
  ]);
  protected readonly periodText = computed(() =>
    filterChipText(
      this.i18n.translate('admin.deleg.filter.period'),
      this.periodOptions().find((o) => o.value === this.period())?.label,
    ),
  );

  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.failed())
      return { state: 'error', message: this.i18n.translate('admin.holders.loadFailed'), retry: () => this.load() };
    const rows = this.search
      .filter(this.lists()[this.period()], (m) => [this.name(m)])
      .map((m) => ({ id: m.id, title: this.name(m) }));
    return searchedRows(
      rows.length
        ? { state: 'ready', data: rows }
        : {
            state: 'empty',
            icon: 'users',
            heading: this.i18n.translate(this.period() === 'former' ? 'admin.holders.noneFormer' : 'admin.holders.none'),
          },
      this.search,
      this.i18n.translate('admin.list.noHits'),
    );
  });
  protected readonly hits = computed(() => hitCount(this.rows(), this.search));

  protected readonly actions = computed<readonly Action[]>(() =>
    this.editable() ? [{ key: 'add', label: this.i18n.translate('admin.holders.add'), priority: 'fab' }] : [],
  );
  /** The holders of the role are the substitutes of its team (spec 003563). */
  protected readonly substitutes = computed(() => !!this.role()?.permissions?.includes('team.vote.substitute'));
  /** The membership of the open dialog "Vertritt". */
  protected readonly editing = signal<RoleMembership | null>(null);

  protected menu(m: RoleMembership): readonly RowMenuSection[] {
    const represents =
      this.substitutes() && this.office && this.lists().current.includes(m);
    return [
      ...(represents
        ? [{ items: [{ id: 'represents', label: this.i18n.translate('admin.holders.representsAction'), icon: 'users' as const }] }]
        : []),
      ...(this.changeable(m)
        ? [{ items: [{ id: 'remove', label: this.i18n.translate('action.remove'), icon: 'trash' as const, danger: true }] }]
        : []),
    ];
  }

  /** The term, and for a substitute of today or later the persons that it represents. */
  protected sub(m: RoleMembership): string {
    if (!this.substitutes() || !this.lists().current.includes(m)) return this.term(m);
    const names =
      m.represents.map((p) => this.name(p)).join(', ') || this.i18n.translate('admin.holders.allMembers');
    return `${this.term(m)} · ${this.i18n.translate('admin.holders.represents', { names })}`;
  }

  protected readonly form = signal<TermForm | null>(null);
  protected readonly saving = signal(false);
  protected readonly removing = signal<RoleMembership | null>(null);
  protected readonly datesValid = computed(() => {
    const f = this.form();
    return !!f && !!f.from && (!f.until || f.until >= f.from);
  });
  protected readonly formValid = computed(
    () => this.datesValid() && (this.form()?.id !== null || !!this.form()?.person),
  );

  /**
   * The active accounts from two characters on: by name or e-mail for a person who reads the
   * accounts, else by name.
   */
  protected readonly persons: LookupSearch = (q) => {
    if (q.trim().length < SEARCH_MIN) return of([]);
    const hits: Observable<readonly LookupOption[]> =
      this.admin || this.office
        ? this.api.listPrincipals(q).pipe(
            map((list) =>
              list
                .filter((p) => p.active !== false && !p.mergedIntoId)
                .map((p) => ({
                  value: p.id,
                  label: p.displayName || p.email || p.sub,
                  detail: p.displayName ? (p.email ?? undefined) : undefined,
                })),
            ),
          )
        : this.api
            .searchCandidates(this.roleId, q)
            .pipe(map((list) => list.map((p) => ({ value: p.principalId, label: this.name(p) }))));
    return hits.pipe(catchError(() => of([])));
  };

  constructor() {
    this.load();
  }

  /** Read the role and its memberships; also the retry of the load error. */
  protected load(): void {
    this.loading.set(true);
    this.failed.set(false);
    forkJoin({ role: this.api.getRole(this.roleId), list: this.api.listRoleMemberships(this.roleId) }).subscribe({
      next: ({ role, list }) => {
        this.role.set(role);
        this.memberships.set(list);
        this.loading.set(false);
      },
      error: () => {
        this.failed.set(true);
        this.loading.set(false);
      },
    });
  }

  protected setPeriod(value: string): void {
    this.period.set(value === 'former' ? 'former' : 'current');
  }

  protected membershipOf(id: string): RoleMembership {
    return this.memberships().find((m) => m.id === id)!;
  }

  protected name(m: Pick<RoleMembership, 'displayName'>): string {
    return m.displayName || this.i18n.translate('admin.holders.noName');
  }

  protected term(m: RoleMembership): string {
    const day = (value: string | null): string => dayMonthYear(value, this.i18n.formatLocale());
    return this.i18n.translate(termKey(m, this.today), { from: day(m.validFrom), until: day(m.validUntil) });
  }

  /** A membership by hand that the person can change; an ended one stays as history. */
  protected changeable(m: RoleMembership): boolean {
    return this.editable() && m.source === 'manual' && this.lists().current.includes(m);
  }

  /** A new membership starts today and ends on the default end of the role (spec 003512). */
  protected openAdd(): void {
    this.form.set({
      id: null,
      name: '',
      person: null,
      from: this.today,
      until: defaultTermEnd(this.today, this.terms()) ?? '',
    });
  }

  protected openEdit(m: RoleMembership): void {
    this.form.set({ id: m.id, name: this.name(m), person: null, from: m.validFrom, until: m.validUntil ?? '' });
  }

  protected patch(change: Partial<TermForm>): void {
    this.form.update((f) => (f ? { ...f, ...change } : f));
  }

  /** A new start date moves the end date that still is the default of the old start. */
  protected setFrom(from: string | null): void {
    const f = this.form();
    if (!f) return;
    const follows = f.id === null && f.until === (defaultTermEnd(f.from, this.terms()) ?? '');
    this.patch({
      from: from ?? '',
      ...(follows ? { until: defaultTermEnd(from ?? '', this.terms()) ?? '' } : {}),
    });
  }

  protected save(): void {
    const f = this.form();
    const roleId = this.roleId;
    if (!f || !this.formValid() || this.saving()) return;
    const until = f.until || null;
    const request = f.id
      ? this.api.updateMembership(f.id, { validFrom: f.from, validUntil: until })
      : this.api.addMembership(roleId, f.person!.value, f.from, until);
    this.saving.set(true);
    request.subscribe({
      next: () => {
        this.saving.set(false);
        this.form.set(null);
        this.toast.show(this.i18n.translate('admin.common.saved'), 'success');
        this.load();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        this.toast.show(this.i18n.translate(roleError(err)), 'error');
      },
    });
  }

  protected remove(): void {
    const m = this.removing();
    if (!m || this.saving()) return;
    this.saving.set(true);
    this.api.removeMembership(m.id).subscribe({
      next: () => {
        this.saving.set(false);
        this.removing.set(null);
        this.toast.show(this.i18n.translate('admin.holders.removed'), 'success');
        this.load();
      },
      error: (err: unknown) => {
        this.saving.set(false);
        this.removing.set(null);
        this.toast.show(this.i18n.translate(roleError(err)), 'error');
      },
    });
  }
}
