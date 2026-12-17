/**
 * API of the tab "Teams" (`/api/teams`). Every call reads, except `saveInfo`, the
 * save of the Info tab (team permission `team.info.edit`), and `notify`, the message to the
 * members (team permission `team.member.notify`).
 *
 * The server shows a team to an active member, to `team.view` and to the admin
 * role. Any other caller gets 404 for a team, so a hidden team looks like a missing
 * one. The client only binds the data; the server stays authoritative for RBAC.
 *
 * The excuse text of an attendance is in no answer, also not for the person: the tab
 * shows the status only.
 */
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { IsoDateTime, Uuid } from '@core/api/models';
import { detailContext } from '@core/cache/cache.interceptor';
import { skipLoading } from '@stupa-makers/ui-kit';
import { httpParams } from './http-params';

/** A text per locale, for example the name of a team role (`{ de, en }`). */
export type LocalizedText = Readonly<Record<string, string>>;

export type TeamMeetingStatus = 'planned' | 'live' | 'closed';
export type TeamProtocolStatus = 'draft' | 'rendering' | 'final';
/**
 * The state of one person in one closed meeting. `seat` and `noSeat` are the states of a
 * pool substitute (spec 001310): a pool seat taken, or none.
 */
export type TeamAttendanceState =
  | 'present'
  | 'excused'
  | 'absent'
  | 'delegated'
  | 'seat'
  | 'no_seat';
/** `application`: a vote on an application; `motion`: a free motion; `election`. */
export type TeamDecisionKind = 'application' | 'election' | 'motion';
/** `passed` includes an election with a winner; `rejected` includes a tie. */
export type TeamDecisionResultFilter = 'passed' | 'rejected';

/** The live meeting of a team, else its next planned meeting. */
export interface TeamNextMeeting {
  readonly id: Uuid;
  readonly title: string;
  /** `YYYY-MM-DD`, or null for a meeting without a date. */
  readonly date: string | null;
  /** `HH:MM:SS`. */
  readonly startTime: string | null;
  readonly status: TeamMeetingStatus;
}

/** One membership (`GET /teams/{id}/members`). */
export interface TeamMember {
  readonly principalId: Uuid;
  readonly displayName: string | null;
  readonly email: string | null;
  readonly roleId: Uuid;
  readonly roleKey: string;
  readonly roleName: LocalizedText;
  readonly isSelf: boolean;
}

/** One meeting of a team (`GET /teams/{id}/meetings`). */
export interface TeamMeeting {
  readonly id: Uuid;
  readonly title: string;
  readonly date: string | null;
  readonly startTime: string | null;
  readonly endTime: string | null;
  readonly status: TeamMeetingStatus;
  readonly agendaItemCount: number;
  readonly presentCount: number;
  /** The members of the meeting window, plus the people with a record. */
  readonly memberCount: number;
  readonly protocolStatus: TeamProtocolStatus | null;
  /** The final protocol has the mark "genehmigt" (spec 000924). */
  readonly protocolApproved?: boolean;
  /** The values of the read of one meeting for the person (spec 003419). */
  readonly canEdit?: boolean;
  readonly canDelete?: boolean;
}

/** One month of the attendance range: `YYYY-MM` and the number of closed meetings. */
export interface TeamAttendanceMonth {
  readonly month: string;
  readonly meetings: number;
}

/** The attendance of one person in one month. */
export interface TeamAttendanceCell {
  readonly month: string;
  /** A membership overlaps the month; always true in a pool row. */
  readonly member: boolean;
  /** Present meetings; in a pool row the pool seats. */
  readonly present: number;
  readonly excused: number;
  /** Meetings in which the person transferred the vote. */
  readonly delegated: number;
}

/** One person of the attendance matrix. */
export interface TeamAttendanceRow {
  readonly principalId: Uuid;
  readonly displayName: string | null;
  readonly roleKey: string | null;
  readonly roleName: LocalizedText | null;
  readonly isSelf: boolean;
  /** The unexcused absences of the chosen term (spec 000920, 000941). */
  readonly unexcused: number;
  /** One cell per month of `months`, in the same order. */
  readonly cells: readonly TeamAttendanceCell[];
  /** The row of a pool substitute: the cells count pool seats (spec 001310). */
  readonly pool?: boolean;
}

/** `GET /teams/{id}/attendance`: the matrix of a range of months. */
export interface TeamAttendance {
  readonly fromMonth: string;
  readonly toMonth: string;
  /** The first day of the chosen term (`YYYY-MM-DD`). `unexcused` counts from it. */
  readonly termStart: string;
  /** The first day of each term on offer, the newest first; the first one is the current term. */
  readonly terms: readonly string[];
  /** The number of unexcused absences in one term that ends a Mandat. */
  readonly absenceLimit: number;
  readonly months: readonly TeamAttendanceMonth[];
  readonly rows: readonly TeamAttendanceRow[];
}

/** One closed meeting of a month with the state of one person. */
export interface TeamMemberMeeting {
  readonly meetingId: Uuid;
  readonly title: string;
  readonly date: string | null;
  readonly startTime: string | null;
  readonly status: TeamAttendanceState;
  /** The person who received the vote, for `delegated`; the represented member, for `seat`. */
  readonly delegateName: string | null;
  /** The end of the late-excuse window, only on an own `absent` row while it is open (spec 000922). */
  readonly lateExcuseUntil?: string | null;
}

/** `GET /teams/{id}/attendance/{principalId}?month=`. */
export interface TeamMemberAttendance {
  readonly principalId: Uuid;
  readonly displayName: string | null;
  readonly month: string;
  readonly meetings: readonly TeamMemberMeeting[];
}

/** The sums of a closed motion. A vote list never names a voter. */
export interface TeamDecisionCounts {
  readonly yes: number;
  readonly no: number;
  readonly abstain: number;
}

/** One closed vote of a team. */
export interface TeamDecision {
  readonly id: Uuid;
  readonly question: string | null;
  readonly kind: TeamDecisionKind;
  readonly applicationId: Uuid | null;
  readonly applicationTitle: string | null;
  /** The requested amount of the application, as a decimal string ("2890.00"). */
  readonly amount: string | number | null;
  readonly secret: boolean;
  /** One of the five majority rules (`MajorityRule`); null for an election. */
  readonly majorityRule: string | null;
  /** The sums of a motion; null for an election. */
  readonly counts: TeamDecisionCounts | null;
  readonly ballots: number;
  /** `passed`, `rejected`, `tie`, `elected`, `runoff`, or null. */
  readonly result: string | null;
  /** The names of the elected candidates. */
  readonly elected: readonly string[];
  readonly meetingId: Uuid | null;
  readonly meetingTitle: string | null;
  readonly meetingDate: string | null;
  readonly closedAt: IsoDateTime | null;
}

/** One page of decisions, newest first. `nextCursor` is null on the last page. */
export interface TeamDecisionPage {
  readonly items: readonly TeamDecision[];
  readonly nextCursor: string | null;
}

/** The filters of `GET /teams/{id}/decisions`. An empty value is no filter. */
export interface TeamDecisionQuery {
  readonly cursor?: string | null;
  readonly q?: string | null;
  readonly result?: TeamDecisionResultFilter | null;
  readonly kind?: TeamDecisionKind | null;
  /** `YYYY-MM-DD`: only votes closed on this day or later. */
  readonly since?: string | null;
}

/** One labelled link of the Info tab: a label and an `https`, `http` or `mailto` URL. */
export interface TeamInfoLink {
  readonly label: string;
  readonly url: string;
}

/** The Info tab of a team (spec 001010, 001011, 001012, 001013, 001014, 001015). An unsaved Info has version 0. */
export interface TeamInfo {
  readonly bodyMd: string;
  readonly links: readonly TeamInfoLink[];
  readonly version: number;
  readonly updatedAt: IsoDateTime | null;
  readonly updatedByName: string | null;
  /** The caller holds `team.info.edit` in the team. */
  readonly canEdit: boolean;
}

/** A save of the Info tab: text and links together, with the version that was read. */
export interface TeamInfoSave {
  readonly bodyMd: string;
  readonly links: readonly TeamInfoLink[];
  readonly version: number;
}

/** A message to the members (spec 001850, 001851, 001852, 001853, 001854): a subject and a plain text. */
export interface TeamNotify {
  readonly subject: string;
  readonly message: string;
}

/** The result of a send: the number of recipients, never their addresses. */
export interface TeamNotifyResult {
  readonly recipients: number;
}

/**
 * The API calls of the tab "Teams". Every view of the tab has its own skeleton, so no call
 * shows the global overlay.
 */
@Injectable({ providedIn: 'root' })
export class TeamTabsApiService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  members(teamId: Uuid, former = false): Observable<TeamMember[]> {
    const params = former ? new HttpParams().set('former', 'true') : undefined;
    return this.http.get<TeamMember[]>(`${this.base}/teams/${teamId}/members`, {
      params,
      context: skipLoading(),
    });
  }

  /** Kept for the read ahead of the teams list: the first tab of a team shows at once. */
  meetings(teamId: Uuid): Observable<TeamMeeting[]> {
    return this.http.get<TeamMeeting[]>(`${this.base}/teams/${teamId}/meetings`, {
      context: detailContext(),
    });
  }

  /**
   * The months `from` to `to` (`YYYY-MM`). Without them the server gives the last six.
   * `term` is a day (`YYYY-MM-DD`) of the term that `unexcused` counts; with it and
   * without a range the server gives the months of this term (spec 000941).
   */
  attendance(
    teamId: Uuid,
    range: { from?: string; to?: string; term?: string } = {},
  ): Observable<TeamAttendance> {
    const params = httpParams({
      from: range.from || undefined,
      to: range.to || undefined,
      term: range.term || undefined,
    });
    return this.http.get<TeamAttendance>(`${this.base}/teams/${teamId}/attendance`, {
      params,
      context: skipLoading(),
    });
  }

  /**
   * GET /teams/{id}/attendance/export.xlsx — one row per person with the number of
   * closed ordinary meetings with `present`, for the days `from` to `to` (`YYYY-MM-DD`).
   * Needs `team.meeting.run` in the Team (spec 000923).
   */
  attendanceExport(teamId: Uuid, from: string, to: string): Observable<Blob> {
    return this.http.get(`${this.base}/teams/${teamId}/attendance/export.xlsx`, {
      params: new HttpParams().set('from', from).set('to', to),
      responseType: 'blob',
    });
  }

  /** `pool`: read the person as a pool substitute (states `seat` and `no_seat`). */
  memberAttendance(
    teamId: Uuid,
    principalId: Uuid,
    month: string,
    pool = false,
  ): Observable<TeamMemberAttendance> {
    const params = new HttpParams().set('month', month);
    return this.http.get<TeamMemberAttendance>(
      `${this.base}/teams/${teamId}/attendance/${principalId}`,
      { params: pool ? params.set('pool', 'true') : params, context: skipLoading() },
    );
  }

  decisions(teamId: Uuid, query: TeamDecisionQuery = {}): Observable<TeamDecisionPage> {
    const params = httpParams(
      Object.fromEntries(Object.entries(query).map(([key, value]) => [key, value || undefined])),
    );
    return this.http.get<TeamDecisionPage>(`${this.base}/teams/${teamId}/decisions`, {
      params,
      context: skipLoading(),
    });
  }

  /** The Info tab of a team: the Markdown text, the links and `canEdit`. */
  info(teamId: Uuid): Observable<TeamInfo> {
    return this.http.get<TeamInfo>(`${this.base}/teams/${teamId}/info`, {
      context: skipLoading(),
    });
  }

  /** Save text and links; a stale `version` gives 409 `team_info_version_conflict`. */
  saveInfo(teamId: Uuid, body: TeamInfoSave): Observable<TeamInfo> {
    return this.http.put<TeamInfo>(`${this.base}/teams/${teamId}/info`, body);
  }

  /** Mail a message to the members and the pool of the team (`team.member.notify`). */
  notify(teamId: Uuid, body: TeamNotify): Observable<TeamNotifyResult> {
    return this.http.post<TeamNotifyResult>(`${this.base}/teams/${teamId}/notify`, body);
  }
}
