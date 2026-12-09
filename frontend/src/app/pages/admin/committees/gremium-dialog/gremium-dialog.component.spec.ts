import { errorToasts } from '../../../../../testing/load-error';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { of, Subject, throwError } from 'rxjs';
import { AdminApiService } from '../../admin-api.service';
import type { CdVariantOption, Gremium, GremiumDefaults } from '../../admin.models';
import { GremiumDialogComponent, parseRecipients } from './gremium-dialog.component';
import { pickOption } from '../../../../../testing/select';

const CD: CdVariantOption[] = [
  { id: 'cd-1', key: 'stupa', name: 'StuPa-Protokoll' },
  { id: 'cd-2', key: 'asta', name: 'AStA' },
];
const STUPA: Gremium = {
  id: 'g-1',
  name: 'Studierendenparlament',
  slug: 'studierendenparlament',
  cdVariantId: 'cd-1',
  defaultLang: 'de',
  allowVoteDelegation: true,
  delegationLeadMinutes: 60,
  delegationAllowExternal: false,
  quorumPercent: 50,
};

const NO_DEFAULTS: GremiumDefaults = {
  quorumPercent: null,
  repeatQuorumPercent: null,
  guestsMayVote: false,
  allowVoteDelegation: false,
  delegationLeadMinutes: 0,
  delegationMaxPerDelegate: 2,
};

function makeApi(over: Partial<Record<string, jest.Mock>> = {}) {
  return {
    getGremiumMailRecipients: jest.fn(() =>
      of({ recipients: ['protokolle@stupa.example', 'verteiler@lists.example'] }),
    ),
    setGremiumMailRecipients: jest.fn((_id: string, recipients: string[]) => of({ recipients })),
    createGremium: jest.fn((b: Partial<Gremium>) => of({ id: 'g-new', ...b })),
    updateGremium: jest.fn((id: string, b: Partial<Gremium>) => of({ ...STUPA, id, ...b })),
    getGremiumPublicPreview: jest.fn(() => of({ finalCount: 6, missingCount: 5 })),
    getGremiumDefaults: jest.fn(() => of(NO_DEFAULTS)),
    listGremiumRoles: jest.fn(() => of([])),
    ...over,
  };
}

/** NgModel writes its value after a microtask. */
async function setup(gremium: Gremium | null, api = makeApi()) {
  const view = await render(GremiumDialogComponent, {
    providers: [{ provide: AdminApiService, useValue: api }],
    componentInputs: { open: true, gremium, cdVariants: CD },
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  const saved = jest.fn();
  const closed = jest.fn();
  view.fixture.componentInstance.saved.subscribe(saved);
  view.fixture.componentInstance.closed.subscribe(closed);
  return { ...view, api, saved, closed };
}

const dialog = () => screen.getByRole('dialog');
const save = () =>
  within(dialog())
    .getByText(/^(Speichern|Anlegen)$/)
    .closest('button') as HTMLButtonElement;

describe('GremiumDialogComponent', () => {
  it('reads no counts of the question for a new Gremium', async () => {
    const { fixture, api } = await setup(null);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (fixture.componentInstance as any).loadPreview();
    expect(api.getGremiumPublicPreview).not.toHaveBeenCalled();
  });

  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /** The slug of a stored gremium never changes, so the dialog shows the stored one. */
  it('loads every setting of the gremium, the recipients included', async () => {
    const { api } = await setup(STUPA);
    expect(screen.getByRole('heading', { name: 'Gremium bearbeiten' })).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: /Name/ })).toHaveValue('Studierendenparlament');
    expect(screen.getByText('studierendenparlament')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'CD-Variante' })).toHaveTextContent('StuPa-Protokoll');
    expect(screen.getByRole('combobox', { name: 'Standardsprache' })).toHaveTextContent('Deutsch');
    expect(screen.getByRole('spinbutton', { name: 'Quorum (%)' })).toHaveValue(50);
    expect(screen.getByRole('switch', { name: 'Stimm-Delegation erlauben' })).toHaveAttribute(
      'aria-checked',
      'true',
    );
    expect(
      screen.getByRole('spinbutton', { name: 'Vorlauf für Delegationen (Minuten)' }),
    ).toHaveValue(60);
    expect(screen.getByRole('switch', { name: 'Delegation an Externe erlauben' })).toHaveAttribute(
      'aria-checked',
      'false',
    );
    expect(screen.getByRole('textbox', { name: 'Zusätzliche Protokoll-Empfänger' })).toHaveValue(
      'protokolle@stupa.example\nverteiler@lists.example',
    );
    expect(api.getGremiumMailRecipients).toHaveBeenCalledWith('g-1');
  });

  /**
   * The switches are the guest ballot, delegation, delegation to externals, delegation in
   * elections and the public page.
   */
  it('picks the Vorsitz role among the roles of the gremium (spec 003381)', async () => {
    const roles = [
      { id: 'r-1', gremiumId: 'g-1', key: 'member', name: { de: 'Mitglied' } },
      { id: 'r-2', gremiumId: 'g-1', key: 'vorsitz', name: { de: 'Vorsitz' } },
    ];
    const { api } = await setup(STUPA, makeApi({ listGremiumRoles: jest.fn(() => of(roles)) }));
    expect(api.listGremiumRoles).toHaveBeenCalledWith('g-1', { quiet: true });
    await pickOption(screen.getByRole('combobox', { name: 'Vorsitz-Rolle' }), 'Vorsitz');
    await userEvent.click(save());
    await waitFor(() =>
      expect(api.updateGremium).toHaveBeenCalledWith('g-1', expect.objectContaining({ chairRoleId: 'r-2' })),
    );
  });

  it('saves no Vorsitz role without a choice and lists none when the roles fail', async () => {
    const { api } = await setup(
      { ...STUPA, chairRoleId: null },
      makeApi({ listGremiumRoles: jest.fn(() => throwError(() => new Error('x'))) }),
    );
    await userEvent.click(save());
    await waitFor(() =>
      expect(api.updateGremium).toHaveBeenCalledWith('g-1', expect.objectContaining({ chairRoleId: null })),
    );
  });

  it('shows no Vorsitz role for a new gremium', async () => {
    await setup(null);
    expect(screen.queryByRole('combobox', { name: 'Vorsitz-Rolle' })).toBeNull();
  });

  it('has no switch to change a ballot after casting', async () => {
    await setup(STUPA);
    expect(screen.queryByText(/Stimme nach Abgabe/)).toBeNull();
    expect(screen.getAllByRole('switch')).toHaveLength(5);
  });

  /** The quorum is a percent, so 150 becomes 100. */
  it('saves every setting and then the recipients', async () => {
    const { api, saved } = await setup(STUPA);
    await pickOption(screen.getByRole('combobox', { name: 'CD-Variante' }), 'AStA');
    await pickOption(screen.getByRole('combobox', { name: 'Standardsprache' }), 'English');
    const quorum = screen.getByRole('spinbutton', { name: 'Quorum (%)' });
    await userEvent.clear(quorum);
    await userEvent.type(quorum, '150');
    await userEvent.type(screen.getByRole('spinbutton', { name: 'Mindestzahl Anwesender' }), '2000');
    const lead = screen.getByRole('spinbutton', { name: 'Vorlauf für Delegationen (Minuten)' });
    await userEvent.clear(lead);
    await userEvent.type(lead, '30');
    await userEvent.click(screen.getByRole('switch', { name: 'Delegation an Externe erlauben' }));
    const mail = screen.getByRole('textbox', { name: 'Zusätzliche Protokoll-Empfänger' });
    await userEvent.clear(mail);
    await userEvent.type(mail, 'a@x.de, b@x.de;{enter}c@x.de');
    const signs = screen.getByRole('textbox', { name: 'Unterschriften im Protokoll' });
    await userEvent.type(signs, ' Kasse {enter}{enter}Vorsitz');
    await userEvent.click(save());
    expect(api.updateGremium).toHaveBeenCalledWith('g-1', {
      chairRoleId: null,
      name: 'Studierendenparlament',
      protocolsPublic: false,
      protocolSignatures: ['Kasse', 'Vorsitz'],
      cdVariantId: 'cd-2',
      defaultLang: 'en',
      allowVoteDelegation: true,
      delegationLeadMinutes: 30,
      delegationAllowExternal: true,
      delegationMaxPerDelegate: 2,
      delegationInElections: false,
      quorumPercent: 100,
      quorumMinPresent: 1000,
      repeatQuorumPercent: null,
      guestsMayVote: false,
    });
    expect(api.setGremiumMailRecipients).toHaveBeenCalledWith('g-1', [
      'a@x.de',
      'b@x.de',
      'c@x.de',
    ]);
    expect(saved).toHaveBeenCalledWith(
      expect.objectContaining({ created: false, recipients: ['a@x.de', 'b@x.de', 'c@x.de'] }),
    );
  });

  it('creates a gremium with a slug from the name; the delegation fields follow the switch', async () => {
    const { api, saved } = await setup(null);
    expect(screen.getByRole('heading', { name: 'Gremium anlegen' })).toBeInTheDocument();
    expect(save()).toBeDisabled();
    expect(screen.queryByRole('spinbutton', { name: /Vorlauf/ })).toBeNull();
    await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), 'Finanz Ausschuss');
    expect(screen.getByText('finanz-ausschuss')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('switch', { name: 'Stimm-Delegation erlauben' }));
    await waitFor(() => expect(screen.getByRole('spinbutton', { name: /Vorlauf/ })).toHaveValue(0));
    await userEvent.type(screen.getByRole('spinbutton', { name: 'Quorum (%)' }), '40');
    const least = screen.getByRole('spinbutton', { name: 'Mindestzahl Anwesender' });
    await userEvent.type(least, '3');
    await userEvent.clear(least);
    await userEvent.click(save());
    expect(api.createGremium).toHaveBeenCalledWith({
      name: 'Finanz Ausschuss',
      protocolsPublic: false,
      protocolSignatures: [],
      slug: 'finanz-ausschuss',
      cdVariantId: null,
      defaultLang: 'de',
      allowVoteDelegation: true,
      delegationLeadMinutes: 0,
      delegationAllowExternal: false,
      delegationMaxPerDelegate: 2,
      delegationInElections: false,
      quorumPercent: 40,
      quorumMinPresent: null,
      repeatQuorumPercent: null,
      guestsMayVote: false,
    });
    expect(api.setGremiumMailRecipients).toHaveBeenCalledWith('g-new', []);
    expect(saved).toHaveBeenCalledWith(expect.objectContaining({ created: true }));
  });

  /** (spec 000906) */
  it('starts a new Gremium with the defaults, and keeps what the admin typed before', async () => {
    const api = makeApi({
      getGremiumDefaults: jest.fn(() =>
        of({
          quorumPercent: 40,
          repeatQuorumPercent: 25,
          guestsMayVote: false,
          allowVoteDelegation: true,
          delegationLeadMinutes: 120,
          delegationMaxPerDelegate: 3,
        }),
      ),
    });
    await setup(null, api);
    expect(screen.getByRole('spinbutton', { name: 'Höchstzahl Delegationen je Person' })).toHaveValue(3);
    await userEvent.click(screen.getByRole('switch', { name: 'Delegationen auch bei Wahlen' }));
    expect(screen.getByRole('spinbutton', { name: 'Quorum (%)' })).toHaveValue(40);
    expect(screen.getByRole('spinbutton', { name: 'Quorum der Wiederholungssitzung (%)' })).toHaveValue(25);
    expect(screen.getByRole('spinbutton', { name: /Vorlauf/ })).toHaveValue(120);
    await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), 'Neu');
    await userEvent.click(save());
    expect(api.createGremium).toHaveBeenCalledWith(
      expect.objectContaining({
        quorumPercent: 40,
        repeatQuorumPercent: 25,
        guestsMayVote: false,
        allowVoteDelegation: true,
        delegationLeadMinutes: 120,
        delegationMaxPerDelegate: 3,
        delegationInElections: true,
      }),
    );
  });

  /** (spec 000906) */
  it('reads no defaults for a stored Gremium', async () => {
    const stored = await setup(STUPA);
    expect(stored.api.getGremiumDefaults).not.toHaveBeenCalled();
  });

  /** (spec 000906) */
  it('keeps what the admin changed before the defaults arrive', async () => {
    const answer = new Subject<GremiumDefaults>();
    const api = makeApi({ getGremiumDefaults: jest.fn(() => answer) });
    const { fixture } = await setup(null, api);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const cmp = fixture.componentInstance as any;
    cmp.patch('quorumPercent', 10);
    cmp.patch('repeatQuorumPercent', 5);
    cmp.patch('guestsMayVote', true);
    cmp.patch('allowVoteDelegation', true);
    cmp.patch('delegationLeadMinutes', 7);
    cmp.patchMax(5);
    cmp.patchMinPresent('abc');
    answer.next({
      quorumPercent: 40,
      repeatQuorumPercent: 25,
      guestsMayVote: false,
      allowVoteDelegation: false,
      delegationLeadMinutes: 120,
      delegationMaxPerDelegate: 4,
    });
    expect(cmp.form()).toEqual(
      expect.objectContaining({
        quorumPercent: 10,
        repeatQuorumPercent: 5,
        guestsMayVote: true,
        allowVoteDelegation: true,
        delegationLeadMinutes: 7,
        delegationMaxPerDelegate: 5,
        quorumMinPresent: null,
      }),
    );
  });

  /** (spec 000906) */
  it('drops the defaults that arrive after the dialog closed', async () => {
    const answer = new Subject<GremiumDefaults>();
    const api = makeApi({ getGremiumDefaults: jest.fn(() => answer) });
    const { fixture } = await setup(null, api);
    fixture.componentRef.setInput('open', false);
    fixture.detectChanges();
    answer.next({
      quorumPercent: 40,
      repeatQuorumPercent: 25,
      guestsMayVote: true,
      allowVoteDelegation: true,
      delegationLeadMinutes: 120,
      delegationMaxPerDelegate: 4,
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((fixture.componentInstance as any).form().quorumPercent).toBeNull();
  });

  it('survives a failed read of the defaults', async () => {
    const api = makeApi({ getGremiumDefaults: jest.fn(() => throwError(() => ({ status: 500 }))) });
    await setup(null, api);
    expect(screen.getByRole('spinbutton', { name: 'Quorum (%)' })).toHaveValue(null);
  });

  /** (spec 000902), (spec 000904) */
  /** (spec 000948): a stored Gremium has its own start month; a new one takes the setting. */
  it('saves the start month of the term of a stored Gremium', async () => {
    const stored = await setup({ ...STUPA, termStartMonth: 4 });
    expect(screen.getByText('Beginn der Amtszeit')).toBeTruthy();
    stored.fixture.componentInstance['patchTermStart']('13');
    stored.fixture.componentInstance['patchTermStart']('7');
    await userEvent.click(save());
    expect(stored.api.updateGremium).toHaveBeenCalledWith('g-1', expect.objectContaining({ termStartMonth: 7 }));
  });

  it('shows no start month for a new Gremium and sends none', async () => {
    const fresh = await setup(null);
    expect(screen.queryByText('Beginn der Amtszeit')).toBeNull();
    await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), 'Neu');
    await userEvent.click(save());
    expect(fresh.api.createGremium.mock.calls[0][0]).not.toHaveProperty('termStartMonth');
  });

  it('saves the repeat quorum and the guest ballot; a quorum locks the guest switch', async () => {
    const { api } = await setup({ ...STUPA, quorumPercent: null, repeatQuorumPercent: 30 });
    const repeat = screen.getByRole('spinbutton', { name: 'Quorum der Wiederholungssitzung (%)' });
    expect(repeat).toHaveValue(30);
    await userEvent.clear(repeat);
    await userEvent.type(repeat, '25');
    const guests = screen.getByRole('switch', { name: 'Gäste dürfen abstimmen' });
    expect(guests).toBeEnabled();
    await userEvent.click(guests);
    await userEvent.click(save());
    expect(api.updateGremium).toHaveBeenCalledWith(
      'g-1',
      expect.objectContaining({ repeatQuorumPercent: 25, guestsMayVote: true }),
    );
    await userEvent.type(screen.getByRole('spinbutton', { name: 'Quorum (%)' }), '40');
    await waitFor(() =>
      expect(screen.getByRole('switch', { name: 'Gäste dürfen abstimmen' })).toBeDisabled(),
    );
  });

  it('names a taken slug', async () => {
    const api = makeApi({ createGremium: jest.fn(() => throwError(() => ({ status: 409 }))) });
    await setup(null, api);
    await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), 'AStA');
    await userEvent.click(save());
    expect(within(dialog()).getByRole('alert')).toHaveTextContent(
      'Ein Gremium mit diesem Kürzel gibt es schon.',
    );
  });

  /** The page learns that the base data is saved, but the dialog stays open. */
  it('changes the new gremium on a second save after the recipients failed', async () => {
    const api = makeApi({
      setGremiumMailRecipients: jest
        .fn()
        .mockReturnValueOnce(throwError(() => ({ status: 422 })))
        .mockReturnValueOnce(throwError(() => ({ status: 500 })))
        .mockReturnValue(of({ recipients: ['ok@x.de'] })),
    });
    const { saved, fixture } = await setup(null, api);
    const baseSaved = jest.fn();
    fixture.componentInstance.baseSaved.subscribe(baseSaved);
    await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), 'Neu');
    await userEvent.click(save());
    expect(within(dialog()).getByRole('alert')).toHaveTextContent(
      /eine Empfänger-Adresse ist ungültig/,
    );
    expect(baseSaved).toHaveBeenCalledWith(expect.objectContaining({ created: true }));
    expect(saved).not.toHaveBeenCalled();
    await userEvent.click(save());
    expect(within(dialog()).queryByRole('alert')).toBeNull();
    expect(errorToasts().join()).toMatch(/die Protokoll-Empfänger nicht/);
    await userEvent.click(save());
    expect(api.createGremium).toHaveBeenCalledTimes(1);
    expect(api.updateGremium).toHaveBeenCalledTimes(2);
    expect(saved).toHaveBeenCalledWith(
      expect.objectContaining({ created: true, recipients: ['ok@x.de'] }),
    );
  });

  it('names a failed save and a failed recipient read', async () => {
    const api = makeApi({
      updateGremium: jest.fn(() => throwError(() => ({ status: 500 }))),
      getGremiumMailRecipients: jest.fn(() => throwError(() => ({ status: 500 }))),
    });
    await setup(STUPA, api);
    expect(within(dialog()).getByRole('alert')).toHaveTextContent(
      'Die Protokoll-Empfänger konnten nicht geladen werden.',
    );
    await userEvent.click(save());
    expect(within(dialog()).queryByRole('alert')).toBeNull();
    expect(errorToasts()).toEqual(['Gremium konnte nicht gespeichert werden.']);
  });

  /** The empty field would delete the stored list, so it stays locked. */
  it('keeps the stored recipients when their read failed', async () => {
    const api = makeApi({
      getGremiumMailRecipients: jest.fn(() => throwError(() => ({ status: 503 }))),
    });
    const { saved } = await setup(STUPA, api);
    expect(within(dialog()).getByRole('alert')).toHaveTextContent('Speichern ändert sie nicht.');
    expect(within(dialog()).getByRole('textbox', { name: /Protokoll-Empfänger/ })).toBeDisabled();
    await userEvent.clear(screen.getByRole('spinbutton', { name: 'Quorum (%)' }));
    await userEvent.type(screen.getByRole('spinbutton', { name: 'Quorum (%)' }), '60');
    await userEvent.click(save());
    expect(api.updateGremium).toHaveBeenCalledWith(
      'g-1',
      expect.objectContaining({ quorumPercent: 60 }),
    );
    expect(api.setGremiumMailRecipients).not.toHaveBeenCalled();
    expect(saved).toHaveBeenCalledWith(
      expect.objectContaining({ created: false, recipients: null }),
    );
  });

  it('closes on cancel', async () => {
    const { closed } = await setup(STUPA);
    await userEvent.click(within(dialog()).getByText('Abbrechen'));
    expect(closed).toHaveBeenCalled();
  });

  it('reads a cleared quorum as "no quorum" and a cleared lead time as 0', async () => {
    const { api } = await setup(STUPA);
    await userEvent.clear(screen.getByRole('spinbutton', { name: 'Quorum (%)' }));
    await userEvent.clear(screen.getByRole('spinbutton', { name: /Vorlauf/ }));
    await userEvent.click(save());
    expect(api.updateGremium).toHaveBeenCalledWith(
      'g-1',
      expect.objectContaining({ quorumPercent: null, delegationLeadMinutes: 0 }),
    );
  });

  it('splits the recipients at line breaks, commas and semicolons', () => {
    expect(parseRecipients(' a@x.de ,\n\nb@x.de;c@x.de ')).toEqual(['a@x.de', 'b@x.de', 'c@x.de']);
    expect(parseRecipients('')).toEqual([]);
  });

  it('fills the defaults of a sparse gremium and guards the save', async () => {
    const sparse: Gremium = {
      id: 'g-9',
      name: 'Sparse',
      slug: 'sparse',
      cdVariantId: null,
      defaultLang: 'de',
      allowVoteDelegation: false,
    };
    const api = makeApi();
    const { fixture } = await setup(sparse, api);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(c.form()).toMatchObject({
      cdVariantId: '',
      delegationLeadMinutes: 0,
      delegationAllowExternal: false,
      quorumPercent: null,
    });
    c.patchQuorum('abc');
    expect(c.form().quorumPercent).toBeNull();
    c.patchQuorum(-3);
    expect(c.form().quorumPercent).toBe(0);
    c.patchQuorum(undefined);
    expect(c.form().quorumPercent).toBeNull();
    c.patchLead('x');
    expect(c.form().delegationLeadMinutes).toBe(0);
    c.patchLead(-5);
    expect(c.form().delegationLeadMinutes).toBe(0);
    c.patchLead(99999);
    expect(c.form().delegationLeadMinutes).toBe(43200);
    c.patch('name', '   ');
    c.submit();
    expect(api.updateGremium).not.toHaveBeenCalled();
  });

  it('falls back to the lower-case name when the name gives no slug', async () => {
    const api = makeApi();
    await setup(null, api);
    await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), '§§');
    expect(screen.getByText('—')).toBeInTheDocument();
    await userEvent.click(save());
    expect(api.createGremium).toHaveBeenCalledWith(expect.objectContaining({ slug: '§§' }));
  });

  describe('public protocol page', () => {
    const publicSwitch = () =>
      screen.getByRole('switch', { name: /Öffentlich \(Protokolle auf der öffentlichen Seite zeigen\)/ });

    it('explains the switch only while it is on', async () => {
      await setup(STUPA);
      expect(publicSwitch()).toHaveAttribute('aria-checked', 'false');
      expect(screen.queryByText('Was das bedeutet')).toBeNull();
      await userEvent.click(publicSwitch());
      expect(screen.getByText('Was das bedeutet')).toBeInTheDocument();
      expect(screen.getByText(/Sitzungen selbst erscheinen nie öffentlich/)).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /Öffentliche Seite ansehen/ })).toHaveAttribute(
        'href',
        '/protocols',
      );
    });

    it('asks before it publishes, with the counts, and saves on "Veröffentlichen"', async () => {
      const { api, saved } = await setup(STUPA);
      await userEvent.click(publicSwitch());
      await userEvent.click(save());
      expect(api.updateGremium).not.toHaveBeenCalled();
      expect(api.getGremiumPublicPreview).toHaveBeenCalledWith('g-1');
      expect(screen.getByRole('heading', { name: 'Protokolle veröffentlichen?' })).toBeInTheDocument();
      expect(screen.getByText(/6 finalisierte Protokolle von Studierendenparlament/)).toBeInTheDocument();
      expect(screen.getByText(/Für 5 davon gibt es noch keine öffentliche Fassung/)).toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Veröffentlichen' }));
      expect(api.updateGremium).toHaveBeenCalledWith(
        'g-1',
        expect.objectContaining({ protocolsPublic: true }),
      );
      await waitFor(() => expect(saved).toHaveBeenCalled());
    });

    it('omits the missing box when every protocol has its public version', async () => {
      const api = makeApi({
        getGremiumPublicPreview: jest.fn(() => of({ finalCount: 2, missingCount: 0 })),
      });
      await setup(STUPA, api);
      await userEvent.click(publicSwitch());
      await userEvent.click(save());
      expect(screen.getByText(/2 finalisierte Protokolle/)).toBeInTheDocument();
      expect(screen.queryByText(/noch keine öffentliche Fassung/)).toBeNull();
    });

    it('asks in general words when the counts fail, and goes back on "Abbrechen"', async () => {
      const api = makeApi({ getGremiumPublicPreview: jest.fn(() => throwError(() => new Error('x'))) });
      await setup(STUPA, api);
      await userEvent.click(publicSwitch());
      await userEvent.click(save());
      expect(screen.getByText(/alle finalisierten Protokolle von Studierendenparlament/)).toBeInTheDocument();
      const cancels = within(dialog()).getAllByRole('button', { name: 'Abbrechen' });
      await userEvent.click(cancels[cancels.length - 1]);
      expect(screen.getByRole('heading', { name: 'Gremium bearbeiten' })).toBeInTheDocument();
      expect(api.updateGremium).not.toHaveBeenCalled();
    });

    it('saves at once when the gremium is public already, or when it goes private', async () => {
      const { api } = await setup({ ...STUPA, protocolsPublic: true });
      expect(publicSwitch()).toHaveAttribute('aria-checked', 'true');
      await userEvent.click(publicSwitch());
      await userEvent.click(save());
      expect(api.getGremiumPublicPreview).not.toHaveBeenCalled();
      expect(api.updateGremium).toHaveBeenCalledWith(
        'g-1',
        expect.objectContaining({ protocolsPublic: false }),
      );
    });

    it('creates a public gremium without a question: it has no protocols yet', async () => {
      const { api } = await setup(null);
      await userEvent.type(screen.getByRole('textbox', { name: /Name/ }), 'Fachschaft');
      await userEvent.click(publicSwitch());
      await userEvent.click(save());
      expect(api.getGremiumPublicPreview).not.toHaveBeenCalled();
      expect(api.createGremium).toHaveBeenCalledWith(expect.objectContaining({ protocolsPublic: true }));
    });
  });
});
