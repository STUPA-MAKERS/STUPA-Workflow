import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { ElectionConfig, ElectionResult } from '@core/api/models';
import { TestBed } from '@angular/core/testing';
import { ToastService } from '@stupa-makers/ui-kit';
import { I18nService } from '@core/i18n/i18n.service';
import { provideAppUiKit } from '@core/i18n/ui-kit-intl';
import { runAxe } from '../../../../testing/a11y';
import { ElectionResultViewComponent } from '@stupa-makers/ui-kit/views/voting';
import { provideVotingApi } from '../voting-api.provider';

const ELECTION: ElectionConfig = {
  seats: 2,
  candidates: [
    { id: 'c1', name: 'Anna' },
    { id: 'c2', name: 'Ben' },
    { id: 'c3', name: 'Cem' },
    { id: 'c4', name: 'Dana' },
  ],
  secret: true,
};

const RUNOFF: ElectionResult = {
  counts: { c1: 6, c2: 3, c3: 3, c4: 1 },
  abstentions: 1,
  ballots: 7,
  elected: ['c1'],
  runoff: { candidateIds: ['c2', 'c3'], seats: 1, voteId: null },
};

async function setup(over: {
  result?: string | null;
  electionResult?: ElectionResult | null;
  canManage?: boolean;
  election?: ElectionConfig;
  counts?: Record<string, number>;
  round?: number;
  canNextRound?: boolean;
  inCard?: boolean;
}) {
  const changed = jest.fn();
  const view = await render(ElectionResultViewComponent, {
    inputs: {
      election: over.election ?? ELECTION,
      result: over.result === undefined ? 'runoff' : over.result,
      electionResult: over.electionResult === undefined ? RUNOFF : over.electionResult,
      counts: over.counts ?? {},
      voteId: 'e1',
      canManage: over.canManage ?? true,
      round: over.round ?? 1,
      canNextRound: over.canNextRound ?? false,
      inCard: over.inCard ?? false,
    },
    on: { changed },
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideVotingApi(),
      provideAppUiKit(),
    ],
  });
  const http = view.fixture.debugElement.injector.get(HttpTestingController);
  const toasts = () =>
    view.fixture.debugElement.injector
      .get(ToastService)
      .toasts()
      .map((t) => t.message);
  return { ...view, http, changed, toasts };
}

describe('ElectionResultViewComponent', () => {
  it('shows the bars best first with the tags and the runoff banner', async () => {
    const { container } = await setup({});
    expect(screen.getByText('Stichwahl nötig')).toBeInTheDocument();
    const labels = screen
      .getAllByRole('listitem')
      .map((li) => li.querySelector('.bars__label')?.textContent?.trim());
    expect(labels).toEqual([
      'Anna gewählt',
      'Ben Gleichstand',
      'Cem Gleichstand',
      'Dana',
      'Enthaltungen',
    ]);
    expect(
      screen.getByText('Gleichstand an der Grenze: Stichwahl um 1 Posten zwischen Ben, Cem.'),
    ).toBeInTheDocument();
    expect(await runAxe(container)).toHaveNoViolations();
  });

  it('labels an erased candidate in the language of the viewer', async () => {
    const erased: ElectionConfig = {
      ...ELECTION,
      candidates: ELECTION.candidates.map((c) =>
        c.id === 'c2' ? { ...c, name: 'Gelöscht', erased: true } : c,
      ),
    };
    const { fixture } = await setup({ election: erased });
    const labels = () =>
      screen
        .getAllByRole('listitem')
        .map((li) => li.querySelector('.bars__label')?.textContent?.trim());
    expect(labels()).toEqual([
      'Anna gewählt',
      'Gelöscht Gleichstand',
      'Cem Gleichstand',
      'Dana',
      'Enthaltungen',
    ]);
    const i18n = TestBed.inject(I18nService);
    try {
      i18n.setLocale('en');
      fixture.detectChanges();
      expect(labels()[1]).toMatch(/^Deleted /);
      expect(screen.getByText(/Deleted, Cem/)).toBeInTheDocument();
    } finally {
      i18n.setLocale('de');
    }
  });

  it('offers no runoff start: there is no runoff route', async () => {
    await setup({});
    expect(screen.queryByRole('button', { name: 'Stichwahl starten' })).toBeNull();
  });

  it('says the runoff exists and offers no second one', async () => {
    await setup({
      electionResult: { ...RUNOFF, runoff: { ...RUNOFF.runoff!, voteId: 'e2' } },
    });
    expect(screen.queryByRole('button', { name: 'Stichwahl starten' })).toBeNull();
    expect(screen.getByText('Die Stichwahl ist angelegt.')).toBeInTheDocument();
  });

  /**
   * The draw cannot be undone: the first click asks again, and "Abbrechen" steps back. One button
   * serves both steps, so the second click of a double click does not draw.
   */
  it('draws the lot of a tie; only a manager sees the button', async () => {
    const tie: ElectionResult = {
      counts: { c1: 2, c2: 2, c3: 0, c4: 0 },
      abstentions: 0,
      ballots: 4,
      elected: [],
      lot: { among: ['c1', 'c2'], seats: 1, drawn: null },
    };
    const { http, changed, toasts } = await setup({
      result: 'tie',
      electionResult: tie,
      election: { ...ELECTION, seats: 1 },
    });
    expect(screen.getByText('Gleichstand: das Los steht aus')).toBeInTheDocument();
    expect(
      screen.getByText('Gleichstand zwischen Anna, Ben. Das Los entscheidet.'),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Los ziehen' }));
    expect(
      screen.getByText('Das Los ist endgültig und lässt sich nicht zurücknehmen.'),
    ).toBeInTheDocument();
    screen
      .getByRole('button', { name: /^Jetzt Los ziehen/ })
      .dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 2 }));
    http.verify();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    http.verify();
    expect(screen.getByRole('button', { name: 'Los ziehen' })).toHaveFocus();
    await userEvent.click(screen.getByRole('button', { name: 'Los ziehen' }));
    await userEvent.click(screen.getByRole('button', { name: /^Jetzt Los ziehen/ }));
    http.expectOne({ method: 'POST', url: '/api/votes/e1/draw-lot' }).flush({ id: 'e1' });
    expect(changed).toHaveBeenCalledWith({ id: 'e1' });
    expect(toasts()).toContain('Das Los ist gezogen.');
  });

  /** The meeting card states the result itself (spec github.com/STUPA-MAKERS/ui-kit:001006). */
  it('leaves the result heading and the lot banner to the meeting card', async () => {
    const tie: ElectionResult = {
      counts: { c1: 2, c2: 2, c3: 0, c4: 0 },
      abstentions: 0,
      ballots: 4,
      elected: [],
      lot: { among: ['c1', 'c2'], seats: 1, drawn: null },
    };
    const { container } = await setup({
      result: 'tie',
      electionResult: tie,
      election: { ...ELECTION, seats: 1 },
      inCard: true,
    });
    expect(screen.queryByText('Gleichstand: das Los steht aus')).toBeNull();
    expect(screen.queryByText(/Das Los entscheidet/)).toBeNull();
    expect(container.querySelector('.er__banner')).toBeNull();
    expect(screen.getAllByText('Gleichstand')).toHaveLength(2);
    expect(screen.getByRole('button', { name: 'Los ziehen' })).toBeInTheDocument();
  });

  it('tells a member that the lead draws the lot, and shows a drawn lot', async () => {
    const lot = { among: ['c1', 'c2'], seats: 1, drawn: null };
    const tie: ElectionResult = {
      counts: { c1: 2, c2: 2 },
      abstentions: 0,
      ballots: 4,
      elected: [],
      lot,
    };
    const { fixture } = await setup({ result: 'tie', electionResult: tie, canManage: false });
    expect(screen.queryByRole('button', { name: 'Los ziehen' })).toBeNull();
    expect(screen.getByText('Die Sitzungsleitung zieht das Los.')).toBeInTheDocument();
    fixture.componentRef.setInput('result', 'elected');
    fixture.componentRef.setInput('electionResult', {
      ...tie,
      elected: ['c2'],
      lot: { ...lot, drawn: ['c2'] },
    });
    fixture.detectChanges();
    expect(screen.getByText('Gewählt: Ben')).toBeInTheDocument();
    expect(screen.getByText('Durch Los entschieden: Ben')).toBeInTheDocument();
  });

  it('reports a refused action and keeps the button', async () => {
    const tie: ElectionResult = {
      counts: {},
      abstentions: 0,
      ballots: 0,
      elected: [],
      lot: { among: ['c1', 'c2'], seats: 1, drawn: null },
    };
    const { http, toasts, changed, fixture } = await setup({ result: 'tie', electionResult: tie });
    await userEvent.click(screen.getByRole('button', { name: 'Los ziehen' }));
    await userEvent.click(screen.getByRole('button', { name: /^Jetzt Los ziehen/ }));
    http
      .expectOne('/api/votes/e1/draw-lot')
      .flush(
        { code: 'lot_already_drawn', detail: 'lot_already_drawn' },
        { status: 409, statusText: 'Conflict' },
      );
    expect(changed).not.toHaveBeenCalled();
    expect(toasts().some((m) => m.startsWith('Aktion fehlgeschlagen.'))).toBe(true);
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Los ziehen' })).toBeEnabled();
  });

  it('shows nobody elected, and the Ja/Nein bars of a single candidate', async () => {
    const { fixture } = await setup({
      result: 'rejected',
      electionResult: { counts: {}, abstentions: 0, ballots: 0, elected: [] },
    });
    expect(screen.getByText('Niemand gewählt')).toBeInTheDocument();
    fixture.componentRef.setInput('election', {
      seats: 1,
      candidates: [{ id: 'c1', name: 'Anna' }],
      secret: false,
    });
    fixture.componentRef.setInput('result', 'elected');
    fixture.componentRef.setInput('electionResult', {
      counts: { yes: 5, no: 1 },
      abstentions: 1,
      ballots: 7,
      yes: 5,
      no: 1,
      elected: ['c1'],
    });
    fixture.componentRef.setInput('counts', { yes: 5, no: 1, abstain: 1 });
    fixture.detectChanges();
    expect(screen.getByText('Gewählt: Anna')).toBeInTheDocument();
    expect(screen.getByLabelText('Ja: 5 Stimmen, 71 %')).toBeInTheDocument();
    expect(screen.getByLabelText('Nein: 1 Stimmen, 14 %')).toBeInTheDocument();
  });

  it('says that nobody has the majority of the members (spec 000912)', async () => {
    await setup({
      result: 'no_majority',
      election: { ...ELECTION, seats: 1, majorityRule: 'members_majority' },
      electionResult: {
        counts: { c1: 3, c2: 2 },
        abstentions: 0,
        ballots: 5,
        elected: [],
        runoff: null,
      },
    });
    expect(screen.getByText('Keine Mehrheit der Mitglieder')).toBeInTheDocument();
  });

  it('shows no status line while the vote is open', async () => {
    await setup({ result: null, electionResult: null, counts: { c1: 1 } });
    expect(screen.queryByText(/Gewählt|Stichwahl|Niemand/)).toBeNull();
    expect(screen.queryByRole('button')).toBeNull();
  });
  /** While busy there is no second request. */
  it('sends one action at a time, none without a vote id, and reports a bare refusal', async () => {
    const { http, fixture, toasts, changed } = await setup({});
    const cmp = fixture.componentInstance;
    cmp.drawLot();
    cmp.drawLot();
    http
      .expectOne({ method: 'POST', url: '/api/votes/e1/draw-lot' })
      .flush(null, { status: 500, statusText: 'Error' });
    http.verify();
    expect(toasts()).toContain('Aktion fehlgeschlagen.');
    expect(changed).not.toHaveBeenCalled();
    fixture.componentRef.setInput('voteId', null);
    cmp.drawLot();
    http.verify();
  });

  it('shows zero bars for a single candidate without counts or result', async () => {
    await setup({
      result: null,
      electionResult: null,
      election: { seats: 1, candidates: [{ id: 'c1', name: 'Anna' }], secret: false },
      counts: {},
    });
    expect(screen.getByLabelText('Ja: 0 Stimmen, 0 %')).toBeInTheDocument();
    expect(screen.getByLabelText('Nein: 0 Stimmen, 0 %')).toBeInTheDocument();
  });

  /** (spec 000971): the Wahlgänge of an election by the majority of the members. */
  describe('nextRound', () => {
    const MEMBERS: ElectionConfig = { ...ELECTION, seats: 1, majorityRule: 'members_majority' };
    const MISSED: ElectionResult = {
      counts: { c1: 3, c2: 2, c3: 2, c4: 0 },
      abstentions: 0,
      ballots: 7,
      elected: [],
    };

    it('offers the second Wahlgang and creates its draft', async () => {
      const { http, changed, toasts } = await setup({
        election: MEMBERS,
        result: 'no_majority',
        electionResult: MISSED,
        canNextRound: true,
      });
      await userEvent.click(screen.getByRole('button', { name: 'Zweiter Wahlgang' }));
      const req = http.expectOne('/api/votes/e1/next-round');
      expect(req.request.method).toBe('POST');
      req.flush({ id: 'e2', round: 2 });
      expect(changed).toHaveBeenCalledWith({ id: 'e2', round: 2 });
      expect(toasts()).toContain('Der nächste Wahlgang ist vorbereitet.');
    });

    it('offers the third Wahlgang after the second, and names the lot for a place', async () => {
      await setup({
        election: MEMBERS,
        result: 'no_majority',
        electionResult: {
          ...MISSED,
          nextRoundLot: { among: ['c2', 'c3'], seats: 1, drawn: ['c3'] },
        },
        canNextRound: true,
        round: 2,
      });
      expect(screen.getByRole('button', { name: 'Dritter Wahlgang' })).toBeInTheDocument();
      expect(
        screen.getByText('Das Los bestimmt für den dritten Wahlgang: Cem'),
      ).toBeInTheDocument();
    });

    it.each([
      ['after the third', { round: 3, canNextRound: true, result: 'no_majority' }],
      ['with a next one', { round: 1, canNextRound: false, result: 'no_majority' }],
      ['for another result', { round: 1, canNextRound: true, result: 'rejected' }],
    ])('offers no Wahlgang %s', async (_name, over) => {
      await setup({ election: MEMBERS, electionResult: MISSED, ...over });
      expect(screen.queryByRole('button', { name: /Wahlgang/ })).toBeNull();
    });
  });
});
