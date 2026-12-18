import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import type { Uuid } from '@core/api/models';
import { errorStatus, problemErrors } from '@core/api/problem';
import { type Team, type TeamMeetingSettings, TeamsApiService } from '@core/api/teams.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { i18nLabel } from '@shared/forms/i18n-text';
import { monthOptions } from '@shared/month-options';
import { ConfirmDialogComponent, type SelectOption, ToastService } from '@stupa-makers/ui-kit';
import {
  FormComponent,
  type FormValue,
  ScreenGroupDirective,
  type SettingsGroup,
  type SettingsNotice,
  SettingsScreenComponent,
  type SettingsState,
} from '@stupa-makers/ui-kit/screens';
import { type Observable, catchError, concat, forkJoin, last, map, of, switchMap } from 'rxjs';
import { AdminApiService } from '../../admin-api.service';
import type { TeamDefaults, TeamRole } from '../../admin.models';
import { BreadcrumbsComponent } from '../../../../layout/breadcrumbs.component';
import { teamCause } from './team-cause';
import { type TeamSettingsChoices, teamSettingsForm } from './team-settings.form';
import {
  createBody,
  hasChange,
  meetingsOn,
  parentChoices,
  parseRecipients,
  settingsBody,
  settingsOfDefaults,
  teamChange,
  teamValue,
} from './team-settings.util';

/** What the page read from the API. */
interface Loaded {
  /** `null` for a new team. */
  readonly team: Team | null;
  readonly teams: readonly Team[];
  readonly cdVariants: readonly SelectOption[];
  readonly roles: readonly TeamRole[] | null;
  readonly defaults: TeamDefaults | null;
}

/** What a refused save shows: the errors at their fields and the cause above the table. */
interface Refusal {
  readonly errors: Readonly<Record<string, string>>;
  readonly cause: string;
}

/**
 * What the page of a new team hands to the page of the made team when a later step of the
 * first save was refused: the typed values and the refusal. The key of the navigation state.
 */
interface CreateRest extends Refusal {
  readonly value: FormValue;
}
const CREATE_REST = 'teamCreateRest';

/**
 * The own page of a team in the Verwaltung (`/admin/teams/<id>`, spec 003598) and the page of
 * a new team (`/admin/teams/new`, spec 003599). One settings table with each setting of the
 * team; the settings of a team with `meetings` on show only while it is on. A save sends the
 * changed parts to the routes of `/api/teams`; a refused save names its cause and keeps the
 * typed values. An archived team shows its settings but does not change them (spec 003568).
 * The first save of a new team opens the page of the made team also when a later step of
 * the save was refused, with the typed values and the cause, so a second save changes the
 * made team and makes no second one.
 */
@Component({
  selector: 'app-team-settings',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    BreadcrumbsComponent,
    ConfirmDialogComponent,
    FormComponent,
    ScreenGroupDirective,
    SettingsScreenComponent,
    TranslatePipe,
  ],
  templateUrl: './team-settings.component.html',
})
export class TeamSettingsComponent {
  private readonly teamsApi = inject(TeamsApiService);
  private readonly admin = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  /** `null` on `/admin/teams/new`. */
  private readonly id: Uuid | null = inject(ActivatedRoute).snapshot.paramMap.get('id');
  /** The rest of a first save that made this team; the first read shows it once. */
  private readonly createRest = signal<CreateRest | null>(
    ((this.router.getCurrentNavigation()?.extras.state ?? {}) as Record<string, CreateRest>)[
      CREATE_REST
    ] ?? null,
  );

  private readonly loaded = signal<Loaded | null>(null);
  private readonly failure = signal<'notFound' | 'failed' | null>(null);
  private readonly start = signal<FormValue>({});
  protected readonly value = signal<FormValue>({});
  protected readonly errors = signal<Readonly<Record<string, string>>>({});
  protected readonly saving = signal(false);
  private readonly cause = signal<string | null>(null);
  /** The question before the protocols of the team go public; its text once it is known. */
  protected readonly publicAsk = signal<string | null>(null);

  protected readonly groups: readonly SettingsGroup[] = [{ key: 'form', rows: [] }];

  private readonly translate = (
    key: TranslationKey,
    params?: Record<string, string | number>,
  ): string => this.i18n.translate(key, params);

  protected readonly heading = computed(() => {
    const team = this.loaded()?.team;
    if (team) return team.name;
    return this.translate(this.id ? 'admin.teams.title' : 'admin.teams.new');
  });

  protected readonly locked = computed(() => !!this.loaded()?.team?.archived);

  protected readonly state = computed<SettingsState>(() => {
    switch (this.failure()) {
      case 'notFound':
        return {
          state: 'error',
          message: this.translate('admin.teams.notFound'),
          retry: () => this.load(),
        };
      case 'failed':
        return {
          state: 'error',
          message: this.translate('admin.teams.loadFailed'),
          retry: () => this.load(),
        };
      default:
        return this.loaded()
          ? { state: 'ready' }
          : { state: 'loading', skeleton: { variant: 'rows', count: 6 } };
    }
  });

  protected readonly notice = computed<SettingsNotice | null>(() => {
    const cause = this.cause();
    if (cause) return { kind: 'error', text: cause };
    return this.locked()
      ? { kind: 'warn', text: this.translate('admin.teams.archivedNote') }
      : null;
  });

  private readonly choices = computed<TeamSettingsChoices>(() => {
    const l = this.loaded();
    const parents = parentChoices(l?.teams ?? [], this.id).map((t) => ({
      value: t.id,
      label: t.name,
    }));
    return {
      parents,
      langs: this.i18n
        .locales()
        .map((code) => ({ value: code, label: this.i18n.languageName(code) })),
      cdVariants: l?.cdVariants ?? [],
      roles:
        l?.roles?.map((r) => ({
          value: r.id,
          label: i18nLabel(r.name, this.i18n.uiLocale(), r.key),
        })) ?? null,
      months: monthOptions(this.i18n.formatLocale()),
    };
  });

  protected readonly form = computed(() =>
    teamSettingsForm(
      this.value(),
      this.choices(),
      !!this.loaded()?.team?.isRoot,
      this.locked(),
      this.translate,
    ),
  );

  protected readonly dirty = computed(
    () => !this.locked() && (this.id === null || hasChange(teamChange(this.start(), this.value()))),
  );

  /** The team has a name; without one, the save waits (the field is required). */
  protected readonly named = computed(() => !!String(this.value()['name'] ?? '').trim());

  constructor() {
    this.load();
  }

  protected load(): void {
    this.failure.set(null);
    this.loaded.set(null);
    forkJoin({
      team: this.id ? this.teamsApi.detail(this.id).pipe(map((d) => d.team)) : of(null),
      teams: this.teamsApi.list(),
      cdVariants: this.admin
        .listCdVariantOptions()
        .pipe(map((v) => v.map((o) => ({ value: o.id, label: o.name })))),
      defaults: this.admin.getTeamDefaults().pipe(catchError(() => of(null))),
    })
      .pipe(
        switchMap((base) => {
          const team = base.team;
          if (!team?.features.includes('meetings')) {
            return of({
              ...base,
              roles: team ? [] : null,
              settings: null,
              recipients: [] as readonly string[],
            });
          }
          return forkJoin({
            roles: this.admin.listTeamRoles(team.id, { quiet: true }),
            settings: this.teamsApi.meetingSettings(team.id),
            recipients: this.teamsApi.mailRecipients(team.id).pipe(map((r) => r.recipients)),
          }).pipe(map((more) => ({ ...base, ...more })));
        }),
      )
      .subscribe({
        next: ({ settings, recipients, ...loaded }) => this.reset(loaded, settings, recipients),
        error: (err: unknown) => this.failure.set(errorStatus(err) === 404 ? 'notFound' : 'failed'),
      });
  }

  private reset(
    loaded: Loaded,
    settings: TeamMeetingSettings | null,
    recipients: readonly string[],
  ): void {
    const team = loaded.team;
    const root = loaded.teams.find((t) => t.isRoot);
    const value = teamValue(
      team ?? {
        name: '',
        parentId: root?.id ?? null,
        features: [],
        defaultLang: this.i18n.locales()[0] ?? 'de',
        cdVariantId: null,
      },
      settings ?? settingsOfDefaults(loaded.defaults),
      recipients,
    );
    const rest = this.createRest();
    this.createRest.set(null);
    this.loaded.set(loaded);
    this.start.set(value);
    this.value.set({ ...value, ...rest?.value });
    this.errors.set(rest?.errors ?? {});
    this.cause.set(rest?.cause ?? null);
  }

  /** A change of the form; the values of hidden fields stay, so a switch back keeps them. */
  protected change(next: FormValue): void {
    this.value.update((prev) => ({ ...prev, ...next }));
  }

  protected discard(): void {
    this.value.set(this.start());
    this.errors.set({});
    this.cause.set(null);
  }

  protected save(): void {
    if (this.saving() || this.locked() || !this.named()) return;
    const v = this.value();
    const goesPublic =
      meetingsOn(v) &&
      v['protocolsPublic'] === true &&
      !(meetingsOn(this.start()) && this.start()['protocolsPublic'] === true);
    if (goesPublic) this.askPublic(v);
    else this.send();
  }

  /** Ask before the protocols of the team go public, with the number that the switch publishes. */
  private askPublic(v: FormValue): void {
    const name = String(v['name'] ?? '').trim();
    const generic = this.translate('admin.teams.publicConfirm.generic', { name });
    if (!this.id || !meetingsOn(this.start())) {
      this.publicAsk.set(generic);
      return;
    }
    this.teamsApi.publicPreview(this.id).subscribe({
      next: (p) => {
        const count = this.translate('admin.teams.publicConfirm.count', { n: p.finalCount, name });
        const missing = p.missingCount
          ? ` ${this.translate('admin.teams.publicConfirm.missing', { n: p.missingCount })}`
          : '';
        this.publicAsk.set(count + missing);
      },
      error: () => this.publicAsk.set(generic),
    });
  }

  protected confirmPublic(): void {
    this.publicAsk.set(null);
    this.send();
  }

  private send(): void {
    this.saving.set(true);
    this.cause.set(null);
    this.errors.set({});
    if (this.id === null) this.create();
    else this.update(this.id);
  }

  /**
   * The first save of a new team: make it, then its meeting settings, then open its page
   * (spec 003599). Once the team is made, its page opens also when a later step was refused.
   */
  private create(): void {
    const v = this.value();
    this.teamsApi
      .create(createBody(v))
      .pipe(
        switchMap(({ team }) =>
          this.meetingParts(team.id, v, settingsBody(v), parseRecipients(v['mailRecipients'])).pipe(
            map(() => ({ team, rest: null })),
            catchError((err: unknown) =>
              of({ team, rest: { value: v, ...this.refusal(err) } satisfies CreateRest }),
            ),
          ),
        ),
      )
      .subscribe({
        next: ({ team, rest }) => {
          this.saving.set(false);
          this.toast.show(this.translate('admin.teams.toast.created'), 'success');
          void this.router.navigate(['/admin/teams', team.id], {
            replaceUrl: true,
            state: rest ? { [CREATE_REST]: rest } : undefined,
          });
        },
        error: (err: unknown) => this.refused(err),
      });
  }

  private update(id: Uuid): void {
    const v = this.value();
    const change = teamChange(this.start(), v);
    const turnedOn = meetingsOn(v) && !meetingsOn(this.start());
    const settings = turnedOn ? settingsBody(v) : change.settings;
    const recipients = turnedOn ? parseRecipients(v['mailRecipients']) : change.recipients;
    const team: Observable<unknown> = Object.keys(change.team).length
      ? this.teamsApi.patch(id, change.team)
      : of(null);
    team.pipe(switchMap(() => this.meetingParts(id, v, settings, recipients))).subscribe({
      next: () => {
        this.saving.set(false);
        this.toast.show(this.translate('admin.teams.toast.updated'), 'success');
        this.load();
      },
      error: (err: unknown) => this.refused(err),
    });
  }

  /** The meeting settings and the extra recipients, one after the other, when meetings is on. */
  private meetingParts(
    id: Uuid,
    v: FormValue,
    settings: Partial<TeamMeetingSettings> | null,
    recipients: readonly string[] | null,
  ): Observable<unknown> {
    if (!meetingsOn(v)) return of(null);
    const keep = !!recipients && (recipients.length > 0 || (!!this.id && meetingsOn(this.start())));
    const steps: readonly Observable<unknown>[] = [
      ...(settings && Object.keys(settings).length
        ? [this.teamsApi.patchMeetingSettings(id, settings)]
        : []),
      ...(keep && recipients ? [this.teamsApi.saveMailRecipients(id, { recipients })] : []),
    ];
    return steps.length ? concat(...steps).pipe(last()) : of(null);
  }

  /** A refused save: the field errors at their fields and the cause above the table. */
  private refusal(err: unknown): Refusal {
    return {
      errors: Object.fromEntries(
        problemErrors(err).map((p) => [p.field.replace(/^.*\./u, ''), p.msg]),
      ),
      cause: teamCause(err, this.translate, 'admin.teams.toast.failed'),
    };
  }

  private refused(err: unknown): void {
    const { errors, cause } = this.refusal(err);
    this.saving.set(false);
    this.errors.set(errors);
    this.cause.set(cause);
  }
}
