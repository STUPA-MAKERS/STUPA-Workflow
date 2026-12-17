/**
 * API of the teams (`/api/teams`, spec 003074).
 *
 * A team can have sub-teams (`parentId`); the root team has none (`isRoot`). The list
 * shows the teams that the caller reads, with the role of the caller (`isMember`,
 * `roleKey`). Create, change, archive and delete are admin work (`org.admin.team.manage`); the
 * server stays authoritative for every right.
 */
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { API_BASE_URL } from '@core/api/api.config';
import type { Uuid } from '@core/api/models';
import type { TeamNextMeeting, LocalizedText } from '@core/api/team-tabs.service';
import { skipLoading } from '@stupa-makers/ui-kit';

/** A feature that a team switches on, for example `meetings` or `voting`. */
export type TeamFeature = 'meetings' | 'substitutes' | 'board' | 'info' | 'calendar';

/** A team in the list, with the role of the caller (`TeamOut`). */
export interface Team {
  readonly id: Uuid;
  readonly name: string;
  readonly parentId: Uuid | null;
  readonly parentName: string | null;
  /** The own board of the team when the caller reads it, else null. */
  readonly boardId: Uuid | null;
  readonly memberCount: number;
  /** The caller holds a role in the team. */
  readonly isMember: boolean;
  readonly roleKey: string | null;
  readonly roleName: LocalizedText | null;
  /** A meeting of the team runs now. */
  readonly live: boolean;
  readonly nextMeeting: TeamNextMeeting | null;
  /** The square logo of the CD variant (`/api/teams/{id}/logo`), else null. */
  readonly logoUrl: string | null;
  readonly features: readonly TeamFeature[];
  readonly isRoot: boolean;
  readonly archived: boolean;
  readonly defaultLang: string;
  readonly cdVariantId: Uuid | null;
}

/** A team with its sub-teams (`TeamDetailOut`). */
export interface TeamDetail {
  readonly team: Team;
  readonly subTeams: readonly Team[];
}

/** The body of `POST /teams` (`TeamCreate`). */
export interface TeamCreate {
  readonly name: string;
  readonly parentId: Uuid | null;
  readonly features?: readonly TeamFeature[];
  readonly defaultLang?: string;
  readonly cdVariantId?: Uuid | null;
}

/** The body of `PATCH /teams/{id}` (`TeamPatch`): every field optional. */
export type TeamPatch = Partial<TeamCreate>;

/** The meeting settings of a team (`GET /teams/{id}/meeting-settings`). */
export interface TeamMeetingSettings {
  readonly chairRoleId: Uuid | null;
  readonly termStartMonth: number;
  readonly protocolsPublic: boolean;
  readonly guestsMayVote: boolean;
  readonly allowVoteDelegation: boolean;
  readonly delegationLeadMinutes: number;
  readonly delegationAllowExternal: boolean;
  readonly delegationMaxPerDelegate: number;
  readonly delegationInElections: boolean;
  readonly quorumPercent: number | null;
  readonly quorumMinPresent: number | null;
  readonly repeatQuorumPercent: number | null;
}

/** `GET /teams/{id}/public-preview`: what a switch to "public" publishes. */
export interface TeamPublicPreview {
  readonly finalCount: number;
  readonly missingCount: number;
}

/** `GET/PUT /teams/{id}/mail-recipients`. */
export interface TeamMailRecipients {
  readonly recipients: readonly string[];
}

@Injectable({ providedIn: 'root' })
export class TeamsApiService {
  private readonly http = inject(HttpClient);
  private readonly base = `${inject(API_BASE_URL)}/teams`;

  /** Every team that the caller reads, by name; `archived` lists the archived ones. */
  list(archived = false): Observable<readonly Team[]> {
    const params = archived ? new HttpParams().set('archived', 'true') : undefined;
    return this.http.get<readonly Team[]>(this.base, { params, context: skipLoading() });
  }

  detail(teamId: Uuid): Observable<TeamDetail> {
    return this.http.get<TeamDetail>(`${this.base}/${teamId}`, { context: skipLoading() });
  }

  /** A new team (`org.admin.team.manage`). */
  create(body: TeamCreate): Observable<TeamDetail> {
    return this.http.post<TeamDetail>(this.base, body);
  }

  /** Rename or move a team, or change its features (`org.admin.team.manage`). */
  patch(teamId: Uuid, body: TeamPatch): Observable<TeamDetail> {
    return this.http.patch<TeamDetail>(`${this.base}/${teamId}`, body);
  }

  remove(teamId: Uuid): Observable<void> {
    return this.http.delete<void>(`${this.base}/${teamId}`);
  }

  archive(teamId: Uuid): Observable<TeamDetail> {
    return this.http.post<TeamDetail>(`${this.base}/${teamId}/archive`, {});
  }

  unarchive(teamId: Uuid): Observable<TeamDetail> {
    return this.http.delete<TeamDetail>(`${this.base}/${teamId}/archive`);
  }

  /** The meeting settings; whoever reads the team reads them. */
  meetingSettings(teamId: Uuid): Observable<TeamMeetingSettings> {
    return this.http.get<TeamMeetingSettings>(`${this.base}/${teamId}/meeting-settings`, {
      context: skipLoading(),
    });
  }

  patchMeetingSettings(teamId: Uuid, body: Partial<TeamMeetingSettings>): Observable<TeamMeetingSettings> {
    return this.http.patch<TeamMeetingSettings>(`${this.base}/${teamId}/meeting-settings`, body);
  }

  publicPreview(teamId: Uuid): Observable<TeamPublicPreview> {
    return this.http.get<TeamPublicPreview>(`${this.base}/${teamId}/public-preview`, {
      context: skipLoading(),
    });
  }

  mailRecipients(teamId: Uuid): Observable<TeamMailRecipients> {
    return this.http.get<TeamMailRecipients>(`${this.base}/${teamId}/mail-recipients`, {
      context: skipLoading(),
    });
  }

  saveMailRecipients(teamId: Uuid, body: TeamMailRecipients): Observable<TeamMailRecipients> {
    return this.http.put<TeamMailRecipients>(`${this.base}/${teamId}/mail-recipients`, body);
  }
}
