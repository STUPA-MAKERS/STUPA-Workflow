/**
 * The teams of the mock API (`/api/teams`, spec 003074): the list, the detail, the admin
 * writes of the Verwaltung (spec 003597, 003598, 003599), the meeting settings and the extra
 * protocol recipients. A team with its own meetings has content, so its delete answers 409
 * `team_has_content` (spec 003566); the root team is neither archived nor deleted.
 */
import { signal } from '@angular/core';
import type { Team, TeamCreate, TeamMeetingSettings, TeamPatch } from './teams.service';

/** The answer of a mock route: a body, or a problem with its code. */
export type MockTeamsReply =
  | { readonly status: number; readonly body: unknown }
  | { readonly status: number; readonly problem: { readonly code: string; readonly detail: string } };

const ROOT_ID = 'g0000000-0000-0000-0000-000000000000';
const STUPA_ID = 'g0000000-0000-0000-0000-000000000001';
const HHA_ID = 'g0000000-0000-0000-0000-000000000002';
const ALL_FEATURES: Team['features'] = ['meetings', 'substitutes', 'board', 'info', 'calendar'];

function team(id: string, name: string, more: Partial<Team>): Team {
  return {
    id,
    name,
    parentId: null,
    parentName: null,
    boardId: null,
    memberCount: 0,
    isMember: false,
    roleKey: null,
    roleName: null,
    live: false,
    nextMeeting: null,
    logoUrl: null,
    features: ALL_FEATURES,
    isRoot: false,
    archived: false,
    defaultLang: 'de',
    cdVariantId: null,
    ...more,
  };
}

const MEMBER = { isMember: true, roleKey: 'member', roleName: { de: 'Mitglied', en: 'Member' } };

/** The teams at the start: the root, two teams with meetings, one without, one archived. */
export const MOCK_TEAM_LIST: readonly Team[] = [
  team(ROOT_ID, 'Verfasste Studierendenschaft', { isRoot: true, features: ['info'], memberCount: 3 }),
  team(STUPA_ID, 'Studierendenparlament', { ...MEMBER, parentId: ROOT_ID, memberCount: 31 }),
  team(HHA_ID, 'Haushaltsausschuss', { ...MEMBER, parentId: STUPA_ID, memberCount: 7 }),
  team('g0000000-0000-0000-0000-000000000003', 'Referat Kultur', {
    parentId: ROOT_ID,
    features: ['board', 'info'],
    memberCount: 4,
  }),
  team('g0000000-0000-0000-0000-000000000004', 'Wahlausschuss 2024', {
    parentId: STUPA_ID,
    archived: true,
    features: ['meetings'],
    memberCount: 3,
  }),
];

/** The meeting settings of a mock team (`GET /teams/{id}/meeting-settings`). */
export function mockMeetingSettings(quorumPercent: number | null): TeamMeetingSettings {
  return {
    chairRoleId: null,
    termStartMonth: 10,
    protocolsPublic: quorumPercent !== null,
    guestsMayVote: quorumPercent === null,
    allowVoteDelegation: quorumPercent !== null,
    delegationLeadMinutes: 60,
    delegationAllowExternal: false,
    delegationMaxPerDelegate: 2,
    delegationInElections: false,
    quorumPercent,
    quorumMinPresent: null,
    repeatQuorumPercent: null,
  };
}

interface Store {
  readonly teams: readonly Team[];
  readonly settings: Readonly<Record<string, TeamMeetingSettings>>;
  readonly recipients: Readonly<Record<string, readonly string[]>>;
  readonly next: number;
}

function fresh(): Store {
  return {
    teams: MOCK_TEAM_LIST.map((t) => ({ ...t })),
    settings: {},
    recipients: { [STUPA_ID]: ['presse@example.org'] },
    next: 10,
  };
}

const store = signal<Store>(fresh());

/** Start the mock teams afresh (tests). */
export function resetMockTeams(): void {
  store.set(fresh());
}

/** The teams with their parent names. */
function withParents(teams: readonly Team[]): readonly Team[] {
  return teams.map((t) => ({ ...t, parentName: store().teams.find((p) => p.id === t.parentId)?.name ?? null }));
}

function detail(t: Team) {
  return {
    team: withParents([t])[0],
    subTeams: withParents(store().teams.filter((s) => s.parentId === t.id && !s.archived)),
  };
}

/** Change a team in the store and give the changed team. */
function put(id: string, change: Partial<Team>): Team {
  store.update((s) => ({ ...s, teams: s.teams.map((x) => (x.id === id ? { ...x, ...change } : x)) }));
  return store().teams.find((x) => x.id === id)!;
}

function problem(status: number, code: string): MockTeamsReply {
  return { status, problem: { code, detail: code } };
}

function settingsOf(id: string): TeamMeetingSettings {
  return store().settings[id] ?? mockMeetingSettings(id === STUPA_ID ? 50 : null);
}

/** The write of a team by the Verwaltung, or its refusal. */
function write(method: string, t: Team, body: unknown, sub: string | undefined): MockTeamsReply | undefined {
  if (sub === undefined && method === 'PATCH') {
    if (t.archived) return problem(409, 'team_archived');
    const patch = body as TeamPatch;
    if (patch.parentId && patch.parentId === t.id) return problem(409, 'team_cycle');
    return { status: 200, body: detail(put(t.id, patch)) };
  }
  if (sub === undefined && method === 'DELETE') {
    if (t.isRoot) return problem(409, 'team_is_root');
    if ([STUPA_ID, HHA_ID].includes(t.id)) return problem(409, 'team_has_content');
    store.update((s) => ({ ...s, teams: s.teams.filter((x) => x.id !== t.id) }));
    return { status: 204, body: null };
  }
  if (sub === 'archive' && method === 'POST') {
    if (t.isRoot) return problem(409, 'team_is_root');
    return { status: 200, body: detail(put(t.id, { archived: true })) };
  }
  if (sub === 'archive' && method === 'DELETE') {
    if (!t.archived) return problem(409, 'team_not_archived');
    return { status: 200, body: detail(put(t.id, { archived: false })) };
  }
  return undefined;
}

/** The reads of the settings of a team with `meetings` on, and their writes. */
function meetingRoute(method: string, t: Team, sub: string, body: unknown): MockTeamsReply | undefined {
  if (sub === 'meeting-settings' && method === 'GET') return { status: 200, body: settingsOf(t.id) };
  if (sub === 'meeting-settings' && method === 'PATCH') {
    if (t.archived) return problem(409, 'team_archived');
    const next = { ...settingsOf(t.id), ...(body as Partial<TeamMeetingSettings>) };
    store.update((s) => ({ ...s, settings: { ...s.settings, [t.id]: next } }));
    return { status: 200, body: next };
  }
  if (sub === 'mail-recipients' && method === 'GET') {
    return { status: 200, body: { recipients: store().recipients[t.id] ?? [] } };
  }
  if (sub === 'mail-recipients' && method === 'PUT') {
    const recipients = (body as { recipients: readonly string[] }).recipients;
    store.update((s) => ({ ...s, recipients: { ...s.recipients, [t.id]: recipients } }));
    return { status: 200, body: { recipients } };
  }
  if (sub === 'public-preview' && method === 'GET') return { status: 200, body: { finalCount: 6, missingCount: 2 } };
  return undefined;
}

/**
 * The answer of a team route, or `undefined` for a route that another part of the mock
 * answers (the meetings, members and tabs of a team).
 */
export function mockTeams(
  method: string,
  path: string,
  archived: boolean,
  body: unknown,
): MockTeamsReply | undefined {
  if (/\/api\/teams$/.test(path)) {
    if (method === 'GET') return { status: 200, body: withParents(store().teams.filter((t) => t.archived === archived)) };
    if (method === 'POST') {
      const create = body as TeamCreate;
      const number = store().next;
      const made = team(`g0000000-0000-0000-0000-0000000000${number}`, create.name, {
        parentId: create.parentId,
        features: create.features ?? [],
        defaultLang: create.defaultLang ?? 'de',
        cdVariantId: create.cdVariantId ?? null,
      });
      store.update((s) => ({ ...s, teams: [...s.teams, made], next: number + 1 }));
      return { status: 201, body: detail(made) };
    }
    return undefined;
  }
  const match = /\/api\/teams\/([^/]+)(?:\/([^/]+))?$/.exec(path);
  if (!match) return undefined;
  const t = store().teams.find((x) => x.id === match[1]);
  const sub = match[2];
  if (sub !== undefined && !['archive', 'meeting-settings', 'mail-recipients', 'public-preview'].includes(sub)) {
    return undefined;
  }
  if (!t) return problem(404, 'team_not_found');
  if (sub === undefined && method === 'GET') return { status: 200, body: detail(t) };
  return write(method, t, body, sub) ?? meetingRoute(method, t, sub ?? '', body);
}
