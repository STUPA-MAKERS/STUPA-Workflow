import type { Uuid, VoteKind, VoteStatus } from '@core/api/models';
import type { TranslationKey } from '@core/i18n/translations';
import type { RowMenuItem } from '@stupa-makers/ui-kit';
import { deleteConflictKey } from './delete-vote-dialog/delete-vote-dialog.component';

/** What the actions of a vote depend on: the detail and the row of the list fill it the same way. */
export interface VoteActionFacts {
  readonly kind?: VoteKind;
  readonly status: VoteStatus;
  readonly meetingId?: Uuid | null;
  readonly canManage?: boolean;
}

/**
 * The poll of a Gremium (without a meeting) that the person may manage: "Starten" while
 * it is a draft, "beenden" while it is open. An Umlaufverfahren starts the same way,
 * but it ends only at its planned end. A vote of a meeting runs in its meeting.
 */
export function votePollAction(v: VoteActionFacts): 'start' | 'close' | null {
  const circular = v.kind === 'circular';
  const standalone = (v.kind === 'poll' || circular) && !v.meetingId;
  if (!standalone || v.canManage !== true) return null;
  if (v.status === 'draft') return 'start';
  return v.status === 'open' && !circular ? 'close' : null;
}

/**
 * A standalone vote that is not open and that the person manages may go (spec 003140).
 * A vote of a meeting goes through its meeting.
 */
export function voteDeletable(v: VoteActionFacts): boolean {
  return v.status !== 'open' && !v.meetingId && v.canManage === true;
}

/**
 * The actions of a vote that act on the whole vote: the ⋮ of the detail and of the row of
 * the list take them from here (spec 003430, github.com/STUPA-MAKERS/ui-kit:003405).
 */
export function voteActions(
  v: VoteActionFacts,
  t: (key: TranslationKey) => string,
): readonly RowMenuItem[] {
  const action = votePollAction(v);
  return [
    ...(action === 'start' ? [{ id: 'start', label: t('poll.action.start'), icon: 'play' as const }] : []),
    ...(action === 'close' ? [{ id: 'close', label: t('poll.action.close'), icon: 'square' as const }] : []),
    ...(voteDeletable(v)
      ? [{ id: 'delete', label: t('voting.delete.action'), icon: 'trash' as const, danger: true }]
      : []),
  ];
}

/** The toast after a poll action. */
export function pollToastKey(action: 'start' | 'close', kind: VoteKind | undefined): TranslationKey {
  if (action === 'close') return 'poll.toast.closed';
  return kind === 'circular' ? 'circular.toast.started' : 'poll.toast.started';
}

/** The toast of a refused delete of a vote. */
export function voteDeleteErrorKey(err: {
  readonly status?: number;
  readonly error?: { readonly code?: string } | null;
}): TranslationKey {
  if (err.status === 409) return deleteConflictKey(err.error?.code);
  return err.status === 403 ? 'voting.delete.forbidden' : 'voting.delete.failed';
}
