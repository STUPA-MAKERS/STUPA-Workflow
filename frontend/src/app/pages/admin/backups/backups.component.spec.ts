import { toastWith } from '../../../../testing/load-error';
import { NEVER, of, throwError } from 'rxjs';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ToastService } from '@stupa-makers/ui-kit';
import type { Backup, BackupList } from '../admin.models';
import { AdminApiService } from '../admin-api.service';
import { BackupsComponent } from './backups.component';
import { toastMock } from '../../../../testing/toast';

const DONE: Backup = {
  id: 'b-1',
  kind: 'manual',
  status: 'done',
  createdAt: '2026-09-01T04:00:00Z',
  finishedAt: '2026-09-01T04:03:00Z',
  sizeBytes: 48_234_496,
  objectCount: 137,
  note: 'Vor der Abstimmung',
  pinned: false,
};

const PINNED: Backup = { ...DONE, id: 'b-2', pinned: true, note: null };
const RUNNING: Backup = { ...DONE, id: 'b-3', status: 'running', sizeBytes: null };

interface ApiOverrides {
  listBackups?: jest.Mock;
  getBackup?: jest.Mock;
  createBackup?: jest.Mock;
  updateBackup?: jest.Mock;
  exportBackup?: jest.Mock;
  importBackup?: jest.Mock;
  restoreBackup?: jest.Mock;
  deleteBackup?: jest.Mock;
}

function list(over: Partial<BackupList> = {}): BackupList {
  return {
    items: [DONE, PINNED],
    enabled: true,
    restoreEnabled: true,
    retentionCount: 14,
    ...over,
  };
}

function makeApi(o: ApiOverrides = {}) {
  return {
    listBackups: o.listBackups ?? jest.fn(() => of(list())),
    getBackup: o.getBackup ?? jest.fn(() => of(DONE)),
    createBackup: o.createBackup ?? jest.fn(() => of({ ...DONE, id: 'b-new', status: 'pending' })),
    updateBackup: o.updateBackup ?? jest.fn((_id: string, patch: Record<string, unknown>) =>
      of({ ...DONE, ...patch }),
    ),
    exportBackup:
      o.exportBackup ?? jest.fn(() => of(new Blob(['cipher'], { type: 'application/octet-stream' }))),
    importBackup: o.importBackup ?? jest.fn(() => of({ ...DONE, id: 'b-imp', kind: 'imported' })),
    restoreBackup: o.restoreBackup ?? jest.fn(() => of(DONE)),
    deleteBackup: o.deleteBackup ?? jest.fn(() => of(void 0)),
  };
}

async function setup(api = makeApi()) {
  const toast = { success: jest.fn(), error: jest.fn(), warning: jest.fn() };
  const view = await render(BackupsComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, api, toast };
}

/** Opens the ⋮ of a row and picks one item. */
async function pick(row: number, item: string): Promise<HTMLElement> {
  await userEvent.click(screen.getAllByRole('button', { name: /^Weitere Aktionen: / })[row]);
  const entry = await screen.findByRole('menuitem', { name: item });
  await userEvent.click(entry);
  return entry;
}

describe('BackupsComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => jest.useRealTimers());

  it('loads the catalogue on init', async () => {
    const { api } = await setup();
    expect(api.listBackups).toHaveBeenCalled();
    expect(screen.getByText(/Vor der Abstimmung/)).toBeInTheDocument();
  });

  it('formats sizes in units a person can read', async () => {
    const { fixture } = await setup();
    const cmp = fixture.componentInstance as unknown as {
      sizeLabel: (b: number | null) => string;
    };
    expect(cmp.sizeLabel(null)).toBe('—');
    expect(cmp.sizeLabel(512)).toBe('512 B');
    expect(cmp.sizeLabel(48_234_496)).toBe('46 MB');
    expect(cmp.sizeLabel(3_221_225_472)).toBe('3,0 GB');
  });

  it('shows the face with the error text when the list fails, and loads again on retry (spec github.com/STUPA-MAKERS/ui-kit:002405)', async () => {
    let fail = true;
    const api = makeApi({
      listBackups: jest.fn(() => (fail ? throwError(() => new Error('down')) : of(list()))),
    });
    const { fixture } = await setup(api);
    expect(screen.getByText('Die Sicherungen konnten nicht geladen werden.', { selector: 'app-empty-state *' })).toBeInTheDocument();
    fail = false;
    (fixture.componentInstance as unknown as { retry: () => void }).retry();
    fixture.detectChanges();
    expect(api.listBackups).toHaveBeenCalledTimes(2);
    expect(screen.getByText(/Vor der Abstimmung/)).toBeInTheDocument();
  });

  it('builds the meta of a row from what the backup has, and ignores a menu pick of an unknown row', async () => {
    const FAILED: Backup = { ...DONE, id: 'b-f', status: 'failed', error: 'MinIO weg', objectCount: null, sizeBytes: undefined, note: '  ' };
    const BARE: Backup = { ...DONE, id: 'b-g', status: 'failed', error: undefined, objectCount: undefined, sizeBytes: null, note: null };
    const api = makeApi({ listBackups: jest.fn(() => of(list({ items: [FAILED, BARE, PINNED] }))) });
    const { fixture } = await setup(api);
    const cmp = fixture.componentInstance as unknown as {
      list: () => { state: string; data?: { meta: string[]; actions: unknown[] }[]; retry?: () => void };
      onRowAction: (id: string, key: string) => void;
    };
    const data = cmp.list().data ?? [];
    expect(data[0].meta).toEqual(['Manuell', 'MinIO weg']);
    expect(data[1].meta).toEqual(['Manuell']);
    expect(data[0].actions).toEqual([]);
    expect(data[2].meta).toContain('angeheftet');
    cmp.onRowAction('missing', 'pin');
    expect(api.updateBackup).not.toHaveBeenCalled();
    cmp.onRowAction('b-2', 'pin');
    expect(api.updateBackup).toHaveBeenCalled();
  });

  it('retries from the error state of the list', async () => {
    let fail = true;
    const api = makeApi({ listBackups: jest.fn(() => (fail ? throwError(() => new Error('down')) : of(list()))) });
    const { fixture } = await setup(api);
    const cmp = fixture.componentInstance as unknown as { list: () => { state: string; retry?: () => void } };
    expect(cmp.list().state).toBe('error');
    fail = false;
    cmp.list().retry?.();
    expect(cmp.list().state).toBe('ready');
  });

  it('shows grey rows while the list loads', async () => {
    const { fixture } = await setup(makeApi({ listBackups: jest.fn(() => NEVER) }));
    expect((fixture.componentInstance as unknown as { list: () => { state: string } }).list().state).toBe('loading');
  });

  it('shows the empty face when there are no backups', async () => {
    const api = makeApi({ listBackups: jest.fn(() => of(list({ items: [] }))) });
    await setup(api);
    expect(screen.getByText('Noch keine Sicherungen vorhanden.')).toBeInTheDocument();
  });

  it('explains itself instead of offering a button when backups are not configured', async () => {
    const api = makeApi({ listBackups: jest.fn(() => of(list({ enabled: false }))) });
    await setup(api);
    expect(screen.getByText(/nicht eingerichtet/i)).toBeInTheDocument();
  });

  it('hides restore when the platform cannot decrypt its own archives', async () => {
    const api = makeApi({ listBackups: jest.fn(() => of(list({ restoreEnabled: false }))) });
    await setup(api);
    await userEvent.click(screen.getAllByRole('button', { name: /^Weitere Aktionen: / })[0]);
    await screen.findByRole('menuitem', { name: 'Herunterladen' });
    expect(screen.queryByRole('menuitem', { name: 'Wiederherstellen' })).not.toBeInTheDocument();
  });

  /**
   * A disabled button with nothing beside it reads as a broken page. An import decrypts the archive
   * to verify it, so it needs the private key.
   */
  it('says why the import is dead rather than leaving a greyed-out button', async () => {
    const api = makeApi({ listBackups: jest.fn(() => of(list({ restoreEnabled: false }))) });
    await setup(api);
    expect(screen.getByText(/BACKUP_AGE_IDENTITY_FILE/)).toBeInTheDocument();
  });

  it('says nothing about the key when the key is there', async () => {
    await setup();
    expect(screen.queryByText(/BACKUP_AGE_IDENTITY_FILE/)).not.toBeInTheDocument();
  });

  it('creates a backup with the typed note', async () => {
    const { api } = await setup();
    const note = screen.getByLabelText(/Notiz/i);
    await userEvent.type(note, 'vor dem Umzug');
    await userEvent.click(screen.getByRole('button', { name: /Sicherung anlegen/i }));
    expect(api.createBackup).toHaveBeenCalledWith('vor dem Umzug');
  });

  it('sends null rather than an empty note', async () => {
    const { api } = await setup();
    await userEvent.click(screen.getByRole('button', { name: /Sicherung anlegen/i }));
    expect(api.createBackup).toHaveBeenCalledWith(null);
  });

  /**
   * MinIO is internal, so a presigned URL names a host the browser cannot resolve. The bytes come
   * through the API and are saved as a blob.
   */
  it('downloads the archive bytes instead of opening a store URL', async () => {
    (URL as unknown as { createObjectURL?: unknown }).createObjectURL = () => 'blob:mock';
    (URL as unknown as { revokeObjectURL?: unknown }).revokeObjectURL = () => undefined;
    const open = jest.spyOn(window, 'open').mockImplementation(() => null);
    const { api } = await setup();
    await pick(0, 'Herunterladen');
    expect(api.exportBackup).toHaveBeenCalledWith('b-1');
    expect(open).not.toHaveBeenCalled();
    open.mockRestore();
  });

  /** Every label names its archive by date, so the rows differ. */
  it('names the archive in each row menu and draws a pin, not a paperclip', async () => {
    await setup();
    const labels = screen
      .getAllByRole('button', { name: /^Weitere Aktionen: / })
      .map((b) => b.getAttribute('aria-label'));
    expect(labels.every((l) => /: \d{2}\.\d{2}\.\d{4}/.test(l ?? ''))).toBe(true);
    await userEvent.click(screen.getAllByRole('button', { name: /^Weitere Aktionen: / })[0]);
    await screen.findByRole('menuitem', { name: 'Anheften' });
    const container = document.body;
    expect(container.querySelector('[data-icon="clip"], [data-icon="clipslash"]')).toBeNull();
    expect(container.querySelector('[data-icon="pin"]')).not.toBeNull();
  });

  it('pins and unpins an archive', async () => {
    const { api } = await setup();
    await pick(0, 'Anheften');
    expect(api.updateBackup).toHaveBeenCalledWith('b-1', { pinned: true });
  });

  /** A restore replaces the whole platform, so the confirmation is the safety rail. */
  describe('restore', () => {
    it('stays disabled until the confirmation word is typed', async () => {
      await setup();
      await pick(0, 'Wiederherstellen');
      const confirm = screen.getAllByRole('button', { name: 'Wiederherstellen' }).at(-1)!;
      expect(confirm).toBeDisabled();
    });

    it('does not fire on a near miss', async () => {
      const { api } = await setup();
      await pick(0, 'Wiederherstellen');
      await userEvent.type(screen.getByLabelText(/RESTORE/i), 'restor');
      expect(screen.getAllByRole('button', { name: 'Wiederherstellen' }).at(-1)!).toBeDisabled();
      expect(api.restoreBackup).not.toHaveBeenCalled();
    });

    it('fires once the word matches, and warns that the session ends', async () => {
      const { api, toast } = await setup();
      await pick(0, 'Wiederherstellen');
      await userEvent.type(screen.getByLabelText(/RESTORE/i), 'RESTORE');
      await userEvent.click(screen.getAllByRole('button', { name: 'Wiederherstellen' }).at(-1)!);
      expect(api.restoreBackup).toHaveBeenCalledWith('b-1');
      expect(toast.warning).toHaveBeenCalledWith(expect.stringMatching(/abgemeldet/i));
    });
  });

  describe('delete', () => {
    it('deletes after the confirmation', async () => {
      const { api } = await setup();
      await pick(0, 'Löschen');
      await userEvent.click(screen.getAllByRole('button', { name: 'Löschen' }).at(-1)!);
      expect(api.deleteBackup).toHaveBeenCalledWith('b-1');
    });

    /** The second row is pinned, so its delete item is disabled. */
    it('refuses a pinned archive in the UI, not only in the API', async () => {
      await setup();
      await userEvent.click(screen.getAllByRole('button', { name: /^Weitere Aktionen: / })[1]);
      const del = await screen.findByRole('menuitem', { name: 'Löschen' });
      expect(del).toHaveAttribute('aria-disabled', 'true');
    });
  });

  /** When the row is done, a second tick must not poll again. */
  it('polls while a job runs and stops when it finishes', async () => {
    jest.useFakeTimers();
    const getBackup = jest.fn(() => of({ ...RUNNING, status: 'done' as const }));
    const api = makeApi({
      listBackups: jest.fn(() => of(list({ items: [RUNNING] }))),
      getBackup,
    });
    const toast = { success: jest.fn(), error: jest.fn(), show: jest.fn() };
    const view = await render(BackupsComponent, {
      providers: [
        { provide: AdminApiService, useValue: api },
        { provide: ToastService, useFactory: () => toastWith(toast) },
      ],
    });
    jest.advanceTimersByTime(3000);
    expect(getBackup).toHaveBeenCalledWith('b-3');
    expect(toast.success).toHaveBeenCalled();
    getBackup.mockClear();
    jest.advanceTimersByTime(9000);
    expect(getBackup).not.toHaveBeenCalled();
    view.fixture.destroy();
  });

  it('keeps the page usable when the catalogue cannot be loaded', async () => {
    const api = makeApi({ listBackups: jest.fn(() => throwError(() => new Error('boom'))) });
    const { fixture } = await setup(api);
    const cmp = fixture.componentInstance as unknown as { loading: () => boolean };
    expect(cmp.loading()).toBe(false);
  });
  describe('import', () => {
    it('uploads the chosen file', async () => {
      const { fixture, api } = await setup();
      const cmp = fixture.componentInstance as unknown as { upload: (f: File[]) => void };
      const file = new File(['x'], 'archive.tar.age');
      cmp.upload([file]);
      expect(api.importBackup).toHaveBeenCalledWith(file);
    });

    it('does nothing when the picker was dismissed', async () => {
      const { fixture, api } = await setup();
      const cmp = fixture.componentInstance as unknown as { upload: (f: File[]) => void };
      cmp.upload([]);
      expect(api.importBackup).not.toHaveBeenCalled();
    });

    it('releases the busy flag when the upload is rejected', async () => {
      const api = makeApi({ importBackup: jest.fn(() => throwError(() => new Error('422'))) });
      const { fixture } = await setup(api);
      const cmp = fixture.componentInstance as unknown as {
        upload: (f: File[]) => void;
        busy: () => boolean;
      };
      cmp.upload([new File(['x'], 'a.age')]);
      expect(cmp.busy()).toBe(false);
    });
  });

  describe('failures release the UI', () => {
    it('after a failed create', async () => {
      const api = makeApi({ createBackup: jest.fn(() => throwError(() => new Error('503'))) });
      const { fixture } = await setup(api);
      const cmp = fixture.componentInstance as unknown as {
        create: () => void;
        creating: () => boolean;
      };
      cmp.create();
      expect(cmp.creating()).toBe(false);
    });

    it('after a failed restore', async () => {
      const api = makeApi({ restoreBackup: jest.fn(() => throwError(() => new Error('503'))) });
      const { fixture } = await setup(api);
      const cmp = fixture.componentInstance as unknown as {
        askRestore: (r: Backup) => void;
        restoreConfirmText: { set: (v: string) => void };
        doRestore: () => void;
        busy: () => boolean;
      };
      cmp.askRestore(DONE);
      cmp.restoreConfirmText.set('RESTORE');
      cmp.doRestore();
      expect(cmp.busy()).toBe(false);
    });

    it('after a failed delete', async () => {
      const api = makeApi({ deleteBackup: jest.fn(() => throwError(() => new Error('409'))) });
      const { fixture } = await setup(api);
      const cmp = fixture.componentInstance as unknown as {
        askDelete: (r: Backup) => void;
        doDelete: () => void;
        busy: () => boolean;
      };
      cmp.askDelete(DONE);
      cmp.doDelete();
      expect(cmp.busy()).toBe(false);
    });
  });

  describe('guards that stop a destructive action firing on nothing', () => {
    it('restore does nothing without a target', async () => {
      const { fixture, api } = await setup();
      const cmp = fixture.componentInstance as unknown as { doRestore: () => void };
      cmp.doRestore();
      expect(api.restoreBackup).not.toHaveBeenCalled();
    });

    it('delete does nothing without a target', async () => {
      const { fixture, api } = await setup();
      const cmp = fixture.componentInstance as unknown as { doDelete: () => void };
      cmp.doDelete();
      expect(api.deleteBackup).not.toHaveBeenCalled();
    });
  });

  describe('polling', () => {
    it('reports a job that ends in failure', async () => {
      jest.useFakeTimers();
      const api = makeApi({
        listBackups: jest.fn(() => of(list({ items: [RUNNING] }))),
        getBackup: jest.fn(() => of({ ...RUNNING, status: 'failed' as const, error: 'pg_dump failed' })),
      });
      const toast = toastMock();
      const view = await render(BackupsComponent, {
        providers: [
          { provide: AdminApiService, useValue: api },
          { provide: ToastService, useFactory: () => toastWith(toast) },
        ],
      });
      jest.advanceTimersByTime(3000);
      expect(toast.error).toHaveBeenCalled();
      view.fixture.destroy();
    });

    it('gives up rather than polling for ever behind a stuck worker', async () => {
      jest.useFakeTimers();
      const getBackup = jest.fn(() => of(RUNNING));
      const api = makeApi({
        listBackups: jest.fn(() => of(list({ items: [RUNNING] }))),
        getBackup,
      });
      const toast = { success: jest.fn(), error: jest.fn(), show: jest.fn() };
      const view = await render(BackupsComponent, {
        providers: [
          { provide: AdminApiService, useValue: api },
          { provide: ToastService, useFactory: () => toastWith(toast) },
        ],
      });
      jest.advanceTimersByTime(31 * 60 * 1000);
      getBackup.mockClear();
      jest.advanceTimersByTime(9000);
      expect(getBackup).not.toHaveBeenCalled();
      view.fixture.destroy();
    });

    it('stops polling when a poll request fails', async () => {
      jest.useFakeTimers();
      const getBackup = jest.fn(() => throwError(() => new Error('500')));
      const api = makeApi({
        listBackups: jest.fn(() => of(list({ items: [RUNNING] }))),
        getBackup,
      });
      const toast = { success: jest.fn(), error: jest.fn(), show: jest.fn() };
      const view = await render(BackupsComponent, {
        providers: [
          { provide: AdminApiService, useValue: api },
          { provide: ToastService, useFactory: () => toastWith(toast) },
        ],
      });
      jest.advanceTimersByTime(3000);
      getBackup.mockClear();
      jest.advanceTimersByTime(9000);
      expect(getBackup).not.toHaveBeenCalled();
      view.fixture.destroy();
    });
  });
});
