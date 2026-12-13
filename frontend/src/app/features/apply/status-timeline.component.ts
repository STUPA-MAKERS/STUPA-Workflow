import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormGroup, ReactiveFormsModule } from '@angular/forms';
import { catchError, forkJoin, of } from 'rxjs';
import { FormlyForm, type FormlyFieldConfig } from '@ngx-formly/core';
import { ApiClient } from '@core/api/api-client.service';
import { API_BASE_URL } from '@core/api/api.config';
import { LOCATION } from '@core/browser/location.token';
import { StatusCatalog } from '@core/api/statuses.service';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type {
  ActorInfo,
  Application,
  ApplicationComment,
  ApplicationVersion,
  EffectiveForm,
  LinkedApplication,
  ProblemDetail,
  TimelineEntry,
  Transition,
  Uuid,
} from '@core/api/models';
import { AnswerViewComponent } from '@shared/forms/answer-view/answer-view.component';
import { toFormlySections } from '@shared/forms/formly-mapper';
import { resolveI18n } from '@shared/forms/i18n-text';
import { withoutKey } from '@shared/util/immutable';
import { applyServerErrors, clearServerErrors } from '@shared/forms/server-errors';
import { type ActorLabelOptions, actorLabel } from '@shared/actor-label.util';
import { DecisionSectionComponent } from '@shared/decision/decision-section.component';
import { decisionHistoryLine } from '@shared/decision/decision.util';
import {
  amountChangeLines,
  orderEventText,
  outsideDecisionLines,
} from '@shared/decision/timeline-lines';
import { flowColorKind } from '@shared/status-kind.util';
import { HistoryComponent, type HistoryEntry } from '@shared/ui/history/history.component';
import { ChatComponent } from '@shared/ui/chat/chat.component';
import { ChatOutbox, draftDropper, sendErrorKey } from '@shared/ui/chat/chat-outbox';
import type { ChatEdit, ChatMessage, ChatRef, ChatSend } from '@shared/ui/chat/chat.models';
import { appendOnce, toChatAttachments, withScanStates } from '@shared/ui/chat/chat.util';
import {
  ButtonComponent,
  ButtonGroupComponent,
  ButtonLinkComponent,
  ConfirmDialogComponent,
  DropOverlayComponent,
  EmptyStateComponent,
  FabComponent,
  FileDropDirective,
  revealFirstInvalid,
  IconComponent,
  MEDIA,
  mediaQuery,
  NoteComponent,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  SectionComponent,
  SheetBarComponent,
  SheetBarTitleDirective,
  SideSheetComponent,
  SkeletonComponent,
  StatusTextComponent,
  type TabItem,
  TabPageDirective,
  TabPagerComponent,
  ToastService,
  SheetBodyDirective,
} from '@stupa-makers/ui-kit';
import { AmountComponent } from '@shared/ui/amount/amount.component';
import { formatMoney } from '@shared/format-money';
import { MY_APPLICATIONS_PAGE } from './my-applications-page';
import { AttachmentsPanelComponent } from '../../pages/applications/attachments-panel.component';
import { ObserversDialogComponent } from './observers-dialog/observers-dialog.component';
import { applicationTitle, transitionLooks } from '../../pages/applications/applications.util';
import { provideFormly } from '@shared/formly/formly.providers';
import { pageItemTitle } from '../../layout/page-title.service';

type Phase = 'loading' | 'expired' | 'error' | 'ready';

/**
 * Status page of the applicant (the same page on the desktop).
 * Routes `/status` and `/my-applications/:id` (the magic link `#t=<token>`).
 *
 * The page verifies the token, strips it from the URL and loads the application with
 * the session cookie. It shows:
 *
 * - The header: "Vorgang 3F9A2C71", the title, the status as coloured text "· seit
 *   <stateSince>", the transitions the applicant may fire, and a menu with
 *   "Anonymisierung beantragen" (Art. 17).
 * - Rows: "Angaben bearbeiten" (disabled with "Im aktuellen Status gesperrt" while
 *   `state.editAllowed` is false), "Anhänge (n)" and "Kommentare (n)". The last two
 *   open a side sheet (a bottom sheet on a phone).
 * - "Angaben": the answers (`app-answer-view`).
 * - "Verlauf" (`app-history`): the status changes with the transition, the versions as
 *   metadata only ("Version 2 gespeichert", "Geändert: …"). The server names
 *   the Gremium as actor for everything the applicant did not do; the
 *   applicant's own entries read "Du".
 *
 * "Angaben bearbeiten" turns the page into the edit form with a bar "Speichern legt
 * Version n+1 an" and "Abbrechen"; the floating "Speichern" shows after the first change
 * of a field. The focus then goes to the title of the bar; "Abbrechen" and a save bring
 * it back to the row. The magic link keeps working without an end when the
 * platform gives links no lifetime; the page then says so (only after the public
 * config loaded, and as the current setting: the verify response has no expiry of the
 * link).
 *
 * The comments run in `app-chat`, the same chat as on the internal detail page. The
 * applicant writes public comments only, and edits or deletes an own comment.
 *
 * The edit form has no form element, so Enter in a field does not save the whole application. The
 * upload limit shows only after the config loaded, because before that "unbegrenzt" can be wrong.
 *
 * The component provides the field types of the form (`provideFormly`), so Formly is not
 * part of the initial bundle.
 */
@Component({
  selector: 'app-status-timeline',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    SheetBodyDirective,
    ObserversDialogComponent,
    NgTemplateOutlet,
    AmountComponent,
    NoteComponent,
    SheetBarComponent,
    SheetBarTitleDirective,
    TabPageDirective,
    TabPagerComponent,
    SectionComponent,
    SkeletonComponent,
    FabComponent,
    ConfirmDialogComponent,
    EmptyStateComponent,
    ReactiveFormsModule,
    RouterLink,
    FormlyForm,
    AnswerViewComponent,
    HistoryComponent,
    RowMenuComponent,
    SideSheetComponent,
    ChatComponent,
    StatusTextComponent,
    ButtonComponent,
    ButtonGroupComponent,
    ButtonLinkComponent,
    IconComponent,
    AttachmentsPanelComponent,
    DropOverlayComponent,
    FileDropDirective,
    TranslatePipe,
    DecisionSectionComponent,
  ],
  providers: [provideFormly()],
  templateUrl: './status-timeline.component.html',
  styleUrl: './status-timeline.component.scss',
})
export class StatusTimelineComponent {
  private readonly api = inject(ApiClient);
  private readonly apiBase = inject(API_BASE_URL);
  private readonly location = inject(LOCATION);
  private readonly i18n = inject(I18nService);
  private readonly statuses = inject(StatusCatalog);
  private readonly toast = inject(ToastService);
  private readonly route = inject(ActivatedRoute);
  private readonly injector = inject(Injector);

  private readonly editTitle = viewChild<ElementRef<HTMLElement>>('editTitle');
  private readonly editRow = viewChild('editRow', { read: ElementRef<HTMLElement> });
  private readonly pageTitle = viewChild<ElementRef<HTMLElement>>('pageTitle');

  protected readonly phone = mediaQuery(MEDIA.phone);
  /** The list of `/my-applications`, when the detail runs in it. */
  private readonly page = inject(MY_APPLICATIONS_PAGE, { optional: true });
  private readonly router = inject(Router);
  /** The list sits beside the detail: two columns, no tabs, as in the detail of "Anträge". */
  readonly split = computed(() => this.page?.split() ?? false);
  /** The title is the page heading on its own; in `/my-applications` the list owns the h1. */
  readonly headingLevel = this.page ? null : 1;
  /** The tab of the narrow layout. */
  readonly tab = signal<'app' | 'history' | 'files'>('app');
  /** The tabs of the narrow layout, by their labels alone, as in the detail of "Anträge". */
  readonly tabs = computed<TabItem[]>(() => [
    { id: 'app', label: this.i18n.translate('applications.detail.tab.app') },
    { id: 'history', label: this.i18n.translate('applications.detail.tab.history') },
    { id: 'files', label: this.i18n.translate('applications.detail.tab.files') },
  ]);
  /** The names of the application types, for "Status · Typ · Betrag". */
  private readonly typeNames = signal<ReadonlyMap<string, string>>(new Map());
  readonly typeName = computed(() => {
    const app = this.application();
    return app ? (this.typeNames().get(app.typeId) ?? null) : null;
  });

  readonly phase = signal<Phase>('loading');
  readonly application = signal<Application | null>(null);
  readonly effForm = signal<EffectiveForm | null>(null);
  readonly timeline = signal<TimelineEntry[]>([]);
  readonly versions = signal<ApplicationVersion[]>([]);
  readonly comments = signal<ApplicationComment[]>([]);
  /** Transitions the applicant can fire (actorIsApplicant gate). Empty ⇒ no actions. */
  readonly actions = signal<Transition[]>([]);
  /** Id of the currently firing transition (button spinner / lock). */
  readonly firing = signal<string | null>(null);
  /** The new versions of this Antrag (spec 001721): the head shows "Ersetzt durch". */
  readonly replacedBy = signal<readonly LinkedApplication[]>([]);
  /** A transition into a terminal state waits for its confirmation (spec 001712). */
  readonly confirmAction = signal<Transition | null>(null);
  /** "Erneut beantragen" is running (spec 001720). */
  readonly creatingVersion = signal(false);

  /** The Antrag is in the initial state of the flow: a draft (spec 001710). */
  readonly isDraft = computed(() => Boolean(this.application()?.state?.isInitial));
  /** A draft offers no transition into a terminal state to the applicant (spec 001712). */
  private readonly offered = computed(() =>
    this.isDraft() ? this.actions().filter((t) => !t.toTerminal) : this.actions(),
  );
  /** "Einreichen" of a draft: the first transition out of the initial state (spec 001710). */
  readonly submitAction = computed(() => (this.isDraft() ? (this.offered()[0] ?? null) : null));
  /** The transition buttons of the head, without the one of the draft note. */
  readonly shownActions = computed(() => this.offered().filter((t) => t !== this.submitAction()));
  /** An Antrag in a terminal state offers "Erneut beantragen" (spec 001720). */
  readonly offersNewVersion = computed(
    () => Boolean(this.application()?.state?.isTerminal) && !this.observer(),
  );

  readonly commentsOpen = signal(false);
  private readonly filesPanel = viewChild(AttachmentsPanelComponent);
  /** Files dropped on the page, until the sheet "Anhänge" has its panel. */
  private readonly droppedFiles = signal<File[]>([]);

  readonly editing = signal(false);
  readonly editFields = signal<FormlyFieldConfig[]>([]);
  editModel: Record<string, unknown> = {};
  editForm = new FormGroup({});
  readonly saving = signal(false);
  /** A field of the edit form changed. Only then the page shows "Speichern". */
  readonly editDirty = signal(false);
  /** Magic-link scope: `view` locks editing regardless of status (old links only). */
  private readonly editScope = signal(true);

  /** Optimistic send: a new comment shows at once, the server answer replaces it. */
  private readonly outbox = new ChatOutbox<ApplicationComment>(
    (req) => this.api.addComment(this.application()?.id ?? '', req.body, 'public', req),
    (created) => this.comments.update((list) => appendOnce(list, created)),
    (err) =>
      this.toast.show(
        this.i18n.translate(sendErrorKey(err, 'status.toast.commentFailed')),
        'error',
      ),
    draftDropper(this.api),
  );
  /** The comments as chat messages, the pending ones last. */
  readonly chatMessages = computed<ChatMessage[]>(() => [
    ...this.comments().map((c) => this.toChatMessage(c)),
    ...this.outbox.messages(),
  ]);

  /** GDPR Art. 17: request anonymization of one's own application data. */
  readonly confirmErase = signal(false);
  readonly requestingErasure = signal(false);

  /** The reader only observes the Antrag (spec 000752): the page hides every action. */
  readonly observer = computed(() => !!this.application()?.observer);
  /** The dialog "Beobachter:innen" is open. */
  readonly observersOpen = signal(false);
  /** How the history and the comments name the applicant: "Du", or for an observer the name. */
  private readonly applicantLabel = computed<ActorLabelOptions>(() =>
    this.observer()
      ? { applicantName: this.application()?.submittedBy ?? null }
      : { applicantKey: 'status.history.you' },
  );

  readonly canEdit = computed(
    () =>
      this.editScope() && !this.observer() && Boolean(this.application()?.state?.editAllowed),
  );

  /** Why "Angaben bearbeiten" is off: the link (old view scope) or the status. */
  readonly lockReason = computed<TranslationKey | null>(() => {
    if (this.observer()) return null;
    if (!this.editScope()) return 'status.edit.linkOnly';
    if (!this.application()?.state?.editAllowed) return 'status.edit.locked';
    return null;
  });

  /**
   * The applicant can add attachments in locked states too, for example receipts and
   * invoices after the decision. Only the magic-link scope counts here. A delete is a
   * data change: the panel gets `canEdit()` for it, and the backend answers 409 in a
   * locked state.
   */
  readonly canUploadAttachments = computed(() => this.editScope() && !this.observer());
  /** A file dropped anywhere on the page becomes an attachment; an open sheet takes its own. */
  readonly takesDrop = computed(
    () => this.canUploadAttachments() && !this.commentsOpen(),
  );

  /** A drop goes to the attachments: in the narrow layout their tab opens first. */
  onFilesDropped(files: File[]): void {
    this.droppedFiles.set(files);
    if (!this.split()) this.tab.set('files');
  }

  readonly title = computed(() =>
    applicationTitle(this.application()?.data, this.i18n.translate('applications.list.untitled')),
  );
  readonly stateKind = computed(() => flowColorKind(this.application()?.state?.color));
  readonly looks = computed(() => transitionLooks(this.actions()));

  /** The ⋮ menu: the observers and the anonymization request; empty for an observer. */
  readonly menu = computed<RowMenuSection[]>(() => this.observer() ? [] : [
    {
      items: [
        ...(this.offersNewVersion()
          ? [{ id: 'newVersion', label: this.i18n.translate('status.newVersion.action'), icon: 'copy' as const }]
          : []),
        { id: 'observers', label: this.i18n.translate('observers.title'), icon: 'eye' },
      ],
    },
    {
      items: [
        {
          id: 'erase',
          label: this.i18n.translate('applications.detail.eraseRequest'),
          icon: 'lock',
          danger: true,
        },
      ],
    },
  ]);

  /** The labels of the form fields, for the changed fields of a version. */
  private readonly labels = computed(() => {
    const lang = this.i18n.uiLocale();
    const fields = (this.effForm()?.sections ?? []).flatMap((s) => s.fields);
    return new Map(fields.map((f) => [f.key, resolveI18n(f.label, lang)] as const));
  });

  /**
   * "Verlauf": the status changes and the versions, by day. A status change shows the
   * new state in its colour, the transition and the note. A version shows only
   * its number and the names of the changed fields. The applicant's own entries
   * read "Du"; the server names the Gremium for the others.
   */
  readonly historyEntries = computed<readonly HistoryEntry[]>(() => {
    const t = (key: TranslationKey, params?: Record<string, string | number>) =>
      this.i18n.translate(key, params);
    const actor = (info: ActorInfo | null | undefined, legacy: string | null): string | null =>
      actorLabel(info, legacy, t, this.applicantLabel());
    const events = [...this.timeline()].sort((a, b) => a.at.localeCompare(b.at));
    const locale = this.i18n.formatLocale();
    const currency = this.application()?.currency ?? 'EUR';
    const amountEntries: readonly HistoryEntry[] = events.flatMap((e) =>
      e.kind === 'amountChange' && e.amountChange
        ? [
            {
              at: e.at,
              icon: 'edit' as const,
              title: t('amendAmount.historyTitle'),
              actor: actor(e.actorInfo, e.actor),
              body: amountChangeLines(e.amountChange, locale, currency, t).join('\n'),
            },
          ]
        : [],
    );
    const statusEntries: readonly HistoryEntry[] = events.filter((e) => (e.kind ?? 'status') === 'status').map((e, i) => {
      const decision = e.decision ? decisionHistoryLine(e.decision, locale, currency, t) : null;
      const lines = [
        ...(e.transitionLabel
          ? [t('applications.history.transition', { label: e.transitionLabel })]
          : []),
        ...(e.outsideDecision
          ? [t('outsideDecision.historyTitle'), ...outsideDecisionLines(e.outsideDecision, locale, t)]
          : []),
        ...(e.note && !e.note.startsWith('outside:') ? [this.noteText(e.note)] : []),
        ...(decision ? [decision] : []),
        ...(e.voteDeleted ? [t('applications.history.voteDeleted')] : []),
      ];
      return {
        at: e.at,
        icon: i === 0 ? 'send' : 'flow',
        title: e.toState?.label || e.label,
        kind: flowColorKind(e.toState?.color),
        actor: actor(e.actorInfo, e.actor),
        body: lines.join('\n') || null,
      };
    });
    const versionEntries = this.versions()
      .filter((v) => !(v.version === 1 && events.length))
      .map((v): HistoryEntry => {
        const changed = (v.changedKeys ?? []).map((k) => this.labels().get(k) ?? k);
        return {
          at: v.at,
          icon: 'edit',
          title: t('status.history.version', { version: v.version }),
          actor: actor(v.changedByInfo, v.changedBy),
          body: changed.length
            ? t('status.history.changed', { fields: changed.join(', ') })
            : null,
        };
      });
    const orderEntries: readonly HistoryEntry[] = events.flatMap((e) =>
      e.kind === 'order' && e.order
        ? [
            {
              at: e.at,
              icon: 'package' as const,
              ...orderEventText(e.order, t, (key) => this.statuses.label('order', key)),
              actor: actor(e.actorInfo, e.actor),
            },
          ]
        : [],
    );
    return [...statusEntries, ...amountEntries, ...orderEntries, ...versionEntries];
  });

  /**
   * The magic-link target is /my-applications/{id}#t={token}: the token is in the fragment, so it does not
   * leak through Referer or logs. The query form (?t=&app=) stays as a fallback.
   */
  constructor() {
    pageItemTitle(() => (this.application() ? this.title() : null));
    this.api.applicationTypes({ quiet: true }).subscribe({
      next: (types) => this.typeNames.set(new Map(types.map((t) => [t.id, t.name]))),
      error: () => this.typeNames.set(new Map()),
    });
    effect(() => {
      const panel = this.filesPanel();
      const files = this.droppedFiles();
      if (!panel || !files.length) return;
      this.droppedFiles.set([]);
      untracked(() => panel.upload(files));
    });
    const snap = this.route.snapshot;
    const query = snap.queryParamMap;
    const fragmentParams = new URLSearchParams(snap.fragment ?? '');
    const token = fragmentParams.get('t') ?? query.get('t');
    const appId = snap.paramMap.get('id') ?? query.get('app') ?? query.get('id');

    if (token) {
      this.verifyAndLoad(token, appId);
    } else if (appId) {
      this.load(appId);
    } else {
      this.phase.set('error');
    }
  }

  /** The token is stripped from the URL, so it does not leak through the history or the Referer. */
  private verifyAndLoad(token: string, fallbackAppId: string | null): void {
    this.api.verifyMagicLink(token).subscribe({
      next: (res) => {
        this.editScope.set(res.scope === 'edit');
        const appId = res.application_id ?? fallbackAppId ?? '';
        this.stripTokenFromUrl(appId);
        this.load(appId);
        this.page?.reload();
      },
      error: (err: { status?: number }) => {
        if (this.page) {
          void this.router.navigate(['/login'], { queryParams: { link: 'invalid' }, replaceUrl: true });
          return;
        }
        this.phase.set(err.status === 410 ? 'expired' : 'error');
      },
    });
  }

  /**
   * Strip the magic-link token from the URL.
   *
   * The token must never land in History or in `Referer`. The method keeps the app
   * id, so a reload can reuse the existing cookie session.
   */
  private stripTokenFromUrl(appId: string): void {
    if (typeof window === 'undefined' || typeof history === 'undefined') return;
    try {
      const url = new URL(this.location.href);
      const frag = new URLSearchParams(url.hash.replace(/^#/, ''));
      if (!url.searchParams.has('t') && !frag.has('t')) return;
      url.searchParams.delete('t');
      frag.delete('t');
      url.hash = frag.toString() ? `#${frag.toString()}` : '';
      if (appId && !url.pathname.includes(appId) && !url.searchParams.has('app')) {
        url.searchParams.set('app', appId);
      }
      history.replaceState(history.state, '', url.toString());
    } catch {
      /* History API unavailable — non-critical */
    }
  }

  /**
   * Read the comments again in the background, for the scan state of their files. Only
   * the scan states change, because the read can be older than a send, an edit or a
   * delete. A failure keeps the thread as it is; an answer for another application is
   * dropped.
   */
  protected refreshComments(appId: Uuid): void {
    this.api.comments(appId, { quiet: true }).subscribe({
      next: (comments) => {
        if (this.application()?.id === appId) this.comments.update((list) => withScanStates(list, comments));
      },
      error: () => undefined,
    });
  }

  private load(appId: Uuid): void {
    if (!appId) {
      this.phase.set('error');
      return;
    }
    forkJoin({
      application: this.api.getApplication(appId),
      timeline: this.api.timeline(appId),
      comments: this.api.comments(appId),
      actions: this.api.applicantTransitions(appId).pipe(catchError(() => of([]))),
      versions: this.api.versions(appId).pipe(catchError(() => of([]))),
      links: this.api.applicationLinks(appId, { quiet: true }).pipe(catchError(() => of(null))),
    }).subscribe({
      next: ({ application, timeline, comments, actions, versions, links }) => {
        this.replacedBy.set(links?.replacedBy ?? []);
        this.application.set(application);
        this.timeline.set(timeline);
        this.comments.set(comments);
        this.actions.set(application.observer ? [] : actions);
        this.versions.set(versions);
        this.loadForm(application);
      },
      error: (err: { status?: number }) => {
        if (this.page && err.status === 401) {
          void this.router.navigate(['/login'], { replaceUrl: true });
          return;
        }
        this.phase.set(err.status === 410 ? 'expired' : 'error');
      },
    });
  }

  private loadForm(application: Application): void {
    this.api.effectiveForm(application.typeId).subscribe({
      next: (eff) => {
        this.effForm.set(eff);
        this.phase.set('ready');
      },
      error: () => this.phase.set('ready'),
    });
  }

  /**
   * Make the machine note of a vote readable; a tie is a rejection. `vote:repeat` marks
   * the move back into the vote state when a meeting votes on the application again,
   * `vote:repeat-cancelled` the return to the first decision after a cancelled repeat, and
   * `vote:deleted` the move back after the delete of the vote (spec 003141).
   */
  noteText(note: string): string {
    const marks: Readonly<Record<string, TranslationKey>> = {
      'vote:repeat': 'status.history.voteRepeat',
      'vote:repeat-cancelled': 'status.history.voteRepeatCancelled',
      'vote:deleted': 'status.history.voteDeleted',
    };
    const mark = marks[note];
    if (mark) return this.i18n.translate(mark);
    const resultKeys = {
      'vote:passed': 'vote.result.passed',
      'vote:rejected': 'vote.result.rejected',
      'vote:tie': 'vote.result.rejected',
    } as const;
    const key = resultKeys[note as keyof typeof resultKeys];
    if (key) {
      return this.i18n.translate('status.history.voteNote', {
        result: this.i18n.translate(key),
      });
    }
    return note;
  }

  /** A comment as a chat message. The applicant view carries no account id, so the
   *  others show initials. */
  private toChatMessage(comment: ApplicationComment): ChatMessage {
    return {
      id: comment.id,
      author: { principalId: null, displayName: this.authorName(comment) },
      body: comment.body,
      at: comment.at,
      editedAt: comment.editedAt,
      own: comment.isOwn,
      attachments: toChatAttachments(this.apiBase, comment.attachments),
    };
  }

  /** Display name of a comment: "Du" for the own ones, else the author or the Gremium. */
  authorName(comment: ApplicationComment): string {
    if (comment.isOwn) return this.i18n.translate('status.history.you');
    const info =
      comment.authorInfo ?? (comment.authorKind === 'applicant' ? { kind: 'applicant' as const } : null);
    const named = this.observer() ? this.applicantLabel() : {};
    return (
      actorLabel(info, comment.author, (key, params) => this.i18n.translate(key, params), named) ??
      this.i18n.translate('applications.comments.author.committee')
    );
  }

  /** A transition into a terminal state asks first (spec 001712); the others fire at once. */
  onAction(t: Transition): void {
    if (t.toTerminal) {
      this.confirmAction.set(t);
      return;
    }
    this.fireAction(t);
  }

  /** The confirmation of a transition into a terminal state. */
  confirmFire(): void {
    const t = this.confirmAction();
    this.confirmAction.set(null);
    if (t) this.fireAction(t);
  }

  /**
   * "Erneut beantragen" (spec 001720): the server creates the draft. A session bound to this one
   * Antrag cannot open the new one, so the server mails a link instead.
   */
  createNewVersion(): void {
    const app = this.application();
    if (!app || this.creatingVersion()) return;
    this.creatingVersion.set(true);
    this.api.newVersion(app.id).subscribe({
      next: (res) => {
        this.creatingVersion.set(false);
        if (res.linkSent) {
          this.toast.show(this.i18n.translate('status.newVersion.linkSent'), 'success');
          return;
        }
        this.page?.reload();
        void this.router.navigate(['/my-applications', res.applicationId]);
      },
      error: () => {
        this.creatingVersion.set(false);
        this.toast.show(this.i18n.translate('status.newVersion.failed'), 'error');
      },
    });
  }

  /** Fire an applicant transition (actorIsApplicant gate) and reload. */
  fireAction(t: Transition): void {
    const app = this.application();
    if (!app || this.firing()) return;
    this.firing.set(t.id);
    this.api.fireApplicantTransition(app.id, { transitionId: t.id }).subscribe({
      next: () => {
        this.firing.set(null);
        this.load(app.id);
      },
      error: () => {
        this.firing.set(null);
        this.toast.show(this.i18n.translate('status.actions.failed'), 'error');
      },
    });
  }

  /** A tab of the narrow layout was chosen. */
  selectTab(id: string | null): void {
    if (id === 'app' || id === 'history' || id === 'files') this.tab.set(id);
  }

  /** The requested amount in its currency. */
  amount(app: Application): string {
    if (app.amount === null) return '';
    return formatMoney(app.amount, this.i18n.formatLocale(), { currency: app.currency }) || app.amount;
  }

  /** The approved amount when it deviates from the requested one, else `''`. */
  approvedAmount(app: Application): string {
    if (app.approvedAmount === null || app.approvedAmount === undefined || app.amount === null) return '';
    if (Number(app.approvedAmount) === Number(app.amount)) return '';
    return formatMoney(app.approvedAmount, this.i18n.formatLocale(), { currency: app.currency });
  }

  onMenu(item: RowMenuItem): void {
    if (item.id === 'newVersion') this.createNewVersion();
    if (item.id === 'erase') this.confirmErase.set(true);
    if (item.id === 'observers') this.observersOpen.set(true);
  }

  /**
   * The server keeps the values of the fields it held back and of the file fields, so the form
   * leaves them out. The answers are JSON, so a JSON copy is a deep copy; jsdom has no
   * structuredClone.
   */
  startEdit(): void {
    const app = this.application();
    const eff = this.effForm();
    if (!app || !eff || !this.canEdit()) return;
    const files = eff.sections.flatMap((s) => s.fields).filter((f) => f.type === 'file');
    this.editFields.set(
      toFormlySections(eff.sections, this.i18n.uiLocale(), { has_budget: eff.hasBudget }, {
        omitKeys: [...(app.hiddenKeys ?? []), ...files.map((f) => f.key)],
      }),
    );
    this.editModel = JSON.parse(JSON.stringify(app.data)) as Record<string, unknown>;
    this.editForm = new FormGroup({});
    this.editDirty.set(false);
    this.editing.set(true);
    window.scrollTo({ top: 0 });
    this.focusAfterRender(() => this.editTitle());
  }

  cancelEdit(): void {
    this.leaveEdit();
  }

  /**
   * Close the edit mode and give the focus back to the row "Angaben bearbeiten". When
   * the status locked the application (409), the row goes off, so the focus goes to
   * the title of the page.
   */
  private leaveEdit(locked = false): void {
    this.editing.set(false);
    this.focusAfterRender(() => (locked ? this.pageTitle() : this.editRow()));
  }

  /**
   * Focus an element once the view drew it (the edit mode swaps the whole article). The
   * edit button is a component, so the focus goes to the native button inside it.
   */
  private focusAfterRender(target: () => ElementRef<HTMLElement> | undefined): void {
    afterNextRender(
      () => {
        const el = target()?.nativeElement;
        (el?.querySelector('button') ?? el)?.focus();
      },
      { injector: this.injector },
    );
  }

  save(): void {
    const app = this.application();
    if (!app || !this.canEdit() || this.saving()) return;
    clearServerErrors(this.editFields());
    if (this.editForm.invalid) {
      this.editForm.markAllAsTouched();
      this.toast.show(this.i18n.translate('apply.error.invalid'), 'error');
      setTimeout(() => revealFirstInvalid(document.querySelector('.sp__edit')));
      return;
    }
    this.saving.set(true);
    this.api.updateApplication(app.id, { ...this.editModel }).subscribe({
      next: (updated) => {
        this.application.set(updated);
        this.saving.set(false);
        this.leaveEdit();
        this.toast.show(this.i18n.translate('status.toast.saved'), 'success');
        this.api.timeline(app.id, { quiet: true }).subscribe((t) => this.timeline.set(t));
        this.api.versions(app.id).subscribe({ next: (v) => this.versions.set(v), error: () => undefined });
      },
      error: (err: { status?: number; error?: ProblemDetail | null }) => {
        this.saving.set(false);
        if (err.status === 409) {
          this.toast.show(this.i18n.translate('status.toast.locked'), 'error');
          this.leaveEdit(true);
          this.api.getApplication(app.id, { quiet: true }).subscribe((a) => this.application.set(a));
          return;
        }
        if (err.status === 422 && err.error?.errors?.length) {
          const placed = applyServerErrors(this.editFields(), err.error.errors, (key) =>
            this.i18n.translate(key),
          );
          if (placed) {
            this.toast.show(this.i18n.translate('apply.error.invalid'), 'error');
            return;
          }
        }
        this.toast.show(
          err.error?.detail ?? this.i18n.translate('status.toast.saveFailed'),
          'error',
        );
      },
    });
  }

  /** GDPR Art. 17: request anonymization of one's own application data. */
  doRequestErasure(): void {
    const app = this.application();
    if (!app || this.requestingErasure()) return;
    this.requestingErasure.set(true);
    this.api.requestErasure(app.id).subscribe({
      next: () => {
        this.requestingErasure.set(false);
        this.confirmErase.set(false);
        this.toast.show(this.i18n.translate('applications.detail.eraseRequested'), 'success');
      },
      error: () => {
        this.requestingErasure.set(false);
        this.toast.show(this.i18n.translate('applications.detail.eraseRequestFailed'), 'error');
      },
    });
  }

  /** The applicant writes public comments only; the files go along. */
  sendComment(req: ChatSend): void {
    this.outbox.send(withoutKey(req, 'visibility'));
  }

  retryComment(ref: ChatRef): void {
    this.outbox.retry(ref.id);
  }

  discardComment(ref: ChatRef): void {
    this.outbox.discard(ref.id);
  }

  /** Translation key for a failed comment change. 403 and 404 read as reasons. */
  private commentErrorKey(status: number | undefined): TranslationKey {
    if (status === 403) return 'applications.comments.forbidden';
    if (status === 404) return 'applications.comments.gone';
    return 'status.toast.commentFailed';
  }

  editComment(change: ChatEdit): void {
    const app = this.application();
    if (!app) return;
    this.api.updateComment(app.id, change.id, change.body).subscribe({
      next: (updated) => {
        this.comments.update((list) => list.map((c) => (c.id === updated.id ? updated : c)));
      },
      error: (err: { status?: number }) => {
        change.restore?.();
        this.toast.show(this.i18n.translate(this.commentErrorKey(err.status)), 'error');
      },
    });
  }

  deleteComment(ref: ChatRef): void {
    const app = this.application();
    if (!app) return;
    this.api.deleteComment(app.id, ref.id).subscribe({
      next: () => {
        this.comments.update((list) => list.filter((c) => c.id !== ref.id));
      },
      error: (err: { status?: number }) => {
        this.toast.show(this.i18n.translate(this.commentErrorKey(err.status)), 'error');
      },
    });
  }
}
