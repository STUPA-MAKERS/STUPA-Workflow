import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { type DelegationSubstitute, DelegationsApiService } from '@core/api/delegations.service';
import type { Uuid } from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  type Action,
  AvatarComponent,
  ButtonGroupComponent,
  DialogComponent,
  IconComponent,
  ListItemComponent,
  type ListRow,
  liveSearch,
  type LoadState,
  NoteComponent,
  RowMenuComponent,
  type RowMenuSection,
  SearchPillComponent,
  SelectFieldComponent,
  type SelectFieldOption,
  ToastService,
  DialogBodyDirective,
} from '@stupa-makers/ui-kit';
import {
  RecordsScreenComponent,
  ScreenRecordDirective,
  ScreenSearchDirective,
} from '@stupa-makers/ui-kit/screens';
import { type Observable, Subscription, map, of, switchMap } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import { type AdminPrincipal, isActiveMembership } from '../admin.models';
import { personLabel } from '@shared/person-label.util';
import { isoDay } from '@shared/date-format';
import { PageFrameService } from '../../../layout/page-frame.service';
import { hitCount, listSearch, searchedRows } from '../list-search';
import { BreadcrumbsComponent } from '../../../layout/breadcrumbs.component';

/** A member of the team: a choice of "Vertritt". */
export interface PoolMember {
  readonly id: string;
  readonly name: string;
}

/** The permission that makes the holders of a role the substitutes of its team (spec 003524). */
const SUBSTITUTE = 'team.vote.substitute';

/**
 * The key of a row. The pool is the memberships of the substitute role, and a membership
 * has one row for each member that it represents, so its id alone names several rows.
 */
const rowKey = (s: DelegationSubstitute): string => `${s.id}:${s.memberId ?? ''}`;

/** The most persons the search shows. */
const SEARCH_LIMIT = 8;

/**
 * The Stellvertretungen of one team on their own page
 * (`/admin/teams/:id/substitutes`, (spec 003528)): the substitute pool as a list page of
 * Verwaltung (spec 002690) with the search of Benutzer (spec 002691).
 *
 * The pool is the memberships of the role of the team that holds `team.vote.substitute`
 * (spec 003524); a membership represents every voting member or the members that it names
 * (spec 003563). A delegation to a pool substitute has no lead time and stays possible
 * until the meeting starts. "Stellvertretung hinzufügen" is the FAB, shown while the team
 * has such a role; its dialog searches the persons on the server. The page loads the
 * members of the team for "Vertritt" and the names of the rows. The last crumb shows the
 * name of the team once it loads.
 *
 * The server checks the rights: `team.role.manage` in the team or `org.admin.office.assign`
 * for a membership, `org.admin.office.assign` for the members that it represents.
 */
@Component({
  selector: 'app-substitute-pool',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    BreadcrumbsComponent,
    DialogBodyDirective,
    NoteComponent,
    FormsModule,
    TranslatePipe,
    AvatarComponent,
    ListItemComponent,
    SearchPillComponent,
    ButtonGroupComponent,
    DialogComponent,
    IconComponent,
    RowMenuComponent,
    SelectFieldComponent,
    RecordsScreenComponent,
    ScreenRecordDirective,
    ScreenSearchDirective,
  ],
  templateUrl: './substitute-pool.component.html',
  styleUrl: './substitute-pool.component.scss',
})
export class SubstitutePoolComponent {
  private readonly api = inject(AdminApiService);
  private readonly delegations = inject(DelegationsApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  private readonly route = inject(ActivatedRoute);
  /** The team of the page, from the route. */
  readonly teamId = (this.route.snapshot.paramMap.get('id') ?? '') as Uuid;
  /** The name of the team for the title and the last crumb; `null` until it loads. */
  protected readonly teamName = signal<string | null>(null);

  protected readonly loading = signal(true);
  protected readonly failed = signal(false);
  protected readonly entries = signal<DelegationSubstitute[]>([]);
  protected readonly memberList = signal<PoolMember[]>([]);

  /** The search of the list (spec 002690, 002691). */
  protected readonly listSearch = listSearch();
  /** The rows of the records screen (spec github.com/STUPA-MAKERS/ui-kit:002257). */
  protected readonly rows = computed<LoadState<readonly ListRow[]>>(() => {
    if (this.loading()) return { state: 'loading' };
    if (this.failed())
      return {
        state: 'error',
        message: this.i18n.translate('admin.substitutes.loadFailed'),
        retry: () => this.retry(),
      };
    const all = this.i18n.translate('admin.substitutes.allMembers');
    const rows = this.listSearch
      .filter(this.entries(), (s) => [this.memberName(s) ?? all, this.entryName(s)])
      .map((s) => ({ id: rowKey(s), title: this.entryName(s) }));
    return searchedRows(
      rows.length
        ? { state: 'ready', data: rows }
        : { state: 'empty', icon: 'users', heading: this.i18n.translate('admin.substitutes.empty') },
      this.listSearch,
      this.i18n.translate('admin.list.noHits'),
    );
  });
  /** The hits of the search for the pill. */
  protected readonly hits = computed(() => hitCount(this.rows(), this.listSearch));
  /** The role of the team whose memberships are the pool; `null` while the team has none. */
  protected readonly substituteRole = signal<Uuid | null>(null);
  /** "Stellvertretung hinzufügen" as the FAB, while the team has a substitute role. */
  protected readonly actions = computed<readonly Action[]>(() =>
    this.substituteRole()
      ? [
          {
            key: 'add',
            label: this.i18n.translate('admin.substitutes.add'),
            icon: 'plus',
            priority: 'fab',
          },
        ]
      : [],
  );
  /** The ids of the entries with a delete in flight. */
  protected readonly removing = signal<ReadonlySet<string>>(new Set());

  /** The ⋮ menu of a pool entry: remove is its only action. */
  protected readonly rowMenu = computed<readonly RowMenuSection[]>(() => [
    { items: [{ id: 'remove', label: this.i18n.translate('admin.substitutes.remove'), icon: 'trash', danger: true }] },
  ]);
  protected readonly addOpen = signal(false);
  protected readonly candidates = signal<AdminPrincipal[]>([]);
  /**
   * The person search runs while the user types. A failed search shows no persons; the
   * next key press searches again.
   */
  protected readonly search = liveSearch<AdminPrincipal[]>({
    run: (q) => this.api.listPrincipals(q),
    result: (list) =>
      this.candidates.set(list.filter((p) => p.active !== false).slice(0, SEARCH_LIMIT)),
    reset: () => this.candidates.set([]),
    error: () => this.candidates.set([]),
  });
  protected readonly selected = signal<AdminPrincipal | null>(null);
  /** An empty value makes a team-wide entry that represents every member. */
  protected readonly memberId = signal('');
  protected readonly adding = signal(false);
  protected readonly addError = signal('');

  protected readonly memberOptions = computed<SelectFieldOption[]>(() => {
    const all = this.i18n.translate('admin.substitutes.allMembers');
    return [
      { value: '', label: all, person: { name: all, icon: 'users' } },
      ...this.memberList().map((m) => ({
        value: m.id,
        label: m.name,
        person: { name: m.name, principalId: m.id },
      })),
    ];
  });

  private loads?: Subscription;

  constructor() {
    const frame = inject(PageFrameService);
    const url =
      '/' +
      this.route.snapshot.pathFromRoot
        .flatMap((r) => r.url.map((s) => s.path))
        .filter(Boolean)
        .join('/');
    effect(() => {
      const name = this.teamName();
      frame.crumbLabel.set(name ? { url, label: name } : null);
    });
    inject(DestroyRef).onDestroy(() => {
      frame.crumbLabel.set(null);
      this.loads?.unsubscribe();
    });
    this.api.listTeamsOptions().subscribe({
      next: (list) => this.teamName.set(list.find((g) => g.id === this.teamId)?.name ?? null),
      error: () => this.teamName.set(null),
    });
    this.load(this.teamId);
  }

  /** The entry of a row of the records screen. */
  protected entryOf(id: string): DelegationSubstitute {
    return this.entries().find((s) => rowKey(s) === id)!;
  }

  /** Load the pool again after a failed load. */
  protected retry(): void {
    this.load(this.teamId);
  }

  private load(id: Uuid): void {
    this.loads?.unsubscribe();
    this.loads = new Subscription();
    this.loading.set(true);
    this.failed.set(false);
    this.loads.add(
      this.delegations.substitutes(id).subscribe({
        next: (list) => {
          this.entries.set(list);
          this.loading.set(false);
        },
        error: () => {
          this.entries.set([]);
          this.failed.set(true);
          this.loading.set(false);
        },
      }),
    );
    this.loads.add(
      this.api.listTeamRoles(id, { quiet: true }).subscribe({
        next: (roles) =>
          this.substituteRole.set(
            roles.find((r) => (r.permissions ?? []).includes(SUBSTITUTE))?.id ?? null,
          ),
        error: () => this.substituteRole.set(null),
      }),
    );
    this.loads.add(
      this.api.listTeamMemberships(id).subscribe({
        next: (rows) => {
          const active = rows.filter(isActiveMembership);
          const list: PoolMember[] = active
            .filter((m, i) => active.findIndex((x) => x.principalId === m.principalId) === i)
            .map((m) => ({
              id: m.principalId,
              name:
                personLabel(m, this.i18n, { fallback: 'admin.teams.unknownMember' }),
            }));
          this.memberList.set(list.sort((a, b) => a.name.localeCompare(b.name)));
        },
        error: () => this.memberList.set([]),
      }),
    );
  }

  protected entryName(s: DelegationSubstitute): string {
    return s.substituteName || this.i18n.translate('admin.teams.unknownMember');
  }

  protected memberName(s: DelegationSubstitute): string | null {
    if (!s.memberId) return null;
    return s.memberName || this.memberList().find((m) => m.id === s.memberId)?.name || '—';
  }

  protected openAdd(): void {
    this.search.sync('');
    this.selected.set(null);
    this.candidates.set([]);
    this.memberId.set('');
    this.addError.set('');
    this.addOpen.set(true);
  }

  protected onSearch(q: string): void {
    if (this.selected() && q !== this.label(this.selected()!)) this.selected.set(null);
    this.search.set(q);
  }

  /** Without a name and an e-mail: "Ohne Namen", never the `sub`. */
  protected label(p: AdminPrincipal): string {
    return personLabel(p, this.i18n);
  }

  protected pick(p: AdminPrincipal): void {
    this.selected.set(p);
    this.search.sync(this.label(p));
    this.candidates.set([]);
  }

  /**
   * Add the chosen person to the pool (spec 003524, 003563). A person without a row gets a
   * membership of the substitute role from today on; the member of "Vertritt" joins the
   * members that the membership represents, and "alle" clears that list.
   */
  protected add(): void {
    const s = this.selected();
    const role = this.substituteRole();
    if (!s || !role || this.adding()) return;
    const member = this.memberId() ? (this.memberId() as Uuid) : null;
    const held = this.entries().filter((e) => e.substituteId === s.id);
    this.addError.set('');
    if (held.some((e) => e.memberId === null || e.memberId === member)) {
      this.addError.set(this.i18n.translate('admin.substitutes.duplicate'));
      return;
    }
    const represents = member ? [...held.flatMap((e) => (e.memberId ? [e.memberId] : [])), member] : [];
    const membership: Observable<Uuid> = held.length
      ? of(held[0].id)
      : this.api.addMembership(role, s.id, isoDay(new Date())).pipe(map((m) => m.id));
    this.adding.set(true);
    membership
      .pipe(
        switchMap((id) =>
          held.length || member ? this.api.setRepresents(id, represents) : of(null),
        ),
        switchMap(() => this.delegations.substitutes(this.teamId)),
      )
      .subscribe({
        next: (list) => {
          this.adding.set(false);
          this.addOpen.set(false);
          this.entries.set(list);
          this.toast.show(this.i18n.translate('admin.substitutes.added'), 'success');
        },
        error: (err: { status?: number }) => {
          this.adding.set(false);
          if (err.status !== 409 && err.status !== 422) {
            this.toast.show(this.i18n.translate('admin.substitutes.failed'), 'error');
            return;
          }
          this.addError.set(
            this.i18n.translate(
              err.status === 409 ? 'admin.substitutes.duplicate' : 'admin.substitutes.invalid',
            ),
          );
        },
      });
  }

  /**
   * Remove a row: the membership ends with its last row; before that, the member of the
   * row leaves the members that the membership represents.
   */
  protected remove(s: DelegationSubstitute): void {
    const key = rowKey(s);
    if (this.removing().has(key)) return;
    const rest = this.entries().filter((e) => e.id === s.id && rowKey(e) !== key);
    const write: Observable<unknown> = rest.length
      ? this.api.setRepresents(s.id, rest.flatMap((e) => (e.memberId ? [e.memberId] : [])))
      : this.api.removeMembership(s.id);
    this.removing.update((r) => new Set(r).add(key));
    write.subscribe({
      next: () => {
        this.done(key);
        this.entries.update((list) => list.filter((x) => rowKey(x) !== key));
        this.toast.show(this.i18n.translate('admin.substitutes.removed'), 'success');
      },
      error: () => {
        this.done(key);
        this.toast.show(this.i18n.translate('admin.substitutes.failed'), 'error');
      },
    });
  }

  private done(id: string): void {
    this.removing.update((r) => new Set([...r].filter((x) => x !== id)));
  }
}
