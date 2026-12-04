import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { MeetingStatus, MeetingVote } from '@core/api/models';
import { vote } from '../../../../testing/meeting-fixtures';
import { liveOpenedVote } from '../meetings-display.util';
import { VoteCardViewComponent } from '@stupa-makers/ui-kit/views/voting';
import { provideVotingApi } from '../../voting/voting-api.provider';

const OUTPUTS = [
  'close',
  'cancel',
  'open',
  'remove',
  'cast',
  'insertResult',
  'edit',
  'repeat',
] as const;

interface Inputs {
  vote: MeetingVote;
  meetingStatus: MeetingStatus;
  canManage: boolean;
  canRun: boolean;
  canVote: boolean;
  myChoice: string | null;
  casting: string | null;
  deleting: string | null;
  locked: boolean;
  canInsert: boolean;
  inProtocol: boolean;
  otherOpen: boolean;
  repeated: boolean;
  continued: boolean;
  canRepeat: boolean;
}

async function setup(over: Partial<Inputs> = {}) {
  const on = Object.fromEntries(OUTPUTS.map((name) => [name, jest.fn()])) as Record<
    (typeof OUTPUTS)[number],
    jest.Mock
  >;
  const view = await render(VoteCardViewComponent, {
    inputs: {
      vote: vote(),
      meetingStatus: 'live',
      canManage: true,
      canRun: true,
      canVote: false,
      myChoice: null,
      casting: null,
      deleting: null,
      locked: false,
      canInsert: false,
      inProtocol: false,
      otherOpen: false,
      ...over,
    },
    on,
    providers: [provideHttpClient(), provideHttpClientTesting(), provideVotingApi()],
  });
  return { ...view, on };
}

const MENU = 'Aktionen der Abstimmung';

/** Open the menu (⋮) of the card and give the item, or `null` without menu or item. */
async function menuItem(name: string): Promise<HTMLElement | null> {
  const trigger = screen.queryByRole('button', { name: MENU });
  if (!trigger) return null;
  await userEvent.click(trigger);
  const item = screen.queryByRole('menuitem', { name });
  if (!item) await userEvent.keyboard('{Escape}');
  return item;
}

describe('VoteCardViewComponent', () => {
  describe('an open vote', () => {
    /** The lead gets no interim tally and no line that explains it. */
    it('shows the question, the rules and the progress, but no tally before all voted', async () => {
      await setup({
        vote: vote({
          majorityRule: 'simple',
          secret: false,
          quorum: { type: 'count', value: 12 },
          openedAt: '2026-10-15T16:48:00Z',
          counts: { yes: 2, no: 1 },
        }),
      });
      expect(screen.queryByText('Abstimmung offen')).toBeNull();
      expect(
        screen.getByRole('heading', { name: 'Wird der Nachtragshaushalt beschlossen?' }),
      ).toBeInTheDocument();
      expect(screen.queryByText(/Einfache Mehrheit/)).toBeNull();
      expect(screen.getByText('3 von 4 Anwesenden haben abgestimmt')).toBeInTheDocument();
      expect(screen.getByText('75 %')).toBeInTheDocument();
      expect(
        screen.getByRole('img', { name: '3 von 4 Anwesenden haben abgestimmt' }),
      ).toBeInTheDocument();
      expect(screen.queryByText(/Zwischenstand sichtbar/)).toBeNull();
      expect(screen.queryByRole('definition')).toBeNull();
    });

    it('shows the counts once the server reveals them', async () => {
      await setup({
        vote: vote({ voted: 4, revealed: true, counts: { yes: 3, no: 1 }, leading: 'yes' }),
      });
      expect(screen.queryByText(/Zwischenstand sichtbar/)).toBeNull();
      expect(screen.getByText('Ja').closest('.vc__count')).toHaveClass('vc__count--lead');
      expect(screen.getByText('3')).toBeInTheDocument();
      expect(screen.getByText('Nein')).toBeInTheDocument();
    });

    it('names the rules of a planned vote with a percentage quorum, not its secrecy', async () => {
      await setup({
        vote: vote({ status: 'draft', secret: true, quorum: { type: 'percent', value: 50 } }),
      });
      expect(screen.getByText(/Quorum 50 %/)).toBeInTheDocument();
      expect(screen.queryByText(/geheime Abstimmung/)).toBeNull();
      expect(screen.queryByText(/Das Ergebnis zeigt sich nach dem Schließen/)).toBeNull();
    });

    it('names a secret vote that another manager opened live, before the next read', async () => {
      await setup({
        vote: liveOpenedVote({
          type: 'vote_opened',
          voteId: 'v-live',
          agendaItemId: 't-1',
          question: 'Geheim?',
          options: ['yes', 'no', 'abstain'],
          closesAt: null,
          secret: true,
        }),
      });
      expect(screen.getByRole('heading', { name: 'Geheim?' })).toBeInTheDocument();
      expect(screen.queryByText(/geheime Abstimmung/)).toBeNull();
      expect(screen.queryByText(/Das Ergebnis zeigt sich nach dem Schließen/)).toBeNull();
      expect(screen.queryByText(/Zwischenstand sichtbar/)).toBeNull();
    });

    it('shows 0 % without anybody present', async () => {
      await setup({ vote: vote({ voted: 0, present: 0 }) });
      expect(screen.getByText('0 %')).toBeInTheDocument();
    });

    /** An open vote is part of the record, so there is no delete (spec github.com/STUPA-MAKERS/ui-kit:001007). */
    it('closes with the one button and cancels from the menu, both as danger', async () => {
      const { on, container } = await setup();
      const close = screen.getByRole('button', { name: 'Abstimmung schließen' });
      expect(close).toHaveClass('btn--danger');
      await userEvent.click(close);
      expect(on.close).toHaveBeenCalledWith('v-1');
      expect(container.querySelectorAll('.vc__actions app-button')).toHaveLength(1);
      expect(screen.queryByRole('button', { name: 'Abstimmung abbrechen' })).toBeNull();
      const cancel = await menuItem('Abstimmung abbrechen');
      expect(cancel).not.toBeNull();
      expect(screen.queryByRole('menuitem', { name: 'Abstimmung löschen' })).toBeNull();
      await userEvent.click(cancel!);
      expect(on.cancel).toHaveBeenCalledWith('v-1');
    });

    it('lets a lead who does not keep the minutes neither close nor cancel', async () => {
      const { container } = await setup({ canRun: false });
      expect(screen.queryByRole('button', { name: 'Abstimmung schließen' })).toBeNull();
      expect(screen.queryByRole('button', { name: MENU })).toBeNull();
      expect(container.querySelector('.vc__actions')).toBeNull();
    });

    it('offers no vote control without the vote right', async () => {
      await setup({ canManage: false });
      expect(screen.queryByRole('button', { name: 'Abstimmung schließen' })).toBeNull();
    });

    it('lets a voter cast once; the ballot never changes', async () => {
      const { on, fixture } = await setup({ canVote: true });
      const options = screen.getAllByRole('button', { name: /^(Ja|Nein|Enthaltung)$/ });
      expect(options).toHaveLength(3);
      await userEvent.click(screen.getByRole('button', { name: 'Ja' }));
      expect(on.cast).toHaveBeenCalledWith({ voteId: 'v-1', choice: 'yes' });
      fixture.componentRef.setInput('myChoice', 'yes');
      fixture.detectChanges();
      expect(screen.queryByRole('button', { name: 'Ja' })).toBeNull();
    });

    it('hides the ballot when the server knows the own ballot', async () => {
      await setup({ canVote: true, vote: vote({ myBallot: { cast: true, choice: null } }) });
      expect(screen.queryByRole('button', { name: 'Ja' })).toBeNull();
    });

    it('falls back to the tally keys and keeps an unknown option raw', async () => {
      await setup({ canVote: true, vote: vote({ options: [], counts: { ja: 0, vielleicht: 0 } }) });
      expect(screen.getByRole('button', { name: 'ja' })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'vielleicht' })).toBeInTheDocument();
    });
  });

  describe('a closed vote', () => {
    const closed = vote({
      status: 'closed',
      result: 'passed',
      counts: { yes: 3, no: 1, abstain: 0 },
      leading: 'yes',
      revealed: true,
      closedAt: '2026-10-15T17:02:00Z',
    });

    /** A closed vote can go while the protocol is a draft (spec 003140). */
    it('shows the result once, the counts, the insert into the text and the delete', async () => {
      const { on } = await setup({ vote: closed, canInsert: true });
      expect(screen.queryByText('Abstimmung geschlossen')).toBeNull();
      expect(screen.getAllByText('Angenommen')).toHaveLength(1);
      expect(screen.getByText(/beendet \d\d:02/)).toBeInTheDocument();
      expect(screen.getByText('Enthaltung')).toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Ins Protokoll übernehmen' }));
      expect(on.insertResult).toHaveBeenCalledWith(closed);
      await userEvent.click((await menuItem('Abstimmung löschen'))!);
      expect(on.remove).toHaveBeenCalledWith('v-1');
    });

    /** A repeat or a next Wahlgang goes first (spec 003144), a final protocol keeps it (spec 003142). */
    it('keeps a closed vote that a successor continues or a final protocol holds', async () => {
      const { fixture } = await setup({ vote: closed, meetingStatus: 'closed', continued: true });
      expect(await menuItem('Abstimmung löschen')).toBeNull();
      fixture.componentRef.setInput('continued', false);
      fixture.detectChanges();
      expect(await menuItem('Abstimmung löschen')).not.toBeNull();
      fixture.componentRef.setInput('locked', true);
      fixture.detectChanges();
      expect(await menuItem('Abstimmung löschen')).toBeNull();
    });

    /** The folded card leaves the result to the text. */
    it('says "Im Protokoll" once the text holds the result, and offers no insert then', async () => {
      await setup({ vote: closed, canInsert: true, inProtocol: true });
      expect(screen.getByText('Im Protokoll')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Ins Protokoll übernehmen' })).toBeNull();
      expect(screen.getByText('Angenommen')).toBeInTheDocument();
      expect(screen.queryByText('Ja')).toBeNull();
    });

    it('names a rejection, also a tie, and a missed quorum', async () => {
      await setup({ vote: vote({ status: 'closed', result: 'tie', counts: { yes: 1, no: 1 } }) });
      expect(screen.getByText('Abgelehnt')).toBeInTheDocument();
    });

    /** The pending lot is the next step; the insert waits in the menu (spec github.com/STUPA-MAKERS/ui-kit:001006, github.com/STUPA-MAKERS/ui-kit:001007). */
    it('states a pending lot once and makes "Los ziehen" the one button', async () => {
      const tie = vote({
        status: 'closed',
        result: 'tie',
        kind: 'election',
        counts: { c1: 2, c2: 2, abstain: 0 },
        revealed: true,
        election: {
          seats: 1,
          candidates: [
            { id: 'c1', name: 'A' },
            { id: 'c2', name: 'B' },
          ],
          secret: true,
        },
        electionResult: {
          counts: { c1: 2, c2: 2 },
          abstentions: 0,
          ballots: 4,
          elected: [],
          lot: { among: ['c1', 'c2'], seats: 1, drawn: null },
        },
      });
      const { container } = await setup({ vote: tie, canInsert: true, canRepeat: true });
      expect(screen.getByText('Los steht aus')).toBeInTheDocument();
      expect(screen.queryByText(/Gleichstand zwischen/)).toBeNull();
      expect(screen.queryByText(/das Los steht aus/)).toBeNull();
      expect(screen.getByRole('button', { name: 'Los ziehen' })).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Ins Protokoll übernehmen' })).toBeNull();
      expect(container.querySelector('.vc__actions')).toBeNull();
      expect(await menuItem('Ins Protokoll übernehmen')).not.toBeNull();
    });

    it('names the missed quorum', async () => {
      await setup({ vote: vote({ status: 'closed', result: 'rejected', failedReason: 'quorum' }) });
      expect(screen.getByText('Quorum nicht erreicht')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Ins Protokoll übernehmen' })).toBeNull();
    });
  });

  describe('a planned or cancelled vote', () => {
    it('opens and deletes a planned vote while the meeting is live', async () => {
      const { on } = await setup({
        vote: vote({ status: 'draft', majorityRule: 'absolute', secret: true }),
      });
      expect(screen.getByText('Abstimmung vorbereitet')).toBeInTheDocument();
      expect(screen.getByText('Absolute Mehrheit')).toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Abstimmung öffnen' }));
      expect(on.open).toHaveBeenCalledWith('v-1');
      await userEvent.click((await menuItem('Abstimmung löschen'))!);
      expect(on.remove).toHaveBeenCalledWith('v-1');
    });

    /** The planned vote can still go. */
    it('keeps a planned vote shut while another vote of the meeting is open', async () => {
      const { on } = await setup({ vote: vote({ status: 'draft' }), otherOpen: true });
      const open = screen.getByRole('button', { name: 'Abstimmung öffnen' });
      expect(open).toBeDisabled();
      expect(open).toHaveAttribute('title', 'Erst die offene Abstimmung schließen oder abbrechen.');
      expect(screen.getByText('Erst die offene Abstimmung schließen oder abbrechen.')).toHaveClass(
        'vc__hint',
      );
      await userEvent.click(open);
      expect(on.open).not.toHaveBeenCalled();
      expect(await menuItem('Abstimmung löschen')).not.toBeNull();
    });

    it('does not open a planned vote before the meeting runs', async () => {
      await setup({ vote: vote({ status: 'draft' }), meetingStatus: 'planned' });
      expect(screen.queryByRole('button', { name: 'Abstimmung öffnen' })).toBeNull();
      expect(
        screen.getByText('Öffnen kannst du sie, sobald die Sitzung eröffnet ist.'),
      ).toHaveClass('vc__hint');
      expect(await menuItem('Abstimmung löschen')).not.toBeNull();
    });

    it('deletes a cancelled vote, but not twice while the delete is in flight', async () => {
      const { on } = await setup({
        vote: vote({ status: 'cancelled', closedAt: null }),
        deleting: 'v-1',
      });
      expect(screen.getByText('Abstimmung abgebrochen')).toBeInTheDocument();
      await userEvent.click((await menuItem('Abstimmung löschen'))!);
      expect(on.remove).not.toHaveBeenCalled();
    });

    it('deletes the votes of a closed meeting, but keeps those of a locked protocol and of a reader', async () => {
      const { fixture } = await setup({
        vote: vote({ status: 'cancelled' }),
        meetingStatus: 'closed',
      });
      expect(await menuItem('Abstimmung löschen')).not.toBeNull();
      fixture.componentRef.setInput('locked', true);
      fixture.detectChanges();
      expect(screen.queryByRole('button', { name: MENU })).toBeNull();
      fixture.componentRef.setInput('locked', false);
      fixture.componentRef.setInput('canManage', false);
      fixture.detectChanges();
      expect(screen.queryByRole('button', { name: MENU })).toBeNull();
    });

    it('names an untitled question and leaves out an empty rules line', async () => {
      const { container } = await setup({ vote: vote({ status: 'cancelled', question: null }) });
      expect(screen.getByRole('heading', { name: 'Beschlussfrage' })).toBeInTheDocument();
      expect(container.querySelector('.vc__meta')).toBeNull();
    });
  });

  describe('a vote with guests', () => {
    it('leaves the room and the rules off while open', async () => {
      await setup({
        vote: vote({
          guestsVote: true,
          majorityRule: 'simple',
          presentMembers: 19,
          presentGuests: 7,
        }),
      });
      expect(screen.queryByText('19 Mitglieder + 7 Gäste anwesend')).toBeNull();
      expect(screen.queryByText(/Einfache Mehrheit der abgegebenen Stimmen/)).toBeNull();
    });

    it('sums the closed result up without a quorum', async () => {
      await setup({
        vote: vote({
          guestsVote: true,
          status: 'closed',
          result: 'passed',
          counts: { yes: 17, no: 4, abstain: 3 },
          revealed: true,
          presentMembers: 19,
          presentGuests: 7,
        }),
      });
      const sum = document.querySelector('.vc__sum')!;
      expect(sum).toHaveTextContent('Abgegeben24');
      expect(sum).toHaveTextContent('26');
      expect(sum).toHaveTextContent('erreicht');
    });

    it('says "nicht erreicht" for a rejection and skips the room while unknown', async () => {
      await setup({
        vote: vote({
          guestsVote: true,
          status: 'closed',
          result: 'rejected',
          counts: null,
          revealed: true,
        }),
      });
      const sum = document.querySelector('.vc__sum')!;
      expect(sum).toHaveTextContent('nicht erreicht');
      expect(sum).toHaveTextContent('Abgegeben0');
      expect(screen.queryByText(/Gäste anwesend/)).toBeNull();
    });
  });
  describe('edit and repeat', () => {
    it('lets the manager change a prepared vote', async () => {
      const draft = vote({ status: 'draft' });
      const { on } = await setup({ vote: draft, meetingStatus: 'planned' });
      await userEvent.click((await menuItem('Bearbeiten'))!);
      expect(on.edit).toHaveBeenCalledWith(draft);
    });

    it('offers no edit without the manage right or after the close', async () => {
      await setup({ vote: vote({ status: 'draft' }), canManage: false });
      expect(screen.queryByRole('button', { name: MENU })).toBeNull();
    });

    it('repeats a closed vote in a live meeting', async () => {
      const closed = vote({ status: 'closed', result: 'passed', counts: { yes: 3 } });
      const { on } = await setup({ vote: closed, canRepeat: true });
      await userEvent.click((await menuItem('Erneut abstimmen'))!);
      expect(on.repeat).toHaveBeenCalledWith(closed);
    });

    it('offers no repeat while the item waits or in a planned meeting', async () => {
      const closed = vote({ status: 'closed', result: 'passed' });
      await setup({ vote: closed, canRepeat: false });
      expect(await menuItem('Erneut abstimmen')).toBeNull();
    });

    it('names a repeated election "Wahlgang wiederholen"', async () => {
      await setup({
        vote: vote({
          status: 'closed',
          result: 'elected',
          kind: 'election',
          election: {
            seats: 1,
            candidates: [
              { id: 'c1', name: 'A' },
              { id: 'c2', name: 'B' },
            ],
            secret: true,
          },
          electionResult: { counts: { c1: 2, c2: 1 }, abstentions: 0, ballots: 3, elected: ['c1'] },
        }),
        canRepeat: true,
      });
      expect(await menuItem('Wahlgang wiederholen')).not.toBeNull();
    });

    it('marks the repeated vote and names the attempt of the repeat', async () => {
      await setup({ vote: vote({ status: 'closed', result: 'passed' }), repeated: true });
      expect(screen.getByText('Wiederholt')).toBeInTheDocument();
    });

    it('names the attempt of a repeat', async () => {
      await setup({ vote: vote({ status: 'open', attempt: 2, repeatOfId: 'v-0' }) });
      expect(screen.getByText('2. Abstimmung')).toBeInTheDocument();
    });

    it('names the ballot of a repeated election', async () => {
      await setup({
        vote: vote({
          status: 'draft',
          attempt: 2,
          repeatOfId: 'v-0',
          kind: 'election',
          election: {
            seats: 1,
            candidates: [
              { id: 'c1', name: 'A' },
              { id: 'c2', name: 'B' },
            ],
            secret: true,
          },
        }),
      });
      expect(screen.getByText(/^2\. Wahlgang · /)).toBeInTheDocument();
    });
  });
});
