import { of, throwError } from 'rxjs';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { AdminApiService } from '../admin-api.service';
import type { HelpSettings } from '../admin.models';
import { HelpComponent, isHttpUrl, isReportUrl } from './help.component';
import { toastWith } from '../../../../testing/load-error';

const STORED: HelpSettings = { wikiUrl: 'https://wiki.example.org/handbuch', reportUrl: '' };

function makeApi(initial: HelpSettings = STORED) {
  return {
    getHelp: jest.fn(() => of(initial)),
    putHelp: jest.fn((b: HelpSettings) => of(b)),
  };
}

async function setup(opts: { api?: ReturnType<typeof makeApi> | Record<string, jest.Mock>; perms?: string[] } = {}) {
  const api = opts.api ?? makeApi();
  const perms = new Set(opts.perms ?? ['org.admin.site.manage']);
  const toast = { success: jest.fn(), error: jest.fn() };
  const view = await render(HelpComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: { can: (p: string) => perms.has(p) } },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, api, toast };
}

const wikiField = (): HTMLInputElement => screen.getByLabelText(/Adresse des Handbuchs/);
const reportField = (): HTMLInputElement => screen.getByLabelText('Adresse für Problem melden');
const saveButton = (): HTMLButtonElement => screen.getByRole('button', { name: 'Speichern' });

describe('isReportUrl (spec 003280)', () => {
  it('takes an empty value, http(s) and mailto:, nothing else', () => {
    expect(isReportUrl('')).toBe(true);
    expect(isReportUrl('  ')).toBe(true);
    expect(isReportUrl('https://forms.example.org/problem')).toBe(true);
    expect(isReportUrl('http://x.example')).toBe(true);
    expect(isReportUrl('mailto:it@example.org')).toBe(true);
    expect(isReportUrl('javascript:alert(1)')).toBe(false);
    expect(isReportUrl('forms.example.org')).toBe(false);
    expect(isReportUrl('mailto:')).toBe(false);
    expect(isHttpUrl('mailto:it@example.org')).toBe(false);
  });
});

describe('HelpComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('shows the stored addresses, the report address below the handbook', async () => {
    const { api } = await setup({ api: makeApi({ ...STORED, reportUrl: 'mailto:it@example.org' }) });
    expect(api.getHelp).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('heading', { name: 'Hilfe' })).toBeInTheDocument();
    expect(wikiField().value).toBe(STORED.wikiUrl);
    expect(reportField().value).toBe('mailto:it@example.org');
    expect(wikiField().compareDocumentPosition(reportField()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('saves a report address', async () => {
    const { api, toast } = await setup();
    await userEvent.type(reportField(), ' https://forms.example.org/problem ');
    await userEvent.click(saveButton());
    expect(api.putHelp).toHaveBeenCalledWith({
      wikiUrl: STORED.wikiUrl,
      reportUrl: 'https://forms.example.org/problem',
    });
    expect(toast.success).toHaveBeenCalled();
  });

  it('refuses an address that is not http(s) or mailto:', async () => {
    const { api } = await setup();
    await userEvent.type(reportField(), 'javascript:alert(1)');
    expect(screen.getByText('Bitte eine Adresse mit http://, https:// oder mailto: eingeben.')).toBeInTheDocument();
    expect(saveButton()).toBeDisabled();
    await userEvent.clear(wikiField());
    expect(screen.getByText('Bitte eine Adresse mit http:// oder https:// eingeben.')).toBeInTheDocument();
    expect(api.putHelp).not.toHaveBeenCalled();
  });

  it('puts the stored values back on "Verwerfen"', async () => {
    const { fixture } = await setup();
    await userEvent.type(reportField(), 'mailto:x@example.org');
    await userEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(reportField().value).toBe('');
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
  });

  it('shows no form without org.admin.site.manage', async () => {
    const { api } = await setup({ perms: [] });
    expect(api.getHelp).not.toHaveBeenCalled();
    expect(screen.queryByLabelText('Adresse für Problem melden')).toBeNull();
    expect(screen.getByText('Für diese Einstellungen fehlt das Recht, die Website zu verwalten.')).toBeInTheDocument();
  });

  it('offers a retry when the read fails', async () => {
    const api = { getHelp: jest.fn(() => throwError(() => new Error('x'))), putHelp: jest.fn() };
    await setup({ api });
    expect(screen.getByText('Die Einstellungen konnten nicht geladen werden.')).toBeInTheDocument();
  });
});
