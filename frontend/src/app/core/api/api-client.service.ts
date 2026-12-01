import {
  HttpClient,
  type HttpContext,
  HttpErrorResponse,
  HttpHeaders,
  HttpParams,
  type HttpResponse,
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { type Observable, catchError, map, of, throwError } from 'rxjs';
import { detailContext, listContext } from '@core/cache/cache.interceptor';
import { I18nService } from '@core/i18n/i18n.service';
import { skipLoading } from '@stupa-makers/ui-kit';
import type { KnownName } from '@stupa-makers/ui-kit/markdown-editor';
import { API_BASE_URL } from './api.config';
import { type ParamValue, httpParams } from './http-params';
import {
  mapApplication,
  mapApplicationCreated,
  mapApplicationLinks,
  mapApplicationListItem,
  mapApplicationType,
  mapBulkOption,
  mapAttachment,
  mapComment,
  mapMeeting,
  mapMeetingPage,
  mapProtocol,
  mapSignedUrl,
  mapState,
  mapTimelineEvent,
  mapTransition,
  mapVersion,
  messageFiles,
  toApplicationCreateBody,
} from './mappers';
import type {
  BulkItemResult,
  BulkTransitionOption,
  BulkTransitionOptionWire,
  NewVersionCreated,
  AmendAmountBody,
  AmendAmountResult,
  ForcedEvent,
  ForcedReport,
  OutsideDecisionBody,
  ApplicantCandidate,
  OnBehalfApplication,
  CalendarFeed,
  ConsentRequest,
  McpSetup,
  NotificationPreference,
  Profile,
  PushDevice,
  PushDeviceIn,
  PushKey,
  OAuthGrant,
  PersonRef,
  Application,
  ApplicationComment,
  ApplicationCreated,
  ApplicationCreatedWire,
  ApplicationLinks,
  ApplicationLinksWire,
  ApplicationListItem,
  ApplicationListItemWire,
  ApplicationListQuery,
  ApplicationOutWire,
  ApplicationPrefill,
  ApplicationState,
  ApplicationType,
  ApplicationTypeGroup,
  ApplicationTypeListItemWire,
  ApplicationVersion,
  Attachment,
  AttachmentOutWire,
  CommentCreateBody,
  CommentOutWire,
  CommentVisibility,
  MessageFiles,
  DraftAttachmentOutWire,
  DraftUpload,
  EffectiveForm,
  HandoverMode,
  LogoutOut,
  MagicLinkVerifyResult,
  MajorityRule,
  EmailLoginRequest,
  ApplicantApplications,
  ApplicationObserver,
  Meeting,
  MeetingCreateBody,
  MeetingMember,
  AgendaItem,
  DecisionProposal,
  AltchaChallenge,
  AssignableApplication,
  AssignablePlans,
  Attendance,
  AttendanceStatus,
  SelfAttendanceStatus,
  MeetingOutWire,
  MeetingPage,
  SearchResults,
  MeetingPageWire,
  MeetingPatchBody,
  MeetingGuest,
  MeetingDefaults,
  JoinLink,
  PublicMeetingHead,
  GuestMe,
  NewApplication,
  Page,
  Principal,
  Protocol,
  PublicSiteConfig,
  ProtocolOutWire,
  ProtocolSendOutWire,
  ProtocolVotesBody,
  SignedUrl,
  SignedUrlOutWire,
  StateOutWire,
  TimelineDirection,
  TimelineEntry,
  TimelineEventOutWire,
  ForceStatusBody,
  Transition,
  TransitionOutWire,
  TransitionRequestBody,
  TransitionResult,
  TypeChangeBody,
  TypeChangePreview,
  Uuid,
  VersionOutWire,
  CircularCreateBody,
  PollCreateBody,
  PollIn,
  Vote,
  VoteClosed,
  VoteKind,
  VoteListItem,
  VoteListQuery,
  BallotChoice,
  BallotResult,
} from './models';

/**
 * Header of the draft token of the wizard uploads. A header keeps the token out of
 * the URL and out of the access log.
 */
export const DRAFT_TOKEN_HEADER = 'X-Draft-Token';

/**
 * The context of a detail read. `quiet` skips the loading bar; `detail` keeps the answer
 * in the HTTP cache, for a read that the detail of a list row makes when it opens and
 * that its list reads ahead (`prefetchDetails`). A refresh after a write leaves `detail`
 * off, so it never paints an older answer first.
 */
function readContext(opts: {
  readonly quiet?: boolean;
  readonly detail?: boolean;
}): HttpContext | undefined {
  if (opts.detail) return detailContext();
  return opts.quiet ? skipLoading() : undefined;
}

/**
 * Typed REST client for the OpenAPI contracts.
 *
 * Responses arrive in the backend wire form (`*Wire`, camelCase via
 * `_CamelModel`). `mappers.ts` translates them into the FE view models and
 * resolves the i18n labels for the current `lang`. Components see only the
 * view models.
 */
/** The body part of the estimated duration of a new agenda item (spec 001140). */
function minutesBody(estimatedMinutes?: number): { readonly estimatedMinutes?: number } {
  return estimatedMinutes ? { estimatedMinutes } : {};
}

@Injectable({ providedIn: 'root' })
export class ApiClient {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);
  private readonly i18n = inject(I18nService);

  me(): Observable<Principal> {
    return this.http.get<Principal>(`${this.base}/auth/me`);
  }

  logout(): Observable<LogoutOut> {
    return this.http.post<LogoutOut>(`${this.base}/auth/logout`, {});
  }

  /** GET /calendar/me — own iCal subscription URL (`url` is null until created). */
  myCalendar(): Observable<CalendarFeed> {
    return this.http.get<CalendarFeed>(`${this.base}/calendar/me`, {
      context: skipLoading(),
    });
  }

  /** POST /calendar/me/rotate — generate a new feed token. The old URL stops working. */
  rotateCalendar(): Observable<CalendarFeed> {
    return this.http.post<CalendarFeed>(`${this.base}/calendar/me/rotate`, {});
  }

  /**
   * POST /auth/magic-link/verify — exchange the magic-link token from the mail
   * URL for an HttpOnly applicant session cookie.
   *
   * The server sets the cookie. The response carries no session token.
   * Follow-up requests authenticate with `withCredentials` and store nothing in
   * JavaScript. `MagicLinkVerifyOut` is a plain `BaseModel`, so
   * `application_id` stays snake_case.
   */
  verifyMagicLink(token: string): Observable<MagicLinkVerifyResult> {
    return this.http.post<MagicLinkVerifyResult>(`${this.base}/auth/magic-link/verify`, {
      token,
    });
  }

  /**
   * POST /auth/email-login — ask for a login link for an address without an account. The
   * server answers 202 for every address, so the answer tells nothing about it.
   */
  requestEmailLogin(body: EmailLoginRequest): Observable<void> {
    return this.http.post<void>(`${this.base}/auth/email-login`, body);
  }

  /**
   * POST /auth/email-login/verify — exchange the token of a login link for an HttpOnly
   * applicant session of the address. The response carries no session token.
   */
  verifyEmailLogin(token: string): Observable<void> {
    return this.http.post<void>(`${this.base}/auth/email-login/verify`, { token });
  }

  /** GET /applicant/applications — the Anträge of the address of the e-mail session. */
  applicantApplications(): Observable<ApplicantApplications> {
    return this.http.get<ApplicantApplications>(`${this.base}/applicant/applications`);
  }

  /**
   * GET /application-types — the backend returns a Page. The FE wants the list.
   *
   * `lang` is mandatory here, unlike everywhere else in this client. This route
   * resolves the i18n map of the type name SERVER-side and returns one string, so
   * `mapApplicationType` has nothing left to choose from. The parameter defaults to
   * German on the server, which is why an English UI showed German type names. Every
   * other list keeps the map and resolves it in the mapper.
   *
   * `quiet` skips the global overlay for a background type-cache load.
   */
  applicationTypes(opts: { quiet?: boolean } = {}): Observable<ApplicationType[]> {
    const params = new HttpParams().set('lang', this.i18n.uiLocale());
    return this.http
      .get<Page<ApplicationTypeListItemWire>>(`${this.base}/application-types`, {
        params,
        context: opts.quiet ? skipLoading() : undefined,
      })
      .pipe(map((page) => page.items.map(mapApplicationType)));
  }

  /**
   * GET /application-type-groups — the groups of step 1 of the apply wizard in their order
   * (spec 001181). Like the types, the server resolves the texts for `lang`.
   */
  applicationTypeGroups(): Observable<ApplicationTypeGroup[]> {
    const params = new HttpParams().set('lang', this.i18n.uiLocale());
    return this.http.get<ApplicationTypeGroup[]>(`${this.base}/application-type-groups`, {
      params,
      context: skipLoading(),
    });
  }

  /** Effective form definition of an application type. */
  effectiveForm(typeId: Uuid): Observable<EffectiveForm> {
    return this.http.get<EffectiveForm>(`${this.base}/application-types/${typeId}/form`, {
      context: skipLoading(),
    });
  }

  /**
   * Effective form of an existing application, taken from its pinned version.
   *
   * The result holds the fields the server validates against, even after the
   * active form version changed.
   */
  applicationForm(applicationId: Uuid, opts: { detail?: boolean } = {}): Observable<EffectiveForm> {
    return this.http.get<EffectiveForm>(`${this.base}/applications/${applicationId}/form`, {
      context: readContext({ quiet: true, ...opts }),
    });
  }

  listApplications(query: ApplicationListQuery = {}): Observable<Page<ApplicationListItem>> {
    const params = listParams(query, false);
    const lang = this.i18n.uiLocale();
    return this.http
      .get<Page<ApplicationListItemWire>>(`${this.base}/applications`, {
        params,
        context: listContext(query.offset),
      })
      .pipe(
        map((page) => ({
          ...page,
          items: page.items.map((item) => mapApplicationListItem(item, lang)),
        })),
      );
  }

  /** GET /applications/export.xlsx — filtered list as Excel (P(`application.export`)). */
  exportApplicationsXlsx(query: ApplicationListQuery = {}): Observable<Blob> {
    const params = listParams(query, true);
    return this.http.get(`${this.base}/applications/export.xlsx`, {
      params,
      responseType: 'blob',
      context: skipLoading(),
    });
  }

  /** GET /applications/tasks — open decisions for the current role. */
  listTasks(): Observable<ApplicationListItem[]> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<ApplicationListItemWire[]>(`${this.base}/applications/tasks`, {
        context: skipLoading(),
      })
      .pipe(map((items) => items.map((item) => mapApplicationListItem(item, lang))));
  }

  /** `quiet` skips the global overlay for a background reload after a mutation. */
  getApplication(id: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<Application> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<ApplicationOutWire>(`${this.base}/applications/${id}`, {
        context: readContext(opts),
      })
      .pipe(map((wire) => mapApplication(wire, lang)));
  }

  /**
   * GET /applications/{id}/pdf — the Antrag as PDF, as the reader sees it on the detail
   * page. The response keeps its headers, because the server names the file.
   */
  applicationPdf(id: Uuid): Observable<HttpResponse<Blob>> {
    return this.http.get(`${this.base}/applications/${id}/pdf`, {
      observe: 'response',
      responseType: 'blob',
      context: skipLoading(),
    });
  }

  /**
   * GET /altcha/challenge — fresh, server-signed PoW challenge. Returns `null`
   * when the server turns ALTCHA off (404 → no captcha).
   */
  altchaChallenge(): Observable<AltchaChallenge | null> {
    return this.http
      .get<AltchaChallenge>(`${this.base}/altcha/challenge`)
      .pipe(
        catchError((err: HttpErrorResponse) =>
          err.status === 404 ? of(null) : throwError(() => err),
        ),
      );
  }

  /** POST /applications — camelCase body. The response is `{ applicationId }`, not a full DTO. */
  createApplication(input: NewApplication): Observable<ApplicationCreated> {
    return this.http
      .post<ApplicationCreatedWire>(`${this.base}/applications`, toApplicationCreateBody(input))
      .pipe(map(mapApplicationCreated));
  }

  /**
   * POST /applications/on-behalf — capture and submit an application for an applicant.
   * Needs `application.create_on_behalf`. The response is `{ applicationId }`.
   */
  createApplicationOnBehalf(input: OnBehalfApplication): Observable<ApplicationCreated> {
    return this.http
      .post<ApplicationCreatedWire>(`${this.base}/applications/on-behalf`, input)
      .pipe(map(mapApplicationCreated));
  }

  /**
   * GET /applications/on-behalf/applicants — the accounts that match `q` by name or
   * e-mail. The server answers at most 20 and needs two characters.
   */
  searchOnBehalfApplicants(q: string): Observable<ApplicantCandidate[]> {
    return this.http.get<ApplicantCandidate[]>(`${this.base}/applications/on-behalf/applicants`, {
      params: new HttpParams().set('q', q),
      context: skipLoading(),
    });
  }

  /** PATCH /applications/{id} — update `data` (only when state.editAllowed). */
  updateApplication(id: Uuid, data: Record<string, unknown>): Observable<Application> {
    const lang = this.i18n.uiLocale();
    return this.http
      .patch<ApplicationOutWire>(`${this.base}/applications/${id}`, { data })
      .pipe(map((wire) => mapApplication(wire, lang)));
  }

  /** DELETE /applications/{id} — manager or creator. */
  deleteApplication(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/applications/${id}`);
  }

  /**
   * Move an application out of the working list, or bring it back.
   *
   * Reversible, and it destroys nothing: an archived application stays fully readable.
   * Not to be confused with `requestErasure`, which is the GDPR Art. 17 path.
   */
  setApplicationArchived(id: Uuid, archived: boolean): Observable<Application> {
    const url = `${this.base}/applications/${id}/archive`;
    const lang = this.i18n.uiLocale();
    const call = archived
      ? this.http.post<ApplicationOutWire>(url, {})
      : this.http.delete<ApplicationOutWire>(url);
    return call.pipe(map((wire) => mapApplication(wire, lang)));
  }

  /**
   * GET /applications/{id}/links — the Vorgänger, the Folgeanträge and the link history.
   * The server leaves out a linked application that the reader cannot open.
   */
  applicationLinks(id: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<ApplicationLinks> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<ApplicationLinksWire>(`${this.base}/applications/${id}/links`, {
        context: readContext({ quiet: true, ...opts }),
      })
      .pipe(map((wire) => mapApplicationLinks(wire, lang)));
  }

  /** GET /applications/{id}/observers — the observers, the oldest first (applicant only). */
  applicationObservers(id: Uuid): Observable<readonly ApplicationObserver[]> {
    return this.http.get<readonly ApplicationObserver[]>(`${this.base}/applications/${id}/observers`, {
      context: readContext({ quiet: true }),
    });
  }

  /** POST /applications/{id}/observers — add an observer; the server mails the address. */
  addApplicationObserver(id: Uuid, email: string): Observable<ApplicationObserver> {
    return this.http.post<ApplicationObserver>(`${this.base}/applications/${id}/observers`, { email });
  }

  /** DELETE /applications/{id}/observers/{observerId} — remove an observer. */
  removeApplicationObserver(id: Uuid, observerId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/applications/${id}/observers/${observerId}`);
  }

  /** POST /observers/end — end an observation with the token of the end link, no login. */
  endObservation(token: string): Observable<void> {
    return this.http.post<void>(`${this.base}/observers/end`, { token });
  }

  /**
   * PUT /applications/{id}/predecessor — set or change the Vorgänger. Needs the edit right
   * on both applications; only the link changes, never the answers.
   */
  setPredecessor(id: Uuid, predecessorId: Uuid): Observable<ApplicationLinks> {
    const lang = this.i18n.uiLocale();
    return this.http
      .put<ApplicationLinksWire>(`${this.base}/applications/${id}/predecessor`, { predecessorId })
      .pipe(map((wire) => mapApplicationLinks(wire, lang)));
  }

  /** DELETE /applications/{id}/predecessor — remove the Vorgänger. */
  removePredecessor(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/applications/${id}/predecessor`);
  }

  /**
   * GET /applications/{id}/prefill — the answers of a Vorgänger that fit the current form
   * of its type, for a new Antrag. Needs a login.
   */
  applicationPrefill(id: Uuid): Observable<ApplicationPrefill> {
    return this.http.get<ApplicationPrefill>(`${this.base}/applications/${id}/prefill`, {
      context: skipLoading(),
    });
  }

  /** POST /applications/{id}/new-version — create the new version of an Antrag (spec 001720). */
  newVersion(id: Uuid): Observable<NewVersionCreated> {
    return this.http.post<NewVersionCreated>(`${this.base}/applications/${id}/new-version`, {});
  }

  /** POST /bulk/applications/transitions — the targets that every Antrag reaches (spec 001701). */
  bulkTransitions(ids: readonly Uuid[]): Observable<BulkTransitionOption[]> {
    const lang = this.i18n.uiLocale();
    return this.http
      .post<BulkTransitionOptionWire[]>(`${this.base}/bulk/applications/transitions`, {
        applicationIds: ids,
      })
      .pipe(map((list) => list.map((w) => mapBulkOption(w, lang))));
  }

  /** POST /bulk/applications/transition — move every Antrag into one state (spec 001701). */
  fireBulkTransition(ids: readonly Uuid[], toStateId: Uuid): Observable<readonly BulkItemResult[]> {
    return this.http
      .post<{ results: readonly BulkItemResult[] }>(`${this.base}/bulk/applications/transition`, {
        applicationIds: ids,
        toStateId,
      })
      .pipe(map((res) => res.results));
  }

  /** POST /bulk/applications/comments — one public comment on each Antrag (spec 001702). */
  bulkComment(ids: readonly Uuid[], body: string): Observable<readonly BulkItemResult[]> {
    return this.http
      .post<{ results: readonly BulkItemResult[] }>(`${this.base}/bulk/applications/comments`, {
        applicationIds: ids,
        body,
      })
      .pipe(map((res) => res.results));
  }

  /** POST /applications/{id}/erasure-request — file a GDPR Art. 17 erasure request. */
  requestErasure(id: Uuid): Observable<void> {
    return this.http.post<void>(`${this.base}/applications/${id}/erasure-request`, {});
  }

  /** `quiet` skips the global overlay for a refresh after a mutation. */
  timeline(id: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<TimelineEntry[]> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<TimelineEventOutWire[]>(`${this.base}/applications/${id}/timeline`, {
        context: readContext(opts),
      })
      .pipe(map((events) => events.map((e) => mapTimelineEvent(e, lang))));
  }

  /**
   * GET /applications/{id}/versions — version history + diff (principal-only).
   *
   * The diff is language-neutral and holds raw field values. It needs no `lang`
   * mapping.
   */
  versions(id: Uuid, opts: { detail?: boolean } = {}): Observable<ApplicationVersion[]> {
    return this.http
      .get<VersionOutWire[]>(`${this.base}/applications/${id}/versions`, {
        context: readContext({ quiet: true, ...opts }),
      })
      .pipe(map((items) => items.map(mapVersion)));
  }

  /** `quiet` skips the global overlay for a background refresh. */
  comments(id: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<ApplicationComment[]> {
    return this.http
      .get<CommentOutWire[]>(`${this.base}/applications/${id}/comments`, {
        context: readContext(opts),
      })
      .pipe(map((comments) => comments.map(mapComment)));
  }

  /**
   * Applicants may write only `public` (the backend rejects `internal` with 403).
   * `files` binds draft uploads of `POST /apply/attachments` (at most 5).
   */
  addComment(
    id: Uuid,
    body: string,
    visibility: CommentVisibility = 'public',
    files: MessageFiles = {},
    mentions?: Uuid[],
  ): Observable<ApplicationComment> {
    const payload: CommentCreateBody = {
      body,
      visibility,
      ...messageFiles(files),
      ...(mentions?.length ? { mentions } : {}),
    };
    return this.http
      .post<CommentOutWire>(`${this.base}/applications/${id}/comments`, payload)
      .pipe(map(mapComment));
  }

  /**
   * PATCH /applications/{id}/comments/{commentId} — replace the body.
   *
   * The visibility is deliberately not patchable. Allowed for the author of the
   * comment and for a holder of `application.manage`. The server decides. `mentions`
   * replaces the people the comment mentions; without it they stay.
   */
  updateComment(
    id: Uuid,
    commentId: Uuid,
    body: string,
    mentions?: Uuid[],
  ): Observable<ApplicationComment> {
    return this.http
      .patch<CommentOutWire>(
        `${this.base}/applications/${id}/comments/${commentId}`,
        mentions ? { body, mentions } : { body },
      )
      .pipe(map(mapComment));
  }

  /**
   * GET /applications/{id}/mentionable — the people who read the internal comments, the
   * "@" list of the composer. Only a member reads it; anyone else gets 403.
   */
  mentionable(id: Uuid): Observable<PersonRef[]> {
    return this.http.get<PersonRef[]>(`${this.base}/applications/${id}/mentionable`, {
      context: skipLoading(),
    });
  }

  /** DELETE /applications/{id}/comments/{commentId} — author or `application.manage`. */
  deleteComment(id: Uuid, commentId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/applications/${id}/comments/${commentId}`);
  }

  /**
   * The transitions the person can fire. `orderStatus` keeps those that the flow offers
   * after a Bestellung of the Antrag got this status (setting `offerOnOrderStatus`).
   */
  transitions(
    id: Uuid,
    opts: { detail?: boolean; orderStatus?: string } = {},
  ): Observable<Transition[]> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<TransitionOutWire[]>(`${this.base}/applications/${id}/transitions`, {
        ...(opts.orderStatus ? { params: { orderStatus: opts.orderStatus } } : {}),
        context: readContext({ quiet: true, detail: opts.detail }),
      })
      .pipe(map((items) => items.map((t) => mapTransition(t, lang))));
  }

  fireTransition(id: Uuid, req: TransitionRequestBody): Observable<TransitionResult> {
    return this.http.post<TransitionResult>(`${this.base}/applications/${id}/transition`, req);
  }

  /** GET /applications/{id}/flow-states — all states of the application flow.
   *  They fill the force-status picker. Needs `application.force_status`. */
  flowStates(id: Uuid): Observable<ApplicationState[]> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<StateOutWire[]>(`${this.base}/applications/${id}/flow-states`, {
        context: skipLoading(),
      })
      .pipe(
        map((items) =>
          items.map((s) => mapState(s, lang)).filter((s): s is ApplicationState => s !== null),
        ),
      );
  }

  /** POST /applications/{id}/force-status — set a status directly. This privileged
   *  override bypasses guards and transitions. Needs `application.force_status`. */
  forceStatus(id: Uuid, req: ForceStatusBody): Observable<TransitionResult> {
    return this.http.post<TransitionResult>(`${this.base}/applications/${id}/force-status`, req);
  }

  /** POST /applications/{id}/outside-decision — record a decision that a Gremium made in
   *  a meeting without a vote on the platform. Needs `application.record_decision`. */
  recordOutsideDecision(id: Uuid, req: OutsideDecisionBody): Observable<TransitionResult> {
    return this.http.post<TransitionResult>(
      `${this.base}/applications/${id}/outside-decision`,
      req,
    );
  }

  /** POST /applications/{id}/approved-amount — change the approved amount of an
   *  approved application. Needs `application.amend_decision`. */
  amendApprovedAmount(id: Uuid, req: AmendAmountBody): Observable<AmendAmountResult> {
    return this.http.post<AmendAmountResult>(
      `${this.base}/applications/${id}/approved-amount`,
      req,
    );
  }

  /** GET /committees — every Gremium by id and name, the master data of a picker. */
  committeeNames(): Observable<{ id: Uuid; name: string }[]> {
    return this.http.get<{ id: Uuid; name: string }[]>(`${this.base}/committees`, {
      context: skipLoading(),
    });
  }

  /** GET /admin/forced-status — the forced status changes per reason and per path. */
  forcedReport(range: { from?: string; to?: string } = {}): Observable<ForcedReport> {
    return this.http.get<ForcedReport>(`${this.base}/admin/forced-status`, {
      params: httpParams(range),
    });
  }

  /** GET /admin/forced-status/events — the forced changes behind one count. */
  forcedEvents(filter: {
    from?: string;
    to?: string;
    reason?: string;
    fromKey?: string;
    toKey?: string;
  }): Observable<ForcedEvent[]> {
    return this.http.get<ForcedEvent[]>(`${this.base}/admin/forced-status/events`, {
      params: httpParams(filter),
    });
  }

  /** What a change of the Antragsart to `typeId` carries, misses and drops (spec 001661). */
  typeChangePreview(id: Uuid, typeId: Uuid): Observable<TypeChangePreview> {
    return this.http.get<TypeChangePreview>(`${this.base}/applications/${id}/type-change`, {
      params: { typeId },
      context: skipLoading(),
    });
  }

  /** Change the Antragsart of an application (`application.change_type`, spec 001660). */
  changeType(id: Uuid, body: TypeChangeBody): Observable<Application> {
    const lang = this.i18n.uiLocale();
    return this.http
      .post<ApplicationOutWire>(`${this.base}/applications/${id}/type-change`, body)
      .pipe(map((wire) => mapApplication(wire, lang)));
  }

  /** Transitions the magic-link applicant may fire (actorIsApplicant gate). */
  applicantTransitions(id: Uuid): Observable<Transition[]> {
    const lang = this.i18n.uiLocale();
    return this.http
      .get<TransitionOutWire[]>(`${this.base}/applications/${id}/applicant-transitions`)
      .pipe(map((items) => items.map((t) => mapTransition(t, lang))));
  }

  fireApplicantTransition(id: Uuid, req: TransitionRequestBody): Observable<TransitionResult> {
    return this.http.post<TransitionResult>(
      `${this.base}/applications/${id}/applicant-transition`,
      req,
    );
  }

  /**
   * POST /applications/{id}/attachments — multipart upload (≤10 MB, A(edit)/P).
   *
   * The server scans the file asynchronously with ClamAV. The response carries
   * `scanned=false` until the worker finishes. Errors: 413 (too large), 415
   * (type), 429 (rate limit), 503 (storage off).
   */
  uploadAttachment(
    id: Uuid,
    file: File,
    opts: { fieldKey?: string | null } = {},
  ): Observable<Attachment> {
    const form = new FormData();
    form.append('file', file);
    if (opts.fieldKey) form.append('field_key', opts.fieldKey);
    return this.http
      .post<AttachmentOutWire>(`${this.base}/applications/${id}/attachments`, form)
      .pipe(map(mapAttachment));
  }

  /**
   * POST /apply/attachments — a file of the wizard before the application exists.
   *
   * The first upload of a draft has no token: an anonymous caller then sends an ALTCHA
   * solution (`altcha`), a logged-in caller none. The response carries the token; every
   * later upload sends it in the `X-Draft-Token` header (never in the URL), and needs no
   * ALTCHA. Errors: 400 (ALTCHA), 413 (file or draft too large), 415 (type), 422 (token
   * unknown or expired), 429 (rate limit), 503 (storage off).
   */
  uploadDraftAttachment(
    file: File,
    opts: {
      token?: string | null;
      altcha?: string | null;
      fieldKey?: string | null;
    } = {},
  ): Observable<DraftUpload> {
    const form = new FormData();
    form.append('file', file);
    if (opts.fieldKey) form.append('field_key', opts.fieldKey);
    if (!opts.token && opts.altcha) form.append('altcha', opts.altcha);
    const headers = opts.token ? new HttpHeaders({ [DRAFT_TOKEN_HEADER]: opts.token }) : undefined;
    return this.http
      .post<DraftAttachmentOutWire>(`${this.base}/apply/attachments`, form, { headers })
      .pipe(
        map((wire) => ({
          attachment: mapAttachment(wire),
          draftToken: wire.draftToken,
          draftExpiresAt: wire.draftExpiresAt,
        })),
      );
  }

  /** DELETE /apply/attachments/{id} — remove a draft file; the token must own it. */
  deleteDraftAttachment(attachmentId: Uuid, token: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/apply/attachments/${attachmentId}`, {
      headers: new HttpHeaders({ [DRAFT_TOKEN_HEADER]: token }),
    });
  }

  /** GET /applications/{id}/attachments — existing attachments (panel hydration). */
  listAttachments(id: Uuid): Observable<Attachment[]> {
    return this.http
      .get<AttachmentOutWire[]>(`${this.base}/applications/${id}/attachments`, {
        context: readContext({ quiet: true, detail: true }),
      })
      .pipe(map((list) => list.map(mapAttachment)));
  }

  /**
   * GET /attachments/{id} — short-lived signed MinIO URL. 409 = not yet scanned
   * clean / quarantined, 410 = expired/consumed.
   */
  attachmentUrl(attachmentId: Uuid): Observable<SignedUrl> {
    return this.http
      .get<SignedUrlOutWire>(`${this.base}/attachments/${attachmentId}`, {
        context: skipLoading(),
      })
      .pipe(map(mapSignedUrl));
  }

  /** DELETE /attachments/{id} — delete an attachment (principal/applicant/creator). */
  deleteAttachment(attachmentId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/attachments/${attachmentId}`);
  }

  /**
   * GET /votes/{id} — vote state + tally.
   *
   * `VoteOut` is a `_CamelModel` (camelCase) and needs no mapper layer. For a
   * `secret` vote the server returns only `counts` in `tally`.
   */
  /** `quiet` skips the global overlay for a tally refresh after casting. */
  getVote(id: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<Vote> {
    return this.http.get<Vote>(`${this.base}/votes/${id}`, {
      context: readContext(opts),
    });
  }

  /**
   * GET /votes — the votes the caller can read, the open ones first, with the own
   * ballot state of each row and no tally. The server applies the read rule of
   * `GET /votes/{id}`. The page shows its own placeholder, so the call skips the global
   * overlay.
   */
  listVotes(query: VoteListQuery = {}): Observable<Page<VoteListItem>> {
    const params = httpParams({
      status: query.status ?? [],
      gremiumId: query.gremiumId || undefined,
      q: query.q || undefined,
      kind: query.kind || undefined,
      cancelledReason: query.cancelledReason,
      limit: query.limit,
      offset: query.offset,
    });
    return this.http.get<Page<VoteListItem>>(`${this.base}/votes`, {
      params,
      context: skipLoading(),
    });
  }

  /**
   * POST /votes/{id}/ballot — cast a ballot (`choice` ∈ config.options).
   *
   * A ballot never changes after the cast. A second cast gives 409 with the code
   * `already_voted`. Another 409 means that the vote is not open. 403 = not
   * eligible. The components evaluate the status. A personnel election with several
   * candidates takes the list of the chosen candidate ids (`[]` = full abstention). A
   * single or multi poll takes the chosen option ids, a date poll one answer per date.
   */
  castBallot(id: Uuid, choice: BallotChoice, asDelegation = false): Observable<BallotResult> {
    return this.http.post<BallotResult>(`${this.base}/votes/${id}/ballot`, {
      choice,
      asDelegation,
    });
  }

  /**
   * POST /votes — create a poll of a Gremium, without a meeting (gremium `vote.manage`).
   * Without `draft` it opens at once and the members get the mail `poll_started`.
   */
  createPoll(body: PollCreateBody): Observable<Vote> {
    return this.http.post<Vote>(`${this.base}/votes`, body);
  }

  /**
   * POST /votes — create an Umlaufverfahren of a Gremium (gremium `vote.manage`). Its end
   * lies at least `circularMinDays` days ahead (422 `circular_window_too_short`).
   */
  createCircular(body: CircularCreateBody): Observable<Vote> {
    return this.http.post<Vote>(`${this.base}/votes`, body);
  }

  /** GET /votes/circular-rules — the least number of days of an Umlaufverfahren. */
  circularRules(): Observable<{ readonly minDays: number }> {
    return this.http.get<{ readonly minDays: number }>(`${this.base}/votes/circular-rules`, {
      context: skipLoading(),
    });
  }

  /** POST /votes/{id}/objection — object to an open Umlaufverfahren; this cancels it. */
  objectToCircular(voteId: Uuid): Observable<Vote> {
    return this.http.post<Vote>(`${this.base}/votes/${voteId}/objection`, {});
  }

  /** POST /meetings — create a meeting (gremium `session.manage`, or admin). */
  createMeeting(body: MeetingCreateBody): Observable<Meeting> {
    return this.http.post<MeetingOutWire>(`${this.base}/meetings`, body).pipe(map(mapMeeting));
  }

  /** GET /committees/{id}/meeting-members — protokollant candidates (P(session.manage)). */
  listMeetingMembers(gremiumId: Uuid): Observable<MeetingMember[]> {
    return this.http.get<MeetingMember[]>(`${this.base}/committees/${gremiumId}/meeting-members`, {
      context: skipLoading(),
    });
  }

  /**
   * GET /meetings — list meetings (newest first), optionally gremium-filtered.
   *
   * `range` limits the list to the meetings with a planned date from `from` to `to`
   * (`YYYY-MM-DD`, both included). The calendar view reads one month this way; a
   * meeting without a date is then not in the list.
   */
  listMeetings(gremiumId?: Uuid, range?: { from: string; to: string }): Observable<Meeting[]> {
    const params = httpParams({
      gremiumId: gremiumId || undefined,
      dateFrom: range?.from,
      dateTo: range?.to,
    });
    return this.http
      .get<MeetingOutWire[]>(`${this.base}/meetings`, { params, context: skipLoading() })
      .pipe(map((items) => items.map(mapMeeting)));
  }

  /**
   * GET /meetings/timeline — keyset-paginated timeline around *now*.
   *
   * `direction: 'upcoming'` runs forward in time. `'past'` runs backward for
   * the infinite scroll upward. `cursor` comes from `nextCursor` of the
   * previous page. A `null` or empty cursor starts at *now*.
   * `nextCursor === null` marks the end of the direction.
   */
  /**
   * Global search across every kind of record the caller may see.
   *
   * `skipLoading` on purpose: the palette runs this on every keystroke, and the global
   * overlay flashing on each one would be worse than no feedback at all. The palette
   * shows its own inline state.
   */
  search(q: string): Observable<SearchResults> {
    const params = new HttpParams().set('q', q.trim()).set('lang', this.i18n.uiLocale());
    return this.http.get<SearchResults>(`${this.base}/search`, {
      params,
      context: skipLoading(),
    });
  }

  listMeetingsTimeline(opts: {
    direction: TimelineDirection;
    cursor?: string | null;
    limit?: number;
    gremiumId?: Uuid;
    q?: string;
  }): Observable<MeetingPage> {
    const params = httpParams({
      direction: opts.direction,
      cursor: opts.cursor || undefined,
      limit: opts.limit || undefined,
      gremiumId: opts.gremiumId || undefined,
      q: opts.q?.trim() || undefined,
    });
    return this.http
      .get<MeetingPageWire>(`${this.base}/meetings/timeline`, { params, context: skipLoading() })
      .pipe(map(mapMeetingPage));
  }

  /**
   * GET /meetings/committees — gremien for the meeting-overview filter.
   *
   * The list holds every Gremium with at least ONE meeting the user may read.
   * It is not the list of member Gremien. The response is already camelCase
   * (`id`/`name`) and needs no wire mapping.
   *
   * It uses `skipLoading` like the timeline beside it, because it fills a filter dropdown while the
   * list loads its own rows, and without it the page showed its own placeholder and the global
   * overlay at the same time.
   */
  listMeetingFilterGremien(): Observable<{ id: Uuid; name: string; logoUrl?: string | null }[]> {
    return this.http.get<{ id: Uuid; name: string; logoUrl?: string | null }[]>(`${this.base}/meetings/committees`, {
      context: skipLoading(),
    });
  }

  /** GET /meetings/{id} — meeting state + votes. */
  /** `quiet` skips the global overlay for a background reload after a vote action. */
  getMeeting(id: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<Meeting> {
    return this.http
      .get<MeetingOutWire>(`${this.base}/meetings/${id}`, {
        context: readContext(opts),
      })
      .pipe(map(mapMeeting));
  }

  /** PATCH /meetings/{id} — set status and/or the active application. */
  patchMeeting(id: Uuid, body: MeetingPatchBody): Observable<Meeting> {
    return this.http
      .patch<MeetingOutWire>(`${this.base}/meetings/${id}`, body)
      .pipe(map(mapMeeting));
  }

  /**
   * POST /meetings/{id}/minute-taker-handover — hand the minutes of a live meeting
   * over. `now` at once, `next_item` with the next agenda item.
   */
  handOverProtokollant(id: Uuid, principalId: Uuid, mode: HandoverMode): Observable<Meeting> {
    return this.http
      .post<MeetingOutWire>(`${this.base}/meetings/${id}/minute-taker-handover`, {
        principalId,
        mode,
      })
      .pipe(map(mapMeeting));
  }

  /** DELETE /meetings/{id}/minute-taker-handover — discard the planned handover. */
  cancelProtokollantHandover(id: Uuid): Observable<Meeting> {
    return this.http
      .delete<MeetingOutWire>(`${this.base}/meetings/${id}/minute-taker-handover`)
      .pipe(map(mapMeeting));
  }

  /** DELETE /meetings/{id} — delete a meeting (P(session.manage)/admin). */
  deleteMeeting(id: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/meetings/${id}`);
  }

  /** GET /meetings/{id}/attendance — roster of current members + status. */
  /** `quiet` skips the global overlay for a roster reload in a dialog. */
  listAttendance(meetingId: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<Attendance[]> {
    return this.http.get<Attendance[]>(`${this.base}/meetings/${meetingId}/attendance`, {
      context: readContext(opts),
    });
  }

  /**
   * PUT /meetings/{id}/attendance/me — report the own attendance (present or excused).
   * `note` is the reason of an excuse. Leave it out to keep the stored reason; `null`
   * removes it.
   */
  setOwnAttendance(
    meetingId: Uuid,
    status: SelfAttendanceStatus,
    note?: string | null,
  ): Observable<Attendance[]> {
    return this.http.put<Attendance[]>(
      `${this.base}/meetings/${meetingId}/attendance/me`,
      attendanceBody(status, note),
    );
  }

  /**
   * POST /meetings/{id}/attendance/me/late-excuse — change the own absence of a closed
   * meeting to an excuse, with the reason (spec 000922). 409 `late_excuse_expired` after the period.
   */
  excuseLate(meetingId: Uuid, note: string): Observable<Attendance[]> {
    return this.http.post<Attendance[]>(`${this.base}/meetings/${meetingId}/attendance/me/late-excuse`, {
      note,
    });
  }

  /** PUT /meetings/{id}/attendance/{principalId} — set a member (meeting lead). */
  setMemberAttendance(
    meetingId: Uuid,
    principalId: Uuid,
    status: AttendanceStatus,
    note?: string | null,
  ): Observable<Attendance[]> {
    return this.http.put<Attendance[]>(
      `${this.base}/meetings/${meetingId}/attendance/${principalId}`,
      attendanceBody(status, note),
    );
  }

  /** DELETE /meetings/{id}/attendance/{principalId} — reset a member to "open" (meeting lead). */
  resetMemberAttendance(meetingId: Uuid, principalId: Uuid): Observable<Attendance[]> {
    return this.http.delete<Attendance[]>(
      `${this.base}/meetings/${meetingId}/attendance/${principalId}`,
    );
  }

  /** GET /meetings/{id}/agenda — assigned applications (ordered). */
  /** `quiet` skips the global overlay for a reload after a WS event or mutation. */
  listAgenda(meetingId: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<AgendaItem[]> {
    return this.http.get<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda`, {
      context: readContext(opts),
    });
  }

  /** GET /meetings/{id}/agenda/assignable — vote applications not yet on the agenda. */
  listAssignableApplications(meetingId: Uuid): Observable<AssignableApplication[]> {
    return this.http.get<AssignableApplication[]>(
      `${this.base}/meetings/${meetingId}/agenda/assignable`,
      { context: skipLoading() },
    );
  }

  /** GET /meetings/{id}/agenda/assignable-plans — the plans that the agenda can take (meeting lead). */
  listAssignablePlans(meetingId: Uuid): Observable<AssignablePlans> {
    return this.http.get<AssignablePlans>(`${this.base}/meetings/${meetingId}/agenda/assignable-plans`, {
      context: skipLoading(),
    });
  }

  /** POST /meetings/{id}/agenda — put a waiting version of a Haushaltsplan on the agenda. */
  addAgendaPlan(
    meetingId: Uuid,
    planVersionId: Uuid,
    nonPublic = false,
    estimatedMinutes?: number,
  ): Observable<AgendaItem[]> {
    return this.http.post<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda`, {
      planVersionId,
      nonPublic,
      ...minutesBody(estimatedMinutes),
    });
  }

  /**
   * POST /meetings/{id}/agenda — put an application on the agenda (meeting lead).
   * `nonPublic` marks the new item as non-public (NÖ) at once.
   */
  addAgendaItem(
    meetingId: Uuid,
    applicationId: Uuid,
    nonPublic = false,
    estimatedMinutes?: number,
  ): Observable<AgendaItem[]> {
    return this.http.post<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda`, {
      applicationId,
      nonPublic,
      ...minutesBody(estimatedMinutes),
    });
  }

  /**
   * POST /meetings/{id}/agenda — create a free-text agenda item (no application).
   * `nonPublic` marks the new item as non-public (NÖ) at once. A `description` becomes
   * the start of the item text as a block quote (spec 000861).
   */
  addAgendaFreetext(
    meetingId: Uuid,
    title: string,
    nonPublic = false,
    description?: string,
    estimatedMinutes?: number,
  ): Observable<AgendaItem[]> {
    return this.http.post<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda`, {
      title,
      nonPublic,
      ...(description ? { description } : {}),
      ...minutesBody(estimatedMinutes),
    });
  }

  /**
   * POST /meetings/{id}/agenda — put a to-do of the gremium board on the agenda. The item
   * takes the card title, and the server links the card to the item.
   */
  addAgendaTodo(
    meetingId: Uuid,
    todoId: Uuid,
    nonPublic = false,
    estimatedMinutes?: number,
  ): Observable<AgendaItem[]> {
    return this.http.post<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda`, {
      todoId,
      nonPublic,
      ...minutesBody(estimatedMinutes),
    });
  }

  /**
   * PUT /meetings/{id}/agenda/{itemId}/duration — set or clear the estimated duration of an
   * item in minutes, 1 to 480 (spec 001140). `null` clears it.
   */
  setAgendaDuration(meetingId: Uuid, itemId: Uuid, minutes: number | null): Observable<AgendaItem[]> {
    return this.http.put<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/${itemId}/duration`, {
      minutes,
    });
  }

  /** DELETE /meetings/{id}/agenda/{itemId} — remove an item from the agenda. */
  removeAgendaItem(meetingId: Uuid, itemId: Uuid): Observable<AgendaItem[]> {
    return this.http.delete<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/${itemId}`);
  }

  /** PATCH /meetings/{id}/agenda/{itemId} — set the markdown text of an item. */
  setAgendaBody(meetingId: Uuid, itemId: Uuid, body: string): Observable<AgendaItem[]> {
    return this.http.patch<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/${itemId}`, {
      body,
    });
  }

  /** PATCH /meetings/{id}/agenda/{itemId} — rename a free-text item (set title). */
  renameAgendaItem(meetingId: Uuid, itemId: Uuid, title: string): Observable<AgendaItem[]> {
    return this.http.patch<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/${itemId}`, {
      title,
    });
  }

  /** PATCH /meetings/{id}/agenda/{itemId} — mark an item (non-)public. */
  setAgendaNonPublic(meetingId: Uuid, itemId: Uuid, nonPublic: boolean): Observable<AgendaItem[]> {
    return this.http.patch<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/${itemId}`, {
      nonPublic,
    });
  }

  /** PUT /meetings/{id}/agenda/{itemId}/done — set or remove the done mark of an item. */
  setAgendaDone(meetingId: Uuid, itemId: Uuid, done: boolean): Observable<AgendaItem[]> {
    return this.http.put<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/${itemId}/done`, {
      done,
    });
  }

  /** PUT /meetings/{id}/agenda/order — order items in the supplied sequence. */
  reorderAgenda(meetingId: Uuid, itemIds: Uuid[]): Observable<AgendaItem[]> {
    return this.http.put<AgendaItem[]>(`${this.base}/meetings/${meetingId}/agenda/order`, {
      itemIds,
    });
  }

  /**
   * POST /meetings/{id}/votes — create and open a live vote for an application,
   * with a motion for the protocol. `draft` only prepares it: the vote stays a draft,
   * also in a planned meeting, until `openPreparedMeetingVote`. The response is the
   * updated meeting.
   */
  openMeetingVote(
    meetingId: Uuid,
    body: {
      agendaItemId: Uuid;
      question?: string | null;
      options?: string[];
      majorityRule?: MajorityRule;
      secret?: boolean;
      quorumPercent?: number | null;
      /** Admitted guests vote too (no quorum). `undefined` lets the server choose. */
      guestsVote?: boolean | null;
      /** The decision proposal of an application item. */
      proposal?: DecisionProposal | null;
      /** `election` opens a personnel election on a free-text item. */
      kind?: VoteKind;
      seats?: number;
      candidates?: { name: string; principalId?: Uuid | null }[];
      /** `poll` opens a poll on a free-text item: its mode and options. */
      poll?: PollIn;
      /** Prepare the question only; it opens later. */
      draft?: boolean;
      /** Repeat this closed vote of the same agenda item ("Erneut abstimmen"). */
      repeatOf?: Uuid;
    },
  ): Observable<Meeting> {
    return this.http
      .post<MeetingOutWire>(`${this.base}/meetings/${meetingId}/votes`, body)
      .pipe(map(mapMeeting));
  }

  /**
   * PUT /meetings/{id}/votes/{voteId} — change a prepared (draft) vote: the body of
   * the create without `draft` and `repeatOf`. The agenda item stays. The response is
   * the updated meeting.
   */
  updateMeetingVote(
    meetingId: Uuid,
    voteId: Uuid,
    body: Omit<Parameters<ApiClient['openMeetingVote']>[1], 'draft' | 'repeatOf'>,
  ): Observable<Meeting> {
    return this.http
      .put<MeetingOutWire>(`${this.base}/meetings/${meetingId}/votes/${voteId}`, body)
      .pipe(map(mapMeeting));
  }

  /**
   * POST /meetings/{id}/votes/{voteId}/open — open a prepared draft vote of a live
   * meeting. The server checks it again and counts the voters from the current roster.
   * The response is the updated meeting.
   */
  openPreparedMeetingVote(meetingId: Uuid, voteId: Uuid): Observable<Meeting> {
    return this.http
      .post<MeetingOutWire>(`${this.base}/meetings/${meetingId}/votes/${voteId}/open`, {})
      .pipe(map(mapMeeting));
  }

  /** GET /meetings/{id}/guests — the join requests and guests (`session.manage`). */
  listMeetingGuests(meetingId: Uuid): Observable<MeetingGuest[]> {
    return this.http.get<MeetingGuest[]>(`${this.base}/meetings/${meetingId}/guests`, {
      context: skipLoading(),
    });
  }

  /** POST /meetings/{id}/guests/{guestId}/{admit|reject|remove} — decide on a guest. */
  decideMeetingGuest(
    meetingId: Uuid,
    guestId: Uuid,
    action: 'admit' | 'reject' | 'remove',
  ): Observable<MeetingGuest> {
    return this.http.post<MeetingGuest>(
      `${this.base}/meetings/${meetingId}/guests/${guestId}/${action}`,
      {},
      { context: skipLoading() },
    );
  }

  /** POST /meetings/{id}/guests/{guestId}/rename — the lead corrects the name of a guest. */
  renameMeetingGuest(meetingId: Uuid, guestId: Uuid, displayName: string): Observable<MeetingGuest> {
    return this.http.post<MeetingGuest>(
      `${this.base}/meetings/${meetingId}/guests/${guestId}/rename`,
      { displayName },
    );
  }

  /** POST /meetings/{id}/guests/admit-all — admit every open request. */
  admitAllMeetingGuests(meetingId: Uuid): Observable<MeetingGuest[]> {
    return this.http.post<MeetingGuest[]>(
      `${this.base}/meetings/${meetingId}/guests/admit-all`,
      {},
    );
  }

  /** GET /committees/{id}/meeting-defaults — the defaults of a new meeting (`session.manage`). */
  meetingDefaults(gremiumId: Uuid): Observable<MeetingDefaults> {
    return this.http.get<MeetingDefaults>(`${this.base}/committees/${gremiumId}/meeting-defaults`, {
      context: skipLoading(),
    });
  }

  /** GET /meetings/{id}/join-link — the join code, URL and QR matrix (`session.manage`). */
  getJoinLink(meetingId: Uuid): Observable<JoinLink> {
    return this.http.get<JoinLink>(`${this.base}/meetings/${meetingId}/join-link`, {
      context: skipLoading(),
    });
  }

  /** POST /meetings/{id}/join-code/rotate — a new code; the open requests become void. */
  rotateJoinCode(meetingId: Uuid): Observable<JoinLink> {
    return this.http.post<JoinLink>(`${this.base}/meetings/${meetingId}/join-code/rotate`, {});
  }

  /**
   * GET /meetings/join/{code} — the meeting of a join code, for a logged-in principal who
   * can read it (403 else, 404 for an unknown code or a closed meeting).
   */
  meetingOfJoinCode(code: string): Observable<{ meetingId: Uuid }> {
    return this.http.get<{ meetingId: Uuid }>(`${this.base}/meetings/join/${code}`, {
      context: skipLoading(),
    });
  }

  /** GET /public/meetings/{code} — the head of a public meeting (no login). */
  publicMeeting(code: string): Observable<PublicMeetingHead> {
    return this.http.get<PublicMeetingHead>(`${this.base}/public/meetings/${code}`, {
      context: skipLoading(),
    });
  }

  /**
   * POST /public/meetings/join/{code} — ask to join. The server sets the HttpOnly device
   * cookie; the page never sees the token.
   */
  joinPublicMeeting(code: string, displayName: string, altcha: string | null): Observable<GuestMe> {
    return this.http.post<GuestMe>(`${this.base}/public/meetings/join/${code}`, {
      displayName,
      altcha,
    });
  }

  /** GET /public/meetings/{code}/me — the own request or participation of this device. */
  guestMe(code: string): Observable<GuestMe> {
    return this.http.get<GuestMe>(`${this.base}/public/meetings/${code}/me`, {
      context: skipLoading(),
    });
  }

  /** PATCH /public/meetings/{code}/me — change the name of an open request. */
  renameGuestMe(code: string, displayName: string): Observable<GuestMe> {
    return this.http.patch<GuestMe>(`${this.base}/public/meetings/${code}/me`, { displayName });
  }

  /** DELETE /public/meetings/{code}/me — withdraw the request or leave the meeting. */
  leavePublicMeeting(code: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/public/meetings/${code}/me`);
  }

  /** POST /public/meetings/{code}/votes/{voteId}/ballot — the ballot of an admitted guest. */
  castGuestBallot(code: string, voteId: Uuid, choice: BallotChoice): Observable<BallotResult> {
    return this.http.post<BallotResult>(
      `${this.base}/public/meetings/${code}/votes/${voteId}/ballot`,
      { choice },
    );
  }

  /** DELETE /meetings/{id}/votes/{voteId} — delete a motion (incl. ballots). */
  deleteMeetingVote(meetingId: Uuid, voteId: Uuid): Observable<Meeting> {
    return this.http
      .delete<MeetingOutWire>(`${this.base}/meetings/${meetingId}/votes/${voteId}`)
      .pipe(map(mapMeeting));
  }

  /** POST /votes/{id}/open — open a vote, a live one too (gremium `vote.manage` or
   *  `session.manage`). */
  openVote(voteId: Uuid): Observable<void> {
    return this.http.post<void>(`${this.base}/votes/${voteId}/open`, {});
  }

  /** POST /votes/{id}/close — close a vote → result → flow branch. The close
   *  always ends the vote. `branchFired: false` means that the pass or fail
   *  transition is blocked and a person must fire it by hand. */
  closeVote(voteId: Uuid): Observable<VoteClosed> {
    return this.http.post<VoteClosed>(`${this.base}/votes/${voteId}/close`, {});
  }

  /**
   * GET /budget-plan-versions/{id}/readable — say if the reader may read the
   * Haushaltsplan that holds this version. The vote of a step links to the plan only
   * then. The server answers 200 for a reader without the right too (spec 000928).
   */
  planOfVersionReadable(versionId: Uuid): Observable<boolean> {
    return this.http
      .get<{ readonly readable: boolean }>(`${this.base}/budget-plan-versions/${versionId}/readable`, { context: skipLoading() })
      .pipe(
        map((answer) => answer.readable),
        catchError(() => of(false)),
      );
  }

  /** POST /votes/{id}/draw-lot — draw the lot of a tied election (vote manager). */
  drawElectionLot(voteId: Uuid): Observable<Vote> {
    return this.http.post<Vote>(`${this.base}/votes/${voteId}/draw-lot`, {});
  }

  /** POST /votes/{id}/next-round — create the draft of the next Wahlgang of an election. */
  nextElectionRound(voteId: Uuid): Observable<Vote> {
    return this.http.post<Vote>(`${this.base}/votes/${voteId}/next-round`, {});
  }

  /** POST /votes/{id}/cancel — cancel a vote: no result, no branch. */
  cancelVote(voteId: Uuid): Observable<void> {
    return this.http.post<void>(`${this.base}/votes/${voteId}/cancel`, {});
  }

  /**
   * DELETE /votes/{id} — remove a standalone vote that never opened.
   *
   * The server answers 409 with `vote_meeting_bound`, `vote_not_draft` or
   * `vote_has_ballots`. Use `cancel` for a vote that is already open.
   */
  deleteVote(voteId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/votes/${voteId}`);
  }

  /** GET /site-config — public (auth-free) active branding config. */
  publicSiteConfig(version: string | null = null): Observable<PublicSiteConfig> {
    return this.http.get<PublicSiteConfig>(`${this.base}/site-config`, {
      params: version ? { v: version } : {},
    });
  }

  /** POST /meetings/{id}/protocol — create or load the protocol (idempotent). */
  loadProtocol(meetingId: Uuid): Observable<Protocol> {
    return this.http
      .post<ProtocolOutWire>(`${this.base}/meetings/${meetingId}/protocol`, {})
      .pipe(map(mapProtocol));
  }

  /** GET /meetings/{id}/protocol — read the protocol (404 if none).

      Use this route for reload and status polling. The default write rate limit
      does not apply to a GET. The 4s poll over the POST route soon hit 429. */
  getProtocol(meetingId: Uuid, opts: { quiet?: boolean; detail?: boolean } = {}): Observable<Protocol> {
    return this.http
      .get<ProtocolOutWire>(`${this.base}/meetings/${meetingId}/protocol`, {
        context: readContext(opts),
      })
      .pipe(map(mapProtocol));
  }

  /** GET /meetings/{id}/known-names — the first and last names for the automatic blackout (spec 000970). */
  getKnownNames(meetingId: Uuid): Observable<readonly KnownName[]> {
    return this.http.get<readonly KnownName[]>(`${this.base}/meetings/${meetingId}/known-names`, {
      context: skipLoading(),
    });
  }

  /** PATCH /protocols/{id} — update markdown. */
  updateProtocol(protocolId: Uuid, markdown: string): Observable<Protocol> {
    return this.http
      .patch<ProtocolOutWire>(`${this.base}/protocols/${protocolId}`, { markdown })
      .pipe(map(mapProtocol));
  }

  /** POST /protocols/{id}/votes — embed vote snippets server-side. */
  embedVotes(protocolId: Uuid, voteIds: Uuid[]): Observable<Protocol> {
    const body: ProtocolVotesBody = { voteIds };
    return this.http
      .post<ProtocolOutWire>(`${this.base}/protocols/${protocolId}/votes`, body)
      .pipe(map(mapProtocol));
  }

  /** PATCH /protocols/{id} — hold a protocol back from the public page, or publish it
   *  again (`publicWithheld`). It works on a final protocol too; it needs the right to
   *  finalize in the gremium. */
  setProtocolWithheld(protocolId: Uuid, publicWithheld: boolean): Observable<Protocol> {
    return this.http
      .patch<ProtocolOutWire>(`${this.base}/protocols/${protocolId}`, { publicWithheld })
      .pipe(map(mapProtocol));
  }

  /**
   * POST /protocols/{id}/draft-mail — send the PDF of a draft, with the watermark
   * "Entwurf", to the members of the Gremium (spec 000925). The state stays `draft`.
   */
  sendProtocolDraft(
    protocolId: Uuid,
  ): Observable<{ readonly recipients: number; readonly draftSentAt?: string | null }> {
    return this.http.post<{ readonly recipients: number; readonly draftSentAt?: string | null }>(
      `${this.base}/protocols/${protocolId}/draft-mail`,
      {},
    );
  }

  /**
   * PUT /protocols/{id}/approval — mark a final protocol as approved by `meetingId`;
   * `null` removes the mark (DELETE). Needs the right to finalize (spec 000924).
   */
  setProtocolApproval(protocolId: Uuid, meetingId: Uuid | null): Observable<Protocol> {
    const url = `${this.base}/protocols/${protocolId}/approval`;
    const req = meetingId
      ? this.http.put<ProtocolOutWire>(url, { meetingId })
      : this.http.delete<ProtocolOutWire>(url);
    return req.pipe(map(mapProtocol));
  }

  /**
   * POST /protocols/{id}/reopen — set a final protocol back to draft. Needs the right to
   * finalize; 409 `protocol_approved` with an approval mark (spec 000983).
   */
  reopenProtocol(protocolId: Uuid): Observable<Protocol> {
    return this.http
      .post<ProtocolOutWire>(`${this.base}/protocols/${protocolId}/reopen`, {})
      .pipe(map(mapProtocol));
  }

  /**
   * POST /protocols/{id}/send — mail the stored PDF of a final protocol to the members and
   * the mailing list. Needs the right to finalize; 409 `protocol_not_final` or
   * `protocol_no_recipients` (spec 003019).
   */
  sendProtocol(protocolId: Uuid): Observable<{ recipients: number; protocol: Protocol }> {
    return this.http
      .post<ProtocolSendOutWire>(`${this.base}/protocols/${protocolId}/send`, {})
      .pipe(map(({ recipients, protocol }) => ({ recipients, protocol: mapProtocol(protocol) })));
  }

  /** POST /protocols/{id}/finalize — →PDF (typst) → MinIO, without a mail (spec 003019).
   *  `publicWithheld` keeps the protocol of a public gremium off the public page. */
  finalizeProtocol(
    protocolId: Uuid,
    opts: { publicWithheld?: boolean } = {},
  ): Observable<Protocol> {
    const body = opts.publicWithheld === undefined ? {} : { publicWithheld: opts.publicWithheld };
    return this.http
      .post<ProtocolOutWire>(`${this.base}/protocols/${protocolId}/finalize`, body)
      .pipe(map(mapProtocol));
  }

  /** GET /auth/me/profile — the SSO claims of the signed-in person (spec 001120). */
  getMyProfile(): Observable<Profile> {
    return this.http.get<Profile>(`${this.base}/auth/me/profile`, { context: skipLoading() });
  }

  /** GET /notifications/preferences — own toggles (full catalog). */
  listNotificationPreferences(): Observable<NotificationPreference[]> {
    return this.http.get<NotificationPreference[]>(`${this.base}/notifications/preferences`, {
      context: skipLoading(),
    });
  }

  /** PUT /notifications/preferences — set own toggles (bulk). */
  setNotificationPreferences(
    preferences: NotificationPreference[],
  ): Observable<NotificationPreference[]> {
    return this.http.put<NotificationPreference[]>(`${this.base}/notifications/preferences`, {
      preferences,
    });
  }

  /** GET /push/key — the public VAPID key of the platform. */
  getPushKey(): Observable<PushKey> {
    return this.http.get<PushKey>(`${this.base}/push/key`, { context: skipLoading() });
  }

  /** GET /push/devices — the own devices with push. */
  listPushDevices(): Observable<PushDevice[]> {
    return this.http.get<PushDevice[]>(`${this.base}/push/devices`, { context: skipLoading() });
  }

  /** POST /push/devices — store the subscription of this device. */
  addPushDevice(device: PushDeviceIn): Observable<PushDevice> {
    return this.http.post<PushDevice>(`${this.base}/push/devices`, device);
  }

  /** DELETE /push/devices/{id} — remove one own device. */
  removePushDevice(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/push/devices/${encodeURIComponent(id)}`);
  }

  /** GET /push/preferences — the own push switch of every kind. */
  listPushPreferences(): Observable<NotificationPreference[]> {
    return this.http.get<NotificationPreference[]>(`${this.base}/push/preferences`, {
      context: skipLoading(),
    });
  }

  /** PUT /push/preferences — set the own push switches (bulk). */
  setPushPreferences(preferences: NotificationPreference[]): Observable<NotificationPreference[]> {
    return this.http.put<NotificationPreference[]>(`${this.base}/push/preferences`, {
      preferences,
    });
  }

  /** GET /oauth/grants — own active agent/MCP grants. */
  listGrants(): Observable<OAuthGrant[]> {
    return this.http.get<OAuthGrant[]>(`${this.base}/oauth/grants`, {
      context: skipLoading(),
    });
  }

  /** DELETE /oauth/grants/{id} — revoke one of your own grants. */
  revokeGrant(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/oauth/grants/${id}`);
  }

  /** DELETE /oauth/grants — revoke all your own grants (kill switch). */
  revokeAllGrants(): Observable<void> {
    return this.http.delete<void>(`${this.base}/oauth/grants`);
  }

  /** GET /oauth/consent-request — pending authorize request for the consent FE. */
  consentRequest(): Observable<ConsentRequest> {
    return this.http.get<ConsentRequest>(`${this.base}/oauth/consent-request`, {
      context: skipLoading(),
    });
  }

  /** POST /oauth/consent — approve/reject scope+lifetime → redirect URL. */
  submitConsent(body: {
    approve: boolean;
    scopes: string[];
    lifetime: string;
  }): Observable<{ redirect: string }> {
    return this.http.post<{ redirect: string }>(`${this.base}/oauth/consent`, body);
  }

  /** GET /mcp/config — ready-made mcpServers snippet for this platform (P(`mcp.use`)). */
  mcpConfig(): Observable<McpSetup> {
    return this.http.get<McpSetup>(`${this.base}/mcp/config`);
  }

  /** GET /mcp/package — MCP source package as .tar.gz (P(`mcp.use`)). */
  downloadMcpPackage(): Observable<Blob> {
    return this.http.get(`${this.base}/mcp/package`, { responseType: 'blob' });
  }
}

/** Build an attendance body. It sends `note` only when the caller gives one (or `null`). */
function attendanceBody(
  status: AttendanceStatus,
  note: string | null | undefined,
): { readonly status: AttendanceStatus; readonly note?: string | null } {
  return note === undefined ? { status } : { status, note };
}

/**
 * The query of the application list and of its XLSX export as HTTP params.
 *
 * An array value repeats its key once per entry (`?state=a&state=b`). An empty
 * array, `undefined` and `null` add nothing. The export (`forExport`) leaves out the
 * paging keys, because the file holds every matching row.
 */
function listParams(query: ApplicationListQuery, forExport: boolean): HttpParams {
  const kept = Object.entries(query).filter(
    ([key]) => !(forExport && (key === 'limit' || key === 'offset')),
  );
  return httpParams(Object.fromEntries(kept) as Readonly<Record<string, ParamValue>>);
}

