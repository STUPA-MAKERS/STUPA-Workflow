import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { AuthService } from '@core/auth/auth.service';
import { BrandingService } from '@core/branding/branding.service';
import { of, throwError, type Observable } from 'rxjs';
import type {
  PublicProtocolPage,
  PublicProtocolSummary,
} from '../features/public-protocols/public-protocols.models';
import { PublicProtocolsService } from '../features/public-protocols/public-protocols.service';
import { HomeComponent } from './home.component';

const EMPTY: PublicProtocolPage = { items: [], total: 0, limit: 3, offset: 0 };

function summary(over: Partial<PublicProtocolSummary> = {}): PublicProtocolSummary {
  return {
    id: 'p-1',
    title: '34. Sitzung des Studierendenparlaments',
    date: '2026-09-29',
    semester: 'ss-2026',
    finalizedAt: '2026-10-02T10:00:00Z',
    gremium: { id: 'g-1', name: 'Studierendenparlament', slug: 'stupa' },
    tops: [
      { number: 1, title: 'Begrüßung', nonPublic: false, results: [] },
      { number: 2, title: null, nonPublic: true, results: [] },
      { number: 3, title: 'Haushalt', nonPublic: false, results: ['passed'] },
    ],
    hasPdf: true,
    pdfSize: 1000,
    ...over,
  };
}

function protocolsApi(reply: Observable<PublicProtocolPage> = of(EMPTY)) {
  return { list: jest.fn(() => reply) };
}

function setup(
  auth: { login: jest.Mock } = { login: jest.fn() },
  freetexts: Record<string, Record<string, string>> = {},
  protocols = protocolsApi(),
) {
  return render(HomeComponent, {
    providers: [
      provideRouter([]),
      { provide: AuthService, useValue: auth },
      { provide: BrandingService, useValue: { freetexts: signal(freetexts) } },
      { provide: PublicProtocolsService, useValue: protocols },
    ],
  }).then((view) => ({ ...view, auth, protocols }));
}

describe('HomeComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => localStorage.clear());

  /**
   * Every choice is a router link: the login choice opens `/login`, which offers the account and
   * the e-mail link (F/public/public-pages/000589), and the calendar choice opens the public
   * calendar. Nothing else competes with them.
   */
  it('offers the application, the calendar and the login and nothing else without public protocols', async () => {
    const { protocols } = await setup();
    expect(protocols.list).toHaveBeenCalledWith({ limit: 3 });
    const apply = screen.getByRole('link', { name: /Antrag stellen/ });
    expect(apply).toHaveAttribute('href', '/apply');
    expect(screen.getByRole('link', { name: /^Anmelden/ })).toHaveAttribute('href', '/login');
    expect(screen.getByRole('link', { name: /^Kalender/ })).toHaveAttribute('href', '/public-calendar');
    expect(screen.getAllByRole('link')).toHaveLength(3);
    expect(screen.queryAllByRole('button')).toHaveLength(0);
  });

  it('shows the configured welcome text below the heading, in the active language', async () => {
    await setup(undefined, { welcome: { de: 'Hier stellst du Anträge an den StuPa.', en: 'Apply here.' } });
    expect(screen.getByText('Hier stellst du Anträge an den StuPa.')).toBeInTheDocument();
  });

  it('shows no welcome line without a configured text', async () => {
    const { container } = await setup(undefined, { welcome: { de: '   ' } });
    expect(container.querySelector('.home__welcome')).toBeNull();
  });

  it('localizes both choices to English', async () => {
    localStorage.setItem('ap.locale', 'en');
    await setup();
    expect(screen.getByRole('heading', { level: 1, name: 'Welcome' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Submit an application/ })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /^Log in/ })).toHaveAttribute('href', '/login');
  });

  describe('refused login', () => {
    async function withQuery(q: Record<string, string>) {
      return render(HomeComponent, {
        providers: [
          provideRouter([]),
          { provide: AuthService, useValue: { login: jest.fn() } },
          { provide: BrandingService, useValue: { freetexts: signal({}) } },
          { provide: PublicProtocolsService, useValue: protocolsApi() },
          {
            provide: ActivatedRoute,
            useValue: { snapshot: { queryParamMap: convertToParamMap(q) } },
          },
        ],
      });
    }

    it('says why the login of a merged account was refused', async () => {
      await withQuery({ loginError: 'account_merged' });
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Dieses Konto wurde zusammengeführt und ist gesperrt.',
      );
    });

    it('ignores an unknown reason', async () => {
      await withQuery({ loginError: 'anything' });
      expect(screen.queryByRole('alert')).toBeNull();
    });
  });

  describe('public protocols', () => {
    /** Two of the three agenda items are public. The login stays. */
    it('adds the protocol card and the strip of the newest protocols', async () => {
      const page: PublicProtocolPage = {
        items: [summary(), summary({ id: 'p-2', title: '6. Sitzung der Fachschaft' })],
        total: 23,
        limit: 3,
        offset: 0,
      };
      await setup(undefined, {}, protocolsApi(of(page)));
      expect(screen.getByRole('link', { name: /^Protokolle/ })).toHaveAttribute('href', '/protocols');
      const tiles = [...document.querySelectorAll('.home__choice')].map((a) => a.getAttribute('href'));
      expect(tiles.indexOf('/decisions')).toBe(tiles.indexOf('/protocols') + 1);
      expect(screen.getByRole('link', { name: /^Beschlüsse/ })).toHaveAttribute('href', '/decisions');
      expect(screen.getByRole('heading', { name: 'Zuletzt veröffentlicht' })).toBeInTheDocument();
      const first = screen.getByRole('link', { name: /34\. Sitzung des Studierendenparlaments/ });
      expect(first).toHaveAttribute('href', '/protocols/p-1');
      expect(first).toHaveTextContent('Studierendenparlament · 2 öffentliche TOPs');
      expect(screen.getByRole('link', { name: /Alle 23 Protokolle/ })).toHaveAttribute(
        'href',
        '/protocols',
      );
      expect(screen.getByRole('link', { name: /^Anmelden/ })).toHaveAttribute('href', '/login');
    });

    it('looks as before when the protocols cannot load', async () => {
      await setup(undefined, {}, protocolsApi(throwError(() => new Error('down'))));
      expect(screen.queryByText('Zuletzt veröffentlicht')).toBeNull();
      expect(screen.queryByRole('link', { name: /^Beschlüsse/ })).toBeNull();
      expect(screen.getAllByRole('link')).toHaveLength(3);
    });
  });

  /** Spec 000758: the start page omits the tiles of a feature that is off. */
  it('leaves out the calendar while Kalender is off', async () => {
    localStorage.setItem('ap.features.off', JSON.stringify(['calendar']));
    await setup();
    expect(screen.queryByRole('link', { name: /^Kalender/ })).toBeNull();
    expect(screen.getAllByRole('link')).toHaveLength(2);
  });

  it('does not ask for the protocols while Sitzungen is off', async () => {
    localStorage.setItem('ap.features.off', JSON.stringify(['meetings']));
    const { protocols } = await setup();
    expect(protocols.list).not.toHaveBeenCalled();
    expect(screen.queryByRole('link', { name: /Protokolle/ })).toBeNull();
  });
});
