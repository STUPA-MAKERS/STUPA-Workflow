import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { AgendaItem, Attendance, Meeting } from '@core/api/models';
import {
  AGENDA,
  ATTENDANCE,
  WITH_VOTER,
  matchMediaQueries,
  meeting,
} from '../../../../testing/meeting-fixtures';
import { MEDIA } from '@stupa-makers/ui-kit';
import { type DockPanel, type Meeting as KitMeeting, SessionDockViewComponent } from '@stupa-makers/ui-kit/views/meeting';

/**
 * Spec 000946: three members with a voting right, one of them present, and one present
 * member without a voting right. The pool seat of the meeting adds one person.
 */
const COUNTED: Attendance[] = [
  ...ATTENDANCE.map((a) => ({ ...a, canVote: true })),
  {
    principalId: 'pr-9',
    displayName: 'Rita Rat',
    email: null,
    status: 'present',
    source: 'self',
    note: null,
    isSelf: false,
    canKeepProtocol: false,
    canVote: false,
  },
];

const OUTPUTS = ['step', 'jumpNow', 'setProtokollant', 'pickHandover', 'cancelHandover'] as const;

interface Inputs {
  meeting: Meeting & KitMeeting;
  agenda: AgendaItem[];
  topIndex: number;
  attendance: Attendance[];
  myVote: string | null;
  panel: DockPanel;
}

let restoreMedia: (() => void) | null = null;
afterEach(() => {
  restoreMedia?.();
  restoreMedia = null;
  document.body.style.overflow = '';
});

/** Render the dock; `media` lists the width queries that match (none: wider than a phone). */
async function setup(over: Partial<Inputs> = {}, media: string[] = []) {
  restoreMedia = matchMediaQueries(...media);
  const on = Object.fromEntries(OUTPUTS.map((name) => [name, jest.fn()])) as Record<
    (typeof OUTPUTS)[number],
    jest.Mock
  >;
  const view = await render(SessionDockViewComponent, {
    inputs: {
      meeting: meeting(),
      agenda: AGENDA,
      topIndex: 0,
      attendance: ATTENDANCE,
      myVote: null,
      panel: 'none',
      ...over,
    },
    on,
  });
  return { ...view, on };
}

const planned = (over: Partial<Meeting> = {}) => meeting({ status: 'planned', ...over });

describe('SessionDockViewComponent', () => {
  describe('live', () => {
    it('steps through the agenda and disables the edges', async () => {
      const { on, fixture } = await setup();
      expect(screen.getByText('1 von 3', { selector: '.sd__strong' })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Vorheriger TOP' })).toBeDisabled();
      await userEvent.click(screen.getByRole('button', { name: 'Nächster TOP' }));
      expect(on.step).toHaveBeenCalledWith(1);
      fixture.componentRef.setInput('topIndex', 2);
      fixture.detectChanges();
      expect(screen.getByRole('button', { name: 'Nächster TOP' })).toBeDisabled();
      await userEvent.click(screen.getByRole('button', { name: 'Vorheriger TOP' }));
      expect(on.step).toHaveBeenCalledWith(-1);
    });

    it('shows no position while no item is open', async () => {
      await setup({ topIndex: -1 });
      expect(screen.getByText('—')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Nächster TOP' })).toBeDisabled();
    });

    it('shows the own ballot and no word count', async () => {
      await setup({ myVote: 'Ja' });
      expect(screen.queryByText(/Wörter/)).toBeNull();
      expect(screen.getByText('Deine Stimme', { exact: false })).toHaveTextContent(
        'Deine Stimme: Ja',
      );
    });

    /** The way back wins over the own ballot. */
    it('points back to the item that runs now', async () => {
      const { on } = await setup({
        meeting: meeting({ currentAgendaItemId: 't-2' }),
        myVote: 'Ja',
      });
      expect(
        screen.getByText('Jetzt läuft TOP 2 · Bericht des Finanzreferats'),
      ).toBeInTheDocument();
      expect(screen.queryByText(/Deine Stimme/)).toBeNull();
      await userEvent.click(screen.getByRole('button', { name: 'Zurück zu Jetzt' }));
      expect(on.jumpNow).toHaveBeenCalledWith('t-2');
    });

    it('names an untitled item that runs now', async () => {
      await setup({
        agenda: [AGENDA[0], { ...AGENDA[1], title: null }],
        meeting: meeting({ currentAgendaItemId: 't-2' }),
      });
      expect(screen.getByText('Jetzt läuft TOP 2 · Unbenannter TOP')).toBeInTheDocument();
    });

    /** The sheet belongs to the page; the dock opens no popover for it. */
    it('counts the present members and opens the attendance sheet of the page', async () => {
      const { fixture } = await setup({
        meeting: meeting({ presentSeats: 1 }),
        attendance: COUNTED,
      });
      const chip = screen.getByTitle('Anwesenheit');
      expect(chip).toHaveTextContent('2 von 3');
      expect(chip).toHaveAccessibleName('Anwesend 2 von 3');
      await userEvent.click(chip);
      expect(fixture.componentInstance.panel()).toBe('attendance');
      expect(chip).toHaveAttribute('aria-expanded', 'true');
      expect(screen.queryByRole('dialog')).toBeNull();
      await userEvent.click(chip);
      expect(fixture.componentInstance.panel()).toBe('none');
    });

    /** Spec 000946: a closed meeting shows the count that its close fixed. */
    it('shows the present count that the close fixed', async () => {
      await setup({
        meeting: meeting({ status: 'closed', presentCount: 7, eligibleCount: 9 }),
        attendance: COUNTED,
      });
      expect(screen.getByTitle('Anwesenheit')).toHaveAccessibleName('Anwesend 7 von 9');
    });

    it('closes the minute-taker menu on the backdrop, on Escape and on a second click', async () => {
      const { fixture, container } = await setup();
      const dock = fixture.componentInstance;
      const chip = screen.getByTitle('Protokollführung übergeben');
      await userEvent.click(chip);
      expect(
        screen.getByRole('dialog', { name: 'Protokollführung übergeben' }),
      ).toBeInTheDocument();
      await userEvent.keyboard('{Escape}');
      expect(dock.panel()).toBe('none');
      await userEvent.click(chip);
      await userEvent.click(container.querySelector('.sd__backdrop') as HTMLElement);
      expect(dock.panel()).toBe('none');
      await userEvent.click(chip);
      await userEvent.click(chip);
      expect(dock.panel()).toBe('none');
    });

    /** In right-to-left text the end edge is the left edge. */
    it('puts the end edge of the minute-taker menu in line with the end edge of its chip', async () => {
      const { fixture, container } = await setup();
      const rect = (left: number, right: number) => ({ left, right, top: 0, bottom: 0 }) as DOMRect;
      jest
        .spyOn(fixture.nativeElement as HTMLElement, 'getBoundingClientRect')
        .mockReturnValue(rect(96, 1428));
      const chip = screen.getByTitle('Protokollführung übergeben');
      jest.spyOn(chip, 'getBoundingClientRect').mockReturnValue(rect(1080, 1308));
      await userEvent.click(chip);
      const pop = container.querySelector('.sd__pop') as HTMLElement;
      expect(pop.style.getPropertyValue('--sd-pop-end')).toBe('120px');
      await userEvent.click(chip);
      (fixture.nativeElement as HTMLElement).style.direction = 'rtl';
      await userEvent.click(chip);
      expect(
        (container.querySelector('.sd__pop') as HTMLElement).style.getPropertyValue('--sd-pop-end'),
      ).toBe('984px');
    });
  });

  describe('handover during a live meeting', () => {
    const chip = (): HTMLElement => screen.getByTitle('Protokollführung übergeben');

    /** The tooltip names the minute-taker in full, for a name that the chip cuts off. */
    it('shows the minute-taker without the handover to a member who neither leads nor keeps the minutes', async () => {
      await setup({ meeting: meeting({ canManage: false, isProtokollant: false }) });
      expect(screen.queryByTitle('Protokollführung übergeben')).toBeNull();
      expect(screen.getByText('Pia Protokoll')).toBeInTheDocument();
      expect(screen.getByTitle('Protokoll: Pia Protokoll')).toHaveClass('sd__chip--static');
    });

    it('offers the handover to the minute-taker', async () => {
      await setup({ meeting: meeting({ canManage: false, isProtokollant: true }) });
      expect(chip()).toHaveTextContent('Pia Protokoll');
    });

    /** The current minute-taker is marked and is no target. */
    it('passes a pick on to the handover dialog, only for members who can keep the minutes', async () => {
      const { on } = await setup({ attendance: WITH_VOTER });
      await userEvent.click(chip());
      const menu = screen.getByRole('dialog', { name: 'Protokollführung übergeben' });
      expect(within(menu).getByText('Protokollführung übergeben an')).toBeInTheDocument();
      expect(within(menu).queryByRole('button', { name: /Vera Votum/ })).toBeNull();
      const current = within(menu).getByRole('button', { name: /Pia Protokoll/ });
      expect(current).toHaveAttribute('aria-current', 'true');
      expect(current).toHaveTextContent('Anwesend · führt das Protokoll');
      await userEvent.click(current);
      expect(on.pickHandover).not.toHaveBeenCalled();
      expect(screen.queryByRole('dialog', { name: 'Protokollführung übergeben' })).toBeNull();
      await userEvent.click(chip());
      const again = screen.getByRole('dialog', { name: 'Protokollführung übergeben' });
      await userEvent.click(within(again).getByRole('button', { name: /Mika Mitglied/ }));
      expect(on.pickHandover).toHaveBeenCalledWith('pr-2');
      expect(on.setProtokollant).not.toHaveBeenCalled();
      expect(screen.queryByRole('dialog', { name: 'Protokollführung übergeben' })).toBeNull();
    });

    /** Without a known TOP number the plan says "with the next item". */
    it('shows and discards the planned handover', async () => {
      const plan = {
        principalId: 'pr-2',
        name: 'Mika Mitglied',
        fromAt: null,
        toAt: null,
        fromAgendaItemId: 't-2',
        toAgendaItemId: null,
        fromPosition: 2,
        toPosition: null,
      };
      const { on, fixture } = await setup({ meeting: meeting({ plannedHandover: plan }) });
      expect(within(chip()).getByText(/Übergabe geplant/)).toBeInTheDocument();
      await userEvent.click(chip());
      const menu = screen.getByRole('dialog', { name: 'Protokollführung übergeben' });
      expect(within(menu).getByText('Geplant')).toBeInTheDocument();
      expect(within(menu).getByText('übernimmt ab TOP 2')).toBeInTheDocument();
      await userEvent.click(within(menu).getByRole('button', { name: 'Verwerfen' }));
      expect(on.cancelHandover).toHaveBeenCalled();
      expect(fixture.componentInstance.panel()).toBe('none');
      fixture.componentRef.setInput(
        'meeting',
        meeting({ plannedHandover: { ...plan, fromPosition: null } }),
      );
      fixture.detectChanges();
      await userEvent.click(chip());
      expect(screen.getByText('übernimmt mit dem nächsten TOP')).toBeInTheDocument();
    });
  });

  describe('planned', () => {
    it('says that the meeting is not open yet and shows no step while no item is open', async () => {
      await setup({ meeting: planned(), topIndex: -1 });
      expect(screen.getByText('Noch nicht eröffnet')).toBeInTheDocument();
      expect(screen.getByText('3 TOPs vorbereitet')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Nächster TOP' })).toBeNull();
    });

    it('steps through the agenda while an item is open', async () => {
      const { on } = await setup({ meeting: planned(), topIndex: 1 });
      expect(screen.queryByText('Noch nicht eröffnet')).toBeNull();
      expect(screen.getByText('2 von 3', { selector: '.sd__strong' })).toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Nächster TOP' }));
      expect(on.step).toHaveBeenCalledWith(1);
      await userEvent.click(screen.getByRole('button', { name: 'Vorheriger TOP' }));
      expect(on.step).toHaveBeenCalledWith(-1);
    });

    it('steps through the agenda on a phone too', async () => {
      await setup({ meeting: planned(), topIndex: 0 }, [MEDIA.phone]);
      expect(screen.getByRole('button', { name: 'Nächster TOP' })).toBeEnabled();
    });

    it('marks a missing minute-taker and opens the picker', async () => {
      await setup({ meeting: planned({ protokollantId: null, protokollantName: null }) });
      const chip = screen.getByRole('button', { name: /Protokollführung fehlt/ });
      expect(chip).toHaveClass('sd__chip--warn');
      expect(chip).toHaveAttribute('aria-expanded', 'false');
      await userEvent.click(chip);
      expect(chip).toHaveAttribute('aria-expanded', 'true');
      expect(screen.getByRole('dialog', { name: 'Protokollführung wählen' })).toBeInTheDocument();
      expect(screen.getByText('Protokollführung zuweisen')).toBeInTheDocument();
    });

    it('names the minute-taker on the chip once one is set', async () => {
      await setup({ meeting: planned() });
      expect(screen.getByRole('button', { name: /Protokoll: Pia Protokoll/ })).not.toHaveClass(
        'sd__chip--warn',
      );
    });

    it('searches the roster and names the picked member at once', async () => {
      const { on } = await setup({
        meeting: planned({ protokollantId: null, protokollantName: null }),
      });
      await userEvent.click(screen.getByRole('button', { name: /Protokollführung fehlt/ }));
      const picker = screen.getByRole('dialog', { name: 'Protokollführung wählen' });
      expect(within(picker).getByText('PP')).toBeInTheDocument();
      expect(within(picker).getByText('Anwesend')).toBeInTheDocument();
      expect(within(picker).getByText('Offen')).toBeInTheDocument();
      const search = within(picker).getByRole('searchbox', { name: 'Mitglied suchen' });
      await userEvent.type(search, 'mika');
      expect(within(picker).getAllByRole('button', { name: /Mika Mitglied/ })).toHaveLength(1);
      expect(within(picker).queryByRole('button', { name: /Alina Admin/ })).toBeNull();
      await userEvent.clear(search);
      await userEvent.type(search, 'zzz');
      expect(
        within(picker).getByText('Kein Mitglied mit Protokollrecht gefunden.'),
      ).toBeInTheDocument();
      await userEvent.clear(search);
      await userEvent.click(within(picker).getByRole('button', { name: /Alina Admin/ }));
      expect(on.setProtokollant).toHaveBeenCalledWith('pr-3');
      expect(on.pickHandover).not.toHaveBeenCalled();
      expect(screen.queryByRole('dialog', { name: 'Protokollführung wählen' })).toBeNull();
    });

    it('offers only the members who can keep the minutes', async () => {
      await setup({
        meeting: planned({ protokollantId: null, protokollantName: null }),
        attendance: WITH_VOTER,
      });
      await userEvent.click(screen.getByRole('button', { name: /Protokollführung fehlt/ }));
      const picker = screen.getByRole('dialog', { name: 'Protokollführung wählen' });
      expect(within(picker).getByRole('button', { name: /Mika Mitglied/ })).toBeInTheDocument();
      expect(within(picker).queryByRole('button', { name: /Vera Votum/ })).toBeNull();
    });

    it('does not send the minute-taker that is already set', async () => {
      const { on } = await setup({ meeting: planned() });
      await userEvent.click(screen.getByRole('button', { name: /Protokoll: Pia Protokoll/ }));
      const picker = screen.getByRole('dialog', { name: 'Protokollführung wählen' });
      await userEvent.click(within(picker).getByRole('button', { name: /Pia Protokoll/ }));
      expect(on.setProtokollant).not.toHaveBeenCalled();
    });

    it('falls back to the e-mail for a member without a name, never to the id', async () => {
      await setup({
        meeting: planned(),
        attendance: [
          {
            principalId: 'pr-7',
            displayName: null,
            email: 'kai.klar@x.de',
            status: 'absent',
            source: null,
            note: null,
            isSelf: false,
            canKeepProtocol: true,
          },
          {
            principalId: 'pr-8',
            displayName: null,
            email: null,
            status: null,
            source: null,
            note: null,
            isSelf: false,
            canKeepProtocol: true,
          },
        ],
      });
      await userEvent.click(screen.getByRole('button', { name: /Protokoll: Pia Protokoll/ }));
      const picker = screen.getByRole('dialog', { name: 'Protokollführung wählen' });
      expect(within(picker).getByText('kai.klar@x.de')).toBeInTheDocument();
      expect(within(picker).queryByText('pr-8')).toBeNull();
      expect(within(picker).getByText('—')).toBeInTheDocument();
      await userEvent.type(
        within(picker).getByRole('searchbox', { name: 'Mitglied suchen' }),
        'kai',
      );
      expect(within(picker).queryByText('—')).toBeNull();
    });

    it('shows a plain mark to a lead who may not name the minute-taker', async () => {
      await setup({
        meeting: planned({ protokollantId: null, protokollantName: null, canManage: false }),
      });
      expect(screen.getByText('Protokollführung fehlt')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /Protokollführung fehlt/ })).toBeNull();
    });
  });

  describe('closed', () => {
    const closed = (over: Partial<Meeting> = {}) =>
      meeting({
        status: 'closed',
        closedAt: '2026-10-15T19:12:00Z',
        keeperPeriods: [
          {
            principalId: 'pr-1',
            name: 'Pia Protokoll',
            fromAt: '2026-10-15T16:04:00Z',
            toAt: '2026-10-15T16:55:00Z',
            fromAgendaItemId: 't-1',
            toAgendaItemId: 't-2',
            fromPosition: 1,
            toPosition: 2,
          },
          {
            principalId: 'pr-2',
            name: 'Mika Mitglied',
            fromAt: '2026-10-15T16:55:00Z',
            toAt: '2026-10-15T19:12:00Z',
            fromAgendaItemId: 't-2',
            toAgendaItemId: 't-3',
            fromPosition: 2,
            toPosition: 3,
          },
          {
            principalId: 'pr-1',
            name: 'Pia Protokoll',
            fromAt: '2026-10-15T19:00:00Z',
            toAt: '2026-10-15T19:12:00Z',
            fromAgendaItemId: 't-3',
            toAgendaItemId: 't-3',
            fromPosition: 3,
            toPosition: 3,
          },
        ],
        ...over,
      });

    it('says when the meeting closed, counts the TOPs and steps no more', async () => {
      await setup({ meeting: closed() });
      expect(screen.getByText(/^Geschlossen um \d\d:12$/)).toBeInTheDocument();
      expect(screen.getByText('3 TOPs')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Nächster TOP' })).toBeNull();
    });

    /** The chip can cut the names off, so the tooltip names them in full and then says why. */
    it('names every minute-taker once, locked, and keeps the attendance', async () => {
      const { fixture } = await setup({ meeting: closed() });
      const keepers = screen.getByTitle(/Sitzung geschlossen — die Protokollführung steht fest\.$/);
      expect(keepers.getAttribute('title')).toBe(
        'Protokoll: Pia Protokoll, Mika Mitglied\nSitzung geschlossen — die Protokollführung steht fest.',
      );
      expect(keepers).toHaveTextContent('Pia Protokoll, Mika Mitglied');
      expect(keepers.tagName).toBe('SPAN');
      await userEvent.click(screen.getByTitle('Anwesenheit'));
      expect(fixture.componentInstance.panel()).toBe('attendance');
    });

    it('falls back to the minute-taker and to the bare state without periods and a close time', async () => {
      await setup({ meeting: closed({ keeperPeriods: [], closedAt: null }), agenda: [AGENDA[0]] });
      expect(screen.getByText('Geschlossen')).toBeInTheDocument();
      expect(screen.getByText('1 TOP')).toBeInTheDocument();
      expect(screen.getByText('Pia Protokoll')).toBeInTheDocument();
    });
  });

  describe('on a phone', () => {
    /**
     * There is no popover and no own backdrop, because the sheet has its scrim. The dock
     * has no chips there: the session menu of the page sets the panel.
     */
    it('has no chips and opens the minute-taker menu from the panel as a bottom sheet over the navigation bar', async () => {
      const { fixture, container, on } = await setup(
        { meeting: planned({ protokollantId: null, protokollantName: null }), topIndex: -1 },
        [MEDIA.phone],
      );
      const dock = fixture.componentInstance;
      const host = fixture.nativeElement as HTMLElement;
      expect(container.querySelector('.sd__chips')).toBeNull();
      expect(screen.queryByRole('button', { name: /Protokollführung fehlt/ })).toBeNull();
      expect(screen.queryByTitle('Anwesenheit')).toBeNull();
      expect(host.style.zIndex).toBe('');
      fixture.componentRef.setInput('panel', 'protokollant');
      fixture.detectChanges();
      let sheet = await screen.findByRole('dialog', { name: 'Protokollführung wählen' });
      expect(sheet).toHaveClass('ss', 'ss--bottom');
      expect(sheet.querySelector('.ss__handle')).not.toBeNull();
      expect(container.querySelector('.sd__pop')).toBeNull();
      expect(container.querySelector('.sd__backdrop')).toBeNull();
      expect(host.style.zIndex).toBe('var(--z-dialog)');
      await userEvent.keyboard('{Escape}');
      expect(dock.panel()).toBe('none');
      expect(host.style.zIndex).toBe('');
      dock.panel.set('protokollant');
      fixture.detectChanges();
      sheet = await screen.findByRole('dialog', { name: 'Protokollführung wählen' });
      await userEvent.click(within(sheet).getByRole('button', { name: /Mika Mitglied/ }));
      expect(on.setProtokollant).toHaveBeenCalledWith('pr-2');
      expect(screen.queryByRole('dialog')).toBeNull();
    });

    it('keeps the dock below the dialog level while the attendance sheet of the page is open', async () => {
      const { fixture } = await setup({}, [MEDIA.phone]);
      fixture.componentRef.setInput('panel', 'attendance');
      fixture.detectChanges();
      expect(fixture.componentInstance.panel()).toBe('attendance');
      expect((fixture.nativeElement as HTMLElement).style.zIndex).toBe('');
    });

    it('opens no sheet for the minute-taker without the right to change it', async () => {
      const { fixture } = await setup(
        { meeting: meeting({ canManage: false, isProtokollant: false }) },
        [MEDIA.phone],
      );
      fixture.componentRef.setInput('panel', 'protokollant');
      fixture.detectChanges();
      expect(screen.queryByRole('dialog')).toBeNull();
    });
  });

  describe('public meeting', () => {
    it('counts the guests on the attendance chip and badges the open requests', async () => {
      const { fixture } = await setup({
        meeting: meeting({ publicJoin: true, admittedGuests: 7, pendingGuests: 3 }),
      });
      const chip = screen.getByRole('button', { name: /Anwesend/ });
      expect(chip).toHaveTextContent(/^\d+ \+ 7 Gäste/);
      expect(chip).toHaveAccessibleName(/^Anwesend \d+ \+ 7 Gäste$/);
      expect(within(chip).getByLabelText('3 offene Beitrittsanfragen')).toHaveTextContent('3');
      fixture.componentRef.setInput(
        'meeting',
        meeting({ publicJoin: false, admittedGuests: 2, pendingGuests: 4, status: 'closed' }),
      );
      fixture.detectChanges();
      const closedChip = screen.getByRole('button', { name: /Anwesend/ });
      expect(closedChip).toHaveTextContent(/\+ 2 Gäste/);
      expect(within(closedChip).queryByLabelText(/offene Beitrittsanfragen/)).toBeNull();
    });
  });
});
