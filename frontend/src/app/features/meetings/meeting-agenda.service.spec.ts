import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import { ApiClient } from '@core/api/api-client.service';
import type { AgendaItem } from '@core/api/models';
import { ToastService } from '@stupa-makers/ui-kit';
import {
  AGENDA_REFRESH_MIN_MS,
  AGENDA_REFRESH_SPREAD_MS,
  MeetingAgendaService,
} from './meeting-agenda.service';
import { toastMock } from '../../../testing/toast';

const item = (body: string): AgendaItem => ({
  id: 't-1',
  applicationId: null,
  title: 'Anschaffung',
  body,
  position: 0,
});

/**
 * A read of the agenda that started before a save must not set the text of the minute-taker back.
 * The next insert (a vote result) appends to that text, so an older text from the server would
 * replace what the minute-taker typed last.
 */
describe('MeetingAgendaService — text of the minute-taker', () => {
  let svc: MeetingAgendaService;
  let reads: Subject<AgendaItem[]>[];
  let saves: Subject<AgendaItem[]>[];

  beforeEach(() => {
    jest.useFakeTimers();
    reads = [];
    saves = [];
    const api = {
      listAgenda: jest.fn(() => {
        const s = new Subject<AgendaItem[]>();
        reads.push(s);
        return s;
      }),
      setAgendaBody: jest.fn(() => {
        const s = new Subject<AgendaItem[]>();
        saves.push(s);
        return s;
      }),
    };
    TestBed.configureTestingModule({
      providers: [
        MeetingAgendaService,
        { provide: ApiClient, useValue: api },
        { provide: ToastService, useValue: toastMock() },
      ],
    });
    svc = TestBed.inject(MeetingAgendaService);
    svc.agenda.set([item('')]);
  });

  afterEach(() => jest.useRealTimers());

  const body = (): string | null | undefined => svc.agenda()[0]?.body;

  /**
   * The viewers of a meeting get `agenda_changed` at the same moment. A run of events folds into
   * one read, which waits a random time, and a page that goes away drops the waiting read.
   */
  it('folds agenda_changed events into one late read', () => {
    jest.spyOn(Math, 'random').mockReturnValue(0.5);
    const wait = AGENDA_REFRESH_MIN_MS + 0.5 * AGENDA_REFRESH_SPREAD_MS;
    svc.refreshSoon('m-1');
    svc.refreshSoon('m-1');
    jest.advanceTimersByTime(wait - 1);
    expect(reads).toHaveLength(0);
    svc.refreshSoon('m-1');
    jest.advanceTimersByTime(1);
    expect(reads).toHaveLength(1);
    reads[0].next([item('gespeichert')]);
    expect(body()).toBe('gespeichert');
    svc.refreshSoon('m-1');
    svc.ngOnDestroy();
    jest.advanceTimersByTime(AGENDA_REFRESH_MIN_MS + AGENDA_REFRESH_SPREAD_MS);
    expect(reads).toHaveLength(1);
    svc.ngOnDestroy();
    jest.restoreAllMocks();
  });

  /**
   * A text that waits for the autosave stays. While the save runs and the server has not confirmed
   * it, the text stays too.
   */
  it('shows a live draft, but never over a text that this tab has not saved yet', () => {
    svc.applyDraft('t-1', 'Entwurf');
    expect(body()).toBe('Entwurf');
    const same = svc.agenda();
    svc.applyDraft('t-1', 'Entwurf');
    expect(svc.agenda()[0]).toBe(same[0]);
    svc.applyDraft('t-9', 'anderes');
    expect(svc.agenda()).toHaveLength(1);
    svc.onTopBodyChange('m-1', 't-1', 'Eigener Text');
    svc.applyDraft('t-1', 'Entwurf 2');
    expect(body()).toBe('Eigener Text');
    jest.advanceTimersByTime(1000);
    svc.applyDraft('t-1', 'Entwurf 3');
    expect(body()).toBe('Eigener Text');
    saves[0].next([item('Eigener Text')]);
    svc.applyDraft('t-1', 'Entwurf 4');
    expect(body()).toBe('Entwurf 4');
  });

  /**
   * The save broadcasts meeting_state, and the page reads the agenda again. The pending save
   * confirms the newest text; then the server text counts again.
   */
  it('keeps the newer local text when an older read of the agenda arrives', () => {
    svc.onTopBodyChange('m-1', 't-1', 'Erster Satz.');
    jest.advanceTimersByTime(1000);
    svc.load('m-1');
    svc.onTopBodyChange('m-1', 't-1', 'Erster Satz. Mein liebevoller Satz.');
    saves[0].next([item('Erster Satz.')]);
    reads[0].next([item('Erster Satz.')]);
    expect(body()).toBe('Erster Satz. Mein liebevoller Satz.');

    jest.advanceTimersByTime(1000);
    saves[1].next([item('Erster Satz. Mein liebevoller Satz.')]);
    svc.load('m-1');
    reads[1].next([item('Vom Server')]);
    expect(body()).toBe('Vom Server');
  });

  it('keeps the local text after a failed save', () => {
    svc.onTopBodyChange('m-1', 't-1', 'Ungespeichert');
    jest.advanceTimersByTime(1000);
    saves[0].error(new Error('offline'));
    svc.load('m-1');
    reads[0].next([item('')]);
    expect(body()).toBe('Ungespeichert');
    expect(svc.saveState()).toBe('error');
  });

  it('drops the local text when no meeting can take the save', () => {
    svc.onTopBodyChange('m-1', 't-1', 'Entwurf');
    svc.flushPendingBody(null);
    svc.load('m-1');
    reads[0].next([item('Vom Server')]);
    expect(body()).toBe('Vom Server');
  });

  it('saves a pending edit when the page goes away', () => {
    svc.onTopBodyChange('m-1', 't-1', 'Beim Verlassen');
    svc.ngOnDestroy();
    expect(saves.length).toBe(1);
  });

  it('tells the finalize that the server holds the text, without a request when it does', () => {
    let held: boolean | undefined;
    svc.persistBody('m-1').subscribe((h) => (held = h));
    expect(held).toBe(true);
    expect(saves.length).toBe(0);
  });
});

describe('MeetingAgendaService — the item a link names', () => {
  let svc: MeetingAgendaService;
  let reads: Subject<AgendaItem[]>[];
  const rows = (...ids: string[]): AgendaItem[] =>
    ids.map((id, position) => ({ id, applicationId: null, title: id, body: '', position }));

  beforeEach(() => {
    reads = [];
    const api = {
      listAgenda: jest.fn(() => {
        const s = new Subject<AgendaItem[]>();
        reads.push(s);
        return s;
      }),
    };
    TestBed.configureTestingModule({
      providers: [
        MeetingAgendaService,
        { provide: ApiClient, useValue: api },
        { provide: ToastService, useValue: toastMock() },
      ],
    });
    svc = TestBed.inject(MeetingAgendaService);
  });

  /** A later read keeps the selection that the user makes after that. */
  it('selects the named item at the first read, ahead of the item the room handles', () => {
    svc.requestTop('t-3');
    svc.load('m-1', 't-2');
    reads[0].next(rows('t-1', 't-2', 't-3'));
    expect(svc.selectedTopId()).toBe('t-3');
    svc.selectTop(null, 't-1');
    svc.load('m-1', 't-2');
    reads[1].next(rows('t-1', 't-2', 't-3'));
    expect(svc.selectedTopId()).toBe('t-1');
  });

  it('falls back to the item the room handles when the named item is not on the agenda', () => {
    svc.requestTop('t-9');
    svc.load('m-1', 't-2');
    reads[0].next(rows('t-1', 't-2'));
    expect(svc.selectedTopId()).toBe('t-2');
  });

  it('selects at once when the agenda already holds the item', () => {
    svc.agenda.set(rows('t-1', 't-2'));
    svc.selectedTopId.set('t-1');
    svc.requestTop('t-2');
    expect(svc.selectedTopId()).toBe('t-2');
    svc.requestTop(null);
    expect(svc.selectedTopId()).toBe('t-2');
  });
});

describe('MeetingAgendaService — the duration of a TOP', () => {
  let svc: MeetingAgendaService;
  let saves: Subject<AgendaItem[]>[];
  let api: { setAgendaDuration: jest.Mock };
  let toast: { error: jest.Mock };

  beforeEach(() => {
    saves = [];
    api = {
      setAgendaDuration: jest.fn(() => {
        const s = new Subject<AgendaItem[]>();
        saves.push(s);
        return s;
      }),
    };
    toast = toastMock();
    TestBed.configureTestingModule({
      providers: [
        MeetingAgendaService,
        { provide: ApiClient, useValue: api },
        { provide: ToastService, useValue: toast },
      ],
    });
    svc = TestBed.inject(MeetingAgendaService);
  });

  it('takes the agenda that the server sends back (spec 001140)', () => {
    svc.setDuration('m-1', 't-1', 20);
    expect(api.setAgendaDuration).toHaveBeenCalledWith('m-1', 't-1', 20);
    expect(svc.savingAgenda()).toBe(true);
    saves[0].next([{ ...item(''), estimatedMinutes: 20 }]);
    expect(svc.savingAgenda()).toBe(false);
    expect(svc.agenda()[0]?.estimatedMinutes).toBe(20);
  });

  it('ends the save and reports a failed one', () => {
    svc.setDuration('m-1', 't-1', null);
    saves[0].error(new Error('boom'));
    expect(svc.savingAgenda()).toBe(false);
  });
});

/** "Nächster TOP" shows the tick of the item that the room leaves at once. */
describe('MeetingAgendaService — the tick of "Nächster TOP"', () => {
  let svc: MeetingAgendaService;
  let reads: Subject<AgendaItem[]>[];
  const row = (id: string, doneAt: string | null = null): AgendaItem => ({
    id,
    applicationId: null,
    title: id,
    body: '',
    position: 0,
    doneAt,
  });

  beforeEach(() => {
    reads = [];
    const api = {
      listAgenda: jest.fn(() => {
        const s = new Subject<AgendaItem[]>();
        reads.push(s);
        return s;
      }),
    };
    TestBed.configureTestingModule({
      providers: [
        MeetingAgendaService,
        { provide: ApiClient, useValue: api },
        { provide: ToastService, useValue: toastMock() },
      ],
    });
    svc = TestBed.inject(MeetingAgendaService);
    svc.agenda.set([row('t-1'), row('t-2')]);
  });

  it('ticks the item at once and keeps the tick against an older read', () => {
    svc.markDoneNow('t-1');
    const tick = svc.agenda()[0].doneAt;
    expect(tick).toEqual(expect.any(String));
    svc.load('m-1', null);
    reads[0].next([row('t-1'), row('t-2')]);
    expect(svc.agenda()[0].doneAt).toBe(tick);
    expect(svc.agenda()[1].doneAt).toBeNull();
  });

  it('keeps the time of an item that is ticked already, and ignores an unknown item', () => {
    svc.agenda.set([row('t-1', '2026-10-15T16:30:00Z')]);
    svc.markDoneNow('t-1');
    svc.markDoneNow('t-9');
    expect(svc.agenda()[0].doneAt).toBe('2026-10-15T16:30:00Z');
  });

  it('takes the tick back after a refusal and keeps it after a success', () => {
    svc.markDoneNow('t-1');
    svc.settleDone('t-2', false);
    expect(svc.agenda()[0].doneAt).toEqual(expect.any(String));
    svc.settleDone('t-1', false);
    expect(svc.agenda()[0].doneAt).toBeNull();
    svc.markDoneNow('t-1');
    svc.settleDone('t-1', true);
    expect(svc.agenda()[0].doneAt).toEqual(expect.any(String));
    svc.load('m-1', null);
    reads[0].next([row('t-1', '2026-10-15T16:30:00Z'), row('t-2')]);
    expect(svc.agenda()[0].doneAt).toBe('2026-10-15T16:30:00Z');
  });
});
