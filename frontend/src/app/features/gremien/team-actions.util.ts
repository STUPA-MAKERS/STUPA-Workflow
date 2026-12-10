import { problemCode } from '@core/api/problem';
import type { Uuid } from '@core/api/models';
import type { TranslationKey } from '@core/i18n/translations';
import type { RowMenuItem } from '@stupa-makers/ui-kit';

/** What the actions of a team depend on: the detail and the row fill it the same way. */
export interface TeamActionFacts {
  /** The id of the Gremium of an inherent team, else null (a free team or a sub-team). */
  readonly gremiumId: Uuid | null;
  /** The own role in the Gremium holds `members.notify`. */
  readonly canNotify: boolean;
  /** The board that the person reads, else null. */
  readonly boardId: Uuid | null | undefined;
  readonly meetingsOn: boolean;
  readonly votingOn: boolean;
  /** The person manages the free team. */
  readonly canManage: boolean;
}

/**
 * The actions of a team that act on the whole team: the ⋮ of the detail and of the row of the
 * list take them from here (spec 003418, github.com/STUPA-MAKERS/ui-kit:003405).
 */
export function teamActions(
  f: TeamActionFacts,
  t: (key: TranslationKey) => string,
): readonly RowMenuItem[] {
  const board: readonly RowMenuItem[] = f.boardId
    ? [{ id: 'board', label: t('gremien.detail.openBoard'), icon: 'kanban' }]
    : [];
  if (!f.gremiumId) {
    return [
      ...board,
      ...(f.canManage
        ? [
            { id: 'rename', label: t('teams.rename'), icon: 'edit' as const },
            { id: 'delete', label: t('teams.delete'), icon: 'trash' as const, danger: true },
          ]
        : []),
    ];
  }
  return [
    ...(f.canNotify ? [{ id: 'notify', label: t('gremien.detail.notify'), icon: 'mail' as const }] : []),
    ...board,
    ...(f.meetingsOn
      ? [{ id: 'meetings', label: t('gremien.detail.allMeetings'), icon: 'users' as const }]
      : []),
    ...(f.votingOn ? [{ id: 'votes', label: t('gremien.detail.votes'), icon: 'vote' as const }] : []),
  ];
}

/** The route of a link entry of a team, or null for an entry that opens a dialog. */
export function teamActionRoute(
  id: string,
  f: Pick<TeamActionFacts, 'gremiumId' | 'boardId'>,
): { readonly commands: readonly unknown[]; readonly query?: Record<string, string> } | null {
  switch (id) {
    case 'board':
      return f.boardId ? { commands: ['/todos', f.boardId] } : null;
    case 'meetings':
      return f.gremiumId ? { commands: ['/meetings'], query: { committee: f.gremiumId } } : null;
    case 'votes':
      return f.gremiumId ? { commands: ['/voting'], query: { committee: f.gremiumId } } : null;
    default:
      return null;
  }
}

/** The toast of a failed delete of a team. */
export function teamDeleteErrorKey(err: unknown): TranslationKey {
  const code = problemCode(err);
  return code === 'team_has_sub_teams'
    ? 'teams.toast.hasSubTeams'
    : code === 'team_board_not_empty'
      ? 'teams.toast.boardNotEmpty'
      : 'teams.toast.failed';
}
