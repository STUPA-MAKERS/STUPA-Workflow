import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import type { TranslationKey } from '@core/i18n/translations';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { ConfirmDialogComponent } from '@stupa-makers/ui-kit';

/** The 409 codes of a vote delete, mapped to their explanation. */
const DELETE_CONFLICT_KEYS: Readonly<Record<string, TranslationKey>> = {
  vote_meeting_bound: 'voting.delete.conflict.meetingBound',
  vote_not_deletable: 'voting.delete.conflict.notDeletable',
  vote_has_successor: 'voting.delete.conflict.hasSuccessor',
  protocol_finalized: 'voting.delete.conflict.protocolFinalized',
  plan_step_moved_on: 'voting.delete.conflict.planMovedOn',
};

/** The explanation of a refused vote delete (409), by its problem code. */
export function deleteConflictKey(code: string | null | undefined): TranslationKey {
  return DELETE_CONFLICT_KEYS[code ?? ''] ?? 'voting.delete.conflict.other';
}

/** What the dialog needs of a vote: its question, its status and its result. */
export interface DeletableVote {
  readonly question?: string | null;
  readonly title?: string | null;
  readonly status: string;
  readonly result?: string | null;
}

/**
 * "Abstimmung löschen?": the confirmation before a vote goes for good (§F/meetings/voting/003146).
 *
 * The text names the question of the vote and, for a closed vote, its result, and it
 * says that the delete cannot be undone. The meeting page and the page of a vote
 * without a meeting share it. A poll has no result, so its text names none.
 */
@Component({
  selector: 'app-delete-vote-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ConfirmDialogComponent, TranslatePipe],
  templateUrl: './delete-vote-dialog.component.html',
})
export class DeleteVoteDialogComponent {
  private readonly i18n = inject(I18nService);

  /** The vote to delete; `null` keeps the dialog closed. */
  readonly vote = input<DeletableVote | null>(null);
  readonly busy = input(false);

  readonly confirm = output<void>();
  readonly cancel = output<void>();

  protected readonly body = computed(() => {
    const vote = this.vote();
    if (!vote) return '';
    const question =
      vote.question?.trim() || vote.title?.trim() || this.i18n.translate('meetings.vote.untitled');
    return vote.status === 'closed' && vote.result
      ? this.i18n.translate('voting.delete.bodyClosed', {
          question,
          result: this.i18n.translate(`vote.result.${vote.result}` as TranslationKey),
        })
      : this.i18n.translate('voting.delete.body', { question });
  });
}
