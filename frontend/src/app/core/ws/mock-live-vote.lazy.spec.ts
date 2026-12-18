import { TestBed } from '@angular/core/testing';
import { lazyMockLiveVoteSource } from './mock-live-vote.lazy';
import { MockLiveVoteSource } from './mock-live-vote.source';
import type { ServerMessage } from './ws-messages';

describe('lazyMockLiveVoteSource (spec 002003)', () => {
  it('opens the channel at once and gives the frames to the mock after the load', async () => {
    jest.useFakeTimers();
    const source = TestBed.runInInjectionContext(lazyMockLiveVoteSource);
    const channel = source.connectMeeting('m1', true);
    const seen: ServerMessage[] = [];
    const done = jest.fn();
    channel.messages$.subscribe({ next: (msg) => seen.push(msg), complete: done });
    channel.send({ type: 'subscribe' });
    expect(seen).toEqual([]);
    await jest.advanceTimersByTimeAsync(0);
    expect(seen.map((msg) => msg.type)).toEqual(['meeting_state', 'vote_opened', 'vote_tally']);
    expect(TestBed.inject(MockLiveVoteSource)).toBeTruthy();
    channel.close();
    await jest.advanceTimersByTimeAsync(0);
    expect(done).toHaveBeenCalled();
    jest.useRealTimers();
  });
});
