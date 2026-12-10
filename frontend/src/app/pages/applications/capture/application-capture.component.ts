import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormGroup, FormsModule } from '@angular/forms';
import { FormlyForm, type FormlyFieldConfig } from '@ngx-formly/core';
import { ApiClient } from '@core/api/api-client.service';
import type {
  ApplicantCandidate,
  ApplicationListItem,
  ApplicationType,
  EffectiveForm,
  OnBehalfApplication,
  ProblemDetail,
  Uuid,
} from '@core/api/models';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { toFormlySections } from '@shared/forms/formly-mapper';
import { applyServerErrors, clearServerErrors } from '@shared/forms/server-errors';
import { debounced } from '@shared/debounced';
import { type Observable, catchError, map, of, tap } from 'rxjs';
import {
  DatepickerComponent,
  FabComponent,
  revealFirstInvalid,
  IconComponent,
  InputComponent,
  LookupComponent,
  type LookupOption,
  type LookupSearch,
  NoteComponent,
  SectionComponent,
  SegmentedComponent,
  type SegmentedOption,
  SelectFieldComponent,
  type SelectOption,
  SkeletonComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import {
  DRAFT_FILES_STORAGE_KEY,
  DraftAttachmentsService,
} from '../../../features/apply/draft-attachments.service';
import { DraftFilesComponent } from '../../../features/apply/draft-files/draft-files.component';
import { PredecessorFieldComponent } from '../../../features/apply/predecessor-field/predecessor-field.component';
import { FormlyDraftFilesType } from '../../../features/apply/draft-files/formly-draft-files.type';
import { provideFormly } from '@shared/formly/formly.providers';
import { PaneFormHeadComponent } from '@shared/ui/pane-form/pane-form-head.component';
import { localToday } from '@shared/date-format';

/** Who the application is for: an account, or a new person without one. */
export type ApplicantMode = 'account' | 'guest';

/** The `sessionStorage` key of the draft files of the capture (not the wizard's). */
export const CAPTURE_FILES_KEY = 'ap.captureFiles';

/** The wait after the last key stroke before the applicant search asks the server. */
export const APPLICANT_SEARCH_DELAY_MS = 250;
/** The shortest search text; the server answers nothing for a shorter one. */
const APPLICANT_SEARCH_MIN = 2;

/** The oldest received date, in days before today; the server checks it again. */
export const RECEIVED_MAX_AGE_DAYS = 365;

/** The refusal codes of the capture route, as texts of this form. */
const ERROR_TEXTS: Record<string, TranslationKey> = {
  applicant_unavailable: 'applications.capture.error.applicantUnavailable',
  received_on_in_future: 'applications.capture.receivedFuture',
  received_on_too_old: 'applications.capture.receivedTooOld',
};

/** A plain e-mail check; the server validates the address again. */
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** The sections with every field of `fileKeys` in the first one drawn as draft files. */
function withDraftFiles(
  sections: readonly FormlyFieldConfig[],
  fileKeys: ReadonlySet<string>,
): FormlyFieldConfig[] {
  const [first, ...rest] = sections;
  if (!first?.fieldGroup) return [...sections];
  const fieldGroup = first.fieldGroup.map((field) =>
    typeof field.key === 'string' && fileKeys.has(field.key)
      ? { ...field, type: FormlyDraftFilesType, className: 'fe-full' }
      : field,
  );
  return [{ ...first, fieldGroup }, ...rest];
}

/**
 * "Antrag erfassen": capture an application on behalf of an applicant.
 *
 * The form has the pattern of "Buchung hinzufügen" (`booking-form`): a fixed head with
 * the title and the close button, a body of sections that scrolls with a fade, and a
 * floating submit (`app-fab`). Side by side it fills the detail pane
 * (`layout="pane"`); on a phone a bottom sheet holds it (`layout="sheet"`, the sheet
 * brings the head).
 *
 * Sections:
 * 1. Antragsteller:in: an account from the search (name or e-mail), or "Neue Person"
 *    with name and e-mail (a guest, who gets a personal access link).
 * 2. Antrag: the type, the received date (default today, never in the future) and the
 *    free-text "Eingang" (for example "per PDF").
 * 3. Angaben: the effective form of the type, in the grid and the look of the apply
 *    wizard, and the general files ("Anhänge"), uploaded as drafts like in the wizard.
 *
 * The server validates the data like a normal submission; a 422 goes onto the fields it
 * names. On success the component emits `created` with the new id.
 *
 * The component provides the field types of the form (`provideFormly`), so Formly is not
 * part of the initial bundle.
 */
@Component({
  selector: 'app-application-capture',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SectionComponent,
    LookupComponent,
    PaneFormHeadComponent,
    NoteComponent,
    FormsModule,
    FormlyForm,
    TranslatePipe,
    FabComponent,
    DatepickerComponent,
    IconComponent,
    InputComponent,
    SegmentedComponent,
    SelectFieldComponent,
    SkeletonComponent,
    DraftFilesComponent,
    PredecessorFieldComponent,
  ],
  providers: [
    provideFormly(),
    DraftAttachmentsService,
    { provide: DRAFT_FILES_STORAGE_KEY, useValue: CAPTURE_FILES_KEY },
  ],
  templateUrl: './application-capture.component.html',
  styleUrl: './application-capture.component.scss',
})
export class ApplicationCaptureComponent {
  private readonly api = inject(ApiClient);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly drafts = inject(DraftAttachmentsService);

  /**
   * `pane`: the detail pane side by side; `page`: the detail alone (one pane at a time,
   * the foot sticks to the viewport); `sheet`: the bottom sheet of a phone.
   */
  readonly layout = input<'pane' | 'page' | 'sheet'>('pane');
  /** The application types; the form offers the active ones. */
  readonly types = input<readonly ApplicationType[]>([]);

  readonly closed = output<void>();
  readonly created = output<Uuid>();

  readonly mode = signal<ApplicantMode>('account');
  /** The text of the last search of the account field. */
  readonly query = signal('');
  /** The accounts of the last search, to keep the whole chosen one. */
  readonly candidates = signal<readonly ApplicantCandidate[]>([]);
  readonly searching = signal(false);
  /**
   * The account search behind the lookup field of the kit (spec 003429), from two
   * characters on. The kit field waits and cancels an older search; a failed search has no
   * hits.
   */
  readonly applicantLookup: LookupSearch = (q) => {
    this.query.set(q);
    this.candidates.set([]);
    if (q.trim().length < APPLICANT_SEARCH_MIN) return of([]) as Observable<readonly LookupOption[]>;
    this.searching.set(true);
    return this.api.searchOnBehalfApplicants(q).pipe(
      catchError(() => of([] as ApplicantCandidate[])),
      tap((hits) => {
        this.candidates.set(hits);
        this.searching.set(false);
      }),
      map((hits) => hits.map((c) => ({ value: c.id, label: c.displayName || c.email || '', detail: c.displayName ? (c.email ?? undefined) : undefined }))),
    );
  };
  readonly picked = signal<ApplicantCandidate | null>(null);
  readonly guestName = signal('');
  readonly guestEmail = signal('');
  /**
   * The account that a typed guest e-mail belongs to. The form then switched to that
   * account and says so ("Zu dieser E-Mail gibt es ein Konto: <Name>").
   */
  readonly emailMatch = signal<ApplicantCandidate | null>(null);
  private emailSeq = 0;

  readonly typeId = signal('');
  /** The Vorgänger of a Folgeantrag: its fitting answers fill the form, the submit links it. */
  readonly predecessor = signal<{ readonly id: Uuid; readonly title: string } | null>(null);
  readonly effForm = signal<EffectiveForm | null>(null);
  readonly loadingForm = signal(false);
  readonly today = localToday();
  /** The oldest allowed received date. */
  readonly minReceived = localToday(daysAgo(RECEIVED_MAX_AGE_DAYS));
  readonly receivedOn = signal(this.today);
  readonly intake = signal('');
  readonly saving = signal(false);

  readonly fields = signal<FormlyFieldConfig[]>([]);
  form = this.trackedGroup();
  /** The Formly model (stable reference, see the apply wizard). */
  model: Record<string, unknown> = {};
  /** Counts the Formly changes, so `canSubmit` follows the validity of the form. */
  private readonly formTick = signal(0);

  protected readonly modeOptions = computed<SegmentedOption[]>(() => {
    this.i18n.uiLocale();
    return [
      { value: 'account', label: this.i18n.translate('applications.capture.mode.account') },
      { value: 'guest', label: this.i18n.translate('applications.capture.mode.guest') },
    ];
  });

  protected readonly typeOptions = computed<SelectOption[]>(() =>
    this.types()
      .filter((t) => t.active)
      .map((t) => ({ value: t.id, label: t.name })),
  );

  /** "Keine Treffer": a finished search of two or more characters without a hit. */
  protected readonly noHits = computed(
    () =>
      this.picked() === null &&
      !this.searching() &&
      this.query().trim().length >= APPLICANT_SEARCH_MIN &&
      this.candidates().length === 0,
  );

  protected readonly guestEmailError = computed(() => {
    const email = this.guestEmail().trim();
    return email && !EMAIL.test(email) ? 'applications.capture.emailInvalid' : null;
  });

  protected readonly futureDate = computed(() => this.receivedOn() > this.today);
  protected readonly tooOld = computed(() => {
    const d = this.receivedOn();
    return d !== '' && d < this.minReceived;
  });
  /** The error text of the received date, or null. */
  protected readonly receivedError = computed<TranslationKey | null>(() =>
    this.futureDate()
      ? 'applications.capture.receivedFuture'
      : this.tooOld()
        ? 'applications.capture.receivedTooOld'
        : null,
  );

  private readonly applicantReady = computed(() =>
    this.mode() === 'account'
      ? this.picked() !== null
      : this.guestName().trim() !== '' && EMAIL.test(this.guestEmail().trim()),
  );

  readonly canSubmit = computed(() => {
    this.formTick();
    return (
      this.applicantReady() &&
      this.effForm() !== null &&
      this.receivedOn() !== '' &&
      this.receivedError() === null &&
      this.form.valid &&
      !this.drafts.busy() &&
      !this.drafts.hasFailed()
    );
  });

  /** The chosen account as the value of the lookup field. */
  protected readonly pickedOption = computed<LookupOption | null>(() => {
    const p = this.picked();
    return p ? { value: p.id, label: candidateLabel(p) } : null;
  });

  setMode(value: string): void {
    this.mode.set(value === 'guest' ? 'guest' : 'account');
    this.emailMatch.set(null);
  }

  /** A choice or the × of the account field. */
  onChoice(option: LookupOption | null): void {
    const candidate = option ? this.candidates().find((c) => c.id === option.value) : undefined;
    if (candidate) this.pick(candidate);
    if (!option) this.clearPick();
  }

  pick(candidate: ApplicantCandidate): void {
    this.picked.set(candidate);
    this.candidates.set([]);
    this.query.set('');
  }

  clearPick(): void {
    this.picked.set(null);
    this.emailMatch.set(null);
    this.query.set('');
  }

  /**
   * The e-mail of a new person. When it belongs to an active account (compared without
   * case), the form switches to that account. The server
   * does the same.
   */
  onGuestEmail(value: string): void {
    this.guestEmail.set(value);
    this.lookUpEmail.cancel();
    const email = value.trim();
    this.emailSeq = this.emailSeq + 1;
    const seq = this.emailSeq;
    if (EMAIL.test(email)) this.lookUpEmail(email, seq);
  }

  /** After a pause: switch to the account that the typed e-mail belongs to. */
  private readonly lookUpEmail = debounced((email: string, seq: number) => {
    this.api.searchOnBehalfApplicants(email).subscribe({
      next: (hits) => {
        if (seq !== this.emailSeq || this.mode() !== 'guest') return;
        const match = hits.find((h) => h.email?.toLowerCase() === email.toLowerCase());
        if (!match) return;
        this.pick(match);
        this.emailMatch.set(match);
        this.mode.set('account');
      },
      error: () => undefined,
    });
  }, APPLICANT_SEARCH_DELAY_MS);

  /** "Neue Person": the search text moves into the name or the e-mail field. */
  useAsGuest(): void {
    const text = this.query().trim();
    if (EMAIL.test(text)) this.guestEmail.set(text);
    else this.guestName.set(text);
    this.mode.set('guest');
  }

  selectType(id: string): void {
    if (!id || id === this.typeId()) return;
    this.typeId.set(id);
    this.predecessor.set(null);
    this.loadingForm.set(true);
    this.api.effectiveForm(id).subscribe({
      next: (eff) => {
        this.model = {};
        this.effForm.set(eff);
        this.buildFields(eff);
        this.loadingForm.set(false);
      },
      error: () => {
        this.effForm.set(null);
        this.fields.set([]);
        this.loadingForm.set(false);
        this.toast.show(this.i18n.translate('apply.error.formLoad'), 'error');
      },
    });
  }

  /**
   * A Vorgänger is picked: its fitting answers replace the answers of the form, as in the
   * apply wizard. The fields are built again, because Formly reads the model only then.
   */
  choosePredecessor(item: ApplicationListItem): void {
    const title = item.title || this.i18n.translate('applications.predecessor.untitled');
    this.predecessor.set({ id: item.id, title });
    this.api.applicationPrefill(item.id).subscribe({
      next: (prefill) => {
        const eff = this.effForm();
        if (!eff || prefill.typeId !== this.typeId()) return;
        this.model = { ...this.model, ...prefill.data };
        this.buildFields(eff);
        this.toast.show(this.i18n.translate('applications.predecessor.prefilled'));
      },
      error: () => {
        this.predecessor.set(null);
        this.toast.show(this.i18n.translate('applications.predecessor.error'), 'error');
      },
    });
  }

  /** The fields of the form, as the wizard draws them; a `file` field takes drafts. */
  private buildFields(eff: EffectiveForm): void {
    const fileKeys = new Set(
      eff.sections
        .flatMap((s) => s.fields)
        .filter((f) => f.type === 'file')
        .map((f) => f.key),
    );
    void this.drafts.scopeToFields(fileKeys);
    const sections = toFormlySections(eff.sections, this.i18n.uiLocale(), {
      has_budget: eff.hasBudget,
    });
    this.form = this.trackedGroup();
    this.fields.set(withDraftFiles(sections, fileKeys));
  }

  /** A form group that tells `canSubmit` about every change of Formly. */
  private trackedGroup(): FormGroup {
    const form = new FormGroup({});
    form.statusChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.formTick.update((n) => n + 1));
    return form;
  }

  close(): void {
    void this.drafts.discard();
    this.closed.emit();
  }

  submit(event?: Event): void {
    event?.preventDefault();
    if (this.saving()) return;
    if (!this.canSubmit()) {
      this.form.markAllAsTouched();
      this.toast.show(this.i18n.translate('applications.capture.incomplete'), 'error');
      const root = event?.currentTarget instanceof HTMLElement ? event.currentTarget : null;
      setTimeout(() => revealFirstInvalid(root));
      return;
    }
    const ids = this.drafts.attachmentIds();
    const picked = this.mode() === 'account' ? this.picked() : null;
    const payload: OnBehalfApplication = {
      typeId: this.typeId(),
      data: { ...this.model },
      applicantPrincipalId: picked?.id ?? null,
      applicantName: picked ? null : this.guestName().trim(),
      applicantEmail: picked ? null : this.guestEmail().trim(),
      receivedOn: this.receivedOn(),
      intake: this.intake().trim() || null,
      lang: this.i18n.uiLocale(),
      attachmentIds: ids,
      draftToken: ids.length ? this.drafts.token() : null,
      predecessorId: this.predecessor()?.id ?? null,
    };
    this.saving.set(true);
    clearServerErrors(this.fields());
    this.api.createApplicationOnBehalf(payload).subscribe({
      next: (res) => {
        this.saving.set(false);
        this.drafts.clear();
        this.toast.show(this.i18n.translate('applications.capture.done'), 'success');
        this.created.emit(res.applicationId);
      },
      error: (err: { status?: number; error?: ProblemDetail | null }) => {
        this.saving.set(false);
        this.onError(err.status, err.error ?? null);
      },
    });
  }

  /**
   * A known refusal code gets its own text; a 422 with field errors goes onto the
   * fields; any other error is a toast with a generic text. The server `detail` is
   * English and technical, so the form never shows it.
   */
  private onError(status: number | undefined, problem: ProblemDetail | null): void {
    const known = problem?.code ? ERROR_TEXTS[problem.code] : undefined;
    if (known) {
      this.toast.show(this.i18n.translate(known), 'error');
      return;
    }
    if (status === 422) {
      this.drafts.markFailed(problem);
      const t = (key: TranslationKey) => this.i18n.translate(key);
      const errors = problem?.errors ?? [];
      if (errors.length && applyServerErrors(this.fields(), errors, t)) {
        this.toast.show(this.i18n.translate('apply.error.invalid'), 'error');
        return;
      }
    }
    this.toast.show(this.i18n.translate('applications.capture.error'), 'error');
  }
}

/** "Name · e-mail", or the one that exists. */
export function candidateLabel(c: ApplicantCandidate): string {
  return [c.displayName, c.email].filter(Boolean).join(' · ');
}

/** The date `days` before today, as a local `Date`. */
function daysAgo(days: number, now: Date = new Date()): Date {
  const d = new Date(now);
  d.setDate(d.getDate() - days);
  return d;
}
