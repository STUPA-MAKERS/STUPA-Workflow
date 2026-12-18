import { EnvironmentInjector, inject } from '@angular/core';
import { Subject } from 'rxjs';
import type { LiveVoteSource } from './live-vote.source';
import type { ServerMessage } from './ws-messages';

/**
 * The live-vote source of mock mode. It loads the mock (`mock-live-vote.source`) when the
 * first channel opens, so the mock is not part of the start bundle (spec 002003). The
 * channel exists at once: it keeps the frames in their order and gives them to the mock
 * after the load.
 */
export function lazyMockLiveVoteSource(): LiveVoteSource {
  const injector = inject(EnvironmentInjector);
  return {
    connectMeeting: (meetingId, beamer) => {
      const messages = new Subject<ServerMessage>();
      const channel = import('./mock-live-vote.source').then((m) => {
        const opened = injector.get(m.MockLiveVoteSource).connectMeeting(meetingId, beamer);
        opened.messages$.subscribe(messages);
        return opened;
      });
      return {
        messages$: messages.asObservable(),
        send: (msg) => void channel.then((opened) => opened.send(msg)),
        close: () => void channel.then((opened) => opened.close()),
      };
    },
  };
}
