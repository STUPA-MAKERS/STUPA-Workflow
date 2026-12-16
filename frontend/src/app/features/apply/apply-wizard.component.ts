import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  TemplateRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { catchError, filter, of, startWith } from 'rxjs';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, NavigationEnd, Router } from '@angular/router';
import { FormlyForm, type FormlyFieldConfig } from '@ngx-formly/core';
import { ApiClient } from '@core/api/api-client.service';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type {
  ApplicationListItem,
  ApplicationType,
  ApplicationTypeGroup,
  EffectiveForm,
  FormFieldDef,
  NewApplication,
  ProblemDetail,
  Uuid,
} from '@core/api/models';
import { AnswerViewComponent } from '@shared/forms/answer-view/answer-view.component';
import { resolveI18n } from '@shared/forms/i18n-text';
import { toFormlyFields, toFormlySections } from '@shared/forms/formly-mapper';
import { fillHint, hintText } from '@shared/forms/form-hints';
import { applyServerErrors, clearServerErrors } from '@shared/forms/server-errors';
import { brokenRules } from '@shared/forms/form-rules';
import { renderMarkdown } from '../meetings/meetings.util';
import {
  ButtonComponent,
  ButtonGroupComponent,
  ConfirmDialogComponent,
  EmptyStateComponent,
  FieldGroupComponent,
  FieldRowComponent,
  revealFirstInvalid,
  IconComponent,
  InputComponent,
  ListDetailBarComponent,
  ListDetailNav,
  ListDetailNavDirective,
  MEDIA,
  NoteComponent,
  mediaQuery,
  PageFrame,
  SectionComponent,
  SkeletonComponent,
  type Step,
  StepperComponent,
  ToastService,
} from '@stupa-makers/ui-kit';
import { AltchaComponent } from './altcha.component';
import { DraftAttachmentsService } from './draft-attachments.service';
import { DraftFilesComponent } from './draft-files/draft-files.component';
import { FormlyDraftFilesType } from './draft-files/formly-draft-files.type';
import { provideFormly } from '@shared/formly/formly.providers';
import { PredecessorFieldComponent } from './predecessor-field/predecessor-field.component';

/** The steps of the wizard. `contact` drops out for a signed-in user without PII fields. */
export type StepKey = 'type' | 'details' | 'contact' | 'review';

/** The autosave of one application type (`sessionStorage`, this tab). */
/** One block of step 1: a group, or the types without a group (spec 001181, 001182). */
interface TypeBlock {
  readonly id: string;
  /** The heading; empty for the one list of a step without groups. */
  readonly heading: string;
  /** The rendered Markdown text of the group; empty without a text. */
  readonly html: string;
  readonly types: readonly ApplicationType[];
}

interface StoredAnswers {
  readonly v: 1;
  readonly model: Readonly<Record<string, unknown>>;
  readonly step: StepKey;
}

/** The key prefix of the autosave per application type. */
export const DRAFT_PREFIX = 'ap.draft.';
/** The key of the application type of the last autosave. */
export const DRAFT_LAST_TYPE = 'ap.draft.lastType';
/** The wait after the last change before the autosave writes. */
const AUTOSAVE_DELAY_MS = 400;

const STEP_TITLE: Record<StepKey, TranslationKey> = {
  type: 'apply.type.title',
  details: 'apply.details.title',
  contact: 'apply.contact.title',
  review: 'apply.review.title',
};

const STEP_LABEL: Record<StepKey, TranslationKey> = {
  type: 'apply.steps.type',
  details: 'apply.steps.details',
  contact: 'apply.steps.contact',
  review: 'apply.steps.review',
};

/**
 * Public application wizard.
 *
 * Layout: at the start a column with the title, the purpose, the vertical stepper (done
 * steps take a click back) and the autosave note; beside it the sheet "Schritt n von N ·
 * <Typ>" with the step and a bar with "Entwurf verwerfen", "Zurück" and "Weiter" or
 * "Antrag anlegen". On a phone the column keeps only the title; the sheet header names
 * the step.
 *
 * Steps:
 * 1. Antragsart: the active types by group, each group with its heading and its text
 *    (spec 001181, 001182); the types without a group last under "Weitere Anträge".
 * 2. Angaben: every section of the effective form in one grid (`toFormlySections`),
 *    without the PII fields. A `file` field uploads its files as drafts; the block
 *    "Anhänge" below takes any other file (`DraftAttachmentsService`).
 * 3. Kontakt: e-mail and name of a guest, plus the PII fields of the form (for example
 *    the IBAN). A signed-in user sees the account instead; without PII fields the step
 *    drops out.
 * 4. Prüfen & absenden: the answers (`app-answer-view`), the contact, the files, and the
 *    ALTCHA of a guest.
 *
 * All forms stay in the page (only the current one shows), so the submit checks every
 * field even after a restore jumped over a step.
 *
 * Autosave: the answers go into `sessionStorage` per type (this tab only, as before
 * the redesign), WITHOUT the contact step, the PII fields and the file fields. A
 * storage that throws only ends the autosave. The submit and "Entwurf verwerfen" clear
 * the autosave of every type. The draft token of the files also stays in
 * `sessionStorage` (see the service). The values of the file fields come back from
 * the draft files, which survive a reload in the same tab.
 *
 * A type switch keeps the general files ("Anhänge") but deletes the files of the file
 * fields that the new form does not have: the server would bind them with a field
 * reference that the new form does not know.
 *
 * Every form step stays in the page, so the submit checks all fields.
 *
 * The component provides the field types of the form (`provideFormly`), so Formly is not
 * part of the initial bundle.
 */
@Component({
  selector: 'app-apply-wizard',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    NgTemplateOutlet,
    NoteComponent,
    SectionComponent,
    ConfirmDialogComponent,
    EmptyStateComponent,
    SkeletonComponent,
    ReactiveFormsModule,
    FormlyForm,
    AnswerViewComponent,
    FieldGroupComponent,
    FieldRowComponent,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    InputComponent,
    StepperComponent,
    AltchaComponent,
    DraftFilesComponent,
    PredecessorFieldComponent,
    ListDetailBarComponent,
    ListDetailNavDirective,
    TranslatePipe,
  ],
  providers: [
    DraftAttachmentsService,
    provideFormly(),
  ],
  templateUrl: './apply-wizard.component.html',
  styleUrl: './apply-wizard.component.scss',
  host: { '[class.wz--fill]': '!phone()' },
})
export class ApplyWizardComponent {
  private readonly api = inject(ApiClient);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly hostEl = inject<ElementRef<HTMLElement>>(ElementRef);
  protected readonly drafts = inject(DraftAttachmentsService);
  protected readonly phone = mediaQuery(MEDIA.phone);

  /** The arrow of the phone bar: out of the wizard to the home page. */
  protected leave(): void {
    void this.router.navigateByUrl('/');
  }

  /**
   * True when a principal is logged in. The account then gives the identity: no e-mail
   * field and no ALTCHA.
   */
  protected readonly loggedIn = this.auth.isAuthenticated;
  /**
   * The bar of a detail with the arrow back, on a phone in the signed-in frame. The public
   * frame has its own bar at the top (logo, help, language), so a second bar below it would
   * stack two bars; there the title stays in the page.
   */
  protected readonly bar = computed(() => this.phone() && this.loggedIn());
  private readonly barNav = viewChild(ListDetailNavDirective, { read: ListDetailNav });
  private readonly discardButton = viewChild.required<TemplateRef<unknown>>('discardButton');

  readonly types = signal<ApplicationType[]>([]);
  /** The groups of step 1 in their order (spec 001181). A failed load shows one list. */
  readonly groups = toSignal(
    this.api.applicationTypeGroups().pipe(catchError(() => of<ApplicationTypeGroup[]>([]))),
    { initialValue: [] as ApplicationTypeGroup[] },
  );
  readonly typeId = signal<Uuid | null>(null);
  readonly effForm = signal<EffectiveForm | null>(null);
  readonly activeIndex = signal(0);
  readonly loadingForm = signal(false);
  readonly submitting = signal(false);
  readonly altchaSolution = signal<string | null>(null);
  /** Whether an anonymous submission needs an Altcha solution (false ⇒ Altcha off). */
  readonly altchaRequired = signal(true);
  /** The confirmation of "Entwurf verwerfen" is open. */
  readonly confirmDiscard = signal(false);
  /** The autosave wrote at least once (the note shows). */
  readonly saved = signal(false);
  /** Counts the failed submits: a new value draws a new ALTCHA widget. */
  readonly altchaRound = signal(0);
  /**
   * The Vorgänger of a Folgeantrag, picked on the type step by a signed-in user. The
   * pick fills the form with the fitting answers of the Vorgänger; the submit links it.
   */
  readonly predecessor = signal<{ readonly id: Uuid; readonly title: string } | null>(null);

  /**
   * Shared Formly model of all steps.
   *
   * Formly needs a stable object reference for `[model]`, so it writes each answer into
   * the same object. A plain field would therefore stay invisible to the signal graph.
   * The signal keeps the reference but reports every write: `equal` always says "not
   * equal", so {@link touchModel} notifies its readers although the object is the same
   * one.
   */
  private readonly modelSignal = signal<Record<string, unknown>>({}, { equal: () => false });

  /** Shared Formly model of all steps (stable reference). */
  get model(): Record<string, unknown> {
    return this.modelSignal();
  }
  set model(next: Record<string, unknown>) {
    this.modelSignal.set(next);
  }

  /** The model as a signal, for the review. */
  protected readonly answers = computed(() => ({ ...this.modelSignal() }));

  readonly contactForm = new FormGroup({
    email: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required, Validators.email],
    }),
    name: new FormControl('', { nonNullable: true }),
  });

  /** The Formly fields of the step "Angaben" and of the PII part of "Kontakt". */
  readonly detailsFields = signal<FormlyFieldConfig[]>([]);
  readonly piiFields = signal<FormlyFieldConfig[]>([]);
  detailsForm = this.trackedGroup();
  piiForm = this.trackedGroup();

  /** The PII fields of the form: they belong to "Kontakt" and stay out of the autosave. */
  private readonly piiDefs = computed<FormFieldDef[]>(() =>
    (this.effForm()?.sections ?? []).flatMap((s) =>
      s.fields.filter((f) => f.isPII && f.type !== 'section' && f.type !== 'markdown'),
    ),
  );
  /**
   * The fields of "Kontakt": the PII fields, plus the display texts of their sections
   * (for example "Die Auszahlung geht an dieses Konto." above the IBAN), in form order.
   */
  private readonly contactDefs = computed<FormFieldDef[]>(() => {
    const pii = new Set(this.piiDefs().map((f) => f.key));
    return (this.effForm()?.sections ?? []).flatMap((s) =>
      s.fields.some((f) => pii.has(f.key))
        ? s.fields.filter((f) => pii.has(f.key) || f.type === 'markdown')
        : [],
    );
  });
  /** The `file` fields: their values are draft ids of this tab, not for the autosave. */
  private readonly fileKeys = computed<ReadonlySet<string>>(
    () =>
      new Set(
        (this.effForm()?.sections ?? [])
          .flatMap((s) => s.fields)
          .filter((f) => f.type === 'file')
          .map((f) => f.key),
      ),
  );

  /** The keys of the `positions` fields. */
  private readonly positionKeys = computed<ReadonlySet<string>>(
    () => new Set(this.allFields().filter((f) => f.type === 'positions').map((f) => f.key)),
  );
  /**
   * The question before a submit without a file (spec 001731): the hints `noFileTitle` and
   * `noFileBody` of the first `positions` field that has one of them (spec 003010). Without
   * both texts the form asks nothing. The placeholders read the answers at the submit.
   */
  protected readonly noFileHint = signal<{ readonly title: string; readonly body: string } | null>(null);
  /** The texts of the question without a file, filled in with the answers, or null. */
  private noFileQuestion(): { readonly title: string; readonly body: string } | null {
    const fields = this.allFields();
    const lang = this.i18n.uiLocale();
    const locale = this.i18n.formatLocale();
    const found = fields
      .filter((f) => f.type === 'positions')
      .map((f) => ({
        title: hintText(f.validation?.hints, 'noFileTitle', lang),
        body: hintText(f.validation?.hints, 'noFileBody', lang),
      }))
      .find((h) => h.title !== '' || h.body !== '');
    return found
      ? {
          title: fillHint(found.title, fields, this.model, locale),
          body: fillHint(found.body, fields, this.model, locale),
        }
      : null;
  }

  /** Every field of the form, in form order. */
  private readonly allFields = computed<readonly FormFieldDef[]>(() =>
    (this.effForm()?.sections ?? []).flatMap((s) => s.fields),
  );

  /**
   * The messages of the rules that the answers break (spec 001670, 001671), in the UI
   * language: a `block` rule stops the submit, a `warn` rule only shows.
   */
  readonly ruleMessages = computed(() => {
    const rules = this.effForm()?.rules ?? [];
    const lang = this.i18n.uiLocale();
    const broken = brokenRules(rules, this.allFields(), this.modelSignal()).map((i) => rules[i]);
    const text = (severity: 'block' | 'warn') =>
      broken.filter((r) => r.severity === severity).map((r) => resolveI18n(r.message, lang));
    return { block: text('block'), warn: text('warn') };
  });

  /** The Antragsart needs a file, and the draft has none (spec 001732). */
  readonly fileMissing = computed(
    () => !!this.effForm()?.attachmentRequired && this.drafts.count() === 0,
  );

  /** The warning before a submit without a file is open (spec 001731). */
  readonly confirmNoFile = signal(false);

  /** The steps in order. */
  readonly stepKeys = computed<StepKey[]>(() => {
    const contact = !this.loggedIn() || this.piiDefs().length > 0;
    return contact ? ['type', 'details', 'contact', 'review'] : ['type', 'details', 'review'];
  });

  readonly currentStep = computed<StepKey>(
    () => this.stepKeys()[this.activeIndex()] ?? 'review',
  );

  private readonly typeName = computed(
    () => this.types().find((t) => t.id === this.typeId())?.name ?? '',
  );

  /** The steps of the stepper: label and the second line. */
  readonly steps = computed<Step[]>(() => {
    this.i18n.uiLocale();
    return this.stepKeys().map((key) => ({
      label: this.i18n.translate(STEP_LABEL[key]),
      hint: this.stepHint(key),
    }));
  });

  /** "Schritt 2 von 4 · Förderantrag". */
  readonly stepLine = computed(() => {
    const line = this.i18n.translate('apply.stepOf', {
      n: this.activeIndex() + 1,
      total: this.stepKeys().length,
    });
    const type = this.activeIndex() > 0 ? this.typeName() : '';
    return type ? `${line} · ${type}` : line;
  });

  readonly stepTitle = computed(() => this.i18n.translate(STEP_TITLE[this.currentStep()]));

  /** The account in the step "Kontakt" of a signed-in user. */
  readonly account = computed(() => {
    const p = this.auth.principal();
    return { name: this.auth.displayName(), email: p?.email ?? '' };
  });

  /** The e-mail of the review: the account or the contact field. */
  readonly reviewEmail = computed(() =>
    this.loggedIn() ? this.account().email || this.account().name : this.contactForm.controls.email.value,
  );

  /** The context of `visibleIf` and `compute`, as on the server. */
  readonly formContext = computed(() => ({ has_budget: this.effForm()?.hasBudget ?? false }));

  /**
   * The blocks of step 1 (spec 001181, 001182): each group with an offered type, with its
   * heading and its rendered text, then the types without a group under "Weitere Anträge".
   * Without a shown group there is one block without a heading. The server sends the types
   * in this order, so a block keeps it.
   */
  readonly typeBlocks = computed<readonly TypeBlock[]>(() => {
    const types = this.types();
    const groups = this.groups();
    const known = new Set(groups.map((g) => g.id));
    const blocks: readonly TypeBlock[] = groups
      .map((g) => ({
        id: g.id,
        heading: g.name,
        html: g.text.trim() ? renderMarkdown(g.text) : '',
        types: types.filter((t) => t.groupId === g.id),
      }))
      .filter((b) => b.types.length > 0);
    const rest = types.filter((t) => !t.groupId || !known.has(t.groupId));
    const other: TypeBlock = {
      id: 'other',
      heading: blocks.length ? this.i18n.translate('apply.type.other') : '',
      html: '',
      types: rest,
    };
    return rest.length ? [...blocks, other] : blocks;
  });

  readonly canSubmit = computed(() => {
    this.modelSignal();
    return (
      (this.loggedIn() || !this.altchaRequired() || this.altchaSolution() !== null) &&
      (this.loggedIn() || this.contactForm.valid) &&
      this.detailsForm.valid &&
      this.piiForm.valid &&
      !this.drafts.busy() &&
      !this.drafts.hasFailed() &&
      this.ruleMessages().block.length === 0 &&
      !this.fileMissing()
    );
  });

  private autosaveTimer: ReturnType<typeof setTimeout> | null = null;
  /** The type segment of the URL (`/apply/<key>`, the child route `:type`). */
  private urlType: string | null = null;
  /** The type of an old link (`/apply?type=<id>`, spec 001173). */
  private oldUrlType: string | null = null;
  /** The list of types is loaded, so the URL can be matched. */
  private typesLoaded = false;

  constructor() {
    this.fillWindow();
    this.auth.ensureLoaded().subscribe();
    this.router.events
      .pipe(
        filter((e) => e instanceof NavigationEnd),
        startWith(null),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(() => {
        const snap = this.route.snapshot;
        const type = snap.firstChild?.paramMap.get('type') ?? null;
        const oldType = snap.queryParamMap.get('type');
        if (type === this.urlType && oldType === this.oldUrlType) return;
        this.urlType = type;
        this.oldUrlType = oldType;
        if (this.typesLoaded) this.openFromUrl(false);
      });
    this.api.applicationTypes().subscribe({
      next: (t) => {
        this.types.set(t.filter((x) => x.active && x.usable !== false));
        this.typesLoaded = true;
        this.openFromUrl(true);
      },
      error: () => this.toast.show(this.i18n.translate('apply.error.typesLoad'), 'error'),
    });
    this.contactForm.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.touchModel());

    effect(() => {
      this.modelSignal();
      this.activeIndex();
      untracked(() => this.scheduleAutosave());
    });
    // On a phone "Entwurf verwerfen" is an action of the bar at the top
    // (spec github.com/STUPA-MAKERS/ui-kit:003801).
    effect((onCleanup) => {
      const nav = this.barNav();
      if (!nav || !this.effForm()) return;
      const client = { actions: this.discardButton() };
      nav.register(client);
      onCleanup(() => nav.unregister(client));
    });
    this.destroyRef.onDestroy(() => {
      if (this.autosaveTimer) clearTimeout(this.autosaveTimer);
    });
  }

  selectType(id: Uuid, pastTypeStep = false): void {
    if (this.typeId() === id) return;
    this.typeId.set(id);
    this.predecessor.set(null);
    this.loadForm(id, pastTypeStep);
  }

  /** The segment of a type in the apply URL: its key (spec 001170), else its id. */
  private slugOf(id: Uuid | null): string | null {
    const type = this.types().find((t) => t.id === id);
    return type ? (type.key ?? type.id) : null;
  }

  /** The active type that a URL segment names, by key or by id. */
  private typeBySlug(slug: string): ApplicationType | undefined {
    return this.types().find((t) => t.key === slug || t.id === slug);
  }

  /**
   * Bring the wizard to the URL (spec 001170, 001171, 001173).
   *
   * - `/apply/<key>`: that type, past the type step. An unknown key goes back to `/apply`
   *   with a toast.
   * - `/apply?type=<id>` (old link): replaced by `/apply/<key>`.
   * - `/apply`: the type step. On the first open the type of the last autosave of this
   *   tab comes back; when its autosave is past the type step, the URL gets its key.
   *
   * The browser buttons change only the URL, so the step follows it here when the type in
   * the URL changes (a navigation to the same URL changes nothing): back to
   * `/apply` shows the type step with the type still chosen, forward shows the details.
   */
  private openFromUrl(first: boolean): void {
    const slug = this.urlType;
    if (!slug && this.oldUrlType) {
      const old = this.typeBySlug(this.oldUrlType);
      this.navigateToType(old?.key ?? old?.id ?? null, true);
      if (!old) this.toast.show(this.i18n.translate('apply.error.typeUnknown'), 'error');
      return;
    }
    if (!slug) {
      if (first) {
        const last = readStorage(DRAFT_LAST_TYPE);
        if (last && this.typeBySlug(last)?.id === last) this.selectType(last);
      } else if (this.activeIndex() > 0) {
        this.activeIndex.set(0);
      }
      return;
    }
    const type = this.typeBySlug(slug);
    if (!type) {
      this.unknownType(slug);
      return;
    }
    if (this.typeId() !== type.id) this.selectType(type.id, true);
    else if (this.activeIndex() === 0 && this.effForm()) this.goTo(1);
  }

  /**
   * A key that names no type of the list. A visitor signs in first and comes back to the
   * link (spec 003452); a signed-in person gets the type step and a toast (spec 001171).
   */
  private unknownType(slug: string): void {
    this.auth
      .ensureLoaded()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe((principal) => {
        if (!principal && !this.auth.loginJustFailed()) {
          this.auth.login(`/apply/${encodeURIComponent(slug)}`);
          return;
        }
        this.toast.show(this.i18n.translate('apply.error.typeUnknown'), 'error');
        this.activeIndex.set(0);
        this.navigateToType(null, true);
      });
  }

  /** Go to `/apply/<slug>`, or to `/apply` without a slug. */
  private navigateToType(slug: string | null, replaceUrl: boolean): void {
    void this.router.navigate(slug ? ['/apply', slug] : ['/apply'], { replaceUrl });
  }

  /**
   * A Vorgänger is picked: its fitting answers replace the answers of the form (the server
   * leaves out files, the fields that the form lost and the values that no longer fit).
   * The fields are built again, because Formly reads the model only when it builds them.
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
        this.syncFileFields();
        this.toast.show(this.i18n.translate('applications.predecessor.prefilled'));
      },
      error: () => {
        this.predecessor.set(null);
        this.toast.show(this.i18n.translate('applications.predecessor.error'), 'error');
      },
    });
  }

  /** The Vorgänger goes; the answers stay, so the user keeps what was already changed. */
  clearPredecessor(): void {
    this.predecessor.set(null);
  }

  /**
   * Load the form of a type and restore its autosave. `pastTypeStep` (the URL names the
   * type) opens at least the first step after the type step. An autosave past the type
   * step on `/apply` puts the key into the URL, because every step after the type step
   * has the URL `/apply/<key>` (spec 001170).
   */
  private loadForm(id: Uuid, pastTypeStep = false): void {
    this.loadingForm.set(true);
    this.api.effectiveForm(id).subscribe({
      next: (eff) => {
        if (this.typeId() !== id) return;
        this.model = {};
        this.effForm.set(eff);
        this.buildFields(eff);
        this.restoreDraft(id);
        this.syncFileFields();
        this.loadingForm.set(false);
        if (pastTypeStep && this.activeIndex() === 0) this.activeIndex.set(1);
        else if (!pastTypeStep && !this.urlType && this.activeIndex() > 0) {
          this.navigateToType(this.slugOf(id), true);
        }
      },
      error: () => {
        this.loadingForm.set(false);
        this.toast.show(this.i18n.translate('apply.error.formLoad'), 'error');
      },
    });
  }

  /**
   * Match the draft files to the file fields of the current form. The files of a field
   * that the form does not have go (a type switch); each file field gets the ids of its
   * files as value, because the autosave leaves them out.
   */
  private syncFileFields(): void {
    const keys = this.fileKeys();
    void this.drafts.scopeToFields(new Set([...keys, ...this.positionKeys()]));
    for (const key of keys) {
      const ids = this.drafts
        .filesOf(key)
        .filter((f) => !f.failed)
        .map((f) => f.id);
      if (ids.length) this.model[key] = ids;
    }
    this.touchModel();
  }

  /** Build the fields of "Angaben" and of the PII part of "Kontakt". */
  private buildFields(eff: EffectiveForm): void {
    const lang = this.i18n.uiLocale();
    const ctx = this.formContext();
    const contact = this.contactDefs();
    const details = toFormlySections(eff.sections, lang, ctx, {
      omitKeys: contact.map((f) => f.key),
    });
    const files = this.fileKeys();
    for (const field of details[0]?.fieldGroup ?? []) {
      if (typeof field.key === 'string' && files.has(field.key)) {
        field.type = FormlyDraftFilesType;
        field.className = 'fe-full';
      }
    }
    this.detailsFields.set(details);
    this.piiFields.set(
      contact.length
        ? [
            {
              fieldGroupClassName: 'fe-grid',
              fieldGroup: toFormlyFields(contact, lang, ctx).map((f, i) => ({
                ...f,
                className: contact[i].type === 'markdown' ? 'fe-full' : 'fe-half',
              })),
            },
          ]
        : [],
    );
    this.detailsForm = this.trackedGroup();
    this.piiForm = this.trackedGroup();
  }

  /**
   * A form group that reports every answer to the signal graph.
   *
   * Formly writes the value into {@link model} from the subscription of the single
   * control. Angular emits the value of the control before the value of the group, so
   * the model already holds the new answer when this handler runs.
   */
  private trackedGroup(): FormGroup {
    const form = new FormGroup({});
    form.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.touchModel());
    return form;
  }

  /** Tell the readers of {@link model} that Formly changed the object. */
  private touchModel(): void {
    this.modelSignal.update((m) => m);
  }

  /** The step is complete; else it shows its errors and gives false. */
  private checkStep(step: StepKey): boolean {
    switch (step) {
      case 'type':
        return this.effForm() !== null;
      case 'details':
        if (this.drafts.busy()) {
          this.toast.show(this.i18n.translate('apply.files.wait'));
          return false;
        }
        return this.checkForm(this.detailsForm);
      case 'contact':
        if (!this.loggedIn() && this.contactForm.invalid) {
          this.contactForm.markAllAsTouched();
          this.revealError();
          return false;
        }
        return this.checkForm(this.piiForm);
      default:
        return true;
    }
  }

  private checkForm(form: FormGroup): boolean {
    if (form.valid) return true;
    form.markAllAsTouched();
    this.toast.show(this.i18n.translate('apply.error.invalid'), 'error');
    this.revealError();
    return false;
  }

  /** "Weiter". From the type step, the URL gets the key of the type (spec 001170). */
  next(): void {
    const from = this.currentStep();
    if (!this.checkStep(from)) return;
    this.goTo(Math.min(this.activeIndex() + 1, this.stepKeys().length - 1));
    if (from === 'type') this.navigateToType(this.slugOf(this.typeId()), false);
  }

  prev(): void {
    this.toStep(Math.max(this.activeIndex() - 1, 0));
  }

  /** A click on a done step of the stepper. */
  goToStep(index: number): void {
    if (index < this.activeIndex()) this.toStep(index);
  }

  /** Go back to a step; the type step has the URL `/apply` (spec 001170). */
  private toStep(index: number): void {
    this.goTo(index);
    if (index === 0) this.navigateToType(null, false);
  }

  private goTo(index: number): void {
    this.activeIndex.set(index);
    window.scrollTo({ top: 0 });
    this.hostEl.nativeElement.querySelector('.wz__body')?.scrollTo?.({ top: 0 });
  }

  /** On a desktop the page is one window high, and only the body of the step scrolls (spec 003497). */
  private fillWindow(): void {
    const frame = inject(PageFrame);
    effect(() => {
      const fill = !this.phone();
      untracked(() => frame.fill.set(fill));
    });
    this.destroyRef.onDestroy(() => frame.fill.set(false));
  }

  onAltchaSolved(solution: string): void {
    this.altchaSolution.set(solution);
  }

  /** Altcha is disabled server-side (404) → require no solution. */
  onAltchaUnavailable(): void {
    this.altchaRequired.set(false);
  }

  /**
   * A signed-in applicant sends no identity and no ALTCHA solution, because the backend derives
   * them from the account. A solution is good for one request, so the next submit needs a new one.
   */
  submit(withoutFile = false): void {
    if (!this.canSubmit() || this.submitting()) return;
    const typeId = this.typeId();
    if (!typeId) return;
    if (!withoutFile && this.drafts.count() === 0) {
      const hint = this.noFileQuestion();
      if (hint) {
        this.noFileHint.set(hint);
        this.confirmNoFile.set(true);
        return;
      }
    }
    this.confirmNoFile.set(false);
    const altcha = this.altchaSolution();
    const ids = this.drafts.attachmentIds();
    const token = this.drafts.token();
    const payload: NewApplication = {
      typeId,
      data: this.submitData(),
      applicantEmail: this.loggedIn() ? null : this.contactForm.controls.email.value,
      applicantName: this.loggedIn() ? null : this.contactForm.controls.name.value || null,
      lang: this.i18n.uiLocale(),
      altcha: this.loggedIn() ? null : altcha,
      attachmentIds: ids,
      draftToken: ids.length ? token : null,
      predecessorId: this.loggedIn() ? (this.predecessor()?.id ?? null) : null,
    };

    this.submitting.set(true);
    clearServerErrors(this.detailsFields());
    clearServerErrors(this.piiFields());
    this.api.createApplication(payload).subscribe({
      next: (created) => {
        this.clearAutosave();
        this.drafts.clear();
        this.submitting.set(false);
        void this.router.navigate(['/apply/confirmation'], {
          queryParams: { id: created.applicationId },
        });
      },
      error: (err: { status?: number; error?: ProblemDetail | null }) => {
        this.submitting.set(false);
        this.altchaSolution.set(null);
        this.altchaRound.update((n) => n + 1);
        if (err.status === 422) this.onInvalid(err.error ?? null);
        else
          this.toast.show(err.error?.detail ?? this.i18n.translate('apply.error.submit'), 'error');
      },
    });
  }

  /** The answers to send: file fields keep only the files the server still holds. */
  private submitData(): Record<string, unknown> {
    const model = this.model;
    const usable = new Set(this.drafts.attachmentIds());
    const files = [...this.fileKeys()].flatMap((key) => {
      const value = model[key];
      if (!Array.isArray(value)) return [];
      const kept = value.filter((id) => typeof id === 'string' && usable.has(id));
      return [[key, kept.length ? kept : null] as const];
    });
    return { ...model, ...Object.fromEntries(files) };
  }

  /**
   * A 422 of the submit. Lost files get their mark and the applicant goes back to
   * "Angaben" to upload them again. Field errors go onto the fields and the wizard
   * opens the first step with one.
   */
  private onInvalid(problem: ProblemDetail | null): void {
    if (problem?.code === 'form_rule_failed') {
      this.toast.show(this.serverRuleText(problem), 'error');
      return;
    }
    if (problem?.code === 'attachment_required') {
      this.toast.show(this.i18n.translate('apply.files.requiredByType'), 'error');
      this.goTo(this.stepKeys().indexOf('details'));
      return;
    }
    const lost = this.drafts.markFailed(problem);
    if (lost.length) {
      this.dropFileRefs(new Set(lost));
      this.toast.show(this.i18n.translate('apply.files.error.lost'), 'error');
      this.goTo(this.stepKeys().indexOf('details'));
      return;
    }
    const errors = problem?.errors ?? [];
    const t = (key: TranslationKey) => this.i18n.translate(key);
    const inDetails = errors.length > 0 && applyServerErrors(this.detailsFields(), errors, t);
    const inPii = errors.length > 0 && applyServerErrors(this.piiFields(), errors, t);
    if (inDetails || inPii) {
      this.toast.show(this.i18n.translate('apply.error.invalid'), 'error');
      this.goTo(this.stepKeys().indexOf(inDetails ? 'details' : 'contact'));
      this.revealError();
      return;
    }
    this.toast.show(problem?.detail ?? this.i18n.translate('apply.error.submit'), 'error');
  }

  /**
   * The messages of the rules that the server names (`rules[<i>]`), in the UI language.
   * A rule the form does not know shows the text of the server.
   */
  private serverRuleText(problem: ProblemDetail): string {
    const rules = this.effForm()?.rules ?? [];
    const lang = this.i18n.uiLocale();
    const texts = (problem.errors ?? []).map((e) => {
      const rule = rules[Number(/^rules\[(\d+)\]$/.exec(e.field)?.[1] ?? -1)];
      return rule ? resolveI18n(rule.message, lang) : e.msg;
    });
    return texts.join(' ') || (problem.detail ?? this.i18n.translate('apply.error.submit'));
  }

  /** Take lost files out of the values of the file fields. */
  private dropFileRefs(lost: Set<string>): void {
    for (const key of this.fileKeys()) {
      const value = this.model[key];
      if (!Array.isArray(value)) continue;
      const kept = value.filter((id) => !lost.has(id as string));
      this.model[key] = kept.length ? kept : null;
      this.detailsForm.get(key)?.setValue(this.model[key]);
    }
    this.touchModel();
  }

  /** "Entwurf verwerfen": answers, contact, files and autosave; back to step 1. */
  async discardDraft(): Promise<void> {
    this.confirmDiscard.set(false);
    this.clearAutosave();
    this.model = {};
    this.contactForm.reset();
    this.altchaSolution.set(null);
    this.predecessor.set(null);
    const eff = this.effForm();
    if (eff) this.buildFields(eff);
    this.activeIndex.set(0);
    this.saved.set(false);
    if (this.urlType) this.navigateToType(null, true);
    await this.drafts.discard();
  }

  private draftKey(): string | null {
    const id = this.typeId();
    return id ? `${DRAFT_PREFIX}${id}` : null;
  }

  private scheduleAutosave(): void {
    if (!this.draftKey()) return;
    if (this.autosaveTimer) clearTimeout(this.autosaveTimer);
    this.autosaveTimer = setTimeout(() => {
      this.autosaveTimer = null;
      this.persistDraft();
    }, AUTOSAVE_DELAY_MS);
  }

  /**
   * Write the autosave: the answers without the PII and file fields, and the step. The
   * contact step is never stored. A storage that throws ends the autosave quietly.
   *
   * Without an answer, there is no draft: the autosave of the type goes and the note
   * "saved" goes. Thus a type pick alone and an "Entwurf verwerfen" store nothing (the
   * autosave effect runs after the discard and sees the empty model).
   */
  persistDraft(): void {
    const key = this.draftKey();
    const typeId = this.typeId();
    if (!key || !typeId || !this.effForm()) return;
    const skip = new Set([...this.piiDefs().map((f) => f.key), ...this.fileKeys()]);
    const model = Object.fromEntries(Object.entries(this.model).filter(([k]) => !skip.has(k)));
    if (!Object.values(model).some(hasAnswer)) {
      this.dropDraft(key, typeId);
      return;
    }
    const draft: StoredAnswers = { v: 1, model, step: this.currentStep() };
    try {
      sessionStorage.setItem(key, JSON.stringify(draft));
      sessionStorage.setItem(DRAFT_LAST_TYPE, typeId);
      this.saved.set(true);
    } catch {
      /* storage blocked: the autosave is best effort */
    }
  }

  /** Remove the autosave of one type, and the last type when it points to this type. */
  private dropDraft(key: string, typeId: Uuid): void {
    this.saved.set(false);
    try {
      sessionStorage.removeItem(key);
      if (sessionStorage.getItem(DRAFT_LAST_TYPE) === typeId) {
        sessionStorage.removeItem(DRAFT_LAST_TYPE);
      }
    } catch {
      /* storage blocked: nothing to remove */
    }
  }

  /** The restore never goes past an empty contact step, because the contact is not stored. */
  private restoreDraft(id: Uuid): void {
    const raw = readStorage(`${DRAFT_PREFIX}${id}`);
    if (!raw) return;
    const draft = parseDraft(raw);
    if (draft === undefined) return;
    if (draft.model && typeof draft.model === 'object') {
      const skip = new Set([...this.piiDefs().map((f) => f.key), ...this.fileKeys()]);
      for (const [k, v] of Object.entries(draft.model)) {
        if (!skip.has(k)) this.model[k] = v;
      }
      this.touchModel();
      this.saved.set(true);
    }
    const keys = this.stepKeys();
    const stored = draft.step ? keys.indexOf(draft.step) : -1;
    if (stored < 0) return;
    const contact = keys.indexOf('contact');
    const skipsContact =
      contact >= 0 && stored > contact && !this.loggedIn() && this.contactForm.invalid;
    this.activeIndex.set(skipsContact ? contact : stored);
  }

  /** Remove the autosave of every type and the last type. */
  private clearAutosave(): void {
    if (this.autosaveTimer) clearTimeout(this.autosaveTimer);
    this.autosaveTimer = null;
    try {
      const keys = Array.from({ length: sessionStorage.length }, (_, i) =>
        sessionStorage.key(i),
      ).filter((key): key is string => !!key?.startsWith(DRAFT_PREFIX));
      for (const key of keys) sessionStorage.removeItem(key);
    } catch {
      /* storage blocked: nothing to clear */
    }
  }

  /** The second line of a step in the stepper. */
  private stepHint(key: StepKey): string {
    switch (key) {
      case 'type':
        return this.typeName();
      case 'details': {
        const contact = new Set(this.contactDefs().map((f) => f.key));
        const labels = (this.effForm()?.sections ?? [])
          .filter((s) => s.fields.some((f) => !contact.has(f.key) && f.type !== 'section'))
          .map((s) => resolveI18n(s.label, this.i18n.uiLocale()))
          .filter(Boolean);
        return this.list(labels);
      }
      case 'contact': {
        const names = this.loggedIn()
          ? []
          : [this.i18n.translate('apply.contact.name'), this.i18n.translate('apply.contact.email')];
        const pii = this.piiDefs().map((f) => resolveI18n(f.label, this.i18n.uiLocale()));
        return this.list([...names, ...pii]);
      }
      default:
        return this.i18n.translate('apply.steps.reviewHint');
    }
  }

  /** "A, B und C" in the active language. */
  private list(parts: readonly string[]): string {
    if (parts.length < 2) return parts[0] ?? '';
    return new Intl.ListFormat(this.i18n.formatLocale(), { type: 'conjunction' }).format(parts);
  }

  /**
   * Focus the first field with an error after the form drew it (spec github.com/STUPA-MAKERS/ui-kit:000519); without a
   * field in error, scroll to the first error text.
   */
  private revealError(): void {
    setTimeout(() => revealFirstInvalid(document.querySelector('.wz__step:not([hidden])')));
  }
}

/** The stored autosave, or `undefined` when its text is no JSON. */
function parseDraft(raw: string): Partial<StoredAnswers> | undefined {
  try {
    return JSON.parse(raw) as Partial<StoredAnswers>;
  } catch {
    return undefined;
  }
}

/** Read a `sessionStorage` entry; a storage that throws gives null. */
function readStorage(key: string): string | null {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

/**
 * The value holds an answer. Empty text, an empty list, an object without an answer,
 * null and false (an unset checkbox) are the state of a new form, so they hold none.
 */
function hasAnswer(value: unknown): boolean {
  if (value === null || value === undefined || value === false) return false;
  if (typeof value === 'string') return value.trim() !== '';
  if (Array.isArray(value)) return value.some(hasAnswer);
  if (typeof value === 'object') return Object.values(value).some(hasAnswer);
  return true;
}
