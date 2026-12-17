import {
  MOCK_TEAM_LIST,
  mockMeetingSettings,
  mockTeams,
  resetMockTeams,
  type MockTeamsReply,
} from './mock-teams';

const ROOT = 'g0000000-0000-0000-0000-000000000000';
const STUPA = 'g0000000-0000-0000-0000-000000000001';
const HHA = 'g0000000-0000-0000-0000-000000000002';
const KULTUR = 'g0000000-0000-0000-0000-000000000003';
const WAHL = 'g0000000-0000-0000-0000-000000000004';

function body(r: MockTeamsReply | undefined): unknown {
  expect(r).toBeDefined();
  expect('body' in r!).toBe(true);
  return (r as { body: unknown }).body;
}

function code(r: MockTeamsReply | undefined): string {
  expect(r).toBeDefined();
  expect('problem' in r!).toBe(true);
  return (r as { problem: { code: string } }).problem.code;
}

describe('mockTeams', () => {
  beforeEach(() => resetMockTeams());

  it('lists the open and the archived teams with their parent names', () => {
    const open = body(mockTeams('GET', '/api/teams', false, null)) as {
      id: string;
      parentName: string | null;
    }[];
    expect(open.map((t) => t.id)).toEqual([ROOT, STUPA, HHA, KULTUR]);
    expect(open.find((t) => t.id === HHA)?.parentName).toBe('Studierendenparlament');
    expect(open.find((t) => t.id === ROOT)?.parentName).toBeNull();
    const archived = body(mockTeams('GET', '/api/teams', true, null)) as { id: string }[];
    expect(archived.map((t) => t.id)).toEqual([WAHL]);
  });

  it('makes a team with the given or the default fields', () => {
    const made = mockTeams('POST', '/api/teams', false, { name: 'Ersti', parentId: ROOT });
    expect(made?.status).toBe(201);
    const team = (
      body(made) as {
        team: { name: string; features: unknown; defaultLang: string; cdVariantId: unknown };
      }
    ).team;
    expect(team).toEqual(
      expect.objectContaining({
        name: 'Ersti',
        features: [],
        defaultLang: 'de',
        cdVariantId: null,
      }),
    );
    const full = body(
      mockTeams('POST', '/api/teams', false, {
        name: 'Sport',
        parentId: ROOT,
        features: ['board'],
        defaultLang: 'en',
        cdVariantId: 'cd-1',
      }),
    ) as { team: { id: string; features: unknown; defaultLang: string; cdVariantId: unknown } };
    expect(full.team).toEqual(
      expect.objectContaining({ features: ['board'], defaultLang: 'en', cdVariantId: 'cd-1' }),
    );
    expect(full.team.id).toBe('g0000000-0000-0000-0000-000000000011');
  });

  it('leaves other methods and paths to the rest of the mock', () => {
    expect(mockTeams('PUT', '/api/teams', false, null)).toBeUndefined();
    expect(mockTeams('GET', '/api/other', false, null)).toBeUndefined();
    expect(mockTeams('GET', `/api/teams/${STUPA}/meetings`, false, null)).toBeUndefined();
    expect(mockTeams('PUT', `/api/teams/${STUPA}`, false, null)).toBeUndefined();
  });

  it('answers 404 for an unknown team', () => {
    expect(code(mockTeams('GET', '/api/teams/nope', false, null))).toBe('team_not_found');
  });

  it('reads one team with its open sub-teams', () => {
    const d = body(mockTeams('GET', `/api/teams/${STUPA}`, false, null)) as {
      team: { id: string };
      subTeams: { id: string }[];
    };
    expect(d.team.id).toBe(STUPA);
    expect(d.subTeams.map((t) => t.id)).toEqual([HHA]);
  });

  it('patches a team, and refuses an archived team and a cycle', () => {
    const d = body(mockTeams('PATCH', `/api/teams/${KULTUR}`, false, { name: 'Kultur' })) as {
      team: { name: string };
    };
    expect(d.team.name).toBe('Kultur');
    expect(code(mockTeams('PATCH', `/api/teams/${WAHL}`, false, { name: 'x' }))).toBe(
      'team_archived',
    );
    expect(code(mockTeams('PATCH', `/api/teams/${KULTUR}`, false, { parentId: KULTUR }))).toBe(
      'team_cycle',
    );
    expect(mockTeams('PATCH', `/api/teams/${KULTUR}`, false, { parentId: STUPA })?.status).toBe(
      200,
    );
  });

  it('deletes a team without content only', () => {
    expect(code(mockTeams('DELETE', `/api/teams/${ROOT}`, false, null))).toBe('team_is_root');
    expect(code(mockTeams('DELETE', `/api/teams/${STUPA}`, false, null))).toBe('team_has_content');
    expect(mockTeams('DELETE', `/api/teams/${KULTUR}`, false, null)).toEqual({
      status: 204,
      body: null,
    });
    expect(code(mockTeams('GET', `/api/teams/${KULTUR}`, false, null))).toBe('team_not_found');
  });

  it('archives and restores a team', () => {
    expect(code(mockTeams('POST', `/api/teams/${ROOT}/archive`, false, null))).toBe('team_is_root');
    const a = body(mockTeams('POST', `/api/teams/${KULTUR}/archive`, false, null)) as {
      team: { archived: boolean };
    };
    expect(a.team.archived).toBe(true);
    const r = body(mockTeams('DELETE', `/api/teams/${KULTUR}/archive`, false, null)) as {
      team: { archived: boolean };
    };
    expect(r.team.archived).toBe(false);
    expect(code(mockTeams('DELETE', `/api/teams/${KULTUR}/archive`, false, null))).toBe(
      'team_not_archived',
    );
    expect(mockTeams('PUT', `/api/teams/${KULTUR}/archive`, false, null)).toBeUndefined();
  });

  it('reads and writes the meeting settings', () => {
    expect(body(mockTeams('GET', `/api/teams/${STUPA}/meeting-settings`, false, null))).toEqual(
      mockMeetingSettings(50),
    );
    expect(body(mockTeams('GET', `/api/teams/${HHA}/meeting-settings`, false, null))).toEqual(
      mockMeetingSettings(null),
    );
    const next = body(
      mockTeams('PATCH', `/api/teams/${HHA}/meeting-settings`, false, { quorumPercent: 40 }),
    ) as {
      quorumPercent: number;
    };
    expect(next.quorumPercent).toBe(40);
    expect(body(mockTeams('GET', `/api/teams/${HHA}/meeting-settings`, false, null))).toEqual(next);
    expect(code(mockTeams('PATCH', `/api/teams/${WAHL}/meeting-settings`, false, {}))).toBe(
      'team_archived',
    );
  });

  it('reads and writes the extra protocol recipients and the public preview', () => {
    expect(body(mockTeams('GET', `/api/teams/${STUPA}/mail-recipients`, false, null))).toEqual({
      recipients: ['presse@example.org'],
    });
    expect(body(mockTeams('GET', `/api/teams/${HHA}/mail-recipients`, false, null))).toEqual({
      recipients: [],
    });
    mockTeams('PUT', `/api/teams/${HHA}/mail-recipients`, false, { recipients: ['a@example.org'] });
    expect(body(mockTeams('GET', `/api/teams/${HHA}/mail-recipients`, false, null))).toEqual({
      recipients: ['a@example.org'],
    });
    expect(body(mockTeams('GET', `/api/teams/${HHA}/public-preview`, false, null))).toEqual({
      finalCount: 6,
      missingCount: 2,
    });
    expect(mockTeams('POST', `/api/teams/${HHA}/public-preview`, false, null)).toBeUndefined();
  });

  it('starts afresh on reset', () => {
    mockTeams('DELETE', `/api/teams/${KULTUR}`, false, null);
    resetMockTeams();
    expect((body(mockTeams('GET', '/api/teams', false, null)) as unknown[]).length).toBe(4);
    expect(MOCK_TEAM_LIST.length).toBe(5);
  });
});
