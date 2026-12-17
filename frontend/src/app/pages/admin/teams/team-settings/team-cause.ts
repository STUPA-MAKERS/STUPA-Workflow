import { problemCode, problemDetail } from '@core/api/problem';
import type { TranslationKey, Translate } from '@core/i18n/translations';

/** The refusals of the team routes whose cause the Verwaltung names (spec 003566, 003567, 003598). */
const CAUSES: Readonly<Record<string, TranslationKey>> = {
  team_has_content: 'admin.teams.cause.team_has_content',
  team_has_history: 'admin.teams.cause.team_has_history',
  team_has_sub_teams: 'admin.teams.cause.team_has_sub_teams',
  team_has_oidc_mappings: 'admin.teams.cause.team_has_oidc_mappings',
  team_has_budget: 'admin.teams.deleteHasBudget',
  team_is_root: 'admin.teams.cause.team_is_root',
  team_archived: 'admin.teams.cause.team_archived',
  team_not_archived: 'admin.teams.cause.team_not_archived',
  team_cycle: 'admin.teams.cause.team_cycle',
  team_feature_in_use: 'admin.teams.cause.team_feature_in_use',
  open_vote: 'admin.teams.deleteOpenVote',
  meeting_finalized: 'admin.teams.deleteFinalized',
};

/**
 * The cause of a refused write to a team: the text of its problem code, else the `detail` of
 * the answer, else `fallback`.
 */
export function teamCause(err: unknown, t: Translate, fallback: TranslationKey): string {
  const key = CAUSES[problemCode(err)];
  if (key) return t(key);
  return problemDetail(err) || t(fallback);
}
