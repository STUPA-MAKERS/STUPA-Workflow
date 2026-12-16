import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import { of, throwError } from 'rxjs';
import { TeamTabsApiService } from '@core/api/team-tabs.service';
import { MEDIA, ToastService } from '@stupa-makers/ui-kit';
import { runAxe } from '../../../../testing/a11y';
import {
  GREMIEN_TEST_NOW,
  gremienApiMock,
  gremiumMeeting,
} from '../../../../testing/gremien-fixtures';
import { matchMediaQueries, meeting } from '../../../../testing/meeting-fixtures';
import { meetingRowItems } from '../../meetings/meeting-actions.util';
import { GREMIEN_NOW } from '../gremien.store';
import { GremiumMeetingsComponent } from './gremium-meetings.component';
import { loadErrorToast, retryLoadError } from '../../../../testing/load-error';

const MEETINGS = [
  gremiumMeeting({ id: 'm-p1', title: '34. Sitzung', date: '2026-10-20', status: 'planned', protocolStatus: null }),
  gremiumMeeting({ id: 'm-p2', title: '35. Sitzung', date: '2026-11-03', status: 'planned', protocolStatus: null }),
  gremiumMeeting({ id: 'm-p3', title: 'Klausur', date: null, startTime: null, status: 'planned', protocolStatus: null }),
  gremiumMeeting({ id: 'm-1', title: '33. Sitzung', date: '2026-10-06', protocolStatus: 'final' }),
  gremiumMeeting({ id: 'm-2', title: '32. Sitzung', date: '2026-09-29', protocolStatus: 'draft' }),
  gremiumMeeting({ id: 'm-3', title: '31. Sitzung', date: '2026-09-15', protocolStatus: 'rendering' }),
  gremiumMeeting({ id: 'm-4', title: '20. Sitzung', date: '2025-11-10', protocolStatus: null }),
  gremiumMeeting({ id: 'm-5', title: 'Alte Sitzung', date: null, protocolStatus: null }),
];

async function setup(
  opts: { api?: ReturnType<typeof gremienApiMock>; phone?: boolean; meetingsApi?: Partial<Record<keyof ApiClient, jest.Mock>> } = {},
) {
  localStorage.setItem('ap.locale', 'de');
  const restore = matchMediaQueries(...(opts.phone ? [MEDIA.phone] : []));
  const api = opts.api ?? gremienApiMock({ meetings: jest.fn(() => of(MEETINGS)) });
  const meetingsApi = opts.meetingsApi ?? {};
  const view = await render(GremiumMeetingsComponent, {
    inputs: { gremiumId: 'g-1' },
    providers: [
      provideRouter([]),
      { provide: TeamTabsApiService, useValue: api },
      { provide: ApiClient, useValue: meetingsApi },
      { provide: GREMIEN_NOW, useValue: GREMIEN_TEST_NOW },
    ],
  });
  const toast = { show: jest.spyOn(view.fixture.debugElement.injector.get(ToastService), 'show') };
  return { ...view, api, meetingsApi, toast, restore, cmp: view.fixture.componentInstance };
}

describe('GremiumMeetingsComponent', () => {
  let restore: (() => void) | null = null;
  afterEach(() => {
    restore?.();
    restore = null;
    localStorage.clear();
  });

  /** (spec 000924) */
  it('shows the mark of an approved protocol in place of "final"', async () => {
    const rows = [gremiumMeeting({ id: 'm-1', title: '33. Sitzung', date: '2026-10-06', protocolStatus: 'final', protocolApproved: true })];
    const view = await setup({ api: gremienApiMock({ meetings: jest.fn(() => of(rows)) }) });
    restore = view.restore;
    expect(view.cmp.groups()[0].rows[0].status.key).toBe('gremien.meetings.protocolApproved');
    expect(screen.getByText('Protokoll genehmigt')).toBeInTheDocument();
  });

  describe('row menu (spec 003419)', () => {
    const t = (k: string) => k;
    const menuOf = (title: string) => screen.queryByRole('button', { name: `Sitzungsmenü: ${title}` });
    const rows = [
      gremiumMeeting({ id: 'm-1', title: '33. Sitzung', date: '2026-10-06', canEdit: true, canDelete: true }),
      gremiumMeeting({ id: 'm-2', title: '32. Sitzung', date: '2026-09-29', canEdit: true, canDelete: false }),
      gremiumMeeting({ id: 'm-3', title: '31. Sitzung', date: '2026-09-15' }),
    ];
    const open = async (view: Awaited<ReturnType<typeof setup>>, title: string, entry: string) => {
      fireEvent.click(menuOf(title)!);
      view.fixture.detectChanges();
      await view.fixture.whenStable();
      await userEvent.click(screen.getByRole('menuitem', { name: entry }));
      await view.fixture.whenStable();
      view.fixture.detectChanges();
    };

    it('gives a row the entries of the page Sitzungen, and no ⋮ without an entry', async () => {
      const view = await setup({ api: gremienApiMock({ meetings: jest.fn(() => of(rows)) }) });
      restore = view.restore;
      expect(view.cmp.rowItems(rows[0]!).map((i) => i.id)).toEqual(meetingRowItems(rows[0]!, t).map((i) => i.id));
      expect(view.cmp.rowItems(rows[0]!).map((i) => i.id)).toEqual(['settings', 'delete']);
      expect(view.cmp.rowItems(rows[1]!).map((i) => i.id)).toEqual(['settings']);
      expect(menuOf('33. Sitzung')).not.toBeNull();
      expect(menuOf('31. Sitzung')).toBeNull();
      fireEvent.click(menuOf('33. Sitzung')!);
      view.fixture.detectChanges();
      await view.fixture.whenStable();
      expect(screen.getAllByRole('menuitem').map((i) => i.textContent?.trim())).toEqual([
        'Sitzung bearbeiten',
        'Sitzung löschen',
      ]);
    });

    it('reads the meeting and opens the settings dialog, then loads the tab again', async () => {
      const full = meeting({ id: 'm-1', title: '33. Sitzung', canEdit: true, protocolFinal: true });
      const view = await setup({
        api: gremienApiMock({ meetings: jest.fn(() => of(rows)) }),
        meetingsApi: { getMeeting: jest.fn(() => of(full)), listAttendance: jest.fn(() => of([])) },
      });
      restore = view.restore;
      await open(view, '33. Sitzung', 'Sitzung bearbeiten');
      expect(view.meetingsApi.getMeeting).toHaveBeenCalledWith('m-1');
      expect(view.cmp.settingsMeeting()).toBe(full);
      expect(view.cmp.deleteMeeting()).toBeNull();
      view.cmp.settingsSaved();
      expect(view.cmp.settingsMeeting()).toBeNull();
      expect(view.api.meetings).toHaveBeenCalledTimes(2);
    });

    it('opens the delete dialog, and a deleted meeting leaves the tab', async () => {
      const full = meeting({ id: 'm-1', title: '33. Sitzung', canDelete: true });
      const view = await setup({
        api: gremienApiMock({ meetings: jest.fn().mockReturnValueOnce(of(rows)).mockReturnValue(of(rows.slice(1))) }),
        meetingsApi: { getMeeting: jest.fn(() => of(full)), listAttendance: jest.fn(() => of([])) },
      });
      restore = view.restore;
      await open(view, '33. Sitzung', 'Sitzung löschen');
      expect(view.cmp.deleteMeeting()).toBe(full);
      expect(within(screen.getByRole('dialog')).getByRole('heading')).toBeInTheDocument();
      view.cmp.meetingDeleted('m-1');
      expect(view.cmp.deleteMeeting()).toBeNull();
      expect(view.cmp.items().map((m) => m.id)).toEqual(['m-2', 'm-3']);
    });

    it('opens no dialog when the read fails', async () => {
      const view = await setup({
        api: gremienApiMock({ meetings: jest.fn(() => of(rows)) }),
        meetingsApi: { getMeeting: jest.fn(() => throwError(() => new Error('x'))) },
      });
      restore = view.restore;
      await open(view, '32. Sitzung', 'Sitzung bearbeiten');
      expect(view.cmp.settingsMeeting()).toBeNull();
      expect(view.toast.show).toHaveBeenCalledWith('Aktion fehlgeschlagen.', 'error');
      view.cmp.onRowMenu(rows[0]!, { id: 'other', label: 'x' });
      expect(view.meetingsApi.getMeeting).toHaveBeenCalledTimes(1);
    });
  });

  it('groups the coming meetings first, then the closed ones by month', async () => {
    const view = await setup();
    restore = view.restore;
    expect(view.api.meetings).toHaveBeenCalledWith('g-1');
    const heads = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent?.replace(/\s+/g, ' ').trim());
    expect(heads).toEqual(['Kommend', 'Oktober 2026', 'September 2026', 'November 2025', 'Ohne Datum']);
    const titles = view.cmp.groups()[0].rows.map((r) => r.meeting.id);
    expect(titles).toEqual(['m-p1', 'm-p2', 'm-p3']);
    const closed = view.cmp.groups()[1].rows[0];
    expect(closed.attendance).toBe('24/31');
    expect(closed.attendanceLabel).toBe('24 von 31 anwesend');
    expect(closed.sub).toContain('18:00–20:30');
    expect(closed.status.key).toBe('gremien.meetings.protocolFinal');
    expect(view.cmp.groups()[2].rows.map((r) => r.status.key)).toEqual([
      'gremien.meetings.protocolDraft',
      'gremien.meetings.protocolRendering',
    ]);
    expect(view.cmp.groups()[3].rows[0].status.key).toBe('gremien.meetings.protocolMissing');
    expect(view.cmp.groups()[0].rows[0].status.key).toBe('meetings.status.planned');
    expect(screen.getByRole('link', { name: /In „Sitzungen“ öffnen/ }).getAttribute('href')).toBe('/meetings?committee=g-1');
    expect(await runAxe(view.container)).toHaveNoViolations();
  });

  it('filters by the range and by the protocol', async () => {
    const view = await setup();
    restore = view.restore;
    const ids = () => view.cmp.groups().flatMap((g) => g.rows.map((r) => r.meeting.id));

    view.cmp.setRange('upcoming');
    expect(ids()).toEqual(['m-p1', 'm-p2', 'm-p3']);
    expect(view.cmp.rangeText()).toBe('Zeitraum: Kommend');

    view.cmp.setRange('past6');
    expect(ids()).toEqual(['m-1', 'm-2', 'm-3']);
    view.cmp.setRange('past12');
    expect(ids()).toEqual(['m-1', 'm-2', 'm-3', 'm-4']);
    view.cmp.setRange('');

    view.cmp.setProtocol('final');
    expect(ids()).toEqual(['m-1']);
    expect(view.cmp.protocolText()).toBe('Protokoll: Protokoll final');
    view.cmp.setProtocol('draft');
    expect(ids()).toEqual(['m-2', 'm-3']);
    view.cmp.setProtocol('none');
    expect(ids()).toEqual(['m-p1', 'm-p2', 'm-p3', 'm-4', 'm-5']);

    view.cmp.setRange('upcoming');
    view.cmp.setProtocol('final');
    view.fixture.detectChanges();
    expect(view.cmp.filterActive()).toBe(true);
    expect(screen.getByText('Keine Sitzung passt zu den Filtern.')).toBeTruthy();
  });

  it('orders by date and time, puts a meeting without a date last and survives an odd chip value', async () => {
    const rows = [
      gremiumMeeting({ id: 'c-x', date: null, protocolStatus: null }),
      gremiumMeeting({ id: 'c-1', date: '2026-10-06', endTime: null }),
      gremiumMeeting({ id: 'c-y', date: null, protocolStatus: null }),
      gremiumMeeting({ id: 'p-n', date: null, startTime: null, status: 'planned' }),
      gremiumMeeting({ id: 'p-b', date: '2026-10-20', startTime: null, status: 'live' }),
      gremiumMeeting({ id: 'p-a', date: '2026-10-20', startTime: '17:00:00', status: 'planned' }),
      gremiumMeeting({ id: 'p-m', date: null, startTime: null, status: 'planned' }),
    ];
    const view = await setup({ api: gremienApiMock({ meetings: jest.fn(() => of(rows)) }) });
    restore = view.restore;
    expect(view.cmp.groups()[0].rows.map((r) => r.meeting.id)).toEqual(['p-b', 'p-a', 'p-n', 'p-m']);
    expect(view.cmp.groups()[0].rows[0].status.key).toBe('meetings.status.live');
    const closed = view.cmp.groups()[1].rows[0];
    expect(closed.meeting.id).toBe('c-1');
    expect(closed.sub).toContain('18:00');
    expect(closed.sub).not.toContain('–');
    expect(view.cmp.groups()[2].rows.map((r) => r.meeting.id)).toEqual(['c-x', 'c-y']);
    view.cmp.setRange('odd');
    expect(view.cmp.rangeText()).toBe('Zeitraum: ');
  });

  it('shows the empty state without meetings', async () => {
    const view = await setup({ api: gremienApiMock({ meetings: jest.fn(() => of([])) }) });
    restore = view.restore;
    expect(screen.getByText('Noch keine Sitzungen')).toBeTruthy();
  });

  it('reports a failed read and reads again', async () => {
    const meetings = jest.fn((): ReturnType<TeamTabsApiService['meetings']> => throwError(() => new Error('x')));
    const view = await setup({ api: gremienApiMock({ meetings }) });
    restore = view.restore;
    expect(loadErrorToast()).toContain('Die Sitzungen konnten nicht geladen werden.');
    meetings.mockReturnValue(of(MEETINGS));
    retryLoadError();
    view.fixture.detectChanges();
    expect(loadErrorToast()).toBeNull();
    expect(meetings).toHaveBeenCalledTimes(2);
  });

  it('shows only the date and the count on a phone', async () => {
    const view = await setup({ phone: true });
    restore = view.restore;
    const closed = view.cmp.groups()[1].rows[0];
    expect(closed.sub).not.toContain('18:00');
    expect(screen.queryByRole('link', { name: /In „Sitzungen“ öffnen/ })).toBeNull();
    expect(screen.queryByText('anwesend')).toBeNull();
    expect(view.cmp.groups()[0].rows[2].sub).toBe('');
  });
});
