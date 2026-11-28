import { NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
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
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { EMPTY, type Observable, map, mergeMap, of, tap } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import { API_BASE_URL } from '@core/api/api.config';
import { AuthService } from '@core/auth/auth.service';
import type { PersonRef, ScanState, Uuid } from '@core/api/models';
import {
  TICKET_KINDS,
  TicketsApiService,
  type MyTicketDetail,
  type TicketAttachment,
  type TicketPaperlessFile,
  type TicketDetail,
  type TicketMail,
  type TicketMailRecipients,
  type TicketKind,
  type TicketListItem,
  type TicketFollowUp,
  type TicketNote,
  type TicketPatch,
  type TicketReporter,
  type TicketStatus,
} from '@core/api/tickets.service';
import { TodosApiService, type TodoBoardKind, type TodoLinkedCard } from '@core/api/todos.service';
import { I18nService } from '@core/i18n/i18n.service';
import { LocalizedDatePipe } from '@core/i18n/localized-date.pipe';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import { ChatOutbox, draftDropper, sendErrorKey } from '@shared/ui/chat/chat-outbox';
import { ChatComponent } from '@shared/ui/chat/chat.component';
import type {
  ChatAttachment,
  ChatEdit,
  ChatEvent,
  ChatMessage,
  ChatRef,
  ChatSend,
  ChatVisibility,
} from '@shared/ui/chat/chat.models';
import { ChatDrafts } from '@shared/ui/chat/chat-drafts';
import { chatPeople } from '@shared/ui/chat/chat-mentions';
import { appendOnce, toChatAttachments, withScanStates } from '@shared/ui/chat/chat.util';
import {
  ButtonComponent,
  ButtonLinkComponent,
  ButtonGroupComponent,
  CheckboxComponent,
  DialogComponent,
  EmptyStateComponent,
  FieldGroupComponent,
  FieldRowComponent,
  FilterSelectComponent,
  type FilterSelectOption,
  IconComponent,
  InputComponent,
  liveSearch,
  MEDIA,
  mediaQuery,
  NoteComponent,
  RowMenuComponent,
  type RowMenuItem,
  type RowMenuSection,
  shareOrCopy,
  SheetBarComponent,
  SheetBarTitleDirective,
  SkeletonComponent,
  StatusTextComponent,
  type TabItem,
  TabPageDirective,
  TabPagerComponent,
  TabsComponent,
  ToastService,
  SectionComponent,
  DialogBodyDirective,
  type IconName,
} from '@stupa-makers/ui-kit';
import { browserLabel, viewportLabel } from '../../features/help/report-context';
import { TodoLinkedListComponent } from '../../features/todos/linked-list/todo-linked-list.component';
import {
  TodoNewDialogComponent,
  type NewTodoLink,
} from '../../features/todos/new-dialog/todo-new-dialog.component';
import { TicketsPageService } from './tickets-page.service';
import {
  KIND_LABEL,
  STATUS_KIND,
  MAIL_SOURCE_NAME,
  SOURCE_LABEL,
  STATUS_LABEL,
  areaOf,
  categoryName,
  eventText,
  addressesValid,
  mailSourceScan,
  parseAddresses,
  recipientsText,
  sentLine,
  skippedLine,
  uncheckedLine,
  withSkipped,
  isOpen,
  reporterEventText,
  reporterName,
  ticketIcon,
} from './tickets.util';
import { clock, dayMonth } from '@shared/date-format';
import { personName } from '@shared/person-label.util';
import { pageItemTitle } from '../../layout/page-title.service';
import { LoadErrorComponent } from '@shared/ui/load-error/load-error.component';
import { detailStateOf } from '@shared/ui/load-state/detail-state';

type DetailTab = 'log' | 'details';

/** One row of "Technische Angaben". */
interface ContextRow {
  readonly label: TranslationKey;
  readonly value: string;
  readonly href?: string;
}

/** The wait before the page reads a ticket with a waiting mail again. */
export const MAIL_STATE_POLL_MS = 10_000;

/** The chat state of a message from the state of its mail; none for a sent or no mail. */
export function mailChatState(mail: TicketMail | undefined): { readonly state?: 'sending' | 'failed' } {
  return mail?.direction === 'out' && (mail.state === 'sending' || mail.state === 'failed')
    ? { state: mail.state }
    : {};
}

/** The fragment of a link to one note: `#note-<id>`. */
const NOTE_FRAGMENT = /^note-(.+)$/;
/**
 * The scan state of a report file: the three-state `scanState` of the server, so that
 * a file with a finding shows as quarantined and not as a link. `scanned` alone only
 * says that the scan ended; it is the fallback of a server without `scanState`.
 */
export function reportScanState(a: TicketAttachment): ScanState {
  return a.scanState ?? (a.scanned ? 'clean' : 'scanning');
}

/** The refusals of a block that say why; any other gets the general text. */
const BLOCK_ERROR: Readonly<Record<string, TranslationKey>> = {
  sender_is_self: 'tickets.detail.error.blockSelf',
  ticket_sender_unknown: 'tickets.detail.error.senderUnknown',
};

/** The text of a refused block or unblock. */
export function blockErrorKey(err: unknown): TranslationKey {
  const code =
    err instanceof HttpErrorResponse ? (err.error as { code?: string } | null)?.code : undefined;
  return (code && BLOCK_ERROR[code]) || 'tickets.detail.error.block';
}

/** A note under the header of the detail, with the ticket it names. */
export interface TicketHint {
  readonly icon: IconName;
  readonly text: string;
  readonly ref: { readonly id: Uuid; readonly number: string } | null;
}

/**
 * The writer of the ticket body. A sender without an account (a mail, a report without a
 * login) is a person with a name and no id, as in the later messages of the same sender, so
 * each message of the sender has the avatar and the same indent. An anonymized ticket has
 * no writer.
 */
export function bodyAuthor(reporter: TicketReporter): ChatMessage['author'] {
  const displayName = reporter.displayName ?? reporter.email ?? null;
  if (reporter.principalId) return { principalId: reporter.principalId, displayName };
  return displayName ? { principalId: null, displayName } : null;
}

/** The id of the ticket body in the thread: it never collides with a note id. */
const BODY_ID = 'ticket-body';

/** The composer of the team on a ticket of an account: internal first, the safe default. */
const TEAM_VISIBILITIES: readonly ChatVisibility[] = ['internal', 'public'];

/**
 * The own ticket of a reporter in the shape of the team detail: no assignee, no
 * context, no to-dos; the events are the status changes without an actor.
 */
export function fromMine(m: MyTicketDetail, reporter: TicketReporter): TicketDetail {
  return {
    id: m.id,
    number: m.number,
    areaId: '',
    kind: m.kind,
    categoryId: null,
    title: m.title,
    status: m.status,
    source: 'help',
    reporter,
    assignee: null,
    createdAt: m.createdAt,
    updatedAt: m.updatedAt,
    body: m.body,
    context: {},
    attachments: m.attachments,
    notes: m.notes,
    events: m.events.map((e) => ({ ...e, actor: null })),
    duplicateOf: null,
    contextTarget: null,
    openTodoCount: 0,
    closedAt: m.closedAt,
    anonymizedAt: null,
    senderBlocked: false,
  };
}

/**
 * The detail of a ticket in the geometry of the
 * application detail: a header with the state, the kind and the assignee and the main
 * actions ("Erledigt", "Ablehnen"), then side by side the thread "Verlauf" (`app-chat`:
 * the report, the internal notes and the events) and "Details" (reporter, assignee,
 * Bereich, Kategorie, the linked to-dos, the technical context). One pane at a time the
 * two are tabs.
 *
 * A ticket of the Bereich "Plattform" has one of the four kinds as its Kategorie; a
 * ticket of another Bereich has a Kategorie of that Bereich or none. The select
 * "Bereich" moves the ticket to any other Bereich. The server then clears the Kategorie,
 * and the assignee when that person does not work there. After a move to a Bereich in
 * which the viewer does not work the page goes back to the list, because the ticket
 * then answers 404. The assignee select and the "@" list hold the team of the Bereich.
 *
 * A note of the team is internal or public; the composer offers the switch (internal
 * first) when an account reported the ticket, because only an account reads a public
 * note. A note takes up to 5 files (not on an anonymized ticket).
 *
 * Without a Bereich to work in the page is the view of the reporter on an own ticket (`/tickets/mine`):
 * the report, the public notes and the status changes, the own messages, the kind and the report
 * time. No actions, no menu, no assignee, no to-dos, no technical context. A block of the sender
 * hides the composer. Closing a ticket with open to-dos asks "Offene To-Dos mit erledigen?"
 * (default yes). With `ticket.manage` the ⋮ menu blocks or unblocks the sender at once, with a
 * toast and no question; the own report offers no block. While a file of the report or a note is in the scan, the chat
 * asks for the thread again (`refreshThread`), and only the scan states of that read change the
 * page.
 *
 * The two layouts re-create the chat. The page provides `ChatDrafts`, so the composer files
 * stay with the page.
 */
@Component({
  selector: 'app-ticket-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    DialogBodyDirective,
    LoadErrorComponent,
    SectionComponent,
    FormsModule,
    NgTemplateOutlet,
    RouterLink,
    TranslatePipe,
    LocalizedDatePipe,
    ButtonComponent,
    ButtonLinkComponent,
    ButtonGroupComponent,
    ChatComponent,
    CheckboxComponent,
    DialogComponent,
    EmptyStateComponent,
    FieldGroupComponent,
    FieldRowComponent,
    FilterSelectComponent,
    IconComponent,
    InputComponent,
    NoteComponent,
    RowMenuComponent,
    SheetBarComponent,
    SheetBarTitleDirective,
    SkeletonComponent,
    StatusTextComponent,
    TabPageDirective,
    TabPagerComponent,
    TabsComponent,
    TodoNewDialogComponent,
    TodoLinkedListComponent,
  ],
  providers: [ChatDrafts],
  templateUrl: './ticket-detail.component.html',
  styleUrl: './ticket-detail.component.scss',
})
export class TicketDetailComponent {
  private readonly api = inject(TicketsApiService);
  private readonly files = inject(ApiClient);
  private readonly apiBase = inject(API_BASE_URL);
  private readonly todosApi = inject(TodosApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly page = inject(TicketsPageService, { optional: true });
  private readonly injector = inject(Injector);
  /** The status buttons: a close or a reopen swaps them, so the focus moves to the new one. */
  private readonly actions = viewChild<ElementRef<HTMLElement>>('actions');

  readonly split = computed(() => this.page?.split() ?? false);
  /** The team view; else the view of the reporter on an own ticket. */
  readonly manager = this.auth.worksOnTickets();
  /** The reporter may write: false while a block holds back the sender. */
  readonly canReply = signal(true);
  /** The own ticket is closed for more than 14 days: a message becomes a new ticket. */
  readonly replyOpensNew = signal(false);
  readonly phone = mediaQuery(MEDIA.phone);

  private id: Uuid = '';
  private seq = 0;
  /** The note of the `#note-` link that the log already showed for this ticket. */
  private linkedNote: string | null = null;
  readonly ticket = signal<TicketDetail | null>(null);
  readonly loading = signal(true);
  readonly notFound = signal(false);
  readonly error = signal(false);
  readonly view = detailStateOf(this.loading, this.notFound, this.error, this.ticket);
  readonly notes = signal<readonly TicketNote[]>([]);
  readonly todos = signal<TodoLinkedCard[]>([]);
  readonly assignees = signal<PersonRef[]>([]);
  /** The Bereich whose team `assignees` holds. */
  private assigneesOf: Uuid | null = null;
  /** A change in flight: the state, the assignee, the Kategorie or the Bereich. */
  readonly saving = signal<'status' | 'assignee' | 'kind' | 'area' | null>(null);
  readonly tab = signal<DetailTab>('log');

  /** The done question: the state to set, and whether the to-dos go along. */
  readonly closing = signal<'done' | 'rejected' | null>(null);
  readonly completeTodos = signal(true);
  /** The ticket a rejection marks as the original, when the question came from the duplicate pick. */
  private closingDuplicateOf: string | null = null;
  /** "Als Duplikat schließen …": the search and the picked ticket. */
  readonly duplicateOpen = signal(false);
  readonly duplicateHits = signal<TicketListItem[]>([]);
  readonly duplicateSearch = liveSearch({
    run: (q) => this.api.list({ q, limit: 8, offset: 0 }),
    result: (page) => this.duplicateHits.set(page.items.filter((t) => t.id !== this.id)),
    reset: () => this.duplicateHits.set([]),
    error: () => this.duplicateHits.set([]),
  });
  readonly todoOpen = signal(false);
  /** A to-do of the ticket starts on the permission board of `ticket.manage`, else the personal one. */
  readonly todoBoardKinds: readonly TodoBoardKind[] = ['permission', 'personal'];
  /** The link of a new to-do to this ticket: "Ticket · T-7K3QX9MD Titel". */
  readonly todoLinks = computed<NewTodoLink[]>(() => {
    const t = this.ticket();
    if (!t) return [];
    const label = `${this.i18n.translate('todos.linkKind.ticket')} · ${t.number} ${t.title}`;
    return [{ kind: 'ticket', targetId: t.id, label }];
  });
  /** A block or an unblock in flight. */
  readonly blocking = signal(false);

  readonly open = computed(() => {
    const t = this.ticket();
    return !!t && isOpen(t.status);
  });
  readonly openTodos = computed(() => this.todos().filter((c) => !c.isDone));
  /** The open to-dos of the close question: the loaded ones, else the count of the ticket. */
  readonly openTodoN = computed(() => this.openTodos().length || this.ticket()?.openTodoCount || 0);

  private readonly t = (key: TranslationKey, params?: Record<string, string | number>): string =>
    this.i18n.translate(key, params);

  readonly reporter = computed(() => {
    const t = this.ticket();
    return t ? reporterName(t.reporter, this.t) : '';
  });

  readonly statusKind = computed(() => STATUS_KIND[this.ticket()?.status ?? 'new']);
  readonly statusLabel = computed(() => this.t(STATUS_LABEL[this.ticket()?.status ?? 'new']));
  /** Every Bereich, from the list page; empty while they load and for the reporter. */
  readonly areas = computed(() => this.page?.areas() ?? []);
  readonly area = computed(() => {
    const t = this.ticket();
    return t ? areaOf(t.areaId, this.areas()) : null;
  });
  /** The ticket has a kind as its Kategorie: a ticket of "Plattform". */
  readonly hasKind = computed(() => !!this.ticket()?.kind);
  /** The Kategorie by name; the empty string without one. */
  readonly categoryLabel = computed(() => {
    const t = this.ticket();
    return t ? categoryName(t, this.areas(), this.t) : '';
  });
  /** The parts of the header line after the number: the Bereich, the Kategorie, the assignee. */
  readonly lineParts = computed(() => [
    ...(this.canMove() && this.area() ? [this.area()!.name] : []),
    ...(this.categoryLabel() ? [this.categoryLabel()] : []),
    ...(this.manager ? [this.assigneeName()] : []),
  ]);
  readonly sourceLabel = computed(() => this.t(SOURCE_LABEL[this.ticket()?.source ?? 'help']));
  /**
   * The notes under the header: the ticket that this one duplicates or follows, and for
   * the reporter that a message on a ticket closed long ago becomes a new ticket.
   */
  readonly hints = computed<readonly TicketHint[]>(() => {
    const t = this.ticket();
    if (!t) return [];
    return [
      ...(t.duplicateOf ? [{ icon: 'copy' as const, text: this.t('tickets.detail.duplicateOf'), ref: t.duplicateOf }] : []),
      ...(t.followUpOf ? [{ icon: 'history' as const, text: this.t('tickets.detail.followUpOf'), ref: t.followUpOf }] : []),
      ...(!this.manager && this.replyOpensNew() && this.canReply()
        ? [{ icon: 'info' as const, text: this.t('tickets.detail.replyOpensNew'), ref: null }]
        : []),
    ];
  });
  readonly kindLabel = computed(() => this.categoryLabel() || this.t('tickets.detail.noCategory'));
  readonly kindIcon = computed(() => ticketIcon(this.ticket()?.kind ?? null));
  /** The select "Bereich" shows with a second Bereich to move to. */
  readonly canMove = computed(() => this.manager && this.areas().length > 1);
  readonly areaOptions = computed<FilterSelectOption[]>(() =>
    this.areas().map((a) => ({ value: a.id, label: a.name })),
  );
  readonly categoryOptions = computed<FilterSelectOption[]>(() => [
    { value: '', label: this.t('tickets.detail.noCategory') },
    ...(this.area()?.categories ?? []).map((c) => ({ value: c.id, label: c.name })),
  ]);
  readonly assigneeName = computed(() => {
    const a = this.ticket()?.assignee;
    return a ? personName(a, this.t) : this.t('tickets.detail.unassigned');
  });
  /** The avatar before the assignee in the select; none while nobody is assigned. */
  readonly assigneePerson = computed(() => {
    const a = this.ticket()?.assignee;
    return a
      ? { name: personName(a, this.t), principalId: a.principalId }
      : { name: this.t('tickets.detail.unassigned'), icon: 'user' as const };
  });

  readonly menuSections = computed<RowMenuSection[]>(() => {
    const t = this.ticket();
    if (!t || !this.manager) return [];
    const reset: RowMenuItem[] =
      t.status !== 'new' ? [{ id: 'reset', label: this.t('tickets.detail.resetNew'), icon: 'history' }] : [];
    const wait: RowMenuItem[] =
      t.status === 'waiting'
        ? [{ id: 'progress', label: this.t('tickets.detail.setInProgress'), icon: 'play' }]
        : isOpen(t.status)
          ? [{ id: 'wait', label: this.t('tickets.detail.setWaiting'), icon: 'clock' }]
          : [];
    const duplicate: RowMenuItem[] = isOpen(t.status)
      ? [{ id: 'duplicate', label: this.t('tickets.detail.duplicate'), icon: 'copy' }]
      : [];
    const blockItem: RowMenuItem = t.senderBlocked
      ? { id: 'unblock', label: this.t('tickets.detail.unblockSender'), icon: 'lock' }
      : { id: 'block', label: this.t('tickets.detail.blockSender'), icon: 'lock' };
    const mayBlock = this.auth.can('ticket.manage') && !t.anonymizedAt && !this.ownReport(t.reporter);
    const block = mayBlock ? [blockItem] : [];
    const apart = [...duplicate, ...block];
    const states = [...wait, ...reset];
    return [...(states.length ? [{ items: states }] : []), ...(apart.length ? [{ items: apart }] : [])];
  });

  readonly tabs = computed<TabItem[]>(() => [
    { id: 'log', label: this.t('tickets.detail.log') },
    { id: 'details', label: this.t('tickets.detail.details') },
  ]);

  readonly assigneeOptions = computed<FilterSelectOption[]>(() => {
    const nobody = this.t('tickets.detail.unassigned');
    const current = this.ticket()?.assignee;
    const people = [...this.assignees(), ...(current ? [current] : [])].filter(
      (p): p is PersonRef & { readonly principalId: Uuid } => !!p.principalId,
    );
    const unique = people.filter(
      (p, i) => people.findIndex((q) => q.principalId === p.principalId) === i,
    );
    const options = unique.map((p): FilterSelectOption => {
      const label = personName(p, this.t);
      return { value: p.principalId, label, person: { name: label, principalId: p.principalId } };
    });
    return [{ value: '', label: nobody, person: { name: nobody, icon: 'user' } }, ...options];
  });

  readonly kindOptions = computed<FilterSelectOption[]>(() =>
    TICKET_KINDS.map((k) => ({ value: k, label: this.t(KIND_LABEL[k]) })),
  );

  /** The visibility switch of the team composer: only an account reads a public note. */
  readonly visibilityOptions = computed<readonly ChatVisibility[]>(() => {
    const t = this.ticket();
    return this.manager && t && (t.reporter.principalId || t.mailAnswer) && !t.anonymizedAt
      ? TEAM_VISIBILITIES
      : [];
  });

  /** The recipients of a public message on a mail ticket; null on another ticket. */
  readonly mailAnswer = computed(() => (this.manager ? (this.ticket()?.mailAnswer ?? null) : null));
  /** The recipients that the writer chose for the next public message. */
  private readonly chosenRecipients = signal<TicketMailRecipients | null>(null);
  readonly recipients = computed<TicketMailRecipients | null>(
    () => this.chosenRecipients() ?? this.mailAnswer(),
  );
  readonly recipientsLine = computed(() => {
    const r = this.recipients();
    return r ? recipientsText(r.to, r.cc, this.t) : '';
  });
  readonly recipientsOpen = signal(false);
  readonly recipientsDraft = signal({ to: '', cc: '' });
  /** The person tried to save the recipients: a wrong address shows its error. */
  readonly recipientsTried = signal(false);
  readonly recipientsError = computed<TranslationKey | null>(() => {
    const draft = this.recipientsDraft();
    const to = parseAddresses(draft.to);
    if (!to.length) return 'tickets.mail.recipients.toMissing';
    return addressesValid([...to, ...parseAddresses(draft.cc)]) ? null : 'tickets.mail.recipients.invalid';
  });

  readonly placeholder = computed<TranslationKey>(() =>
    this.visibilityOptions().length || !this.manager
      ? 'chat.placeholder'
      : 'tickets.detail.notePlaceholder',
  );

  /** The report as the first message, then the notes, then the pending ones. */
  private readonly outbox = new ChatOutbox<TicketNote>(
    (req) =>
      this.manager
        ? this.api.addNote(
            this.id,
            req.body,
            req,
            req.visibility,
            req.mentions,
            req.visibility === 'public' ? this.chosenRecipients() : null,
          )
        : this.api.addMyNote(this.id, req.body, req).pipe(mergeMap((sent) => this.sentByReporter(sent))),
    (created) => {
      this.notes.update((list) => appendOnce(list, created));
      if (created.visibility === 'public' && this.mailAnswer()) this.reload();
    },
    (err) =>
      this.toast.show(
        this.t(this.blockedKey(err) ?? sendErrorKey(err, 'tickets.detail.error.note')),
        'error',
      ),
    draftDropper(this.files),
  );

  /** The "@" list of the staff: the team of the Bereich. The reporter gets none. */
  readonly mentionables = computed(() => (this.manager ? chatPeople(this.assignees()) : []));

  readonly messages = computed<ChatMessage[]>(() => {
    const t = this.ticket();
    if (!t) return [];
    const locale = this.i18n.formatLocale();
    const mails = (t.mails ?? []).filter((m) => !m.automatic);
    const first = mails.find((m) => m.noteId === null && m.direction === 'in');
    const byNote = new Map(mails.filter((m) => m.noteId).map((m) => [m.noteId, m]));
    const body: ChatMessage = {
      id: BODY_ID,
      author: bodyAuthor(t.reporter),
      authorLabel: this.manager ? this.reporter() : null,
      body: withSkipped(
        withSkipped(t.body, skippedLine(first, locale, this.t)),
        uncheckedLine(first, this.t),
      ),
      at: t.createdAt,
      own: !this.manager,
      canEdit: false,
      visibility: this.visibilityOptions().length ? 'public' : null,
      attachments: [
        ...t.attachments.map((a) => ({
          id: a.id,
          filename: a.filename,
          mime: a.mime,
          size: a.size,
          url: this.api.attachmentUrl(a.id),
          scanState: reportScanState(a),
        })),
        ...this.sourceFiles(first),
      ],
    };
    const notes = this.notes().map<ChatMessage>((n) => ({
      id: n.id,
      author: n.author,
      body: withSkipped(
        withSkipped(
          withSkipped(n.body, skippedLine(byNote.get(n.id), locale, this.t)),
          uncheckedLine(byNote.get(n.id), this.t),
        ),
        sentLine(byNote.get(n.id), this.t),
      ),
      ...mailChatState(byNote.get(n.id)),
      at: n.at,
      editedAt: n.editedAt,
      own: n.isOwn,
      attachments: [
        ...toChatAttachments(this.apiBase, n.attachments),
        ...this.sourceFiles(byNote.get(n.id)),
      ],
      visibility: this.manager ? (n.visibility ?? 'internal') : null,
      mentions: n.mentions,
    }));
    return [body, ...notes, ...this.outbox.messages()];
  });

  /** The source of a mail as a file of its message; none once the source is gone. */
  private sourceFiles(mail: TicketMail | undefined): ChatAttachment[] {
    const t = this.ticket();
    const scanState = mail ? mailSourceScan(mail) : null;
    if (!t || !mail || !scanState) return [];
    return [
      {
        id: mail.id,
        filename: MAIL_SOURCE_NAME,
        mime: 'message/rfc822',
        size: mail.sourceSize,
        url: this.api.mailSourceUrl(t.id, mail.id),
        scanState,
      },
    ];
  }

  readonly events = computed<ChatEvent[]>(() => {
    const t = this.ticket();
    if (!t) return [];
    return t.events.map((e) => ({
      id: e.id,
      at: e.at,
      text: this.manager
        ? eventText(e, this.reporter(), this.t)
        : reporterEventText(e.payload, this.t),
    }));
  });

  /** The rows of "Technische Angaben". */
  readonly contextRows = computed(() => {
    const c = this.ticket()?.context ?? {};
    const parts = [
      c.userAgent ? browserLabel(c.userAgent) : null,
      c.viewport ? viewportLabel(c.viewport) : null,
    ];
    const page: readonly ContextRow[] = c.url
      ? [{ label: 'tickets.context.page', value: c.url, href: c.url }]
      : [];
    const version: readonly ContextRow[] = c.appVersion
      ? [{ label: 'tickets.context.version', value: c.appVersion }]
      : [];
    const browser: readonly ContextRow[] =
      c.userAgent || c.viewport
        ? [{ label: 'tickets.context.browser', value: parts.filter(Boolean).join(' · ') }]
        : [];
    return [...page, ...version, ...browser];
  });

  readonly contextLink = computed(() => {
    const target = this.ticket()?.contextTarget;
    if (!target) return null;
    return {
      title: target.title,
      link: target.kind === 'application' ? ['/applications', target.id] : ['/meetings', target.id],
    };
  });

  /**
   * The clean files of the ticket for "In Paperless ablegen"; empty without `paperless.use`,
   * while the connection is off and for a reporter (§F/integrations/ticket-mail/002742).
   */
  protected readonly paperlessFiles = computed<readonly TicketPaperlessFile[]>(() =>
    this.manager ? (this.ticket()?.paperless?.files ?? []) : [],
  );

  /** "In Paperless ablegen": open the job of one file and show its new state at once. */
  fileInPaperless(file: TicketPaperlessFile): void {
    const t = this.ticket();
    if (!t) return;
    this.api.fileInPaperless(t.id, file.id).subscribe({
      next: (filed) => {
        const cur = this.ticket();
        if (!cur?.paperless || cur.id !== t.id) return;
        const files = cur.paperless.files.map((f) => (f.id === filed.id ? filed : f));
        this.ticket.set({ ...cur, paperless: { files } });
      },
      error: () => this.toast.show(this.t('tickets.paperless.error'), 'error'),
    });
  }

  constructor() {
    pageItemTitle(() => this.ticket()?.title);
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((pm) => this.load(pm.get('id')!));
    effect((onCleanup) => {
      const sending = this.ticket()?.mails?.some((m) => m.state === 'sending') ?? false;
      const filing = this.paperlessFiles().some((f) => f.state === 'pending');
      if (!sending && !filing) return;
      const timer = setTimeout(() => this.reload(), MAIL_STATE_POLL_MS);
      onCleanup(() => clearTimeout(timer));
    });
  }

  /** Read the team of the Bereich of the ticket, once per Bereich. */
  private loadAssignees(areaId: Uuid): void {
    if (!this.manager || !areaId || areaId === this.assigneesOf) return;
    this.assigneesOf = areaId;
    this.assignees.set([]);
    this.api.assignees(areaId).subscribe({
      next: (list) => {
        if (areaId === this.assigneesOf) this.assignees.set(list);
      },
      error: () => {
        if (areaId === this.assigneesOf) this.assigneesOf = null;
      },
    });
  }

  /** Load the ticket again after a failed load. */
  retry(): void {
    this.loading.set(true);
    this.load(this.id);
  }

  private load(id: Uuid): void {
    const seq = ++this.seq;
    const opened = id !== this.id;
    if (opened) {
      this.id = id;
      this.outbox.clear();
      this.chosenRecipients.set(null);
      this.ticket.set(null);
      this.todos.set([]);
      this.loading.set(true);
      this.tab.set('log');
      this.linkedNote = null;
    }
    this.notFound.set(false);
    this.error.set(false);
    this.read(id, opened).subscribe({
      next: (t) => {
        if (seq !== this.seq) return;
        this.show(t);
        this.loading.set(false);
      },
      error: (err: unknown) => {
        if (seq !== this.seq) return;
        this.loading.set(false);
        if (err instanceof HttpErrorResponse && err.status === 404) this.notFound.set(true);
        else this.error.set(true);
      },
    });
    this.loadTodos();
  }

  /** The ticket: the team detail, or the own ticket of the reporter in the same shape. */
  private read(id: Uuid, detail = false): Observable<TicketDetail> {
    if (this.manager) return this.api.get(id, { detail });
    const me: TicketReporter = {
      principalId: null,
      displayName: this.auth.displayName() || null,
      email: null,
      anonymized: false,
    };
    return this.api.getMine(id, { detail }).pipe(
      tap((m) => {
        this.canReply.set(m.canReply);
        this.replyOpensNew.set(!!m.replyOpensNew);
      }),
      map((m) => fromMine(m, me)),
    );
  }

  /**
   * Read the ticket again in the background, for the scan state of its files. Only the
   * scan states change: the read can be older than a note, an edit, a delete or a block
   * that ended while it was in flight. A failure keeps the page as it is; the next read
   * or a reload tries again.
   */
  refreshThread(): void {
    const id = this.id;
    const seq = this.seq;
    this.read(id).subscribe({
      next: (t) => {
        if (id === this.id && seq === this.seq) this.takeScanStates(t);
      },
      error: () => undefined,
    });
  }

  private takeScanStates(fresh: TicketDetail): void {
    const cur = this.ticket();
    if (cur) {
      const report = new Map(fresh.attachments.map((a) => [a.id, a]));
      const attachments = cur.attachments.map((a) => {
        const f = report.get(a.id);
        return f ? { ...a, scanned: f.scanned, scanState: f.scanState } : a;
      });
      this.ticket.set({ ...cur, attachments });
    }
    this.notes.update((list) => withScanStates(list, fresh.notes));
  }

  private show(t: TicketDetail): void {
    this.ticket.set(t);
    this.notes.set(t.notes);
    this.loadAssignees(t.areaId);
    this.showLinkedNote();
  }

  /**
   * A link to a note (`#note-<id>`, the mention mail) opens the log and scrolls the note
   * into view once the thread rendered. A note that is gone leaves the log at its end.
   * This happens once per ticket: a reload after a change leaves the tab and the scroll.
   */
  private showLinkedNote(): void {
    const id = NOTE_FRAGMENT.exec(this.route.snapshot.fragment ?? '')?.[1];
    if (!id || this.linkedNote === id || !this.notes().some((n) => n.id === id)) return;
    this.linkedNote = id;
    this.tab.set('log');
    afterNextRender(
      () => {
        const el = document.querySelector(`[data-msg-id="${CSS.escape(id)}"]`);
        el?.scrollIntoView?.({ block: 'center' });
      },
      { injector: this.injector },
    );
  }

  loadTodos(): void {
    if (!this.manager) return;
    const id = this.id;
    this.todosApi.linked('ticket', id).subscribe({
      next: (cards) => {
        if (id === this.id) this.todos.set(cards);
      },
      error: () => {
        if (id === this.id) this.todos.set([]);
      },
    });
  }

  selectTab(id: string | null): void {
    if (id === 'log' || id === 'details') this.tab.set(id);
  }

  onMenu(item: RowMenuItem): void {
    if (item.id === 'reset') this.patch({ status: 'new' }, 'status');
    if (item.id === 'wait') this.patch({ status: 'waiting' }, 'status');
    if (item.id === 'progress') this.patch({ status: 'in_progress' }, 'status');
    if (item.id === 'duplicate') {
      this.duplicateSearch.clear();
      this.duplicateHits.set([]);
      this.duplicateOpen.set(true);
    }
    if (item.id === 'block') this.setBlocked(true);
    if (item.id === 'unblock') this.setBlocked(false);
  }

  private setBlocked(block: boolean): void {
    if (this.blocking()) return;
    const id = this.id;
    this.blocking.set(true);
    (block ? this.api.blockSender(id) : this.api.unblockSender(id)).subscribe({
      next: (t) => {
        this.blocking.set(false);
        if (id !== this.id) return;
        this.ticket.set(t);
        this.toast.show(
          this.t(block ? 'tickets.detail.senderBlocked' : 'tickets.detail.senderUnblocked'),
          'success',
        );
      },
      error: (err: unknown) => {
        this.blocking.set(false);
        this.toast.show(this.t(blockErrorKey(err)), 'error');
      },
    });
  }

  /** The viewer filed the report: the e-mail of the report is the own one. */
  private ownReport(reporter: TicketReporter): boolean {
    const own = this.auth.principal()?.email?.trim().toLowerCase();
    return !!own && reporter.email?.trim().toLowerCase() === own;
  }

  /**
   * Hand on the link of the ticket: the share sheet on a phone (its own feedback; a closed
   * sheet is no failure), else the clipboard.
   */
  async copyLink(): Promise<void> {
    const t = this.ticket();
    const title = t ? `${t.number} ${t.title}` : undefined;
    const outcome = await shareOrCopy({ url: location.href.split('?')[0], title });
    if (outcome === 'copied') this.toast.show(this.t('tickets.detail.linkCopied'), 'success');
    else if (outcome === 'failed') this.toast.show(this.t('tickets.detail.linkFailed'), 'error');
  }

  /** "Erledigt" or "Ablehnen". With open to-dos the dialog asks first. */
  close(status: 'done' | 'rejected'): void {
    const t = this.ticket();
    if (!t || this.saving()) return;
    this.closingDuplicateOf = null;
    if (this.hasOpenTodos(t)) {
      this.completeTodos.set(true);
      this.closing.set(status);
      return;
    }
    this.patch({ status }, 'status');
  }

  confirmClose(): void {
    const status = this.closing();
    if (!status) return;
    const duplicateOfId = this.closingDuplicateOf;
    this.closing.set(null);
    this.closingDuplicateOf = null;
    const body: TicketPatch = {
      status,
      completeTodos: this.completeTodos(),
      ...(duplicateOfId ? { duplicateOfId } : {}),
    };
    this.patch(body, 'status', true);
  }

  /** Close the question without a change. */
  cancelClose(): void {
    this.closing.set(null);
    this.closingDuplicateOf = null;
  }

  reopen(): void {
    this.patch({ status: 'in_progress' }, 'status');
  }

  pickDuplicate(hit: TicketListItem): void {
    this.duplicateOpen.set(false);
    const t = this.ticket();
    if (!t || this.saving()) return;
    if (this.hasOpenTodos(t)) {
      this.closingDuplicateOf = hit.id;
      this.completeTodos.set(true);
      this.closing.set('rejected');
      return;
    }
    this.patch({ status: 'rejected', duplicateOfId: hit.id }, 'status');
  }

  private hasOpenTodos(t: TicketDetail): boolean {
    return this.openTodos().length > 0 || t.openTodoCount > 0;
  }

  setAssignee(value: string): void {
    const current = this.ticket()?.assignee?.principalId ?? '';
    if (value === current) return;
    this.patch({ assigneeId: value || null }, 'assignee');
  }

  setKind(value: string): void {
    if (!TICKET_KINDS.includes(value as TicketKind) || value === this.ticket()?.kind) return;
    this.patch({ kind: value as TicketKind }, 'kind');
  }

  setCategory(value: string): void {
    if (value === (this.ticket()?.categoryId ?? '')) return;
    this.patch({ categoryId: value || null }, 'kind');
  }

  /**
   * Move the ticket to another Bereich. In a Bereich in which the viewer does not work
   * the ticket answers 404 from then on, so the page goes back to the list.
   */
  setArea(value: string): void {
    const target = areaOf(value, this.areas());
    if (!target || value === this.ticket()?.areaId) return;
    this.patch({ areaId: value }, 'area', false, () => {
      this.toast.show(this.t('tickets.detail.moved', { name: target.name }), 'success');
      if (!target.mine) void this.router.navigate(['/tickets'], { queryParamsHandling: 'preserve' });
    });
  }

  private patch(
    body: TicketPatch,
    what: 'status' | 'assignee' | 'kind' | 'area',
    todos = false,
    done?: () => void,
  ): void {
    if (this.saving()) return;
    const id = this.id;
    this.saving.set(what);
    this.api.patch(id, body).subscribe({
      next: (t) => {
        this.saving.set(null);
        if (id !== this.id) return;
        const wasOpen = this.open();
        this.show(t);
        if (what === 'status' && wasOpen !== this.open()) this.focusActions();
        this.page?.notify(id);
        if (todos) this.loadTodos();
        done?.();
      },
      error: (err: unknown) => {
        this.saving.set(null);
        this.toast.show(this.t(this.patchError(err)), 'error');
      },
    });
  }

  /**
   * "Erledigt", "Ablehnen" and "Wieder öffnen" remove the button that has the focus. Give
   * the focus to the button that takes its place, so it does not fall back to the page.
   */
  private focusActions(): void {
    afterNextRender(
      () => this.actions()?.nativeElement.querySelector<HTMLElement>('button')?.focus(),
      {
        injector: this.injector,
      },
    );
  }

  /**
   * The answer to a message of the reporter. A message on a ticket that is closed for
   * more than 14 days became a new ticket: the page opens it, and the outbox of the old
   * ticket clears with the change of the thread.
   */
  private sentByReporter(sent: TicketNote | TicketFollowUp): Observable<TicketNote> {
    if (!('followUp' in sent)) return of(sent);
    this.toast.show(this.t('tickets.detail.followUpCreated', { number: sent.followUp.number }), 'success');
    this.page?.notify(sent.followUp.id);
    void this.router.navigate(['/tickets', sent.followUp.id], { queryParamsHandling: 'preserve' });
    return EMPTY;
  }

  /** A block that the team set while the reporter had the ticket open closes the composer. */
  private blockedKey(err: unknown): TranslationKey | null {
    const code =
      err instanceof HttpErrorResponse ? (err.error as { code?: string } | null)?.code : undefined;
    if (err instanceof HttpErrorResponse && err.status === 403 && code === 'sender_blocked') {
      this.canReply.set(false);
      return 'tickets.detail.error.blocked';
    }
    if (code === 'mailbox_off') return 'tickets.mail.off';
    if (code === 'mail_without_recipient') return 'tickets.mail.recipients.toMissing';
    return null;
  }

  private patchError(err: unknown): TranslationKey {
    const code =
      err instanceof HttpErrorResponse ? (err.error as { code?: string } | null)?.code : undefined;
    if (code === 'assignee_not_allowed') return 'tickets.detail.error.assignee';
    if (code === 'duplicate_invalid') return 'tickets.detail.error.duplicate';
    return 'tickets.detail.error.save';
  }

  sendNote(req: ChatSend): void {
    this.outbox.send(req);
  }

  /** "Erneut senden": a message of the outbox, or the failed mail of a stored message. */
  retryNote(ref: ChatRef): void {
    const mail = this.failedMail(ref.id);
    if (!mail) {
      this.outbox.retry(ref.id);
      return;
    }
    this.api.resendMail(this.id, mail.id).subscribe({
      next: () => this.reload(),
      error: (err: unknown) =>
        this.toast.show(this.t(sendErrorKey(err, 'tickets.mail.error.resend')), 'error'),
    });
  }

  /** "Verwerfen": a message of the outbox, or the stored message whose mail failed. */
  discardNote(ref: ChatRef): void {
    if (this.failedMail(ref.id)) this.deleteNote(ref);
    else this.outbox.discard(ref.id);
  }

  private failedMail(noteId: string): TicketMail | undefined {
    return this.ticket()?.mails?.find((m) => m.noteId === noteId && m.state === 'failed');
  }

  openRecipients(): void {
    const r = this.recipients();
    this.recipientsDraft.set({ to: (r?.to ?? []).join(', '), cc: (r?.cc ?? []).join(', ') });
    this.recipientsTried.set(false);
    this.recipientsOpen.set(true);
  }

  saveRecipients(): void {
    this.recipientsTried.set(true);
    if (this.recipientsError()) return;
    const draft = this.recipientsDraft();
    const to = parseAddresses(draft.to);
    this.chosenRecipients.set({ to, cc: parseAddresses(draft.cc).filter((a) => !to.includes(a)) });
    this.recipientsOpen.set(false);
  }

  /** Read the ticket again without the loading state, for the states of its mails. */
  private reload(): void {
    const id = this.id;
    const seq = this.seq;
    this.read(id).subscribe({
      next: (t) => {
        if (id !== this.id || seq !== this.seq) return;
        this.ticket.set(t);
        this.notes.set(t.notes);
      },
      error: () => undefined,
    });
  }

  editNote(change: ChatEdit): void {
    if (change.id === BODY_ID) return;
    const edit = this.manager
      ? this.api.editNote(this.id, change.id, change.body, change.mentions)
      : this.api.editMyNote(this.id, change.id, change.body);
    edit.subscribe({
      next: (n) => this.notes.update((list) => list.map((x) => (x.id === n.id ? n : x))),
      error: (err: unknown) => {
        change.restore?.();
        this.toast.show(this.t(this.blockedKey(err) ?? 'tickets.detail.error.note'), 'error');
      },
    });
  }

  deleteNote(ref: ChatRef): void {
    if (ref.id === BODY_ID) return;
    const remove = this.manager
      ? this.api.deleteNote(this.id, ref.id)
      : this.api.deleteMyNote(this.id, ref.id);
    remove.subscribe({
      next: () => this.notes.update((list) => list.filter((x) => x.id !== ref.id)),
      error: () => this.toast.show(this.t('tickets.detail.error.note'), 'error'),
    });
  }

  onTodoCreated(): void {
    this.loadTodos();
    this.load(this.id);
  }

  statusOf(status: TicketStatus): string {
    return this.t(STATUS_LABEL[status]);
  }

  /** "14.10., 21:14". */
  private when(at: string): string {
    const locale = this.i18n.formatLocale();
    return `${dayMonth(at, locale)}, ${clock(at, locale)}`;
  }

  reportedAt(t: TicketDetail): string {
    return this.when(t.createdAt);
  }
}
