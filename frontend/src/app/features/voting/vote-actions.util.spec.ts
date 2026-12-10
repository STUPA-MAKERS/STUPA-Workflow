import type { VoteActionFacts } from './vote-actions.util';
import { pollToastKey, voteActions, voteDeletable, voteDeleteErrorKey, votePollAction } from './vote-actions.util';

const v = (over: Partial<VoteActionFacts>): VoteActionFacts => ({
  kind: 'poll',
  status: 'draft',
  meetingId: null,
  canManage: true,
  ...over,
});

describe('vote actions (spec 003430)', () => {
  it('starts a draft poll or Umlaufverfahren and ends only an open poll', () => {
    expect(votePollAction(v({}))).toBe('start');
    expect(votePollAction(v({ kind: 'circular' }))).toBe('start');
    expect(votePollAction(v({ status: 'open' }))).toBe('close');
    expect(votePollAction(v({ kind: 'circular', status: 'open' }))).toBeNull();
    expect(votePollAction(v({ status: 'closed' }))).toBeNull();
    expect(votePollAction(v({ meetingId: 'm1' }))).toBeNull();
    expect(votePollAction(v({ kind: 'motion' }))).toBeNull();
    expect(votePollAction(v({ canManage: false }))).toBeNull();
  });

  it('deletes a standalone vote that is not open', () => {
    expect(voteDeletable(v({ status: 'closed', kind: 'motion' }))).toBe(true);
    expect(voteDeletable(v({ status: 'open' }))).toBe(false);
    expect(voteDeletable(v({ meetingId: 'm1', status: 'closed' }))).toBe(false);
    expect(voteDeletable(v({ canManage: undefined }))).toBe(false);
  });

  it('lists the entries in the order of the detail', () => {
    const t = (k: string) => k;
    expect(voteActions(v({}), t).map((i) => i.id)).toEqual(['start', 'delete']);
    expect(voteActions(v({ status: 'open' }), t).map((i) => i.id)).toEqual(['close']);
    expect(voteActions(v({ canManage: false }), t)).toEqual([]);
  });

  it('names the toasts', () => {
    expect(pollToastKey('start', 'poll')).toBe('poll.toast.started');
    expect(pollToastKey('start', 'circular')).toBe('circular.toast.started');
    expect(pollToastKey('close', 'poll')).toBe('poll.toast.closed');
    expect(voteDeleteErrorKey({ status: 403 })).toBe('voting.delete.forbidden');
    expect(voteDeleteErrorKey({ status: 500 })).toBe('voting.delete.failed');
    expect(voteDeleteErrorKey({ status: 409, error: null })).toMatch(/^voting\.delete\./);
  });
});
