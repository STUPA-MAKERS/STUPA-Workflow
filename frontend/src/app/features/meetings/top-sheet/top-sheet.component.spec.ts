import type { Provider } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { ToastService } from '@stupa-makers/ui-kit';
import { ImageAltService } from '@shared/markdown/image-alt.service';
import { MediaApiService } from '@shared/markdown/media-api.service';
import { ProtocolImageUploadDirective, TopSheetViewComponent } from '@stupa-makers/ui-kit/views/protocol';
import { renderDeferred } from '../../../../testing/defer';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import type { AgendaItem, Meeting, Protocol } from '@core/api/models';
import { MarkdownEditorComponent } from '@stupa-makers/ui-kit/markdown-editor';
import { AGENDA, meeting, protocol } from '../../../../testing/meeting-fixtures';
import { type SaveState, TopSheetComponent } from './top-sheet.component';
import { documentUploadErrorKey } from './protocol-api.provider';
import { KnownNamesService } from './known-names.service';
import { PaperlessService } from '@core/api/paperless.service';
import { NO_LINKED_TODOS } from '../../../../testing/todo-fixtures';
import { kindSpies } from '../../../../testing/toast';

interface Inputs {
  meeting: Meeting;
  protocol: Protocol | null;
  top: AgendaItem | null;
  topIndex: number;
  editable: boolean;
  canEdit: boolean;
  saveState: SaveState;
  revision: number;
  follow: boolean;
  canRename: boolean;
  renamingTopId: string | null;
}

/** The known names of the meeting (spec 000970). */
const KNOWN_NAMES: Provider = {
  provide: KnownNamesService,
  useValue: { names: () => [{ first: 'Lena', last: 'Hoffmann' }] },
};

async function setup(over: Partial<Inputs> = {}, extraProviders: Provider[] = []) {
  const bodyChange = jest.fn();
  const startRename = jest.fn();
  const cancelRename = jest.fn();
  const renameTop = jest.fn();
  const doneChange = jest.fn();
  const view = await render(TopSheetComponent, {
    inputs: {
      meeting: meeting(),
      protocol: protocol(),
      top: AGENDA[0],
      topIndex: 0,
      editable: true,
      canEdit: true,
      saveState: 'saved',
      revision: 0,
      ...over,
    },
    on: { bodyChange, startRename, cancelRename, renameTop, doneChange },
    providers: [provideRouter([]), NO_LINKED_TODOS, KNOWN_NAMES, ...extraProviders],
  });
  await renderDeferred(view.fixture);
  return { ...view, bodyChange, startRename, cancelRename, renameTop, doneChange };
}

function editorOf(view: Awaited<ReturnType<typeof setup>>): MarkdownEditorComponent {
  return view.fixture.debugElement.query((d) => d.componentInstance instanceof MarkdownEditorComponent)
    .componentInstance as MarkdownEditorComponent;
}

const ID = '0f8fad5b-d9cb-469f-a165-70867728950e';

describe('TopSheetComponent', () => {
  it('lists the to-dos linked to the item, and leaves them out of the participant view', async () => {
    const { container, fixture } = await setup();
    expect(container.querySelector('app-todo-linked-list')).not.toBeNull();
    fixture.componentRef.setInput('follow', true);
    fixture.detectChanges();
    expect(container.querySelector('app-todo-linked-list')).toBeNull();
  });

  it('names the item, its kind and the save state', async () => {
    await setup();
    expect(screen.getByText('TOP 1')).toBeInTheDocument();
    expect(screen.queryByText(/Freitext/)).toBeNull();
    expect(screen.getByRole('heading', { level: 1, name: 'Begrüßung' })).toBeInTheDocument();
    expect(screen.getByText('Gespeichert')).toBeInTheDocument();
    expect(screen.queryByText('Entwurf')).toBeNull();
    expect(screen.queryByRole('link', { name: 'Antrag Kulturfestival' })).toBeNull();
  });

  it('ticks the open item with "Erledigt" and removes the tick with the same toggle', async () => {
    const { doneChange, fixture } = await setup();
    const button = screen.getByRole('button', { name: 'Erledigt' });
    expect(button).toHaveAttribute('aria-pressed', 'false');
    expect(button.querySelector('svg[data-icon="check"]')).not.toBeNull();
    await userEvent.click(button);
    expect(doneChange).toHaveBeenCalledWith({ item: AGENDA[0], done: true });
    const ticked = { ...AGENDA[0], doneAt: '2026-10-15T16:30:00Z' };
    fixture.componentRef.setInput('top', ticked);
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Erledigt' })).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(screen.getByRole('button', { name: 'Erledigt' }));
    expect(doneChange).toHaveBeenLastCalledWith({ item: ticked, done: false });
  });

  it('offers no "Erledigt" to a reader or in the participant view', async () => {
    const { fixture } = await setup({ editable: false });
    expect(screen.queryByRole('button', { name: 'Erledigt' })).toBeNull();
    fixture.componentRef.setInput('editable', true);
    fixture.componentRef.setInput('follow', true);
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Erledigt' })).toBeNull();
  });

  it('shows the application as a row above the to-dos, opening in a new tab', async () => {
    const { container } = await setup({
      top: { ...AGENDA[2], title: 'Kulturfestival', applicationTitle: 'Antrag Kulturfestival', amount: '1250' },
      topIndex: 2,
    });
    expect(screen.getByText(/TOP 3 · Antrag/)).not.toHaveTextContent('Abstimmung');
    expect(screen.getByText(/Nicht öffentlich \(NÖ\)/)).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 1, name: 'Kulturfestival' })).toBeInTheDocument();
    const link = screen.getByRole('link', { name: 'Antrag Kulturfestival' });
    expect(link).toHaveAttribute('href', '/applications/app-1');
    expect(link).toHaveAttribute('target', '_blank');
    const row = link.closest('li');
    expect(row).toHaveTextContent(/Antrag · Abstimmung · 1\.250,00\s€/);
    expect(container.querySelector('app-todo-linked-list li')).toBe(row);
  });

  /** (spec 000838): the item of a plan names its kind and links to the version. */
  it('shows the Haushaltsplan of a plan item as a row for a reader of the plan', async () => {
    await setup(
      { top: { ...AGENDA[0], applicationId: null, planVersionId: 'pv-1', title: 'Haushaltsplan VS-Mittel 2026: Beschluss' }, topIndex: 2 },
      [{ provide: ApiClient, useValue: { planOfVersionReadable: () => of(true) } }],
    );
    expect(screen.getByText(/TOP 3 · Haushaltsplan/)).toBeInTheDocument();
    const link = await screen.findByRole('link', { name: 'Haushaltsplan VS-Mittel 2026: Beschluss' });
    expect(link).toHaveAttribute('href', '/budget/plan?planVersion=pv-1');
  });

  it('keeps the application row in the participant view', async () => {
    await setup({ top: AGENDA[2], topIndex: 2, follow: true });
    expect(screen.getByRole('link', { name: 'Antrag Kulturfestival' })).toHaveAttribute('href', '/applications/app-1');
  });

  it('reports saving and a failed save', async () => {
    const { fixture } = await setup({ saveState: 'saving' });
    expect(screen.getByText('Wird gespeichert …')).toBeInTheDocument();
    fixture.componentRef.setInput('saveState', 'error');
    fixture.detectChanges();
    expect(screen.getByText('Speichern fehlgeschlagen')).toBeInTheDocument();
    fixture.componentRef.setInput('saveState', 'idle');
    fixture.detectChanges();
    expect(screen.queryByText('Speichern fehlgeschlagen')).toBeNull();
  });

  it('formats the text from the bar and shows the active format', async () => {
    const view = await setup();
    const editor = editorOf(view);
    const toggle = jest.spyOn(editor, 'toggleFormat').mockImplementation(() => undefined);
    const bar = screen.getByRole('toolbar', { name: 'Format' });
    expect(bar).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Fett' }));
    expect(toggle).toHaveBeenCalledWith('bold');
    await userEvent.click(screen.getByRole('button', { name: 'Überschrift' }));
    await userEvent.click(screen.getByRole('button', { name: 'Kursiv' }));
    await userEvent.click(screen.getByRole('button', { name: 'Liste' }));
    expect(toggle).toHaveBeenCalledTimes(4);
    editor.activeFormats.set(new Set(['italic']));
    view.fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Kursiv' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'Fett' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('inserts a table and an image from the bar', async () => {
    const view = await setup();
    const editor = editorOf(view);
    const table = jest.spyOn(editor, 'insertTable');
    const pick = jest.spyOn(editor, 'pickImage').mockImplementation(() => undefined);
    await userEvent.click(screen.getByRole('button', { name: 'Tabelle einfügen' }));
    expect(table).toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Bild einfügen' }));
    expect(pick).toHaveBeenCalled();
  });

  it('inserts a time note with the current time from the bar (spec github.com/STUPA-MAKERS/ui-kit:000873)', async () => {
    const view = await setup();
    const note = jest.spyOn(editorOf(view), 'insertTimeNote').mockReturnValue(true);
    await userEvent.click(screen.getByRole('button', { name: 'Anmerkung mit Uhrzeit einfügen' }));
    expect(note).toHaveBeenCalledWith(expect.stringMatching(/^\d{2}:\d{2}$/));
  });

  it('uploads an image of the editor through the media service and reports an error', async () => {
    const upload = jest
      .fn()
      .mockReturnValueOnce(of({ id: ID, url: `/api/media/images/${ID}`, mime: 'image/png', width: 1, height: 1, size: 1 }))
      .mockReturnValueOnce(throwError(() => ({ status: 413 })));
    const ask = jest.fn().mockResolvedValueOnce(null).mockResolvedValue('Die Sitzung im Saal');
    const view = await setup({}, [
      { provide: MediaApiService, useValue: { uploadImage: upload } },
      { provide: ImageAltService, useValue: Object.assign(Object.create(ImageAltService.prototype) as ImageAltService, { ask }) },
    ]);
    const uploader = editorOf(view).imageUpload();
    expect(uploader).not.toBeNull();
    const png = new File(['x'], 'Foto.der.Sitzung.png', { type: 'image/png' });
    // A cancelled alt text dialog uploads nothing.
    await expect(uploader!(png)).rejects.toThrow('cancelled');
    expect(upload).not.toHaveBeenCalled();
    await expect(uploader!(png)).resolves.toEqual({ src: `/api/media/images/${ID}`, alt: 'Die Sitzung im Saal' });
    const toast = TestBed.inject(ToastService);
    const error = jest.spyOn(kindSpies(toast), 'error');
    await expect(uploader!(png)).rejects.toEqual({ status: 413 });
    expect(error).toHaveBeenCalled();
  });

  it('uploads a PDF to the protocol of the meeting and opens a badge in the overlay (spec 000862, github.com/STUPA-MAKERS/ui-kit:000863)', async () => {
    const doc = { id: ID, url: `/api/media/documents/${ID}`, name: 'Angebot.pdf', size: 9, pages: 3 };
    const uploadDocument = jest
      .fn()
      .mockReturnValueOnce(of(doc))
      .mockReturnValueOnce(throwError(() => ({ status: 415 })));
    const documentInfo = jest.fn(() => of(doc));
    const view = await setup({}, [{ provide: MediaApiService, useValue: { uploadDocument, documentInfo } }]);
    const editor = editorOf(view);
    const pick = jest.spyOn(editor, 'pickDocument').mockImplementation(() => undefined);
    await userEvent.click(screen.getByRole('button', { name: 'PDF einfügen' }));
    expect(pick).toHaveBeenCalled();
    const uploader = editor.documentUpload();
    const pdf = new File(['x'], 'Angebot.pdf', { type: 'application/pdf' });
    await expect(uploader!(pdf)).resolves.toEqual({ src: doc.url, name: 'Angebot.pdf' });
    expect(uploadDocument).toHaveBeenCalledWith(view.fixture.componentInstance.meeting().id, pdf);
    const error = jest.spyOn(kindSpies(TestBed.inject(ToastService)), 'error');
    await expect(uploader!(pdf)).rejects.toEqual({ status: 415 });
    expect(error).toHaveBeenCalledWith('Nur PDF-Dateien ohne Passwort.');
    await expect(editor.documentInfo()!(doc.url)).resolves.toBe(3);
    await expect(editor.documentInfo()!(doc.url)).resolves.toBe(3);
    expect(documentInfo).toHaveBeenCalledTimes(1);
    editor.documentOpen.emit({ src: doc.url, name: 'Angebot.pdf' });
    view.fixture.detectChanges();
    expect(await screen.findByTitle('Angebot.pdf')).toHaveAttribute('src', `${doc.url}?inline=true`);
  });

  it('puts an uploaded PDF at the caret of the Markdown source', async () => {
    const doc = { id: ID, url: `/api/media/documents/${ID}`, name: 'Plan.pdf', size: 9, pages: 1 };
    const view = await setup({ top: { ...AGENDA[0], body: 'Siehe' } }, [
      { provide: MediaApiService, useValue: { uploadDocument: () => of(doc), documentInfo: () => of(doc) } },
    ]);
    await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
    const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
    area.setSelectionRange(5, 5);
    const event = new Event('paste', { bubbles: true, cancelable: true }) as ClipboardEvent;
    Object.defineProperty(event, 'clipboardData', {
      value: { files: [new File(['x'], 'Plan.pdf', { type: 'application/pdf' })], getData: () => '' },
    });
    area.dispatchEvent(event);
    await new Promise((r) => setTimeout(r, 0));
    expect(event.defaultPrevented).toBe(true);
    expect(area.value).toBe(`Siehe [Plan.pdf](/api/media/documents/${ID}) `);
    expect(view.bodyChange).toHaveBeenLastCalledWith({ itemId: 't-1', body: area.value });
  });

  it('maps each upload status to its message key (spec 000869)', () => {
    expect([403, 413, 415, 429, 503, 500, undefined].map((s) => documentUploadErrorKey(s))).toEqual([
      'markdown.document.error.forbidden',
      'markdown.document.error.tooLarge',
      'markdown.document.error.type',
      'markdown.image.error.rate',
      'markdown.image.error.storage',
      'markdown.document.error.upload',
      'markdown.document.error.upload',
    ]);
  });

  it('picks and drops PDFs into the Markdown source, and leaves other files alone', async () => {
    const doc = { id: ID, url: `/api/media/documents/${ID}`, name: 'Plan.pdf', size: 9, pages: 1 };
    const documentInfo = jest.fn(() => throwError(() => new Error('404')));
    const view = await setup({ top: { ...AGENDA[0], body: '' } }, [
      { provide: MediaApiService, useValue: { uploadDocument: () => of(doc), documentInfo } },
    ]);
    await expect(editorOf(view).documentInfo()!(doc.url)).resolves.toBeNull();
    await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
    const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
    const pdf = new File(['x'], 'Plan.pdf', { type: 'application/pdf' });
    const click = jest.spyOn(HTMLInputElement.prototype, 'click').mockImplementation(function (
      this: HTMLInputElement,
    ) {
      Object.defineProperty(this, 'files', { value: [pdf] });
      this.dispatchEvent(new Event('change'));
    });
    view.fixture.componentInstance.insertDocument();
    await new Promise((r) => setTimeout(r, 0));
    click.mockRestore();
    expect(area.value).toBe(`[Plan.pdf](/api/media/documents/${ID}) `);
    const drop = (files: File[]): Event => {
      const event = new Event('drop', { bubbles: true, cancelable: true });
      Object.defineProperty(event, 'dataTransfer', { value: { files } });
      area.dispatchEvent(event);
      return event;
    };
    expect(drop([new File(['x'], 'a.txt', { type: 'text/plain' })]).defaultPrevented).toBe(false);
    expect(drop([pdf]).defaultPrevented).toBe(true);
    await new Promise((r) => setTimeout(r, 0));
    expect(area.value.match(/Plan\.pdf\]/g)).toHaveLength(2);
  });

  it('gives a reader no PDF upload', async () => {
    const view = await setup({ editable: false });
    expect(editorOf(view).documentUpload()).toBeNull();
  });

  it('gives a reader no image upload', async () => {
    const view = await setup({ editable: false });
    expect(editorOf(view).imageUpload()).toBeNull();
  });

  it('passes the edits of the text on', async () => {
    const view = await setup();
    editorOf(view).valueChange.emit('Neu.');
    expect(view.bodyChange).toHaveBeenCalledWith({ itemId: 't-1', body: 'Neu.' });
  });

  it('passes no change of a reader on, also when the editor emits one', async () => {
    const view = await setup({ editable: false });
    editorOf(view).valueChange.emit('Alter Text');
    expect(view.bodyChange).not.toHaveBeenCalled();
  });

  describe('view of the text', () => {
    it('switches to the Markdown source and back', async () => {
      const view = await setup({ top: { ...AGENDA[0], body: '**Hallo**' } });
      const formatted = screen.getByRole('radio', { name: 'Formatiert' });
      expect(formatted).toHaveAttribute('aria-checked', 'true');
      await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
      const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
      expect(area.value).toBe('**Hallo**');
      await userEvent.type(area, '!');
      expect(view.bodyChange).toHaveBeenLastCalledWith({ itemId: 't-1', body: '**Hallo**!' });
      await userEvent.click(formatted);
      expect(screen.queryByRole('textbox', { name: 'Markdown' })).toBeNull();
      await renderDeferred(view.fixture);
      expect(editorOf(view)).toBeTruthy();
    });

    it('blacks out a known name typed in the Markdown source (spec github.com/STUPA-MAKERS/ui-kit:000969)', async () => {
      const view = await setup({ top: { ...AGENDA[0], body: '' } });
      await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
      const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
      await userEvent.type(area, 'Es spricht lena hoffmann. Lena sagt');
      expect(area.value).toBe('Es spricht %%lena hoffmann%%. %%Lena%% sagt');
      expect(view.bodyChange).toHaveBeenLastCalledWith({ itemId: 't-1', body: area.value });
    });

    it('marks through the undo stack of the browser where it has one', async () => {
      await setup({ top: { ...AGENDA[0], body: '' } });
      await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
      const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
      const exec = jest.fn((_cmd: string, _ui: boolean, text: string) => {
        area.setRangeText(text, area.selectionStart, area.selectionEnd);
        return true;
      });
      Object.defineProperty(document, 'execCommand', { value: exec, configurable: true });
      try {
        await userEvent.type(area, 'Lena,');
      } finally {
        Reflect.deleteProperty(document, 'execCommand');
      }
      expect(exec).toHaveBeenCalledWith('insertText', false, '%%Lena%%');
      expect(area.value).toBe('%%Lena%%,');
    });

    it('marks no name for a reader', async () => {
      const view = await setup({ editable: false, top: { ...AGENDA[0], body: '' } });
      const cmp = view.fixture.debugElement.query((d) => d.componentInstance instanceof TopSheetViewComponent)
        .componentInstance as unknown as { knownNames: () => readonly unknown[] };
      expect(cmp.knownNames()).toEqual([]);
    });

    it('formats the Markdown source from the bar', async () => {
      const view = await setup({ top: { ...AGENDA[0], body: 'Wort' } });
      await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
      const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
      area.setSelectionRange(0, 4);
      await userEvent.click(screen.getByRole('button', { name: 'Fett' }));
      expect(area.value).toBe('**Wort**');
      expect(view.bodyChange).toHaveBeenLastCalledWith({ itemId: 't-1', body: '**Wort**' });
      expect(screen.getByRole('button', { name: 'Fett' })).toHaveAttribute('aria-pressed', 'false');
    });

    it('inserts a table and opens the file dialog in the Markdown source', async () => {
      const view = await setup({ top: { ...AGENDA[0], body: 'Text' } });
      await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
      const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
      area.setSelectionRange(4, 4);
      await userEvent.click(screen.getByRole('button', { name: 'Tabelle einfügen' }));
      expect(area.value).toBe('Text\n\n|  |  |  |\n| --- | --- | --- |\n|  |  |  |\n|  |  |  |\n');
      expect(view.bodyChange).toHaveBeenLastCalledWith({ itemId: 't-1', body: area.value });
      const directive = view.fixture.debugElement
        .query((d) => d.injector.get(ProtocolImageUploadDirective, null) !== null)
        .injector.get(ProtocolImageUploadDirective);
      const pick = jest.spyOn(directive, 'pick').mockImplementation(() => undefined);
      await userEvent.click(screen.getByRole('button', { name: 'Bild einfügen' }));
      expect(pick).toHaveBeenCalled();
      expect(screen.queryByRole('button', { name: 'Tabelle bearbeiten' })).toBeNull();
      area.setSelectionRange(0, 0);
      await userEvent.click(screen.getByRole('button', { name: 'Anmerkung mit Uhrzeit einfügen' }));
      expect(area.value).toMatch(/^Text\n\n> \[!anmerkung \d{2}:\d{2}\] \n\n\|/);
      expect(view.bodyChange).toHaveBeenLastCalledWith({ itemId: 't-1', body: area.value });
    });

    it('keeps the Markdown source of a reader read only', async () => {
      const view = await setup({ editable: false, top: { ...AGENDA[0], body: 'Text' } });
      await userEvent.click(screen.getByRole('radio', { name: 'Markdown' }));
      const area = screen.getByRole<HTMLTextAreaElement>('textbox', { name: 'Markdown' });
      expect(area.readOnly).toBe(true);
      const cmp = view.fixture.componentInstance as unknown as {
        toggleFormat(f: string): void;
      };
      cmp.toggleFormat('bold');
      (cmp as unknown as { insertTable(): void }).insertTable();
      (cmp as unknown as { insertTimeNote(): void }).insertTimeNote();
      area.dispatchEvent(new Event('input'));
      expect(area.value).toBe('Text');
      expect(view.bodyChange).not.toHaveBeenCalled();
    });
  });

  it('shows no format bar to a reader', async () => {
    await setup({ editable: false, canEdit: false });
    expect(screen.queryByRole('toolbar', { name: 'Format' })).toBeNull();
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:001304): the protocol of a closed meeting sits in the meeting head, not on the sheet. */
  it('shows no protocol state and no protocol action on the sheet of a closed meeting', async () => {
    const { container } = await setup({ meeting: meeting({ status: 'closed' }) });
    expect(container.querySelector('.ts__foot')).toBeNull();
    expect(container.querySelector('app-protocol-bar')).toBeNull();
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Finalisieren' })).toBeNull();
  });

  /** The protocol area has no foot: the save state sits in the bar. */
  it('has no foot in a live meeting and keeps the save state in the bar', async () => {
    const { container } = await setup({ saveState: 'saved' });
    expect(container.querySelector('.ts__foot')).toBeNull();
    expect(container.querySelector('.ts__bar .ts__save')).toHaveTextContent('Gespeichert');
  });

  /** A live meeting names its keeper in the dock, not here. */
  it('names every keeper of a closed meeting below the title', async () => {
    const periods = [
      { principalId: 'pr-1', name: 'Pia Protokoll', fromAt: '2026-10-15T16:04:00Z', toAt: '2026-10-15T16:55:00Z', fromAgendaItemId: 't-1', toAgendaItemId: 't-2', fromPosition: 1, toPosition: 2 },
      { principalId: 'pr-2', name: 'Mika Mitglied', fromAt: '2026-10-15T16:55:00Z', toAt: '2026-10-15T19:12:00Z', fromAgendaItemId: 't-2', toAgendaItemId: 't-3', fromPosition: 2, toPosition: 3 },
    ];
    const { fixture } = await setup({ meeting: meeting({ status: 'closed', keeperPeriods: periods }) });
    expect(screen.getByText('Protokoll: Pia Protokoll (TOP 1–2), Mika Mitglied (TOP 2–3)')).toBeInTheDocument();
    fixture.componentRef.setInput('meeting', meeting({ keeperPeriods: periods }));
    fixture.detectChanges();
    expect(screen.queryByText(/^Protokoll: Pia Protokoll \(/)).toBeNull();
  });

  /** A tie is a rejection. */
  it('gives the vote cards of the text the result of the closed votes of the meeting', async () => {
    const closed = {
      id: 'v-1', applicationId: null, agendaItemId: 't-1', title: null, question: 'Frage?', options: ['yes', 'no', 'abstain'],
      status: 'closed' as const, result: 'rejected', counts: { yes: 2, no: 2, abstain: 0 }, leading: null, closesAt: null,
      voted: 4, present: 4, revealed: true, failedReason: 'majority' as const, majorityRule: 'simple' as const,
      closedAt: '2026-10-15T16:52:00Z',
    };
    const view = await setup({
      meeting: meeting({ votes: [closed] }),
      top: { ...AGENDA[0], body: '> [!abstimmung] **Frage?**\n> yes: 2, no: 2, abstain: 0' },
    });
    const card = view.container.querySelector('.mde__vote') as HTMLElement;
    expect(card.dataset['result']).toBe('rejected');
    expect(card.querySelector('.mde__voteKind')?.textContent).toMatch(/^Beschluss · \d\d:52 · Einfache Mehrheit$/);
    expect(card.querySelector('.mde__voteResult')?.textContent).toBe('Abgelehnt');
  });

  /** A non-public item never goes public, and a reader writes nothing. */
  it('reminds the minute-taker of a public gremium that the text goes public', async () => {
    const notice = 'Dieses Protokoll wird öffentlich. Keine Namen Dritter im Freitext.';
    const view = await setup({ protocol: protocol({ gremiumProtocolsPublic: true }) });
    expect(screen.getByText(notice)).toBeInTheDocument();
    view.fixture.componentRef.setInput('top', { ...AGENDA[0], nonPublic: true });
    view.fixture.detectChanges();
    expect(screen.queryByText(notice)).toBeNull();
    view.fixture.componentRef.setInput('top', AGENDA[0]);
    view.fixture.componentRef.setInput('editable', false);
    view.fixture.detectChanges();
    expect(screen.queryByText(notice)).toBeNull();
  });

  it('shows no public notice for a gremium without the public page', async () => {
    await setup();
    expect(screen.queryByText(/Dieses Protokoll wird öffentlich/)).toBeNull();
  });

  it('explains the empty states', async () => {
    const { fixture } = await setup({ top: null, topIndex: -1 });
    expect(screen.getByText('Noch kein TOP geöffnet')).toBeInTheDocument();
    expect(screen.getByText('Wähle links einen TOP, um seinen Text zu bearbeiten.')).toBeInTheDocument();
    fixture.componentRef.setInput('protocol', null);
    fixture.detectChanges();
    expect(screen.getByText('Für diese Sitzung gibt es noch kein Protokoll.')).toBeInTheDocument();
    fixture.componentRef.setInput('meeting', meeting({ status: 'planned' }));
    fixture.detectChanges();
    expect(screen.queryByText(/noch kein Protokoll/)).toBeNull();
  });

  /** Without a protocol there is no notice of the public protocol page and no protocol state. */
  it('prepares the text of an item of a planned meeting without a protocol', async () => {
    await setup({ protocol: null, meeting: meeting({ status: 'planned' }) });
    expect(screen.getByRole('toolbar', { name: 'Format' })).toBeInTheDocument();
    expect(screen.queryByText(/noch kein Protokoll/)).toBeNull();
    expect(screen.queryByText('Entwurf')).toBeNull();
  });

  it('names an untitled item', async () => {
    await setup({ top: { ...AGENDA[0], title: null } });
    expect(screen.getByRole('heading', { level: 1, name: 'Unbenannter TOP' })).toBeInTheDocument();
  });

  describe('participant view (follow)', () => {
    const member = (over: Partial<Meeting> = {}) =>
      meeting({ canWrite: false, isProtokollant: false, protokollantName: 'Mara Keller', currentAgendaItemId: 't-1', ...over });

    /**
     * The reader gets no format bar, no save state, no foot and no note about a missing protocol.
     */
    it('reads the text without a protocol, marks the item of the room and names the keeper', async () => {
      const view = await setup({ follow: true, protocol: null, editable: false, canEdit: false, meeting: member() });
      expect(screen.getByText('Jetzt')).toBeInTheDocument();
      expect(screen.getByText('Mara Keller führt das Protokoll')).toBeInTheDocument();
      const editor = editorOf(view);
      expect(editor.disabled()).toBe(true);
      expect(editor.value()).toBe('Eröffnet.');
      expect(editor.placeholder()).toBe('Noch kein Text zu diesem TOP.');
      expect(screen.queryByRole('toolbar')).toBeNull();
      expect(screen.queryByText('Entwurf')).toBeNull();
      expect(screen.queryByText(/Das Protokoll entsteht/)).toBeNull();
    });

    it('marks no item of the room in another item, a planned or a closed meeting', async () => {
      const { fixture } = await setup({ follow: true, protocol: null, meeting: member(), top: AGENDA[1], topIndex: 1 });
      expect(screen.queryByText('Jetzt')).toBeNull();
      fixture.componentRef.setInput('meeting', member({ status: 'closed' }));
      fixture.componentRef.setInput('top', AGENDA[0]);
      fixture.detectChanges();
      expect(screen.queryByText('Jetzt')).toBeNull();
      expect(screen.queryByText('Mara Keller führt das Protokoll')).toBeNull();
      fixture.componentRef.setInput('meeting', member({ currentAgendaItemId: null }));
      fixture.detectChanges();
      expect(screen.queryByText('Jetzt')).toBeNull();
    });

    it('shows the new text of the same item after a read of the agenda', async () => {
      const { fixture, container } = await setup({ follow: true, protocol: null, editable: false, canEdit: false, meeting: member() });
      expect(container.querySelector('.ProseMirror')?.textContent).toContain('Eröffnet.');
      fixture.componentRef.setInput('top', { ...AGENDA[0], body: 'Eröffnet. Die Sitzung ist beschlussfähig.' });
      fixture.detectChanges();
      expect(container.querySelector('.ProseMirror')?.textContent).toContain('Die Sitzung ist beschlussfähig.');
    });

    it('shows the live text in the read-only pane of a writer who does not keep the minutes', async () => {
      const { fixture, container } = await setup({ editable: false, canEdit: true });
      expect(container.querySelector('.ProseMirror')?.textContent).toContain('Eröffnet.');
      fixture.componentRef.setInput('top', { ...AGENDA[0], body: 'Eröffnet. Die Sitzung ist beschlussfähig.' });
      fixture.detectChanges();
      expect(container.querySelector('.ProseMirror')?.textContent).toContain('Die Sitzung ist beschlussfähig.');
    });

    it('keeps the document of the minute-taker while the text changes', async () => {
      const view = await setup();
      const editor = editorOf(view);
      const key = editor.docKey();
      view.fixture.componentRef.setInput('top', { ...AGENDA[0], body: 'Eröffnet und getippt.' });
      view.fixture.detectChanges();
      expect(editor.docKey()).toBe(key);
      view.fixture.componentRef.setInput('revision', 1);
      view.fixture.detectChanges();
      expect(editor.docKey()).not.toBe(key);
    });

    it('names no keeper when nobody keeps the minutes', async () => {
      await setup({ follow: true, protocol: null, meeting: member({ protokollantName: null }) });
      expect(screen.queryByText(/führt das Protokoll/)).toBeNull();
    });
  });

  describe('rename by a click on the title', () => {
    /** Open the field: the click starts the rename, the parent then names the item. */
    async function openField(view: Awaited<ReturnType<typeof setup>>) {
      await userEvent.click(screen.getByRole('button', { name: 'TOP umbenennen: Begrüßung' }));
      expect(view.startRename).toHaveBeenCalledWith(AGENDA[0]);
      view.fixture.componentRef.setInput('renamingTopId', AGENDA[0].id);
      view.fixture.componentRef.setInput('renameDraft', 'Begrüßung');
      view.fixture.detectChanges();
      return screen.getByRole('textbox', { name: 'TOP umbenennen' });
    }

    it('opens the focused title field and saves on Enter once', async () => {
      const view = await setup({ canRename: true });
      expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Begrüßung');
      const field = await openField(view);
      expect(field).toHaveFocus();
      expect(field).toHaveValue('Begrüßung');
      await userEvent.type(field, '!{Enter}');
      expect(view.renameTop).toHaveBeenCalledTimes(1);
      expect(view.renameTop).toHaveBeenCalledWith(AGENDA[0]);
      expect(screen.queryByRole('textbox', { name: 'TOP umbenennen' })).toBeNull();
    });

    it('saves on blur and keeps the old title on Escape', async () => {
      const view = await setup({ canRename: true });
      let field = await openField(view);
      field.blur();
      view.fixture.detectChanges();
      expect(view.renameTop).toHaveBeenCalledTimes(1);
      view.fixture.componentRef.setInput('renamingTopId', null);
      view.fixture.detectChanges();
      field = await openField(view);
      await userEvent.type(field, '{Escape}');
      expect(view.cancelRename).toHaveBeenCalledTimes(1);
      expect(view.renameTop).toHaveBeenCalledTimes(1);
      expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Begrüßung');
    });

    it('closes the field when the rename ends elsewhere', async () => {
      const view = await setup({ canRename: true });
      await openField(view);
      view.fixture.componentRef.setInput('renamingTopId', null);
      view.fixture.detectChanges();
      expect(screen.queryByRole('textbox', { name: 'TOP umbenennen' })).toBeNull();
      expect(view.renameTop).not.toHaveBeenCalled();
    });

    it('renames an application item too', async () => {
      await setup({ canRename: true, top: AGENDA[2], topIndex: 2 });
      expect(screen.getByRole('button', { name: /TOP umbenennen/ })).toBeInTheDocument();
    });

    it('shows no field for a rename from the agenda pane', async () => {
      await setup({ canRename: true, renamingTopId: AGENDA[0].id });
      expect(screen.queryByRole('textbox', { name: 'TOP umbenennen' })).toBeNull();
    });

    it.each<[string, Partial<Inputs>]>([
      ['a reader', {}],
      ['the participant view', { canRename: true, follow: true }],
    ])('keeps a plain title for %s', async (_name, over) => {
      await setup(over);
      expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /TOP umbenennen/ })).toBeNull();
    });
  });

  /**
   * § ui-kit 002771: the inserts of the text as slash commands.
   * (spec 002527): the command `Paperless` opens the Paperless search.
   */
  describe('slash commands', () => {
    const copy = { name: 'Angebot.pdf', url: `/api/media/documents/${ID}` };
    const paperless = (on: boolean): Provider => ({
      provide: PaperlessService,
      useValue: {
        insertOn: () => of(on),
        linksOn: () => of(false),
        search: () => of([{ documentId: 418, title: 'Angebot', documentType: null, created: null }]),
        insert: jest.fn(() => of(copy)),
      },
    });
    afterEach(() => document.querySelectorAll('.sw-layer').forEach((n) => n.remove()));

    const labels = (view: Awaited<ReturnType<typeof setup>>): string[] =>
      editorOf(view)
        .slashCommands()
        .map((command) => command.label);

    it('offers the inserts of the format bar and runs each of them', async () => {
      const view = await setup({}, [paperless(false)]);
      const editor = editorOf(view);
      expect(labels(view)).toEqual(['Tabelle', 'Bild', 'PDF', 'Anmerkung']);
      const table = jest.spyOn(editor, 'insertTable').mockReturnValue(true);
      const image = jest.spyOn(editor, 'pickImage').mockImplementation(() => {});
      const pdf = jest.spyOn(editor, 'pickDocument').mockImplementation(() => {});
      const note = jest.spyOn(editor, 'insertTimeNote').mockReturnValue(true);
      for (const id of ['table', 'image', 'document', 'timeNote']) editor.slashCommand.emit(id);
      expect([table, image, pdf, note].map((spy) => spy.mock.calls.length)).toEqual([1, 1, 1, 1]);
      expect(view.container.querySelector('app-paperless-insert')).toBeNull();
    });

    it('adds Paperless as the last command with the permission and the part on, and inserts the pick', async () => {
      const view = await setup({}, [
        paperless(true),
        { provide: MediaApiService, useValue: { documentInfo: () => of({ pages: 3 }) } },
      ]);
      const editor = editorOf(view);
      expect(labels(view)).toEqual(['Tabelle', 'Bild', 'PDF', 'Anmerkung', 'Paperless']);
      expect(document.querySelector('.sw')).toBeNull();

      editor.slashCommand.emit('paperless');
      view.fixture.detectChanges();
      await view.fixture.whenStable();
      view.fixture.detectChanges();
      expect(document.querySelector('.sw')?.getAttribute('aria-label')).toBe('In Paperless suchen');

      (document.querySelector('.sw__row') as HTMLElement).click();
      view.fixture.detectChanges();
      expect(TestBed.inject(PaperlessService).insert).toHaveBeenCalledWith(
        view.fixture.componentInstance.meeting().id,
        418,
      );
      expect(document.querySelector('.sw')).toBeNull();
      expect(view.bodyChange).toHaveBeenLastCalledWith(
        expect.objectContaining({ body: expect.stringContaining(`[Angebot.pdf](${copy.url})`) }),
      );
    });

    it('has the tool Paperless in the format bar after Anmerkung, and none with the part off', async () => {
      const view = await setup({}, [paperless(true)]);
      const bar = screen.getByRole('toolbar');
      const names = Array.from(bar.querySelectorAll('button')).map((b) => b.getAttribute('aria-label'));
      expect(names.slice(-2)).toEqual(['Anmerkung mit Uhrzeit einfügen', 'Paperless']);
      await userEvent.click(screen.getByRole('button', { name: 'Paperless' }));
      await view.fixture.whenStable();
      view.fixture.detectChanges();
      expect(document.querySelector('.sw')?.getAttribute('aria-label')).toBe('In Paperless suchen');
    });

    it('has no tool Paperless with the part off', async () => {
      await setup({}, [paperless(false)]);
      expect(screen.queryByRole('button', { name: 'Paperless' })).toBeNull();
    });

    it('puts the pick at the caret of the Markdown source', async () => {
      const view = await setup({ top: { ...AGENDA[0], body: 'Text' } }, [paperless(true)]);
      view.fixture.componentInstance.mode.set('raw');
      view.fixture.detectChanges();
      await view.fixture.whenStable();
      view.fixture.componentInstance.insertFromPaperless();
      view.fixture.detectChanges();
      await view.fixture.whenStable();
      view.fixture.detectChanges();
      (document.querySelector('.sw__row') as HTMLElement).click();
      view.fixture.detectChanges();
      expect(view.bodyChange).toHaveBeenLastCalledWith(
        expect.objectContaining({ body: expect.stringContaining(`[Angebot.pdf](${copy.url})`) }),
      );
    });

    it('gives a reader no commands', async () => {
      const view = await setup({ editable: false }, [paperless(true)]);
      expect(labels(view)).toEqual([]);
    });
  });
});
