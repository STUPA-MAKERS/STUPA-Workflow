import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { runAxe } from '../../../../testing/a11y';
import {
  DeleteVoteDialogComponent,
  type DeletableVote,
  deleteConflictKey,
} from './delete-vote-dialog.component';

async function setup(vote: DeletableVote | null) {
  const confirm = jest.fn();
  const cancel = jest.fn();
  const view = await render(DeleteVoteDialogComponent, {
    inputs: { vote },
    on: { confirm, cancel },
  });
  return { ...view, confirm, cancel };
}

describe('DeleteVoteDialogComponent', () => {
  /** §F/meetings/voting/003146: the dialog names the question and the result of a closed vote. */
  it('names the question and the result of a closed vote', async () => {
    const { confirm, container } = await setup({
      question: 'Antrag annehmen?',
      status: 'closed',
      result: 'passed',
    });
    expect(screen.getByRole('dialog', { name: 'Abstimmung löschen?' })).toBeInTheDocument();
    expect(
      screen.getByText(
        '„Antrag annehmen?“ wird mit allen Stimmen und dem Ergebnis „Angenommen“ endgültig gelöscht. Das lässt sich nicht rückgängig machen.',
      ),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Abstimmung löschen' }));
    expect(confirm).toHaveBeenCalled();
    expect(await runAxe(container)).toHaveNoViolations();
  });

  it('names no result for a draft and falls back to the title', async () => {
    const { cancel } = await setup({ question: null, title: 'TOP 3', status: 'draft' });
    expect(
      screen.getByText(
        '„TOP 3“ wird mit allen Stimmen endgültig gelöscht. Das lässt sich nicht rückgängig machen.',
      ),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(cancel).toHaveBeenCalled();
  });

  it('stays closed without a vote', async () => {
    await setup(null);
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('maps the refusals of the server to their explanation', () => {
    expect(deleteConflictKey('vote_has_successor')).toBe('voting.delete.conflict.hasSuccessor');
    expect(deleteConflictKey('protocol_finalized')).toBe('voting.delete.conflict.protocolFinalized');
    expect(deleteConflictKey('plan_step_moved_on')).toBe('voting.delete.conflict.planMovedOn');
    expect(deleteConflictKey(undefined)).toBe('voting.delete.conflict.other');
  });
});
