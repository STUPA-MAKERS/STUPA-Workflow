import { pollRefusalMessage } from '../poll-refusal';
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
import { FormsModule } from '@angular/forms';
import { ApiClient } from '@core/api/api-client.service';
import type { Vote } from '@core/api/models';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  DatepickerComponent,
  DialogComponent,
  SegmentedComponent,
  type SegmentedOption,
  SelectFieldComponent,
  type SelectOption,
  TextareaComponent,
  TimeInputComponent,
  ToastService,
  DialogBodyDirective,
} from '@stupa-makers/ui-kit';
import { AdminOptionsService } from '../../../pages/admin/admin-options.service';
import { PollEditorComponent } from '../poll-editor/poll-editor.component';
import { type PollDraft, emptyPollDraft, localMoment, pollDraftValid, pollInOf } from '../poll.util';

/** The end of a poll lies at least this far ahead (the server checks it too). */
export const POLL_MIN_RUNTIME_MS = 60 * 60 * 1000;
/** The days of an Umlaufverfahren until the server tells its own number. */
export const CIRCULAR_MIN_DAYS = 3;
const DAY_MS = 24 * 60 * 60 * 1000;
/** What the dialog creates outside a meeting. */
type NewKind = 'poll' | 'circular';

/**
 * "Abstimmung anlegen" (`/voting`, the FAB): a poll or an Umlaufverfahren of a Team,
 * outside a meeting.
 *
 * An Umlaufverfahren takes the Team, the question and the end only: the server fixes
 * Ja/Nein/Enthaltung and the majority of the members, and the end lies at least
 * `minDays` days ahead (`GET /votes/circular-rules`).
 *
 * The person picks the Team (one where they hold `team.vote.run`; the admin any), the
 * question, the mode and the options (`app-poll-editor`), the end (date and time, at
 * least one hour ahead). Every poll is secret, so the dialog has no secrecy switch.
 * "Als Entwurf speichern" keeps it a draft, "Starten" opens it at once; the members with
 * `team.vote.cast` then get a mail.
 */
@Component({
  selector: 'app-new-poll-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DialogBodyDirective,
    ButtonComponent,
    DatepickerComponent,
    DialogComponent,
    FormsModule,
    PollEditorComponent,
    SegmentedComponent,
    SelectFieldComponent,
    TextareaComponent,
    TimeInputComponent,
    TranslatePipe,
  ],
  templateUrl: './new-poll-dialog.component.html',
  styleUrl: './new-poll-dialog.component.scss',
})
export class NewPollDialogComponent {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly options = inject(AdminOptionsService);

  readonly open = input(false);
  /** The Team to preselect, for example the active list filter. */
  readonly teamId = input('');
  readonly closed = output<void>();
  /** The server created the poll. */
  readonly created = output<Vote>();

  readonly kind = signal<NewKind>('poll');
  readonly circular = computed(() => this.kind() === 'circular');
  readonly kindOptions = computed<SegmentedOption[]>(() =>
    (['poll', 'circular'] as const).map((value) => ({
      value,
      label: this.i18n.translate(`meetings.vote.kind.${value}`),
    })),
  );
  /** `circularMinDays` of the server. */
  readonly minDays = signal(CIRCULAR_MIN_DAYS);
  readonly team = signal('');
  readonly question = signal('');
  readonly draft = signal<PollDraft>(emptyPollDraft());
  readonly endDate = signal('');
  readonly endTime = signal('');
  readonly submitting = signal(false);
  /** The running submit saves a draft: its button shows the spinner. */
  readonly savingDraft = signal(false);
  readonly teamOptions = signal<SelectOption[]>([]);
  private optionsLoaded = false;

  /** The end as an ISO moment, or `null`. */
  readonly closesAt = computed(() => localMoment(this.endDate(), this.endTime()));
  /** The end lies at least one hour ahead; that of an Umlaufverfahren `minDays` days. */
  readonly endOk = computed(() => {
    const at = this.closesAt();
    const ahead = this.circular() ? this.minDays() * DAY_MS : POLL_MIN_RUNTIME_MS;
    return !!at && new Date(at).getTime() >= Date.now() + ahead;
  });
  readonly canSubmit = computed(
    () =>
      !!this.team() &&
      !!this.question().trim() &&
      (this.circular() || pollDraftValid(this.draft())) &&
      this.endOk() &&
      !this.submitting(),
  );

  constructor() {
    effect(() => {
      if (this.open()) untracked(() => this.reset());
    });
  }

  setKind(value: string | null): void {
    if (value === 'poll' || value === 'circular') this.kind.set(value);
  }

  private reset(): void {
    this.kind.set('poll');
    this.api.circularRules().subscribe({
      next: (rules) => this.minDays.set(rules.minDays),
      error: () => {},
    });
    this.question.set('');
    this.draft.set(emptyPollDraft());
    this.endDate.set('');
    this.endTime.set('');
    this.submitting.set(false);
    this.savingDraft.set(false);
    this.team.set(this.teamId());
    if (this.optionsLoaded) this.keepKnownTeam();
    else this.loadOptions();
  }

  /** The Teams where the person may create a poll: `team.vote.run`, or the admin. */
  private loadOptions(): void {
    this.options.teamOptions().subscribe({
      next: (opts) => {
        this.teamOptions.set(
          opts.filter((o) => this.auth.canInTeam(String(o.value), 'team.vote.run')),
        );
        this.optionsLoaded = true;
        this.keepKnownTeam();
      },
      error: () => {
        this.teamOptions.set([]);
        this.optionsLoaded = true;
        this.keepKnownTeam();
      },
    });
  }

  /** A preselected Team is a choice only when the person may create a poll there; a
   *  single choice is preselected. */
  private keepKnownTeam(): void {
    const opts = this.teamOptions();
    const id = this.team();
    if (id && !opts.some((o) => o.value === id)) this.team.set('');
    if (!this.team() && opts.length === 1) this.team.set(String(opts[0]!.value));
  }

  cancel(): void {
    this.closed.emit();
  }

  /** "Starten" (`draft` false) or "Als Entwurf speichern" (`draft` true). */
  submit(draft: boolean): void {
    if (!this.canSubmit()) return;
    this.submitting.set(true);
    this.savingDraft.set(draft);
    const circular = this.circular();
    const head = {
      eligibleGroup: this.team(),
      question: this.question().trim(),
      closesAt: this.closesAt()!,
      draft,
    };
    const call = circular
      ? this.api.createCircular({ kind: 'circular', ...head })
      : this.api.createPoll({ kind: 'poll', ...head, ...pollInOf(this.draft()), secret: true });
    const started: TranslationKey = circular ? 'circular.toast.started' : 'poll.toast.started';
    call.subscribe({
      next: (vote) => {
        this.submitting.set(false);
        this.toast.show(this.i18n.translate(draft ? 'poll.toast.saved' : started), 'success');
        this.created.emit(vote);
      },
      error: (err: unknown) => {
        this.submitting.set(false);
        this.toast.show(
          pollRefusalMessage(err, (key, params) => this.i18n.translate(key, params)),
          'error',
        );
      },
    });
  }
}
