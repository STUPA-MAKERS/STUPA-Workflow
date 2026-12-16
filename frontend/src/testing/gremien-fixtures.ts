/**
 * Test data of the tab "Teams": a team, a member, a meeting, an attendance matrix, the
 * meetings of one person and a vote, plus mocks of the APIs that answer with them.
 */
import { of } from 'rxjs';
import type { Team, TeamMeetingSettings, TeamsApiService } from '../app/core/api/teams.service';
import type {
  TeamTabsApiService,
  GremiumAttendance,
  GremiumDecision,
  GremiumInfo,
  GremiumMeeting,
  GremiumMember,
  GremiumMemberAttendance,
} from '../app/core/api/team-tabs.service';

/** A team with meetings, as the list `GET /teams` gives it. */
export function gremium(over: Partial<Team> = {}): Team {
  return {
    id: 'g-1',
    name: 'Studierendenparlament',
    parentId: null,
    parentName: null,
    boardId: null,
    memberCount: 31,
    isMember: true,
    roleKey: 'member',
    roleName: { de: 'Mitglied', en: 'Member' },
    live: false,
    nextMeeting: { id: 'm-9', title: '34. Sitzung', date: '2026-10-20', startTime: '18:00:00', status: 'planned' },
    logoUrl: null,
    features: ['meetings', 'substitutes', 'board', 'info', 'calendar'],
    isRoot: false,
    archived: false,
    defaultLang: 'de',
    cdVariantId: null,
    ...over,
  };
}

/** The meeting settings of a team (`GET /teams/{id}/meeting-settings`). */
export function meetingSettings(over: Partial<TeamMeetingSettings> = {}): TeamMeetingSettings {
  return {
    chairRoleId: null,
    termStartMonth: 10,
    protocolsPublic: true,
    guestsMayVote: false,
    allowVoteDelegation: true,
    delegationLeadMinutes: 0,
    delegationAllowExternal: false,
    delegationMaxPerDelegate: 1,
    delegationInElections: false,
    quorumPercent: 50,
    quorumMinPresent: null,
    repeatQuorumPercent: null,
    ...over,
  };
}

export function member(over: Partial<GremiumMember> = {}): GremiumMember {
  return {
    principalId: 'p-1',
    displayName: 'Finn Schulze',
    email: 'finn.schulze@example.org',
    roleId: 'r-member',
    roleKey: 'member',
    roleName: { de: 'Mitglied', en: 'Member' },
    isSelf: false,
    ...over,
  };
}

export function gremiumMeeting(over: Partial<GremiumMeeting> = {}): GremiumMeeting {
  return {
    id: 'm-1',
    title: '33. Sitzung',
    date: '2026-10-06',
    startTime: '18:00:00',
    endTime: '20:30:00',
    status: 'closed',
    agendaItemCount: 7,
    presentCount: 24,
    memberCount: 31,
    protocolStatus: 'final',
    ...over,
  };
}

/** Two months (September with two meetings, October with none) and three people. */
export function attendance(over: Partial<GremiumAttendance> = {}): GremiumAttendance {
  return {
    fromMonth: '2026-09',
    toMonth: '2026-10',
    termStart: '2026-10-01',
    terms: ['2026-10-01', '2025-10-01'],
    absenceLimit: 3,
    months: [
      { month: '2026-09', meetings: 2 },
      { month: '2026-10', meetings: 0 },
    ],
    rows: [
      {
        principalId: 'p-1',
        displayName: 'Finn Schulze',
        roleKey: 'member',
        roleName: { de: 'Mitglied', en: 'Member' },
        isSelf: false,
        unexcused: 2,
        cells: [
          { month: '2026-09', member: true, present: 1, excused: 1, delegated: 1 },
          { month: '2026-10', member: true, present: 0, excused: 0, delegated: 0 },
        ],
      },
      {
        principalId: 'p-2',
        displayName: 'Anna Berg',
        roleKey: 'vorstand',
        roleName: { de: 'Vorstand', en: 'Board' },
        isSelf: true,
        unexcused: 0,
        cells: [
          { month: '2026-09', member: true, present: 2, excused: 0, delegated: 0 },
          { month: '2026-10', member: true, present: 0, excused: 0, delegated: 0 },
        ],
      },
      {
        principalId: 'p-3',
        displayName: 'Kai Meier',
        roleKey: 'member',
        roleName: { de: 'Mitglied', en: 'Member' },
        isSelf: false,
        unexcused: 0,
        cells: [
          { month: '2026-09', member: false, present: 0, excused: 0, delegated: 0 },
          { month: '2026-10', member: true, present: 0, excused: 0, delegated: 0 },
        ],
      },
    ],
    ...over,
  };
}

export function memberAttendance(over: Partial<GremiumMemberAttendance> = {}): GremiumMemberAttendance {
  return {
    principalId: 'p-1',
    displayName: 'Finn Schulze',
    month: '2026-09',
    meetings: [
      { meetingId: 'm-2', title: '32. Sitzung', date: '2026-09-29', startTime: '18:00:00', status: 'excused', delegateName: null },
      { meetingId: 'm-3', title: '31. Sitzung', date: '2026-09-15', startTime: '18:00:00', status: 'delegated', delegateName: 'Kai Meier' },
    ],
    ...over,
  };
}

export function decision(over: Partial<GremiumDecision> = {}): GremiumDecision {
  return {
    id: 'v-1',
    question: 'Lastenrad für das Fachschaftsbüro',
    kind: 'application',
    applicationId: 'a-1',
    applicationTitle: 'Lastenrad',
    amount: '2890.00',
    secret: false,
    majorityRule: 'simple',
    counts: { yes: 19, no: 4, abstain: 2 },
    ballots: 25,
    result: 'passed',
    elected: [],
    meetingId: 'm-1',
    meetingTitle: '33. Sitzung',
    meetingDate: '2026-10-06',
    closedAt: '2026-10-06T19:12:00Z',
    ...over,
  };
}

/** The Info of a gremium; the default is empty and not editable, so the tab hides. */
export function gremiumInfo(over: Partial<GremiumInfo> = {}): GremiumInfo {
  return {
    bodyMd: '',
    links: [],
    version: 0,
    updatedAt: null,
    updatedByName: null,
    canEdit: false,
    ...over,
  };
}

export type GremienApiMock = { [K in keyof TeamTabsApiService]: jest.Mock };

/** The API of the tab, answering with the data above. */
export function gremienApiMock(over: Partial<GremienApiMock> = {}): GremienApiMock {
  return {
    members: jest.fn(() => of([member()])),
    meetings: jest.fn(() => of([gremiumMeeting()])),
    attendance: jest.fn(() => of(attendance())),
    attendanceExport: jest.fn(() => of(new Blob(['x']))),
    memberAttendance: jest.fn(() => of(memberAttendance())),
    decisions: jest.fn(() => of({ items: [decision()], nextCursor: null })),
    info: jest.fn(() => of(gremiumInfo())),
    saveInfo: jest.fn(() => of(gremiumInfo({ version: 1, canEdit: true }))),
    notify: jest.fn(() => of({ recipients: 3 })),
    ...over,
  };
}

/** The clock of the specs: Thursday, 15 October 2026. */
export const GREMIEN_TEST_NOW = (): Date => new Date(2026, 9, 15, 12, 0, 0);

/** A team without meetings: a board and an Info (spec 003533). */
export function freeTeam(over: Partial<Team> = {}): Team {
  return gremium({
    id: 't-1',
    name: 'Ersti-Woche',
    boardId: 'b-t1',
    memberCount: 3,
    roleKey: 'member',
    nextMeeting: null,
    features: ['board', 'info'],
    ...over,
  });
}

/** The team API of the tab: the list answers `teams`. */
export function teamsApiMock(
  teams: readonly Team[] = [gremium()],
): { [K in keyof TeamsApiService]: jest.Mock } {
  return {
    list: jest.fn(() => of(teams)),
    detail: jest.fn((id: string) =>
      of({ team: teams.find((t) => t.id === id) ?? freeTeam({ id }), subTeams: [] }),
    ),
    create: jest.fn(() => of({ team: freeTeam({ id: 't-new' }), subTeams: [] })),
    patch: jest.fn(() => of({ team: freeTeam(), subTeams: [] })),
    remove: jest.fn(() => of(undefined)),
    archive: jest.fn(() => of({ team: freeTeam({ archived: true }), subTeams: [] })),
    unarchive: jest.fn(() => of({ team: freeTeam(), subTeams: [] })),
    meetingSettings: jest.fn(() => of(meetingSettings())),
    patchMeetingSettings: jest.fn(() => of(meetingSettings())),
    publicPreview: jest.fn(() => of({ finalCount: 0, missingCount: 0 })),
    mailRecipients: jest.fn(() => of({ recipients: [] })),
    saveMailRecipients: jest.fn(() => of({ recipients: [] })),
  };
}
