import { of, throwError } from 'rxjs';
import { fireEvent, render, screen } from '@testing-library/angular';
import { AuthService } from '@core/auth/auth.service';
import { BrandingService } from '@core/branding/branding.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { AdminApiService } from '../admin-api.service';
import type { LinkHostsSettings } from '../admin.models';
import { LinkHostsComponent, hostEntry } from './link-hosts.component';
import { toastWith } from '../../../../testing/load-error';

function makeApi(initial: LinkHostsSettings = { hosts: ['*.example.org'] }) {
  return {
    getLinkHosts: jest.fn(() => of(initial)),
    putLinkHosts: jest.fn((b: LinkHostsSettings) => of(b)),
  };
}

async function setup(opts: { api?: Record<string, jest.Mock>; perms?: string[] } = {}) {
  const api = opts.api ?? makeApi();
  const perms = new Set(opts.perms ?? ['admin.link_hosts']);
  const branding = { setWebLinks: jest.fn() };
  const view = await render(LinkHostsComponent, {
    providers: [
      { provide: AdminApiService, useValue: api },
      { provide: AuthService, useValue: { can: (p: string) => perms.has(p) } },
      { provide: BrandingService, useValue: branding },
      { provide: ToastService, useFactory: () => toastWith({ success: jest.fn(), error: jest.fn() }) },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, api, branding };
}

const fields = (): HTMLInputElement[] => screen.queryAllByRole('textbox', { name: 'Host' }) as HTMLInputElement[];
const saveButton = (): HTMLButtonElement => screen.getByRole('button', { name: 'Speichern' });

describe('hostEntry (spec 003392)', () => {
  it('takes a host name or *. and a host name, nothing else', () => {
    expect(hostEntry(' Wiki.Example.ORG ')).toBe('wiki.example.org');
    expect(hostEntry('*.example.org')).toBe('*.example.org');
    expect(hostEntry('bücher.example.org')).toBe('xn--bcher-kva.example.org');
    for (const bad of ['https://example.org', 'example.org/x', 'example.org:443', '10.0.0.1', 'localhost', '*.', '', 'a*.example.org', '-a.example.org', 'example.123']) {
      expect(hostEntry(bad)).toBeNull();
    }
  });
});

describe('LinkHostsComponent (spec 003394)', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('adds and removes an entry and saves the list in normal form', async () => {
    const { api, fixture, branding } = await setup();
    expect(screen.getByRole('heading', { name: 'Link-Hosts' })).toBeInTheDocument();
    expect(fields().map((f) => f.value)).toEqual(['*.example.org']);
    fireEvent.click(screen.getByRole('button', { name: 'Host hinzufügen' }));
    fixture.detectChanges();
    fireEvent.input(fields()[1], { target: { value: 'Wiki.Other.ORG' } });
    fixture.detectChanges();
    fireEvent.click(screen.getByRole('button', { name: 'Entfernen: *.example.org' }));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fields().map((f) => f.value)).toEqual(['Wiki.Other.ORG']);
    fireEvent.click(saveButton());
    expect(api.putLinkHosts).toHaveBeenCalledWith({ hosts: ['wiki.other.org'] });
    expect(branding.setWebLinks).toHaveBeenCalledWith(true);
  });

  it('refuses a save while an entry is no host name or stands twice', async () => {
    const { fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Host hinzufügen' }));
    fixture.detectChanges();
    fireEvent.input(fields()[1], { target: { value: 'https://example.org' } });
    fixture.detectChanges();
    expect(screen.getByText('Kein Host-Name.')).toBeInTheDocument();
    expect(saveButton()).toBeDisabled();
    fireEvent.input(fields()[1], { target: { value: '*.EXAMPLE.org' } });
    fixture.detectChanges();
    expect(screen.getByText('Dieser Host steht schon in der Liste.')).toBeInTheDocument();
    expect(saveButton()).toBeDisabled();
  });

  it('discards the changes', async () => {
    const { fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Host hinzufügen' }));
    fixture.detectChanges();
    expect(fields()).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    fixture.detectChanges();
    expect(fields()).toHaveLength(1);
  });

  it('shows the missing right', async () => {
    await setup({ perms: [] });
    expect(screen.getByText(/fehlt das Recht, die Link-Hosts zu verwalten/)).toBeInTheDocument();
  });

  it('shows a load error', async () => {
    await setup({ api: { getLinkHosts: jest.fn(() => throwError(() => new Error('x'))), putLinkHosts: jest.fn() } });
    expect(screen.getByText('Die Link-Hosts konnten nicht geladen werden.')).toBeInTheDocument();
  });
});
