import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import type { Meeting, Protocol } from '@core/api/models';
import { ProtocolBarViewComponent } from '@stupa-makers/ui-kit/views/protocol';
import { provideAppUiKit } from '@core/i18n/ui-kit-intl';
import { kitView, withKitNames } from '@core/kit/kit-names';
import type { Meeting as KitMeeting } from '@stupa-makers/ui-kit/views/meeting';
import { meeting, protocol } from '../../../../testing/meeting-fixtures';

const closed = (over: Partial<Meeting> = {}) => meeting({ status: 'closed', ...over });
const final = (over: Partial<Protocol> = {}) =>
  protocol({ status: 'final', isFinal: true, isLocked: true, isSent: true, ...over });

/**
 * The kit view of the bar (S/framework/views/002273) on the meeting page (`hasSession`), or
 * elsewhere (`session: false`). The view emits the actions; the page runs them.
 */
async function setup(m: Meeting, p: Protocol, opts: { session?: boolean; compact?: boolean } = {}) {
  const finalize = jest.fn();
  const sendDraft = jest.fn();
  const send = jest.fn();
  const reopen = jest.fn();
  const approve = jest.fn();
  const publish = jest.fn();
  const approvalRequest = jest.fn();
  const pdfOpen = jest.fn();
  const view = await render(ProtocolBarViewComponent, {
    providers: [provideAppUiKit()],
    inputs: { meeting: kitView<KitMeeting>(m), protocol: withKitNames(p), compact: opts.compact ?? false, hasSession: opts.session !== false },
    on: { finalize, send, sendDraft, reopen, approve, publish, approvalRequest, pdfOpen },
  });
  const labels = () => view.fixture.componentInstance.menuItems().map((i) => i.label);
  const select = async (label: string) => {
    const item = view.fixture.componentInstance.menuItems().find((i) => i.label === label);
    if (!item) throw new Error(`no item ${label}`);
    view.fixture.componentInstance.select(item.id);
    view.fixture.detectChanges();
    await view.fixture.whenStable();
    view.fixture.detectChanges();
  };
  /** The URLs of the PDFs that a menu item opened in the viewer. */
  const opened = () =>
    pdfOpen.mock.calls
      .filter(([o]) => (o as { event: unknown }).event === null)
      .map(([o]) => (o as { file: { url: string } }).file.url);
  return { ...view, finalize, send, sendDraft, reopen, approve, publish, approvalRequest, pdfOpen, labels, select, opened };
}

/** (spec github.com/STUPA-MAKERS/ui-kit:001304): the protocol part of the meeting head. */
describe('ProtocolBarViewComponent', () => {
  it('offers the finalize of a draft to a holder of the right as the one head action', async () => {
    const { finalize, labels } = await setup(closed(), protocol());
    await userEvent.click(screen.getByRole('button', { name: 'Finalisieren' }));
    expect(finalize).toHaveBeenCalled();
    expect(screen.getAllByRole('button')).toHaveLength(1);
    expect(labels()).not.toContain('Finalisieren');
    expect(screen.queryByRole('status')).toBeNull();
  });

  it('offers no finalize while the meeting is live', async () => {
    const { labels } = await setup(meeting(), protocol());
    expect(screen.queryByRole('button', { name: 'Finalisieren' })).toBeNull();
    expect(labels()).toEqual([]);
  });

  it('shows the finalize disabled with the missing right to a writer, and nothing to a reader', async () => {
    const { fixture } = await setup(closed({ canFinalize: false }), protocol());
    const button = screen.getByRole('button', { name: 'Finalisieren' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('title', expect.stringContaining('Team-Recht „Protokoll finalisieren & senden“'));
    fixture.componentRef.setInput('meeting', closed({ canFinalize: false, canWrite: false }));
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Finalisieren' })).toBeNull();
  });

  it('puts the head action first in the menu on a phone', async () => {
    const { fixture, finalize, labels, select } = await setup(closed(), protocol(), { compact: true });
    expect(screen.queryByRole('button', { name: 'Finalisieren' })).toBeNull();
    expect(labels()[0]).toBe('Finalisieren');
    await select('Finalisieren');
    expect(finalize).toHaveBeenCalled();
    fixture.componentRef.setInput('protocol', final({ pdfUrl: '/p.pdf' }));
    fixture.detectChanges();
    expect(labels()[0]).toBe('PDF');
    expect(screen.queryByRole('link')).toBeNull();
  });

  it('shows "Senden" disabled while the PDF renders, and nothing to a viewer without the right', async () => {
    const rendering = protocol({ status: 'rendering', isLocked: true, pdfUrl: null });
    const { fixture, labels } = await setup(closed(), rendering);
    const button = screen.getByRole('button', { name: 'Senden' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('title', 'Senden geht, sobald das PDF erstellt ist.');
    expect(screen.queryByRole('link')).toBeNull();
    expect(labels()).toEqual([]);
    fixture.componentRef.setInput('meeting', closed({ canFinalize: false }));
    fixture.detectChanges();
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('links the PDF of a final protocol in the head and the public one in the menu', async () => {
    const { fixture, labels } = await setup(
      closed(),
      final({ pdfUrl: '/p.pdf', publicPdfUrl: '/pub.pdf', sentAt: '2026-10-16T08:00:00Z' }),
    );
    expect(screen.getByRole('link', { name: 'PDF intern' })).toHaveAttribute('href', '/p.pdf');
    expect(screen.getByRole('link', { name: 'PDF intern' })).toHaveAttribute('target', '_blank');
    expect(labels()).toContain('PDF öffentlich');
    expect(labels()).not.toContain('PDF intern');
    expect(screen.queryByRole('button', { name: 'Finalisieren' })).toBeNull();
    fixture.componentRef.setInput('protocol', final({ pdfUrl: '/p.pdf' }));
    fixture.detectChanges();
    expect(screen.getByRole('link', { name: 'PDF' })).toHaveAttribute('href', '/p.pdf');
    expect(labels()).not.toContain('PDF öffentlich');
  });

  /** (spec 000950) (draftPdf): every reader of a closed meeting opens the draft as a PDF. */
  it('offers the draft PDF in both variants in the menu', async () => {
    const { fixture, labels } = await setup(closed({ canFinalize: false, canWrite: false }), protocol(), { session: false });
    expect(labels()).toEqual(['PDF intern', 'PDF öffentlich']);
    fixture.componentRef.setInput('meeting', meeting());
    fixture.detectChanges();
    expect(labels()).toEqual([]);
  });

  /** 003019 (sendFinal): finalize and send are two actions. */
  describe('send of a final protocol', () => {
    it('offers the PDF and "Senden" in the head until the protocol went out, then the PDF', async () => {
      const { fixture, send, labels } = await setup(closed(), final({ pdfUrl: '/p.pdf', isSent: false }));
      expect(screen.getByRole('link', { name: 'PDF' })).toHaveAttribute('href', '/p.pdf');
      expect(labels()).not.toContain('PDF');
      expect(labels()).not.toContain('Protokoll senden');
      await userEvent.click(screen.getByRole('button', { name: 'Senden' }));
      const confirm = screen.getByRole('dialog', { name: 'Protokoll senden?' });
      expect(confirm).toHaveTextContent('Verteiler erhalten das finale Protokoll');
      await userEvent.click(within(confirm).getByRole('button', { name: 'Senden' }));
      expect(send).toHaveBeenCalledTimes(1);
      fixture.componentRef.setInput('protocol', final({ pdfUrl: '/p.pdf', sentAt: '2026-10-16T08:00:00Z' }));
      fixture.detectChanges();
      expect(screen.getByRole('link', { name: 'PDF' })).toHaveAttribute('href', '/p.pdf');
      expect(screen.queryByRole('button', { name: 'Senden' })).toBeNull();
    });

    it('sends again from the menu and names the date of the last send', async () => {
      const { send, select } = await setup(closed(), final({ pdfUrl: '/p.pdf', sentAt: '2026-10-16T08:00:00Z' }));
      await select('Protokoll senden');
      const confirm = screen.getByRole('dialog', { name: 'Protokoll senden?' });
      expect(confirm).toHaveTextContent('16. Oktober 2026');
      await userEvent.click(within(confirm).getByRole('button', { name: 'Senden' }));
      expect(send).toHaveBeenCalledTimes(1);
    });

    it('puts "Protokoll senden" first on a phone, and offers no send without the right', async () => {
      const { fixture, labels } = await setup(closed(), final({ pdfUrl: '/p.pdf', isSent: false }), { compact: true });
      expect(labels().slice(0, 2)).toEqual(['Protokoll senden', 'PDF']);
      fixture.componentRef.setInput('meeting', closed({ canFinalize: false }));
      fixture.detectChanges();
      expect(labels()).not.toContain('Protokoll senden');
    });
  });

  describe('draft mail and approval', () => {
    /** (spec 000925) */
    it('sends the draft to the members after a confirmation', async () => {
      const { sendDraft, select } = await setup(closed(), protocol());
      await select('Entwurf senden');
      const confirm = screen.getByRole('dialog', { name: 'Entwurf senden?' });
      expect(confirm).toHaveTextContent('Wasserzeichen „Entwurf“');
      expect(sendDraft).not.toHaveBeenCalled();
      await userEvent.click(within(confirm).getByRole('button', { name: 'Senden' }));
      expect(sendDraft).toHaveBeenCalledTimes(1);
      expect(screen.queryByRole('dialog', { name: 'Entwurf senden?' })).toBeNull();
    });

    /** (spec 000937) (draftSentAt) */
    it('names the date of the last send in the confirmation of a second send', async () => {
      const { sendDraft, select } = await setup(closed(), protocol({ draftSentAt: '2026-11-03T18:30:00Z' }));
      await select('Entwurf senden');
      const confirm = screen.getByRole('dialog', { name: 'Entwurf senden?' });
      expect(confirm).toHaveTextContent('Der Entwurf ging zuletzt am 3. November 2026 an die Mitglieder des Teams.');
      expect(confirm).not.toHaveTextContent('Wasserzeichen');
      await userEvent.click(within(confirm).getByRole('button', { name: 'Senden' }));
      expect(sendDraft).toHaveBeenCalledTimes(1);
    });

    it('keeps the draft on "Abbrechen", and offers no send to a reader or for a live meeting', async () => {
      const { sendDraft, fixture, select, labels } = await setup(closed(), protocol());
      await select('Entwurf senden');
      await userEvent.click(within(screen.getByRole('dialog', { name: 'Entwurf senden?' })).getByRole('button', { name: 'Abbrechen' }));
      expect(sendDraft).not.toHaveBeenCalled();
      fixture.componentRef.setInput('meeting', closed({ canWrite: false, canFinalize: false }));
      fixture.detectChanges();
      expect(labels()).not.toContain('Entwurf senden');
      fixture.componentRef.setInput('meeting', meeting());
      fixture.detectChanges();
      expect(labels()).not.toContain('Entwurf senden');
    });

    /** (spec 000924): the page shows the dialog of the pick; the view asks before it removes the mark. */
    it('asks the page for the approval pick, and removes the mark after a confirmation', async () => {
      const { approve, approvalRequest, fixture, select, labels } = await setup(closed(), final());
      expect(labels()).not.toContain('Entwurf senden');
      await select('Als genehmigt markieren');
      expect(approvalRequest).toHaveBeenCalledTimes(1);
      fixture.componentRef.setInput('protocol', final({ approvedAt: '2026-10-29T18:00:00Z', approvedMeetingId: 'm-2' }));
      fixture.detectChanges();
      await select('Genehmigung entfernen');
      expect(approve).not.toHaveBeenCalled();
      const ask = screen.getByRole('dialog', { name: 'Genehmigung entfernen?' });
      await userEvent.click(within(ask).getByRole('button', { name: 'Entfernen' }));
      expect(approve).toHaveBeenLastCalledWith(null);
    });

    it('offers no mark without the right', async () => {
      const { fixture, labels } = await setup(closed({ canFinalize: false }), final({ approvedAt: '2026-10-29T18:00:00Z' }));
      expect(labels()).not.toContain('Genehmigung entfernen');
      fixture.componentRef.setInput('protocol', final());
      fixture.detectChanges();
      expect(labels()).not.toContain('Als genehmigt markieren');
    });

    /** (spec 000983) (reopenProtocol) */
    it('sets a final protocol back to draft after a confirmation, and not an approved one', async () => {
      const { reopen, fixture, select, labels } = await setup(closed(), final());
      await select('Zurück in Entwurf');
      expect(reopen).not.toHaveBeenCalled();
      const ask = screen.getByRole('dialog', { name: 'Protokoll zurück in den Entwurf setzen?' });
      await userEvent.click(within(ask).getByRole('button', { name: 'Zurück in Entwurf' }));
      expect(reopen).toHaveBeenCalledTimes(1);
      fixture.componentRef.setInput('protocol', final({ approvedAt: '2026-10-29T18:00:00Z' }));
      fixture.detectChanges();
      expect(labels()).not.toContain('Zurück in Entwurf');
      fixture.componentRef.setInput('protocol', final());
      fixture.componentRef.setInput('meeting', closed({ canFinalize: false }));
      fixture.detectChanges();
      expect(labels()).not.toContain('Zurück in Entwurf');
    });
  });

  describe('public team', () => {
    const pub = (over: Partial<Protocol> = {}) => final({ teamProtocolsPublic: true, ...over });

    it('offers to hold a public protocol back', async () => {
      const { publish, select } = await setup(closed(), pub());
      await select('Nicht veröffentlichen');
      expect(publish).toHaveBeenCalledWith(false);
    });

    it('publishes a held-back protocol again', async () => {
      const { publish, select } = await setup(closed(), pub({ publicWithheld: true }));
      await select('Veröffentlichen');
      expect(publish).toHaveBeenCalledWith(true);
    });

    it('offers no switch without the right', async () => {
      const { labels } = await setup(closed({ canFinalize: false }), pub());
      expect(labels()).not.toContain('Nicht veröffentlichen');
    });

    it('offers no switch for a private team', async () => {
      const { labels } = await setup(closed(), pub({ teamProtocolsPublic: false }));
      expect(labels()).not.toContain('Nicht veröffentlichen');
    });

    it('offers no switch outside the meeting page (no session)', async () => {
      const { labels } = await setup(closed(), pub(), { session: false });
      expect(labels()).not.toContain('Nicht veröffentlichen');
    });
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:001304): the PDF items of the menu open the file viewer, with the title of the meeting. */
  describe('PDF items', () => {
    it('opens the final PDF and the public one', async () => {
      const { fixture, pdfOpen, opened } = await setup(closed(), final({ pdfUrl: '/p.pdf', publicPdfUrl: '/pub.pdf' }), { compact: true });
      const bar = fixture.componentInstance;
      expect(bar.select('protocol.pdf')).toBe(true);
      expect(bar.select('protocol.pdfPublic')).toBe(true);
      expect(opened()).toEqual(['/p.pdf', '/pub.pdf']);
      expect(pdfOpen.mock.calls[0][0].file).toEqual(expect.objectContaining({ kind: 'pdf', name: expect.stringContaining('PDF intern') }));
    });

    it('opens both variants of the draft PDF', async () => {
      const { fixture, opened } = await setup(closed(), protocol());
      const bar = fixture.componentInstance;
      expect(bar.select('protocol.draftPdf')).toBe(true);
      expect(bar.select('protocol.draftPdfPublic')).toBe(true);
      expect(opened()).toEqual([expect.stringMatching(/draft-pdf$/), expect.stringMatching(/draft-pdf\?variant=public$/)]);
    });

    it('opens nothing for a PDF the protocol does not have, and leaves other ids to the page', async () => {
      const { fixture, pdfOpen } = await setup(meeting(), protocol());
      const bar = fixture.componentInstance;
      for (const id of ['protocol.pdf', 'protocol.pdfPublic', 'protocol.draftPdf', 'protocol.draftPdfPublic']) {
        expect(bar.select(id)).toBe(true);
      }
      expect(pdfOpen).not.toHaveBeenCalled();
      expect(bar.select('meeting.edit')).toBe(false);
    });

    it('opens the head link in the file viewer', async () => {
      const { pdfOpen } = await setup(closed(), final({ pdfUrl: '/p.pdf' }));
      await userEvent.click(screen.getByRole('link', { name: 'PDF' }));
      expect(pdfOpen).toHaveBeenCalledWith({ event: expect.anything(), file: expect.objectContaining({ url: '/p.pdf' }) });
    });
  });
});
