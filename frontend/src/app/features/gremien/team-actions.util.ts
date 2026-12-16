import type { Uuid } from '@core/api/models';
import type { TranslationKey } from '@core/i18n/translations';
import type { RowMenuItem } from '@stupa-makers/ui-kit';

/** What the actions of a team depend on: the detail and the row fill it the same way. */
export interface TeamActionFacts {
  readonly teamId: Uuid;
  /** The own role in the team holds `members.notify`. */
  readonly canNotify: boolean;
  /** The board that the person reads, else null. */
  readonly boardId: Uuid | null | undefined;
  /** The team holds meetings and the feature is on. */
  readonly meetingsOn: boolean;
  readonly votingOn: boolean;
}

/**
 * The actions of a team that act on the whole team: the ⋮ of the detail and of the row of the
 * list take them from here (spec 003418, github.com/STUPA-MAKERS/ui-kit:003405). Create,
 * rename, archive and delete live only in the administration (specs 003527, 003565).
 */
export function teamActions(
  f: TeamActionFacts,
  t: (key: TranslationKey) => string,
): readonly RowMenuItem[] {
  return [
    ...(f.canNotify ? [{ id: 'notify', label: t('gremien.detail.notify'), icon: 'mail' as const }] : []),
    ...(f.boardId ? [{ id: 'board', label: t('gremien.detail.openBoard'), icon: 'kanban' as const }] : []),
    ...(f.meetingsOn
      ? [{ id: 'meetings', label: t('gremien.detail.allMeetings'), icon: 'users' as const }]
      : []),
    ...(f.votingOn ? [{ id: 'votes', label: t('gremien.detail.votes'), icon: 'vote' as const }] : []),
  ];
}

/** The route of a link entry of a team, or null for an entry that opens a dialog. */
export function teamActionRoute(
  id: string,
  f: Pick<TeamActionFacts, 'teamId' | 'boardId' | 'meetingsOn' | 'votingOn'>,
): { readonly commands: readonly unknown[]; readonly query?: Record<string, string> } | null {
  switch (id) {
    case 'board':
      return f.boardId ? { commands: ['/todos', f.boardId] } : null;
    case 'meetings':
      return f.meetingsOn ? { commands: ['/meetings'], query: { committee: f.teamId } } : null;
    case 'votes':
      return f.votingOn ? { commands: ['/voting'], query: { committee: f.teamId } } : null;
    default:
      return null;
  }
}
