import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { render, screen, within } from '@testing-library/angular';
import { PageFrame } from '@stupa-makers/ui-kit';
import { PageTitleService } from '../page-title.service';
import userEvent from '@testing-library/user-event';
import { USE_MOCK_API } from '@core/api/api.config';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { MEDIA, ThemeService } from '@stupa-makers/ui-kit';
import { createLocationMock, provideLocationMock } from '../../../testing/location-mock';
import { matchMediaQueries } from '../../../testing/meeting-fixtures';
import { PublicHeaderComponent } from './public-header.component';

async function setup() {
  localStorage.setItem('ap.locale', 'de');
  const location = createLocationMock();
  const view = await render(PublicHeaderComponent, {
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      provideLocationMock(location),
    ],
  });
  const injector = view.fixture.debugElement.injector;
  return {
    ...view,
    location,
    auth: injector.get(AuthService),
    http: injector.get(HttpTestingController),
    theme: injector.get(ThemeService),
    i18n: injector.get(I18nService),
  };
}

describe('PublicHeaderComponent', () => {
  afterEach(() => localStorage.clear());

  it('links the wordmark to the public start page and swaps it with the theme', async () => {
    const { fixture, theme, container } = await setup();
    theme.setPreference('light');
    fixture.detectChanges();
    const brand = container.querySelector('a.pub__brand') as HTMLAnchorElement;
    expect(brand).toHaveAttribute('href', '/');
    const logo = container.querySelector('img.pub__logo') as HTMLImageElement;
    expect(logo.getAttribute('src')).toBe('assets/logos/stupa-wordmark-light.svg');
    theme.setPreference('dark');
    fixture.detectChanges();
    expect(logo.getAttribute('src')).toBe('assets/logos/stupa-wordmark-dark.svg');
  });

  it('links the sign-in to the login page', async () => {
    await setup();
    expect(screen.getByRole('link', { name: 'Anmelden' })).toHaveAttribute('href', '/login');
    expect(screen.getByRole('link', { name: 'Anmelden' }).querySelector('app-icon[name="user"]')).not.toBeNull();
  });

  it('shows only the user icon of Anmelden on a phone, the text stays its name (spec github.com/STUPA-MAKERS/ui-kit:001356)', async () => {
    const restore = matchMediaQueries(MEDIA.phone);
    try {
      await setup();
      const link = screen.getByRole('link', { name: 'Anmelden' });
      expect(link.querySelector('app-icon[name="user"]')).not.toBeNull();
      expect(link).not.toHaveTextContent('Anmelden');
      expect(link.querySelector('.btn--icon')).not.toBeNull();
    } finally {
      restore();
    }
  });

  it('shows Abmelden in place of Anmelden for an e-mail session (F/applications/applications/000588)', async () => {
    const { auth, http, fixture, location } = await setup();
    auth.markApplicantSession();
    fixture.detectChanges();
    expect(screen.queryByRole('link', { name: 'Anmelden' })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Abmelden' }));
    http.expectOne('/api/auth/logout').flush({ logout_url: null });
    expect(location.assign).toHaveBeenCalledWith('/');
    expect(auth.applicantSession()).toBe(false);
  });

  it('hides the sign-in for a principal who is signed in', async () => {
    const { auth, http, fixture } = await setup();
    auth.ensureLoaded().subscribe();
    http.expectOne('/api/auth/me').flush({ sub: '1', roles: [], permissions: [], groups: [] });
    fixture.detectChanges();
    expect(screen.queryByRole('link', { name: 'Anmelden' })).not.toBeInTheDocument();
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:001356) the two menus and the sign-in are one button group, each menu a segment of it. */
  it('puts the three menus and the sign-in in one button group, Info between Hilfe and Anmelden (spec github.com/STUPA-MAKERS/ui-kit:003491)', async () => {
    const { container } = await setup();
    const groups = container.querySelectorAll('app-button-group.pub__actions');
    expect(groups).toHaveLength(1);
    const menus = groups[0].querySelectorAll('app-help-menu');
    expect(Array.from(menus).map((m) => m.querySelector('button')?.textContent?.trim())).toEqual([
      'Barrierefreiheit',
      'Hilfe',
      'Info',
    ]);
    menus.forEach((menu) => {
      expect(menu).toHaveClass('btn-grp__seg');
      expect(menu.querySelector('button')).toHaveClass('btn');
    });
    expect(groups[0].querySelector('a[href="/login"]')).not.toBeNull();
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000593) "Dunkles Design" has one switch, in the menu "Barrierefreiheit". */
  it('has no theme button of its own', async () => {
    await setup();
    expect(screen.queryByRole('button', { name: 'Erscheinungsbild wechseln' })).toBeNull();
  });

  it('switches the language with a reload', async () => {
    const { i18n, location } = await setup();
    expect(document.querySelector('select')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Sprache wechseln: DE' }));
    await userEvent.click(screen.getByRole('option', { name: 'English' }));
    expect(i18n.locale()).toBe('en');
    expect(location.reload).toHaveBeenCalled();
  });

  it('offers the help menu with the handbook', async () => {
    const { fixture } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Hilfe' }));
    fixture.detectChanges();
    expect(screen.getByRole('link', { name: /Handbuch im Wiki/ })).toHaveAttribute('target', '_blank');
  });

  /** Spec 000647: "Barrierefreiheit" is its own button, before "Hilfe". */
  it('offers the accessibility menu before the help menu, with the statement', async () => {
    const { fixture } = await setup();
    const a11y = screen.getByRole('button', { name: 'Barrierefreiheit' });
    const help = screen.getByRole('button', { name: 'Hilfe' });
    expect(a11y.compareDocumentPosition(help) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await userEvent.click(a11y);
    fixture.detectChanges();
    expect(screen.getByRole('link', { name: 'Erklärung zur Barrierefreiheit' })).toHaveAttribute('href', '/accessibility');
  });

  /** (spec 003500) */
  describe('crumbs', () => {
    afterEach(() => TestBed.inject(PageFrame).crumbs.set([]));

    const path = () => screen.getByRole('group', { name: 'Seitenpfad' });

    it('shows the crumbs of the page as a path, the last one current', async () => {
      const { fixture } = await setup();
      TestBed.inject(PageFrame).crumbs.set([
        { label: 'Start', link: { commands: ['/'] } },
        { label: 'Öffentliche Protokolle', link: { commands: ['/protocols'] } },
        { label: 'AStA' },
      ]);
      fixture.detectChanges();
      expect(path()).toHaveClass('btn-grp--path');
      expect(within(path()).getByRole('link', { name: 'Start' })).toHaveAttribute('href', '/');
      expect(within(path()).getByRole('link', { name: 'Öffentliche Protokolle' })).toHaveAttribute('href', '/protocols');
      expect(within(path()).getByText('AStA').closest('a')).toHaveAttribute('aria-current', 'page');
    });

    it('shows Start and the title of a page without crumbs', async () => {
      const { fixture } = await setup();
      TestBed.inject(PageTitleService).updateTitle({ url: '/login', root: { data: { title: 'login.heading' }, firstChild: null } } as never);
      fixture.detectChanges();
      const items = Array.from(path().querySelectorAll('a')).map((a) => a.textContent?.trim());
      expect(items).toEqual(['Start', 'Anmelden']);
    });

    /** Spec 003500, github.com/STUPA-MAKERS/ui-kit:003492: on a phone the path shortens until it fits. */
    it('shows one "…" for the segments before the current one that do not fit on a phone', async () => {
      const restore = matchMediaQueries(MEDIA.phone);
      const sw = jest.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (this: HTMLElement) {
        return this.classList.contains('pub__crumbs') ? 500 : 0;
      });
      const cw = jest.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(300);
      try {
        const { fixture } = await setup();
        TestBed.inject(PageFrame).crumbs.set([
          { label: 'Start', link: { commands: ['/'] } },
          { label: 'Öffentliche Protokolle', link: { commands: ['/protocols'] } },
          { label: 'AStA' },
        ]);
        fixture.detectChanges();
        await fixture.whenStable();
        fixture.detectChanges();
        const more = within(path()).getByRole('link', { name: 'Öffentliche Protokolle' });
        expect(more).toContainHTML('pub__more');
        expect(more).toHaveAttribute('href', '/protocols');
        expect(within(path()).queryByRole('link', { name: 'Start' })).not.toBeInTheDocument();
        expect(within(path()).getByText('AStA').closest('a')).toHaveAttribute('aria-current', 'page');
        window.dispatchEvent(new Event('resize'));
      } finally {
        sw.mockRestore();
        cw.mockRestore();
        restore();
      }
    });

    it('shows only Start on the start page', async () => {
      const { fixture } = await setup();
      TestBed.inject(PageTitleService).updateTitle({ url: '/', root: { data: {}, firstChild: null } } as never);
      fixture.detectChanges();
      expect(Array.from(path().querySelectorAll('a')).map((a) => a.textContent?.trim())).toEqual(['Start']);
    });
  });
});
