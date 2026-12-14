import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import { of, throwError, type Observable } from 'rxjs';
import type { PublicProtocolDetail } from './public-protocols.models';
import { PublicProtocolDetailComponent } from './public-protocol-detail.component';
import { PublicProtocolsService } from './public-protocols.service';
import { detailFixture } from './public-protocols.fixtures';

/** The route of the pane `/protocols/<slug>/<id>`, or of the old link `/protocols/<id>`. */
function routeOf(pane: boolean): Partial<ActivatedRoute> {
  const paramMap = convertToParamMap({ id: 'p-1' });
  return {
    snapshot: { paramMap } as ActivatedRoute['snapshot'],
    paramMap: of(paramMap),
    parent: pane
      ? ({ snapshot: { paramMap: convertToParamMap({ committee: 'stupa' }) } } as ActivatedRoute)
      : null,
  };
}

async function setup(reply: Observable<PublicProtocolDetail> = of(detailFixture()), pane = true) {
  const api = {
    detail: jest.fn(() => reply),
    pdfUrl: (id: string) => `/api/public/protocols/${id}/pdf`,
    imageUrl: (id: string, image: string) => `/api/public/protocols/${id}/images/${image}`,
  };
  const view = await render(PublicProtocolDetailComponent, {
    providers: [
      provideRouter([]),
      { provide: PublicProtocolsService, useValue: api },
      { provide: ActivatedRoute, useValue: routeOf(pane) },
    ],
  });
  return { ...view, api };
}

describe('PublicProtocolDetailComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => localStorage.clear());

  /** There is one download, in the head; the side column repeats none. */
  it('shows the head, the PDF and the attendance as counts', async () => {
    const { api } = await setup();
    expect(api.detail).toHaveBeenCalledWith('p-1');
    expect(
      screen.getByRole('heading', { level: 1, name: '34. Sitzung des Studierendenparlaments' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Sitzung vom Di, 29.09.2026')).toBeInTheDocument();
    expect(screen.getByText('finalisiert am 02.10.2026')).toBeInTheDocument();
    const pdfs = screen.getAllByRole('link', { name: /PDF \(öffentliche Fassung\)/ });
    expect(pdfs).toHaveLength(1);
    expect(pdfs[0]).toHaveAttribute('href', '/api/public/protocols/p-1/pdf');
    expect(screen.getByText('PDF · 212 KB')).toBeInTheDocument();
    const att = screen.getByRole('heading', { name: 'Anwesenheit' }).closest('section') as HTMLElement;
    expect(att).toHaveTextContent('Anwesend23');
    expect(att).toHaveTextContent('Entschuldigt6');
    expect(att).toHaveTextContent('Abwesend2');
    expect(att).not.toHaveTextContent('Gäste');
    expect(screen.getByRole('link', { name: /Alle Protokolle: Studierendenparlament/ })).toHaveAttribute(
      'href',
      '/protocols/stupa',
    );
    expect(screen.queryByRole('navigation', { name: 'Pfad' })).not.toBeInTheDocument();
  });

  /** An old link `/protocols/<id>` leads to `/protocols/<slug>/<id>` (spec 003502). */
  it('replaces an old link with the address in the list of its Gremium', async () => {
    const router = { navigate: jest.fn(() => Promise.resolve(true)) };
    await render(PublicProtocolDetailComponent, {
      providers: [
        provideRouter([]),
        { provide: Router, useValue: router },
        {
          provide: PublicProtocolsService,
          useValue: { detail: jest.fn(() => of(detailFixture())), pdfUrl: () => '', imageUrl: () => '' },
        },
        { provide: ActivatedRoute, useValue: routeOf(false) },
      ],
    });
    expect(router.navigate).toHaveBeenCalledWith(['/protocols', 'stupa', 'p-1'], { replaceUrl: true });
    expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument();
  });

  /** The order is yes, no, abstain. */
  it('renders the public text, the decisions and the non-public placeholder', async () => {
    await setup();
    const first = screen.getByRole('heading', { level: 3, name: /Begrüßung/ }).closest('li') as HTMLElement;
    expect(first.querySelector('strong')?.textContent).toBe('18:00');
    const second = screen.getByRole('heading', { level: 3, name: /Haushalt 2027/ }).closest('li') as HTMLElement;
    const [main, secret, open] = within(second).getAllByRole('figure');
    expect(main).toHaveTextContent('Soll der Haushalt beschlossen werden?');
    expect(main.textContent?.replace(/\s+/g, '')).toContain('Ja18Nein3Enthaltung2');
    expect(main).toHaveTextContent('Angenommen');
    expect(main).toHaveTextContent('Einfache Mehrheit');
    expect(secret).toHaveTextContent('Abgelehnt');
    expect(secret).toHaveTextContent('Zweidrittelmehrheit');
    expect(open).not.toHaveTextContent('Ergebnis');
    expect(screen.getByRole('heading', { level: 3, name: /Nicht-öffentlicher Tagesordnungspunkt/ })).toBeInTheDocument();
    expect(screen.getByText('Titel, Inhalt und Beschlüsse sind nicht öffentlich.')).toBeInTheDocument();
    expect(screen.getByText('Ohne Text und ohne Beschluss.')).toBeInTheDocument();
  });

  /** A PDF without a known size shows no size line. */
  it('names guests as a count and an unknown option as it is', async () => {
    const base = detailFixture({
      attendance: { present: 5, excused: 0, absent: 0, guests: 7 },
      pdfSize: null,
    });
    const p = {
      ...base,
      tops: base.tops.map((top, i) =>
        i === 1
          ? {
              ...top,
              decisions: [
                { question: 'Q', counts: { vielleicht: 1 }, result: 'tie' as const, majorityRule: 'simple' as const, secret: false },
              ],
            }
          : top,
      ),
    };
    await setup(of(p));
    expect(screen.getByRole('heading', { name: 'Anwesenheit' }).closest('section')).toHaveTextContent('Gäste7');
    expect(screen.getByText('vielleicht')).toBeInTheDocument();
    expect(screen.getByText('Stimmengleichheit')).toBeInTheDocument();
    expect(screen.queryByText(/^PDF ·/)).toBeNull();
  });

  /** There is no raw tally line and no second callout; the note of the callout stays as text. */
  it('shows a vote callout of the text as the decision box, in its place', async () => {
    const base = detailFixture();
    const p = {
      ...base,
      tops: base.tops.map((top, i) =>
        i === 1
          ? {
              ...top,
              markdown: 'Vorher.\n\n> [!abstimmung] **Im Text?**\n> ja: 4, nein: 1\n> Gäste stimmten mit.\n\nNachher.',
              decisions: [
                { question: 'Im Text?', counts: { ja: 4, nein: 1 }, result: 'passed' as const, majorityRule: 'simple' as const, secret: false, inText: true },
                { question: 'Separat?', counts: { ja: 2 }, result: 'passed' as const, majorityRule: 'simple' as const, secret: false },
              ],
            }
          : top,
      ),
    };
    await setup(of(p));
    const second = screen.getByRole('heading', { level: 3, name: /Haushalt 2027/ }).closest('li') as HTMLElement;
    const figures = within(second).getAllByRole('figure');
    expect(figures).toHaveLength(2);
    expect(figures[0]).toHaveTextContent('Im Text?');
    expect(figures[0].textContent?.replace(/\s+/g, '')).toContain('Ja4Nein1');
    expect(figures[1]).toHaveTextContent('Separat?');
    expect(second).not.toHaveTextContent('ja: 4');
    expect(second.querySelector('.callout')).toBeNull();
    const text = second.textContent ?? '';
    expect(text.indexOf('Vorher.')).toBeLessThan(text.indexOf('Im Text?'));
    expect(text.indexOf('Im Text?')).toBeLessThan(text.indexOf('Gäste stimmten mit.'));
    expect(text.indexOf('Gäste stimmten mit.')).toBeLessThan(text.indexOf('Nachher.'));
  });

  it('shows the free text of a meeting without agenda items, and no PDF without one', async () => {
    await setup(
      of(
        detailFixture({
          tops: [],
          markdown: 'Nur **Freitext**.',
          hasPdf: false,
          pdfSize: null,
          finalizedAt: null,
        }),
      ),
    );
    expect(screen.getByText('Freitext').tagName).toBe('STRONG');
    expect(screen.queryByRole('link', { name: /PDF/ })).toBeNull();
    expect(screen.queryByText(/finalisiert am/)).toBeNull();
  });

  /** The protocol text is in the gremium's language; it is marked when the UI shows another. */
  it('marks the protocol text with its language when it is not the UI language', async () => {
    await setup(of(detailFixture({ lang: 'en' })));
    const title = screen.getByRole('heading', { level: 1 });
    expect(title.getAttribute('lang')).toBe('en');
  });

  it('leaves the lang off when the protocol is in the UI language', async () => {
    await setup(of(detailFixture({ lang: 'de' })));
    expect(screen.getByRole('heading', { level: 1 }).hasAttribute('lang')).toBe(false);
  });

  it('loads the images of the text through the public protocol route', async () => {
    const img = '0b8f3c3e-4d6a-4f43-9a1e-2f0c1d2e3f40';
    const fixture = detailFixture();
    await setup(of(detailFixture({ tops: [], markdown: `![Plan](/api/media/images/${img})` })));
    expect(screen.getByRole('img', { name: 'Plan' })).toHaveAttribute(
      'src',
      `/api/public/protocols/${fixture.id}/images/${img}`,
    );
  });

  it('says when a protocol has no public text at all', async () => {
    await setup(of(detailFixture({ tops: [], markdown: null })));
    expect(screen.getByText(/keinen öffentlichen Text/)).toBeInTheDocument();
  });

  it('answers 404 with "not found" and a way back', async () => {
    await setup(throwError(() => new HttpErrorResponse({ status: 404 })));
    expect(screen.getByRole('heading', { name: 'Protokoll nicht gefunden' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Alle Protokolle/ })).toHaveAttribute('href', '/protocols');
  });

  it('reports another failure as an error', async () => {
    await setup(throwError(() => new HttpErrorResponse({ status: 503 })));
    expect(screen.getByRole('alert')).toHaveTextContent('nicht geladen');
  });

  it('treats a failure without a status as not found', async () => {
    await setup(throwError(() => new Error('x')));
    expect(screen.getByRole('heading', { name: 'Protokoll nicht gefunden' })).toBeInTheDocument();
  });
});
