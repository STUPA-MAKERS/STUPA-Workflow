/**
 * The header of the application detail (board Anträge): the meta line, the status line,
 * the transition buttons, the actions and their menu, and the tabs of the narrow layout.
 *
 * Its own file, like the comments spec: the base spec is large already.
 */
/** A plain copy of the kit module lets a test spy on `downloadBlob`. */
jest.mock('@stupa-makers/ui-kit', () => ({
  __esModule: true,
  ...jest.requireActual('@stupa-makers/ui-kit'),
}));
import { signal } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { BehaviorSubject } from 'rxjs';
import { ListDetailNav, ToastService } from '@stupa-makers/ui-kit';
import { USE_MOCK_API } from '@core/api/api.config';
import { AuthService } from '@core/auth/auth.service';
import type {
  ApplicationOutWire,
  TeamRef,
  StateOutWire,
  TransitionOutWire,
  VersionOutWire,
} from '@core/api/models';
import { provideFormly } from '@shared/formly/formly.providers';
import { RailStatusService } from '../../layout/rail-status.service';
import { FileOpenService } from '@shared/viewer/file-open.service';
import { ApplicationsDetailComponent } from './applications-detail.component';
import { ApplicationsPageService, type ApplicationChange } from './applications-page.service';
import { NO_LINKED_TODOS } from '../../../testing/todo-fixtures';
import { NO_ORDERS } from '../../../testing/order-fixtures';
import { kindSpies } from '../../../testing/toast';

const SUBMITTED: StateOutWire = {
  id: 's1',
  key: 'submitted',
  label: { de: 'Eingereicht' },
  color: '#4a90d9',
  editAllowed: true,
};

function appWire(over: Partial<ApplicationOutWire> = {}): ApplicationOutWire {
  return {
    id: 'app-1',
    typeId: 't1',
    typeName: { de: 'Förderantrag' },
    state: SUBMITTED,
    teamId: 'g1',
    amount: '1250.00',
    currency: 'EUR',
    data: { title: 'Zuschuss Kennenlernwochenende' },
    version: 2,
    lang: 'de',
    createdAt: '2026-09-26T12:12:00Z',
    updatedAt: '2026-09-28T14:20:00Z',
    applicant: { email: 'lea@example.org', name: 'Lea', anonymized: false },
    canEdit: true,
    isOwner: false,
    archivedAt: null,
    ...over,
  };
}

/** One section with the title field: the edit form needs the fields of the form. */
const FORM_SECTIONS = [
  {
    key: 'main',
    label: { de: 'Antrag' },
    fields: [{ key: 'title', type: 'text', label: { de: 'Titel' } }],
  },
];

const VERSIONS: VersionOutWire[] = [
  { version: 1, data: {}, diff: null, changedBy: 'Lea', at: '2026-09-26T12:12:00Z' },
  {
    version: 2,
    data: {},
    diff: { added: {}, removed: {}, changed: {} },
    changedBy: 'applicant',
    at: '2026-09-27T21:05:00Z',
  },
];

const TRANSITIONS: TransitionOutWire[] = [
  {
    id: 'tr-reject',
    fromStateId: 's1',
    toStateId: 's9',
    label: { de: 'Ablehnen' },
    color: '#c0392b',
  },
  {
    id: 'tr-agenda',
    fromStateId: 's1',
    toStateId: 's3',
    label: { de: 'Auf Tagesordnung setzen' },
    addsToAgenda: true,
  },
  {
    id: 'tr-more',
    fromStateId: 's1',
    toStateId: 's1',
    label: { de: 'Nachforderung stellen' },
    color: '#e8a33d',
  },
];

const ALL = [
  'org.application.view',
  'org.application.edit',
  'org.application.status.change',
  'org.application.archive',
  'org.application.status.force',
  'org.application.delete',
];

interface Opts {
  perms?: string[];
  app?: Partial<ApplicationOutWire>;
  versions?: VersionOutWire[];
  transitions?: TransitionOutWire[];
  teams?: TeamRef[];
  split?: boolean;
  page?: boolean;
  phone?: boolean;
  tree?: unknown[];
  /** `hasBudget` of the type, from the effective form; default true (spec 001033). */
  hasBudget?: boolean;
  /** The bar of the list/detail layout, one view at a time. */
  nav?: ListDetailNav;
}

async function setup(opts: Opts = {}) {
  const perms = new Set(opts.perms ?? ALL);
  const page = new ApplicationsPageService();
  page.split.set(opts.split ?? true);
  const paramMap$ = new BehaviorSubject(convertToParamMap({ id: 'app-1' }));
  const originalMatch = window.matchMedia;
  if (opts.phone) {
    window.matchMedia = ((q: string) => ({
      ...originalMatch(q),
      matches: q.includes('max-width: 767.98px'),
    })) as typeof window.matchMedia;
  }
  const view = await render(ApplicationsDetailComponent, {
    providers: [
      NO_LINKED_TODOS,
      NO_ORDERS,
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideFormly(),
      { provide: USE_MOCK_API, useValue: false },
      {
        provide: AuthService,
        useValue: {
          can: (p: string) => perms.has(p),
          teams: signal(
            opts.teams ?? [{ id: 'g1', name: 'Studierendenparlament', slug: 'stupa' }],
          ),
        },
      },
      { provide: RailStatusService, useValue: { refresh: jest.fn() } },
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: paramMap$,
          fragment: new BehaviorSubject<string | null>(null),
          snapshot: { fragment: null },
        },
      },
      ...(opts.page === false ? [] : [{ provide: ApplicationsPageService, useValue: page }]),
      ...(opts.nav ? [{ provide: ListDetailNav, useValue: opts.nav }] : []),
    ],
  });
  window.matchMedia = originalMatch;
  const http = view.fixture.debugElement.injector.get(HttpTestingController);
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const cmp = view.fixture.componentInstance;
  const notices: ApplicationChange[] = [];
  page.changes$.subscribe((c) => notices.push(c));

  http
    .expectOne((r) => r.url === '/api/application-types')
    .flush({
      items: [
        {
          id: 't1',
          name: 'Förderantrag',
          hasBudget: true,
          active: true,
          activeFormVersionId: 'v1',
        },
      ],
      total: 1,
      limit: 20,
      offset: 0,
    });
  http.expectOne((r) => r.url === '/api/applications/app-1').flush(appWire(opts.app));
  http
    .expectOne((r) => r.url === '/api/applications/app-1/versions')
    .flush(opts.versions ?? VERSIONS);
  http.expectOne((r) => r.url === '/api/applications/app-1/comments').flush([]);
  if (perms.has('org.application.status.change')) {
    http
      .expectOne((r) => r.url === '/api/applications/app-1/transitions')
      .flush(opts.transitions ?? TRANSITIONS);
  }
  http
    .expectOne((r) => r.url === '/api/applications/app-1/form')
    .flush({
      applicationTypeId: 't1',
      formVersionId: 'fv',
      hasBudget: opts.hasBudget ?? true,
      sections: FORM_SECTIONS,
    });
  view.detectChanges();
  if (opts.tree) {
    for (const req of http.match((r) => r.url === '/api/budgets')) req.flush(opts.tree);
  }
  flushRest(http);
  view.detectChanges();
  return { ...view, http, toast, cmp, page, notices, paramMap$ };
}

/** The budget tree (managers) and the attachments load on their own. */
function flushRest(http: HttpTestingController) {
  for (const req of http.match(
    (r) => r.url === '/api/budgets' || /\/(attachments|timeline|links)$/.test(r.url),
  )) {
    req.flush([]);
  }
}

/** Answer the reload after a change. */
function flushRefresh(http: HttpTestingController, over: Partial<ApplicationOutWire> = {}) {
  http.expectOne((r) => r.url === '/api/applications/app-1').flush(appWire(over));
  http.expectOne((r) => r.url === '/api/applications/app-1/versions').flush(VERSIONS);
  http.expectOne((r) => r.url === '/api/applications/app-1/comments').flush([]);
  for (const req of http.match((r) => r.url === '/api/applications/app-1/transitions'))
    req.flush([]);
  flushRest(http);
}

async function openMenu(detectChanges: () => void) {
  await userEvent.click(screen.getByRole('button', { name: 'Weitere Aktionen' }));
  await new Promise((r) => setTimeout(r));
  detectChanges();
}

describe('ApplicationsDetailComponent — header', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  /**
   * The title opens the sheet on the line of the actions; no line stands above it. Intl puts a
   * non-breaking space before the currency sign. The meta line is a list of chips, with no dot
   * between them (spec github.com/STUPA-MAKERS/ui-kit:001306) (metaChips).
   */
  it('shows the title and the chips status, type and amount, with no line above the title and no team (metaChips)', async () => {
    await setup();
    expect(
      document.querySelector('app-sheet-bar .sheet-bar__title [appSheetBarTitle]'),
    ).not.toBeNull();
    expect(document.querySelector('.sheet-bar__kicker')).toBeNull();
    expect(
      screen.getByRole('heading', { level: 2, name: 'Zuschuss Kennenlernwochenende' }),
    ).toBeInTheDocument();
    const line = document.querySelector('.ad__line') as HTMLElement;
    const parts = [...line.querySelectorAll('.ad__part')].map((el) =>
      el.textContent?.replace(/\s+/g, ''),
    );
    expect(parts).toEqual(['Eingereicht', 'Förderantrag', '1.250,00€']);
    expect(line.textContent).not.toContain('·');
  });

  /** The application keeps the language it was submitted in (app spec 000523). */
  it('marks the title with the language of the application when it is not the UI language', async () => {
    await setup({ app: { lang: 'en' } });
    expect(document.getElementById('ad-title')?.getAttribute('lang')).toBe('en');
  });

  it('starts the status line with an item when the state is missing', async () => {
    await setup({ app: { state: null } });
    const line = document.querySelector('.ad__line') as HTMLElement;
    const parts = [...line.querySelectorAll('.ad__part')].map((el) =>
      el.textContent?.replace(/\s+/g, ''),
    );
    expect(parts).toEqual(['Förderantrag', '1.250,00€']);
  });

  it('shows the amount alone when the state and the type are missing', async () => {
    await setup({ app: { state: null, teamId: null, typeId: 'other', typeName: {} } });
    const line = document.querySelector('.ad__line') as HTMLElement;
    expect(line.querySelectorAll('.ad__part')).toHaveLength(1);
    expect(line.textContent?.replace(/\s+/g, '')).toBe('1.250,00€');
  });

  /** The versions show newest first. */
  it('lists the versions in the history with their authors', async () => {
    await setup();
    const history = document.querySelector('#ad-history app-history') as HTMLElement;
    expect(history).not.toBeNull();
    const titles = [...history.querySelectorAll('.hist__title')].map((el) =>
      el.textContent?.trim(),
    );
    expect(titles).toEqual(['Version 2', 'Version 1']);
    const metas = [...history.querySelectorAll('.hist__meta')].map((el) => el.textContent ?? '');
    expect(metas[0]).toContain('Antragsteller:in');
    expect(metas[1]).toContain('Lea');
  });

  /** The title opens the sheet on the line of the actions; no line stands above it. */
  it('leaves out an unknown type and a missing amount', async () => {
    const { http } = await setup({ app: { teamId: null, amount: null, typeId: 'other', typeName: {} } });
    expect(
      document.querySelector('app-sheet-bar .sheet-bar__title [appSheetBarTitle]'),
    ).not.toBeNull();
    expect(document.querySelector('.sheet-bar__kicker')).toBeNull();
    expect(document.querySelector('.ad__line')!.textContent?.trim()).toBe('Eingereicht');
    http.verify();
  });

  it('shows the transitions as buttons: the first main, a rejection red, the rest tonal', async () => {
    await setup();
    const group = screen.getByRole('group', { name: 'Übergänge' });
    const buttons = within(group).getAllByRole('button');
    expect(buttons.map((b) => b.textContent?.trim())).toEqual([
      'Ablehnen',
      'Auf Tagesordnung setzen',
      'Nachforderung stellen',
    ]);
    expect(buttons[0]).toHaveClass('btn--danger');
    expect(buttons[1]).toHaveClass('btn--fill');
    expect(buttons[2]).toHaveClass('btn--tonal');
  });

  it('fires a transition and tells the list pane', async () => {
    const { http, notices } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Nachforderung stellen' }));
    http
      .expectOne((r) => r.method === 'POST' && r.url === '/api/applications/app-1/transition')
      .flush({ newStateId: 's1', statusEventId: 'e', dispatchedActions: [] });
    flushRefresh(http);
    expect(notices).toEqual([{ id: 'app-1', kind: 'updated', source: 'detail' }]);
  });

  /** (spec 003433): the PDF is the head button beside Bearbeiten; Archivieren is in the ⋮ menu. */
  it('offers edit and the PDF as icon buttons, and archive in the menu', async () => {
    const { cmp } = await setup();
    expect(screen.getByRole('button', { name: 'Bearbeiten' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Archivieren' })).not.toBeInTheDocument();
    expect(cmp.menuSections().flatMap((s) => s.items.map((i) => i.id))).toContain('archive');
    const open = jest.spyOn(TestBed.inject(FileOpenService), 'open').mockImplementation(() => undefined);
    await userEvent.click(screen.getByRole('button', { name: 'Als PDF öffnen' }));
    expect(open).toHaveBeenCalledWith(expect.objectContaining({ url: '/api/applications/app-1/pdf' }));
  });

  it('offers no edit in a locked state and only the PDF without rights', async () => {
    const { http, cmp } = await setup({
      perms: ['org.application.view'],
      app: { state: { ...SUBMITTED, editAllowed: false } },
      versions: [VERSIONS[0]],
    });
    expect(screen.queryByRole('button', { name: 'Bearbeiten' })).not.toBeInTheDocument();
    expect(cmp.menuSections()).toEqual([]);
    expect(screen.getByRole('button', { name: 'Als PDF öffnen' })).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Übergänge' })).not.toBeInTheDocument();
    http.verify();
  });

  it('offers edit in a locked state to a holder of org.application.edit_locked', async () => {
    await setup({
      perms: ['org.application.view', 'org.application.edit_locked'],
      app: { state: { ...SUBMITTED, editAllowed: false }, canEditLocked: true },
    });
    expect(screen.getByRole('button', { name: 'Bearbeiten' })).toBeInTheDocument();
  });

  it('lets the creator upload, but not delete, attachments in a locked state', async () => {
    const { cmp } = await setup({
      perms: ['org.application.view'],
      app: { state: { ...SUBMITTED, editAllowed: false } },
    });
    expect(cmp.canUploadFiles()).toBe(true);
    expect(cmp.canDeleteFiles()).toBe(false);
  });

  it('lets a holder of org.application.edit_locked delete attachments in a locked state', async () => {
    const { cmp } = await setup({
      perms: ['org.application.view', 'org.application.edit_locked'],
      app: { state: { ...SUBMITTED, editAllowed: false }, canEditLocked: true },
    });
    expect(cmp.canDeleteFiles()).toBe(true);
  });

  it('offers no attachment upload or delete without canEdit', async () => {
    const { cmp } = await setup({ perms: ['org.application.view'], app: { canEdit: false } });
    expect(cmp.canUploadFiles()).toBe(false);
    expect(cmp.canDeleteFiles()).toBe(false);
  });

  it('archives from the head menu and says so on the page', async () => {
    const { http, notices, detectChanges, cmp } = await setup();
    cmp.onMenu({ id: 'archive', label: 'Archivieren' });
    http
      .expectOne((r) => r.method === 'POST' && r.url === '/api/applications/app-1/archive')
      .flush(appWire({ archivedAt: '2026-09-30T10:00:00Z' }));
    detectChanges();
    expect(notices).toEqual([{ id: 'app-1', kind: 'updated', source: 'detail' }]);
    expect(screen.getByRole('status')).toHaveTextContent('Archiviert am');
    expect(cmp.menuSections()[0].items.map((i) => i.label)).toContain('Aus Archiv holen');
  });

  describe('menu', () => {
    it('holds Status setzen, Versionen vergleichen and Löschen in red', async () => {
      const { detectChanges } = await setup();
      await openMenu(detectChanges);
      const items = screen.getAllByRole('menuitem').map((el) => el.textContent?.trim());
      expect(items).toEqual([
        'Status setzen',
        'Archivieren',
        'Beobachter:innen',
        'Versionen vergleichen',
        'Löschen',
      ]);
      expect(screen.getByRole('menuitem', { name: 'Löschen' })).toHaveClass('rm__item--danger');
    });

    it('offers the owner the anonymization, and nobody once it is anonymized', async () => {
      const owner = await setup({ perms: ['org.application.view'], app: { isOwner: true } });
      await openMenu(owner.detectChanges);
      expect(screen.getAllByRole('menuitem').map((el) => el.textContent?.trim())).toEqual([
        'Beobachter:innen',
        'Versionen vergleichen',
        'Anonymisierung beantragen',
      ]);
      await userEvent.click(screen.getByRole('menuitem', { name: 'Anonymisierung beantragen' }));
      expect(owner.cmp.confirmErase()).toBe(true);
      owner.cmp.app.update((a) =>
        a ? { ...a, applicant: { name: null, email: null, anonymized: true } } : a,
      );
      expect(owner.cmp.canRequestErasure()).toBe(false);
    });

    it('opens the observers dialog for the owner', async () => {
      const owner = await setup({ perms: ['org.application.view'], app: { isOwner: true } });
      await openMenu(owner.detectChanges);
      await userEvent.click(screen.getByRole('menuitem', { name: 'Beobachter:innen' }));
      owner.detectChanges();
      owner.http
        .expectOne((r) => r.url === '/api/applications/app-1/observers')
        .flush([{ id: 'o1', email: 'adrian@example.org', addedAt: '2026-11-10T09:00:00Z' }]);
      owner.detectChanges();
      expect(await screen.findByText('adrian@example.org')).toBeInTheDocument();
    });

    it('shows an observer no action, and the name of the applicant', async () => {
      const { cmp } = await setup({
        perms: ['org.application.view', 'org.application.status.change'],
        app: { observer: true, submittedBy: 'Luis Meyer', canEdit: false, applicant: null },
      });
      expect(screen.getByText('Eingereicht von Luis Meyer')).toBeInTheDocument();
      expect(cmp.canManageObservers()).toBe(false);
      expect(cmp.menuSections().flatMap((sec) => sec.items.map((i) => i.id))).toEqual([
        'versions',
      ]);
      expect(screen.queryByRole('group', { name: 'Übergänge' })).not.toBeInTheDocument();
      expect(cmp.historyEntries().some((e) => e.actor === 'Luis Meyer')).toBe(true);
    });

    it('leaves "Versionen vergleichen" out with only one version', async () => {
      const { cmp } = await setup({ versions: [VERSIONS[0]] });
      expect(cmp.menuSections().flatMap((s) => s.items.map((i) => i.id))).toEqual([
        'force',
        'archive',
        'observers',
        'delete',
      ]);
    });

    it('opens the force dialog, confirms the delete, and reloads after a forced state', async () => {
      const { cmp, http, detectChanges, notices } = await setup();
      await openMenu(detectChanges);
      await userEvent.click(screen.getByRole('menuitem', { name: 'Status setzen' }));
      detectChanges();
      expect(cmp.forceDialogOpen()).toBe(true);
      http.expectOne((r) => r.url === '/api/applications/app-1/flow-states').flush([]);
      cmp.onForced();
      flushRefresh(http);
      expect(notices).toHaveLength(1);

      cmp.onMenu({ id: 'delete', label: '' });
      expect(cmp.confirmDelete()).toBe(true);
    });

    it('offers "Antragsart ändern" with its permission and opens the dialog', async () => {
      const { cmp, detectChanges } = await setup({ perms: [...ALL, 'org.application.type.change'] });
      expect(cmp.menuSections().flatMap((s) => s.items.map((i) => i.id))).toEqual([
        'force',
        'archive',
        'type',
        'observers',
        'versions',
        'delete',
      ]);
      cmp.onMenu({ id: 'type', label: '' });
      detectChanges();
      expect(cmp.typeDialogOpen()).toBe(true);
    });

    /** (spec 001660): a draft keeps its Antragsart, so the menu leaves the entry out. */
    it('leaves "Antragsart ändern" out for a draft', async () => {
      const { cmp } = await setup({
        perms: [...ALL, 'org.application.type.change'],
        app: { state: { ...SUBMITTED, isInitial: true } },
      });
      expect(cmp.menuSections().flatMap((s) => s.items.map((i) => i.id))).not.toContain('type');
    });

    it('scrolls to the history side by side', async () => {
      const { cmp } = await setup();
      const el = document.getElementById('ad-history')!;
      const scroll = jest.fn();
      el.scrollIntoView = scroll;
      cmp.onMenu({ id: 'versions', label: '' });
      expect(scroll).toHaveBeenCalled();
      expect(document.activeElement).toBe(el);
    });

    it('does nothing for an unknown item or without an application', async () => {
      const { cmp } = await setup();
      cmp.onMenu({ id: 'nope', label: '' });
      cmp.app.set(null);
      expect(cmp.menuSections()).toEqual([]);
      expect(cmp.typeName()).toBeNull();
      cmp.onMenu({ id: 'delete', label: '' });
      expect(cmp.confirmDelete()).toBe(false);
    });

    it('holds only the rights the reader has on a phone', async () => {
      const { cmp } = await setup({
        phone: true,
        perms: ['org.application.view'],
        versions: [VERSIONS[0]],
        app: { state: { ...SUBMITTED, editAllowed: false } },
      });
      expect(cmp.menuSections().flatMap((s) => s.items.map((i) => i.id))).toEqual(['pdf']);
    });

    it('opens the PDF in the file viewer (spec github.com/STUPA-MAKERS/ui-kit:001080)', async () => {
      const { cmp } = await setup();
      const files = TestBed.inject(FileOpenService);
      const open = jest.spyOn(files, 'open').mockImplementation(() => undefined);
      cmp.onMenu({ id: 'pdf', label: '' });
      expect(open).toHaveBeenCalledWith(
        expect.objectContaining({ url: '/api/applications/app-1/pdf', kind: 'pdf' }),
      );
      expect(open.mock.calls[0][0].name).toMatch(/\.pdf$/);
    });

    /** The edit form needs structuredClone, which jsdom lacks. */
    it('takes the header actions into the menu on a phone', async () => {
      const { cmp, http } = await setup({ phone: true });
      expect(screen.queryByRole('button', { name: 'Bearbeiten' })).not.toBeInTheDocument();
      expect(cmp.menuSections()[0].items.map((i) => i.id)).toEqual(['edit']);
      expect(cmp.menuSections()[1].items.map((i) => i.id)).toEqual(['force', 'archive', 'pdf']);
      cmp.onMenu({ id: 'archive', label: '' });
      http.expectOne((r) => r.url.endsWith('/archive')).flush(appWire({ archivedAt: 'x' }));
      expect(cmp.menuSections()[1].items[1].label).toBe('Aus Archiv holen');
      const g = globalThis as unknown as { structuredClone?: unknown };
      const saved = g.structuredClone;
      g.structuredClone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
      cmp.onMenu({ id: 'edit', label: '' });
      g.structuredClone = saved;
      expect(cmp.editing()).toBe(true);
    });
  });

  describe('tabs (one pane at a time)', () => {
    /** The comments are a header action that opens a sheet, not a tab. */
    it('shows the sections in tabs without counts (spec github.com/STUPA-MAKERS/ui-kit:000560)', async () => {
      const { detectChanges } = await setup({ split: false });
      const tabs = screen
        .getAllByRole('tab')
        .map((t) => t.getAttribute('aria-label') ?? t.textContent?.trim());
      expect(tabs).toEqual(['Antrag', 'Verlauf', 'Anhänge']);
      expect(screen.getByRole('button', { name: 'Kommentare, 0' })).toBeInTheDocument();
      expect(screen.getByRole('tabpanel', { name: 'Antrag' })).toBeVisible();
      await userEvent.click(screen.getByRole('tab', { name: 'Verlauf' }));
      detectChanges();
      expect(screen.getByRole('tabpanel', { name: 'Verlauf' })).toBeInTheDocument();
      expect(screen.queryByRole('tabpanel', { name: 'Antrag' })).not.toBeInTheDocument();
    });

    /**
     * The edit form needs structuredClone, which jsdom lacks. The sheet holds only the edit bar and
     * the form, with no tabs and no header actions. "Speichern" is the floating button, and it
     * shows only after a change.
     */
    it('replaces the tabs with the edit form, also from another tab', async () => {
      const { cmp, detectChanges } = await setup({ split: false });
      await userEvent.click(screen.getByRole('tab', { name: 'Anhänge' }));
      detectChanges();
      expect(cmp.tab()).toBe('files');
      const g = globalThis as unknown as { structuredClone?: unknown };
      const saved = g.structuredClone;
      g.structuredClone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
      try {
        await userEvent.click(screen.getByRole('button', { name: 'Bearbeiten' }));
      } finally {
        g.structuredClone = saved;
      }
      detectChanges();
      expect(cmp.editing()).toBe(true);
      expect(screen.queryByRole('tablist')).not.toBeInTheDocument();
      // The only heading at level 2 is the form head of the kit (spec github.com/STUPA-MAKERS/ui-kit:003291).
      expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Antrag bearbeiten']);
      const bar = document.querySelector('.ad__editBar') as HTMLElement;
      expect(bar.textContent).toContain('Antrag bearbeiten');
      expect(screen.queryByRole('button', { name: 'Speichern' })).not.toBeInTheDocument();
      await userEvent.click(within(bar).getByRole('button', { name: 'Abbrechen' }));
      detectChanges();
      expect(cmp.editing()).toBe(false);
      expect(screen.getByRole('tablist')).toBeInTheDocument();
    });

    it('docks the edit in the bar of the layout: an X and the title there, no own bar', async () => {
      const nav = new ListDetailNav();
      nav.active.set(true);
      const { cmp, detectChanges, fixture } = await setup({ split: false, phone: true, nav });
      const g = globalThis as unknown as { structuredClone?: unknown };
      const saved = g.structuredClone;
      g.structuredClone = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;
      try {
        cmp.startEdit(cmp.app() as NonNullable<ReturnType<typeof cmp.app>>);
      } finally {
        g.structuredClone = saved;
      }
      detectChanges();
      expect(cmp.editDocked()).toBe(true);
      expect(document.querySelector('.ad__editBar')).toBeNull();
      expect(document.querySelector('.ad--docked')).not.toBeNull();
      const task = nav.task();
      expect(task?.title).toBe('Antrag bearbeiten');
      expect(task?.cancelLabel).toBe('Abbrechen');
      task?.cancel();
      detectChanges();
      expect(cmp.editing()).toBe(false);
      expect(nav.task()).toBeNull();
      cmp.editing.set(true);
      detectChanges();
      expect(nav.task()).not.toBeNull();
      fixture.destroy();
      expect(nav.task()).toBeNull();
    });

    it('switches to the history for "Versionen vergleichen"', async () => {
      const { cmp } = await setup({ split: false });
      cmp.showVersions();
      expect(cmp.tab()).toBe('history');
      cmp.selectTab('files');
      expect(cmp.tab()).toBe('files');
      cmp.selectTab('nope');
      cmp.selectTab(null);
      expect(cmp.tab()).toBe('files');
      cmp.selectTab('comments');
      cmp.selectTab('app');
      expect(cmp.tab()).toBe('app');
    });

    it('works without the list page: tabs, no notices', async () => {
      const { cmp, http } = await setup({ page: false });
      expect(cmp.split()).toBe(false);
      cmp.toggleArchived();
      http.expectOne((r) => r.url.endsWith('/archive')).flush(appWire({ archivedAt: 'x' }));
    });
  });

  describe('changes from the list pane', () => {
    it('loads the application again when the list changed it', async () => {
      const { page, http } = await setup();
      page.notify({ id: 'app-1', kind: 'updated', source: 'list' });
      flushRefresh(http);
    });

    it('ignores its own notices, other applications and deletes', async () => {
      const { page, http } = await setup();
      page.notify({ id: 'app-1', kind: 'updated', source: 'detail' });
      page.notify({ id: 'app-2', kind: 'updated', source: 'list' });
      page.notify({ id: 'app-1', kind: 'deleted', source: 'list' });
      http.verify();
    });

    it('tells the list pane about a delete and keeps the filters', async () => {
      const { cmp, http, notices, fixture } = await setup();
      const router = fixture.debugElement.injector.get(Router);
      const nav = jest.spyOn(router, 'navigate').mockResolvedValue(true);
      cmp.doDelete();
      http.expectOne((r) => r.method === 'DELETE').flush(null);
      expect(notices).toEqual([{ id: 'app-1', kind: 'deleted', source: 'detail' }]);
      expect(nav).toHaveBeenCalledWith(['/applications'], { queryParamsHandling: 'preserve' });
    });
  });

  describe('cost centre and fiscal year', () => {
    const TREE = [
      { id: 'b0', parentId: null, key: '000', pathKey: '000', name: 'Leer', children: [] },
      {
        id: 'b1',
        parentId: null,
        key: '100',
        pathKey: '100',
        name: 'Haushalt',
        children: [
          {
            id: 'b2',
            parentId: 'b1',
            key: '110',
            pathKey: '100-110',
            name: 'Kultur',
            children: [],
          },
        ],
      },
    ];
    const YEARS = [
      {
        id: 'fy1',
        budgetId: 'b1',
        year: 2026,
        display: '2026',
        startDate: '',
        endDate: '',
        active: true,
      },
      {
        id: 'fy0',
        budgetId: 'b1',
        year: 2025,
        display: '2025',
        startDate: '',
        endDate: '',
        active: false,
      },
    ];
    const YEARS_URL = (r: { url: string }) => r.url === '/api/budgets/b1/fiscal-years';

    /**
     * The dialog asks for the pair of budget and fiscal year first (spec 000879). A pair of
     * another budget empties the cost centre, a pair of the same budget keeps it.
     */
    it('names the cost centre with its fiscal year and asks for the pair in the dialog', async () => {
      const { http, cmp, detectChanges } = await setup({
        app: { budgetId: 'b2', fiscalYearId: 'fy1' },
        tree: TREE,
      });
      http.expectOne(YEARS_URL).flush(YEARS);
      detectChanges();
      expect(screen.getByText('Kostenstelle · HHJ 2026')).toBeInTheDocument();

      await userEvent.click(screen.getByRole('button', { name: 'Kostenstelle ändern' }));
      const pair = {
        budgetId: 'b1',
        budgetName: 'VS-Mittel',
        fiscalYearId: 'fy1',
        display: '2026',
        current: true,
        past: false,
        startDate: '2026-01-01',
        endDate: '2026-12-31',
      };
      http.expectOne('/api/budget-years').flush([pair]);
      detectChanges();
      const c = cmp as unknown as {
        onAssignPair: (p: typeof pair) => void;
        fiscalChoice: () => string;
        budgetChoice: () => string;
        assignTree: () => { id: string }[];
      };
      expect(c.assignTree().map((n) => n.id)).toEqual(['b1']);
      expect(c.budgetChoice()).toBe('b2');
      expect(c.fiscalChoice()).toBe('fy1');

      c.onAssignPair({ ...pair, budgetId: 'other', fiscalYearId: 'fy9' });
      expect(c.budgetChoice()).toBe('');
      expect(c.fiscalChoice()).toBe('fy9');
      expect(c.assignTree()).toEqual([]);
      http.verify();
    });

    it('names a cost centre without a year and offers "Zuordnen" without one', async () => {
      const { http } = await setup({ app: { budgetId: null, fiscalYearId: null }, tree: TREE });
      expect(screen.getByRole('button', { name: 'Kostenstelle' })).toHaveTextContent('Zuordnen');
      expect(screen.getAllByText('Keine').length).toBeGreaterThan(0);
      http.verify();
    });

    /** An Antrag of a type without money takes no Kostenstelle (spec 001033). */
    it('shows no Kostenstelle row for an Antrag of a type without money', async () => {
      const { http } = await setup({
        app: { budgetId: null, fiscalYearId: null },
        tree: TREE,
        hasBudget: false,
      });
      expect(screen.queryByRole('button', { name: 'Kostenstelle' })).not.toBeInTheDocument();
      http.verify();
    });

    /** An old Kostenstelle of such an Antrag stays visible and can only go away (spec 001033). */
    it('offers only to remove the old Kostenstelle of an Antrag without money', async () => {
      const { http, detectChanges } = await setup({
        app: { budgetId: 'b2', fiscalYearId: 'fy1' },
        tree: TREE,
        hasBudget: false,
      });
      http.expectOne(YEARS_URL).flush(YEARS);
      detectChanges();
      expect(screen.getByText('Kostenstelle · HHJ 2026')).toBeInTheDocument();
      expect(screen.queryByRole('button', { name: 'Kostenstelle ändern' })).not.toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Kostenstelle entfernen' }));
      const post = http.expectOne((r) => r.url === '/api/applications/app-1/assign-budget');
      expect(post.request.body).toEqual({ budgetId: null, fiscalYearId: null });
      for (const req of http.match(() => true)) req.flush([]);
    });

    it('drops the years of an application it no longer shows', async () => {
      const { http, cmp, paramMap$ } = await setup({
        app: { budgetId: 'b2', fiscalYearId: 'fy1' },
        tree: TREE,
      });
      const stale = http.expectOne(YEARS_URL);
      paramMap$.next(convertToParamMap({ id: 'app-1' }));
      stale.flush(YEARS);
      expect((cmp as unknown as { fiscalYears: () => unknown[] }).fiscalYears()).toEqual([]);
      for (const req of http.match(() => true)) req.flush([]);
    });
  });

  it('reports a failed archive', async () => {
    const { http, cmp, toast } = await setup();
    const error = jest.spyOn(kindSpies(toast), 'error');
    cmp.toggleArchived();
    cmp.toggleArchived();
    http.expectOne((r) => r.url.endsWith('/archive')).flush({}, { status: 500, statusText: 'x' });
    expect(error).toHaveBeenCalled();
    expect(cmp.archiving()).toBe(false);
  });
});
