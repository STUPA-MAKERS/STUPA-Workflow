import { loadErrorToast, retryLoadError, toastWith } from '../../../../testing/load-error';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute } from '@angular/router';
import { render, screen, within, waitFor } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { NEVER, of, throwError } from 'rxjs';
import { USE_MOCK_API } from '@core/api/api.config';
import { BrandingService } from '@core/branding/branding.service';
import { CATALOG } from '@core/i18n/translations';
import { MEDIA, ToastService } from '@stupa-makers/ui-kit';
import { matchMediaQueries } from '../../../../testing/meeting-fixtures';
import { AdminApiService } from '../admin-api.service';
import type { Branding, SiteConfig } from '../admin.models';
import { accentContrastIssues } from '@core/theme/accent';
import { BrandingEditorComponent, type BrandingSection } from './branding-editor.component';

jest.mock('@core/theme/accent', () => {
  const actual = jest.requireActual<typeof import('@core/theme/accent')>('@core/theme/accent');
  return { ...actual, accentContrastIssues: jest.fn(actual.accentContrastIssues) };
});

/** The route of one of the two pages. */
function route(section: BrandingSection) {
  return { provide: ActivatedRoute, useValue: { snapshot: { data: { section } } } };
}

/** ngModel writes the branding into the fields after a tick. */
async function setup(section: BrandingSection = 'texts') {
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(BrandingEditorComponent, {
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: true },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      route(section),
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, toast };
}

/** The `meta` line of the header. The page shows no version. */
function metaLine(container: Element): string {
  return container.querySelector('.ph__meta')?.textContent?.replace(/\s+/g, ' ').trim() ?? '';
}

function emptyBranding(): Branding {
  return {
    logos: {},
    copyright: { de: '', en: '' },
    legalLinks: [],
    freetexts: {
      loginHint: { de: '', en: '' },
      welcome: { de: '', en: '' },
      support: { de: '', en: '' },
      emailFooter: { de: '', en: '' },
    },
  };
}

const STUB_CFG: SiteConfig = { version: 3, branding: emptyBranding() };

/** Each test gets a fresh branding, because the editor changes the object in place. */
async function setupWithStub(
  api: Partial<Record<keyof AdminApiService, jest.Mock>>,
  section: BrandingSection = 'branding',
) {
  const toast = { success: jest.fn(), error: jest.fn() };
  const fullApi = {
    getSiteConfig: jest.fn(() => of({ ...STUB_CFG, branding: emptyBranding() })),
    saveSiteConfig: jest.fn((b: Branding) => of({ version: 4, branding: b })),
    listConfigRevisions: jest.fn(() => of([])),
    getPdfAsset: jest.fn(() => of(null)),
    ...api,
  };
  const view = await render(BrandingEditorComponent, {
    providers: [
      { provide: AdminApiService, useValue: fullApi },
      { provide: ToastService, useFactory: () => toastWith(toast) },
      route(section),
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, toast, api: fullApi };
}

describe('BrandingEditorComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows the load error toast with a retry when the branding fails to load', async () => {
    let calls = 0;
    const getSiteConfig = jest.fn(() =>
      ++calls === 1 ? throwError(() => new Error('x')) : of({ ...STUB_CFG, branding: emptyBranding() }),
    );
    await setupWithStub({ getSiteConfig });
    expect(loadErrorToast()).toBe('Das Branding konnte nicht geladen werden.');
    expect(screen.queryByRole('textbox', { name: 'Voller Name (Browser-Tab)' })).toBeNull();
    retryLoadError();
    expect(await screen.findByRole('textbox', { name: 'Voller Name (Browser-Tab)' })).toBeInTheDocument();
  });

  it('shows the texts on the page "Texte" and nothing of the branding', async () => {
    const { container } = await setup('texts');
    expect(screen.getByRole('heading', { level: 1, name: 'Texte' })).toBeInTheDocument();
    expect(metaLine(container)).toBe('');
    expect(screen.getByRole('textbox', { name: 'Willkommenstext (DE)' })).toHaveValue('Willkommen bei STUPA Workflow.');
    expect(screen.queryByRole('textbox', { name: 'Voller Name (Browser-Tab)' })).toBeNull();
    expect(screen.queryByText('Vorschau', { selector: 'summary *' })).toBeNull();
    expect(container.querySelector('details')).toBeNull();
    // (spec github.com/STUPA-MAKERS/ui-kit:000672): the language picker stands in the page head.
    expect(container.querySelector('app-page-header app-content-lang-switch')).not.toBeNull();
    expect(container.querySelectorAll('app-content-lang-switch')).toHaveLength(1);
  });

  /** An empty slot shows the built-in logo and offers the file dialog. */
  it('shows the name, the accent, the switch and the logos on the page "Branding"', async () => {
    await setup('branding');
    expect(screen.getByRole('heading', { level: 1, name: 'Branding' })).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Voller Name (Browser-Tab)' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Akzentfarbe' })).toBeInTheDocument();
    expect(screen.queryByRole('textbox', { name: 'Willkommenstext (DE)' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Auswählen: Wortmarke' })).toBeInTheDocument();
    expect(screen.getAllByText('Standard').length).toBeGreaterThanOrEqual(2);
    expect(document.querySelector('app-content-lang-switch')).toBeNull();
  });

  it('shows the built-in logo of an empty slot in the colours of the theme', async () => {
    const { container } = await setupWithStub({});
    const imgs = Array.from(container.querySelectorAll<HTMLImageElement>('.br__thumb img')).map((i) => i.getAttribute('src'));
    expect(imgs).toEqual([expect.stringMatching(/^assets\/logos\/stupa-wordmark-(light|dark)\.svg$/), 'assets/logos/stupa-mark.svg', 'favicon.ico']);
  });

  it('shows the built-in texts muted as placeholders of the empty fields', async () => {
    await setupWithStub({}, 'texts');
    expect(screen.getByRole('textbox', { name: 'Copyright-Zeile (DE)' })).toHaveAttribute(
      'placeholder',
      'Eine Plattform des Studierendenparlaments',
    );
    await userEvent.click(screen.getByRole('button', { name: /^Sprache der Texte:/ }));
    await userEvent.click(screen.getByRole('option', { name: 'English' }));
    expect(screen.getByRole('textbox', { name: 'Copyright-Zeile (EN)' })).toHaveAttribute('placeholder', expect.stringMatching(/\S/));
  });

  it('falls back to the German built-in text while the other catalogue is missing', async () => {
    const { fixture } = await setupWithStub({}, 'texts');
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const { de, en } = CATALOG;
    CATALOG.en = {};
    try {
      c.lang.set('en');
      expect(c.copyrightDefault()).toBe('Eine Plattform des Studierendenparlaments');
      CATALOG.de = { ...CATALOG.de, 'app.title': undefined };
      expect(c.appNameDefault()).toBe('');
    } finally {
      CATALOG.en = en;
      CATALOG.de = de;
    }
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000635) */
  it('"Verwerfen" sets the fields back and hides with "Speichern"', async () => {
    const { api, fixture } = await setupWithStub({});
    const field = (): HTMLInputElement => screen.getByRole('textbox', { name: 'Kurzname (PWA)' });
    const before = field().value;
    await userEvent.type(field(), 'AP');
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(field().value).toBe(before);
    expect(api.saveSiteConfig).not.toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Verwerfen' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('saves at once, without a version line or a version list', async () => {
    const { api, container, toast } = await setupWithStub({});
    expect(metaLine(container)).toBe('');
    expect(container.querySelector('app-version-history')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    await userEvent.type(screen.getByRole('textbox', { name: 'Kurzname (PWA)' }), 'AP');
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.saveSiteConfig).toHaveBeenCalledWith(expect.objectContaining({ appShortName: 'AP' }));
    expect(toast.success).toHaveBeenCalled();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('save is a no-op without a branding', async () => {
    const { fixture, api } = await setupWithStub({ getSiteConfig: jest.fn(() => of({ ...STUB_CFG, branding: null as unknown as Branding })) });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.save();
    expect(api.saveSiteConfig).not.toHaveBeenCalled();
  });

  it('save toasts an error when the request fails and keeps the edits', async () => {
    const { fixture, toast } = await setupWithStub({
      saveSiteConfig: jest.fn(() => throwError(() => new Error('boom'))),
    });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.setAppName('appName', 'AStA');
    c.save();
    expect(toast.error).toHaveBeenCalledWith('Speichern fehlgeschlagen.');
    expect(c.dirty()).toBe(true);
  });

  describe('accent colour', () => {
    /** "Standard" goes back to the built-in accent. */
    it('previews a picked accent on the whole page and saves it', async () => {
      const { api, fixture } = await setupWithStub({});
      const brand = fixture.debugElement.injector.get(BrandingService);
      const preview = jest.spyOn(brand, 'previewAccent');
      const hex = screen.getByRole('textbox', { name: 'Farbwert' });
      expect(hex).toHaveValue('');
      expect(hex).toHaveAttribute('placeholder', '#72a384');
      await userEvent.type(hex, '#0075BF');
      expect(preview).toHaveBeenLastCalledWith('#0075bf');
      expect(document.documentElement.style.getPropertyValue('--c-accent')).toBe('#0075bf');
      await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
      expect(api.saveSiteConfig).toHaveBeenCalledWith(expect.objectContaining({ accentColor: '#0075bf' }));
      expect(brand.accentColor()).toBe('#0075bf');
      await userEvent.click(screen.getByRole('button', { name: 'Standard' }));
      fixture.detectChanges();
      expect(document.documentElement.style.getPropertyValue('--c-accent')).toBe('');
      brand.applyBranding(null);
    });

    /** Spec 000501: an accent whose palette misses 4.5:1 cannot be saved. */
    it('refuses an accent with a contrast issue', async () => {
      const issues = jest.mocked(accentContrastIssues);
      issues.mockImplementation(() => [{ token: '--c-on-accent', on: '#0075bf', ratio: 3 }]);
      try {
        const { api, fixture } = await setupWithStub({});
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const c = fixture.componentInstance as any;
        c.setAccent('#0075bf');
        fixture.detectChanges();
        expect(screen.getByRole('alert')).toHaveTextContent('Kontrast von 4,5:1');
        c.save();
        expect(api.saveSiteConfig).not.toHaveBeenCalled();
      } finally {
        issues.mockImplementation(jest.requireActual('@core/theme/accent').accentContrastIssues);
      }
    });

    it('takes the native colour picker and ignores a partial value', async () => {
      const { fixture, container } = await setupWithStub({});
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const c = fixture.componentInstance as any;
      const picker = container.querySelector<HTMLInputElement>('input[type="color"]')!;
      picker.value = '#ce1625';
      picker.dispatchEvent(new Event('input'));
      expect(c.draft().accentColor).toBe('#ce1625');
      c.setAccent('#ce16');
      expect(c.draft().accentColor).toBe('#ce1625');
      c.setAccent('#72A384');
      expect(c.draft().accentColor).toBeNull();
    });

    it('ends the preview when the page goes', async () => {
      const { fixture } = await setupWithStub({});
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const c = fixture.componentInstance as any;
      const brand = fixture.debugElement.injector.get(BrandingService);
      c.setAccent('#7a4bc2');
      const preview = jest.spyOn(brand, 'previewAccent');
      fixture.destroy();
      expect(preview).toHaveBeenCalledWith(undefined);
    });
  });

  /** The test types many keys, so the default 5 s is short on a busy runner. */
  it('edits the copyright, the legal links and the mail footer text', async () => {
    const { fixture, container } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(container.querySelector('.br__column')).toBeNull();
    expect(screen.queryByRole('button', { name: /Spalte/ })).toBeNull();
    expect(screen.getByRole('textbox', { name: 'E-Mail-Fußzeile (DE)' })).toHaveValue('Automatische Nachricht – nicht antworten.');
    await userEvent.click(screen.getByRole('button', { name: /^Sprache der Texte:/ }));
    await userEvent.click(screen.getByRole('option', { name: 'English' }));
    const label = screen.getAllByRole('textbox', { name: 'Bezeichnung (EN)' })[0];
    expect(label).toHaveValue('Imprint');
    await userEvent.clear(label);
    await userEvent.type(label, 'Legal');
    expect(c.draft().legalLinks[0].label.en).toBe('Legal');
    const before = c.draft().legalLinks.length;
    await userEvent.click(screen.getByRole('button', { name: 'Link hinzufügen' }));
    expect(c.draft().legalLinks).toHaveLength(before + 1);
    const urls = screen.getAllByRole('textbox', { name: 'URL' });
    await userEvent.type(urls[before], 'https://k.de');
    expect(c.draft().legalLinks[before].url).toBe('https://k.de');
    await userEvent.click(screen.getByRole('button', { name: /^Sprache der Texte:/ }));
    await userEvent.click(screen.getByRole('option', { name: 'Deutsch' }));
    const mail = screen.getByRole('textbox', { name: 'E-Mail-Fußzeile (DE)' });
    await userEvent.clear(mail);
    await userEvent.type(mail, 'Gruß');
    expect(c.draft().freetexts.emailFooter.de).toBe('Gruß');
  }, 15000);

  it('gives the legal links the same fields as every other text', async () => {
    const { fixture, container } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const lists = container.querySelectorAll('ul.br__links');
    expect(lists).toHaveLength(1);
    const row = lists[0].querySelector('li.br__link')!;
    const fields = row.querySelectorAll('label.br__area input.br__areaInput');
    expect(fields).toHaveLength(2);
    expect(fields[1]).toHaveAttribute('placeholder', 'https://');
    const legal = c.draft().legalLinks.length;
    await userEvent.click(within(lists[0] as HTMLElement).getAllByRole('button', { name: /^Link entfernen: / })[0]);
    expect(c.draft().legalLinks).toHaveLength(legal - 1);
  });

  /** The German text stays. */
  it('switches the text fields to English', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    await userEvent.click(screen.getByRole('button', { name: /^Sprache der Texte:/ }));
    await userEvent.click(screen.getByRole('option', { name: 'English' }));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(screen.getByRole('textbox', { name: 'Copyright-Zeile (EN)' })).toHaveValue('© Student body');
    const support = screen.getByRole('textbox', { name: 'Support-Hinweis (EN)' });
    await userEvent.clear(support);
    await userEvent.type(support, 'EN support');
    expect(c.draft().freetexts.support.en).toBe('EN support');
    expect(c.draft().freetexts.support.de).toBe('Bei Fragen: support@example.org');
    const label = screen.getAllByRole('textbox', { name: 'Bezeichnung (EN)' })[0];
    expect(label).toHaveValue('Imprint');
    await userEvent.click(screen.getByRole('button', { name: /^Sprache der Texte:/ }));
    await userEvent.click(screen.getByRole('option', { name: 'Deutsch' }));
    expect(c.lang()).toBe('de');
  });

  it('edits the app name', async () => {
    const { fixture } = await setup('branding');
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    await userEvent.type(screen.getByRole('textbox', { name: 'Kurzname (PWA)' }), 'AP');
    expect(c.draft().appShortName).toBe('AP');
    await userEvent.type(screen.getByRole('textbox', { name: 'Voller Name (Browser-Tab)' }), 'Plattform');
    expect(c.draft().appName).toBe('Plattform');
  });

  it('edits the legal links', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    await userEvent.click(screen.getByRole('button', { name: 'Link entfernen: Datenschutz' }));
    expect(c.draft().legalLinks.map((l: { url: string }) => l.url)).toEqual(['https://example.org/impressum']);
  });

  it('uploads a logo by the file dialog and shows its row', async () => {
    const { container } = await setup('branding');
    const inputs = container.querySelectorAll<HTMLInputElement>('input[type="file"]');
    const file = new File(['x'], 'logo.png', { type: 'image/png' });
    await userEvent.upload(inputs[1], file);
    await waitFor(() => expect(screen.getByText(/logo\.png ·/)).toBeInTheDocument());
    expect(screen.getByRole('button', { name: 'Datei ersetzen: Bildmarke' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Logo entfernen: Bildmarke' }));
    expect(screen.queryByText(/logo\.png ·/)).not.toBeInTheDocument();
  });

  /** A drop without a file changes nothing. */
  it('takes a dropped logo and marks the row while a file is over it', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const prevented = jest.fn();
    c.onDragOver('favicon', { preventDefault: prevented } as unknown as DragEvent);
    expect(c.dropSlot()).toBe('favicon');
    c.onDragLeave();
    expect(c.dropSlot()).toBeNull();
    const file = new File(['ico'], 'fav.ico', { type: 'image/x-icon' });
    c.onDrop('favicon', { preventDefault: prevented, dataTransfer: { files: [file] } } as unknown as DragEvent);
    await waitFor(() => expect(c.draft().logos.favicon?.filename).toBe('fav.ico'));
    expect(prevented).toHaveBeenCalledTimes(2);
    c.onDrop('wordmark', { preventDefault: prevented, dataTransfer: null } as unknown as DragEvent);
    expect(c.draft().logos.wordmark).toBeUndefined();
  });

  /** applyAccept is false, so the handler runs and its own guard rejects the type. */
  it('rejects a disallowed logo MIME type', async () => {
    const { toast, container } = await setup('branding');
    const input = container.querySelectorAll<HTMLInputElement>('input[type="file"]')[2];
    const bad = new File(['x'], 'evil.exe', { type: 'application/x-msdownload' });
    await userEvent.upload(input, bad, { applyAccept: false });
    expect(toast.error).toHaveBeenCalledWith('Dateityp nicht erlaubt.');
  });

  it('rejects an SVG logo upload (img-only contract, no inline-SVG XSS)', async () => {
    const { toast, container } = await setup('branding');
    const input = container.querySelectorAll<HTMLInputElement>('input[type="file"]')[1];
    const svg = new File(['<svg onload="alert(1)"/>'], 'logo.svg', { type: 'image/svg+xml' });
    await userEvent.upload(input, svg, { applyAccept: false });
    expect(toast.error).toHaveBeenCalledWith('Dateityp nicht erlaubt.');
  });

  it('blocks saving when a legal link uses a disallowed scheme', async () => {
    const { fixture, toast } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    c.addLegalLink();
    const links = c.draft().legalLinks;
    c.setUrl(links[links.length - 1], 'javascript:alert(1)');
    expect(c.linkErrors()).toContain('javascript:alert(1)');
    expect(c.isBadUrl('javascript:alert(1)')).toBe(true);
    fixture.detectChanges();
    expect(screen.getByRole('alert')).toHaveTextContent('javascript:alert(1)');
    expect(screen.getByRole('button', { name: 'Speichern' })).toBeDisabled();
    c.save();
    expect(toast.error).toHaveBeenCalledWith(
      'Unzulässige Link-URL — nur http(s):// oder mailto: erlaubt.',
    );
  });

  /**
   * A legal link with an empty URL is dropped, and the valid seed stays. An absent slot takes the
   * safe delete branch.
   */
  it('exercises footer/legal/logo mutators', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;

    c.setText(c.draft().copyright, 'Neu');
    expect(c.draft().copyright.de).toBe('Neu');

    // An extra language with an emptied text leaves the map.
    c.lang.set('fr');
    c.setText(c.draft().copyright, 'Nouveau');
    expect(c.draft().copyright.fr).toBe('Nouveau');
    c.setText(c.draft().copyright, '');
    expect('fr' in c.draft().copyright).toBe(false);
    c.lang.set('de');

    c.addLegalLink();
    expect(c.draft().legalLinks.length).toBeGreaterThan(0);
    c.removeLegalLink(c.draft().legalLinks.length - 1);

    c.removeLogo('wordmark');
    c.save();
    expect(c.saving()).toBe(false);
  });

  it('rejects an oversized logo file', async () => {
    const { fixture, toast } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const big = new File(['x'], 'big.png', { type: 'image/png' });
    Object.defineProperty(big, 'size', { value: 5 * 1024 * 1024 });
    c.onLogoSelected('imagemark', [big]);
    expect(toast.error).toHaveBeenCalledWith('Datei zu groß (max. 2 MB).');
  });

  it('onLogoSelected is a no-op when no file is picked', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const before = JSON.stringify(c.draft().logos);
    expect(() => c.onLogoSelected('imagemark', [])).not.toThrow();
    expect(JSON.stringify(c.draft().logos)).toBe(before);
  });

  it('reads an accepted logo via FileReader and stores it in the slot', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const file = new File(['raw'], 'mark.png', { type: 'image/png' });
    c.onLogoSelected('wordmark', [file]);
    await waitFor(() => expect(c.draft().logos.wordmark).toBeDefined());
    expect(c.draft().logos.wordmark.filename).toBe('mark.png');
    expect(c.draft().logos.wordmark.mime).toBe('image/png');
  });

  it('shows the default, uploads, resets and empties the PDF branding (spec 000891, 000892, 001005)', async () => {
    const builtin = { builtin: true, fileName: null, mime: null, size: null };
    const upload = { builtin: false, fileName: 'logo.svg', mime: 'image/svg+xml', size: 3 };
    const api = {
      getPdfAsset: jest.fn(() => of(builtin)),
      uploadPdfAsset: jest.fn(() => of(upload)),
      resetPdfAsset: jest.fn(() => of(builtin)),
      deletePdfAsset: jest.fn(() => of(undefined)),
    };
    const { toast, container, fixture } = await setupWithStub(api);
    expect(api.getPdfAsset).toHaveBeenCalledWith('logo');
    expect(api.getPdfAsset).toHaveBeenCalledWith('footer');
    expect(screen.getByText('PDF-Logo')).toBeInTheDocument();
    expect(screen.getByText('PDF-Footer-Grafik')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Standard wiederherstellen: PDF-Logo' })).toBeNull();
    const paper = (): (string | null)[] =>
      Array.from(container.querySelectorAll<HTMLImageElement>('.br__thumb--paper img')).map((i) => i.getAttribute('src'));
    expect(paper()).toEqual(['assets/logos/pdf-stupa.svg', 'assets/logos/pdf-skyline.svg']);
    const input = container.querySelectorAll<HTMLInputElement>('input[type="file"]')[3];
    expect(input.accept).toBe('image/png,image/jpeg,image/webp,image/svg+xml,application/pdf');
    await userEvent.upload(input, new File(['x'], 'logo.ico', { type: 'image/x-icon' }), { applyAccept: false });
    expect(toast.error).toHaveBeenCalledWith('Dateityp nicht erlaubt.');
    expect(api.uploadPdfAsset).not.toHaveBeenCalled();
    await userEvent.upload(input, new File(['<svg/>'], 'logo.svg', { type: 'image/svg+xml' }));
    fixture.detectChanges();
    expect(api.uploadPdfAsset).toHaveBeenCalledWith('logo', expect.any(File));
    expect(screen.getByText(/logo\.svg/)).toBeInTheDocument();
    expect(container.querySelector('.br__logos img[src^="data:image/svg"]')).toBeNull();
    expect(paper()).toEqual(['assets/logos/pdf-skyline.svg']);
    await userEvent.click(screen.getByRole('button', { name: 'Standard wiederherstellen: PDF-Logo' }));
    expect(api.resetPdfAsset).toHaveBeenCalledWith('logo');
    await userEvent.click(screen.getByRole('button', { name: 'Entfernen: PDF-Footer-Grafik' }));
    fixture.detectChanges();
    expect(api.deletePdfAsset).toHaveBeenCalledWith('footer');
    expect(screen.getByText('Keine Grafik')).toBeInTheDocument();
    expect(paper()).toEqual(['assets/logos/pdf-stupa.svg']);
    expect(screen.getByRole('button', { name: 'Auswählen: PDF-Footer-Grafik' })).toBeInTheDocument();
  });

  it('drops a file on a PDF branding row and keeps going when the read fails', async () => {
    const api = {
      getPdfAsset: jest.fn(() => throwError(() => new Error('x'))),
      uploadPdfAsset: jest.fn(() => throwError(() => new Error('x'))),
      resetPdfAsset: jest.fn(() => throwError(() => new Error('x'))),
      deletePdfAsset: jest.fn(() => throwError(() => new Error('x'))),
    };
    const { toast, fixture } = await setupWithStub(api);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(screen.getByText('Kein Logo')).toBeInTheDocument();
    const prevented = jest.fn();
    c.onPdfDragOver('footer', { preventDefault: prevented } as unknown as DragEvent);
    expect(c.pdfDrop()).toBe('footer');
    const big = new File([new Uint8Array(3 * 1024 * 1024)], 'big.pdf', { type: 'application/pdf' });
    c.onPdfDrop('footer', { preventDefault: prevented, dataTransfer: { files: [big] } } as unknown as DragEvent);
    expect(c.pdfDrop()).toBeNull();
    expect(api.uploadPdfAsset).not.toHaveBeenCalled();
    c.onPdfAssetSelected('logo', []);
    c.onPdfAssetSelected('logo', [new File(['%PDF'], 'a.pdf', { type: 'application/pdf' })]);
    c.resetPdfAsset('logo');
    c.removePdfAsset('footer');
    expect(toast.error).toHaveBeenCalledWith('Speichern fehlgeschlagen.');
  });

  it('creates a missing text map on first use', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    const d = c.draft();
    delete d.freetexts.support;
    const map = c.freetext(d, 'support');
    expect(map).toEqual({});
    expect(c.freetext(d, 'support')).toBe(map);
    expect(c.freetext(d, 'welcome')).toBe(d.freetexts.welcome);
  });

  it('has no apply info text (spec 001184)', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((fixture.componentInstance as any).freetexts).not.toContain('applyInfo');
  });

  describe('texts after the creation', () => {
    it('shows both fields with the built-in text as placeholder, as plain fields', async () => {
      const { fixture } = await setupWithStub({}, 'texts');
      await fixture.whenStable();
      fixture.detectChanges();
      expect(screen.getByRole('heading', { name: 'Texte nach dem Anlegen' })).toBeInTheDocument();
      const internal = screen.getByRole('textbox', { name: 'Intern: angemeldet mit Konto (DE)' });
      expect(internal).toHaveAttribute('placeholder', expect.stringMatching(/^Vielen Dank! Dein Antrag ist angelegt/));
      expect(screen.getByRole('textbox', { name: 'Extern: Gast mit E-Mail-Bestätigung (DE)' })).toHaveAttribute(
        'placeholder',
        expect.stringMatching(/persönlichen Link/),
      );
      expect(screen.queryByTestId('submitted-preview-external')).toBeNull();
      expect(screen.getByTestId('submitted-internal').classList).toContain('br__area');
    });

    it('writes the Markdown of the picked language into the draft', async () => {
      const { fixture, api } = await setupWithStub({}, 'texts');
      await fixture.whenStable();
      fixture.detectChanges();
      const internal = screen.getByRole('textbox', { name: 'Intern: angemeldet mit Konto (DE)' });
      await userEvent.type(internal, 'Danke **sehr** <b>x</b>');
      await userEvent.click(screen.getByRole('button', { name: /^Sprache der Texte:/ }));
    await userEvent.click(screen.getByRole('option', { name: 'English' }));
      const en = screen.getByRole('textbox', { name: 'Intern: angemeldet mit Konto (EN)' });
      expect(en).toHaveValue('');
      expect(en).toHaveAttribute('placeholder', expect.stringMatching(/^Thank you\. Your application is created/));
      await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
      const saved = api.saveSiteConfig.mock.calls[0][0] as Branding;
      expect(saved.freetexts.submittedInternal).toEqual({ de: 'Danke **sehr** <b>x</b>' });
      expect(saved.freetexts.submittedExternal).toEqual({});
    });

    /** Spec 000495: the statement of `/accessibility` is an admin text. */
    it('edits the accessibility statement per language', async () => {
      const { fixture, api } = await setupWithStub({}, 'texts');
      await fixture.whenStable();
      fixture.detectChanges();
      const field = screen.getByRole('textbox', { name: 'Text der Erklärung (Markdown) (DE)' });
      await userEvent.clear(field);
      await userEvent.type(field, 'Stand: teilweise');
      await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
      const saved = api.saveSiteConfig.mock.calls[0][0] as Branding;
      expect(saved.freetexts.accessibilityStatement?.['de']).toBe('Stand: teilweise');
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const c = fixture.componentInstance as any;
      delete c.draft().freetexts.accessibilityStatement;
      expect(c.statementMap(c.draft())).toEqual({});
    });

    it('keeps a map that the config already has', async () => {
      const { fixture } = await setup();
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const c = fixture.componentInstance as any;
      const d = c.draft();
      d.freetexts.submittedExternal = { de: 'x' };
      expect(c.submittedMap(d, 'external')).toBe(d.freetexts.submittedExternal);
      delete d.freetexts.submittedInternal;
      expect(c.submittedMap(d, 'internal')).toEqual({});
    });
  });

  it('slotLabel localises the logo slot', async () => {
    const { fixture } = await setup();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(typeof c.slotLabel('favicon')).toBe('string');
    expect(c.slotLabel('favicon').length).toBeGreaterThan(0);
  });

  it('shows the shape of the editor until the config arrives', async () => {
    await setupWithStub({ getSiteConfig: jest.fn(() => NEVER) });
    expect(screen.getByRole('status')).toHaveTextContent('Wird geladen …');
  });

  it('patch is a no-op without a draft', async () => {
    const { fixture } = await setupWithStub({ getSiteConfig: jest.fn(() => of({ ...STUB_CFG, branding: null as unknown as Branding })) });
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const c = fixture.componentInstance as any;
    expect(c.draft()).toBeNull();
    expect(() => c.addLegalLink()).not.toThrow();
    expect(c.draft()).toBeNull();
  });

  /** A config without the field counts as on. */
  it('switches the Gravatar images off and saves the switch with the draft', async () => {
    const { api } = await setupWithStub({});
    const sw = screen.getByRole('switch', { name: /Gravatar-Bilder zeigen/ });
    await waitFor(() => expect(sw).toHaveAttribute('aria-checked', 'true'));
    await userEvent.click(sw);
    await waitFor(() => expect(sw).toHaveAttribute('aria-checked', 'false'));
    await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(api.saveSiteConfig).toHaveBeenCalledWith(
      expect.objectContaining({ gravatarEnabled: false }),
    );
  });

  describe('on a phone', () => {
    let restore: () => void;
    beforeEach(() => (restore = matchMediaQueries(MEDIA.phone)));
    afterEach(() => restore());

    it('shows "Speichern" only for unsaved edits and no activate', async () => {
      const { api } = await setupWithStub({});
      expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
      expect(screen.queryByRole('button', { name: /aktivieren/ })).toBeNull();
      await userEvent.click(screen.getByRole('switch', { name: /Gravatar-Bilder zeigen/ }));
      await userEvent.click(screen.getByRole('button', { name: 'Speichern' }));
      expect(api.saveSiteConfig).toHaveBeenCalled();
      expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    });
  });
});
