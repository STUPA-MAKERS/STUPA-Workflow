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
  return { ...view, api, branding, component: view.fixture.componentInstance };
}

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

  it('shows the list without a heading (spec 003915)', async () => {
    await setup();
    expect(screen.getByText('*.example.org')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 2 })).toBeNull();
  });

  it('adds an entry in normal form, removes one and saves the list', async () => {
    const { api, fixture, branding } = await setup();
    expect(screen.getByRole('heading', { name: 'Link-Hosts' })).toBeInTheDocument();
    expect(screen.getByText('*.example.org')).toBeInTheDocument();
    const add = screen.getByRole('button', { name: 'Host hinzufügen' });
    expect(add).toBeDisabled();
    fireEvent.input(screen.getByRole('textbox', { name: 'Host' }), { target: { value: 'Wiki.Other.ORG' } });
    fixture.detectChanges();
    fireEvent.click(add);
    fixture.detectChanges();
    expect(screen.getByText('wiki.other.org')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Entfernen: *.example.org' }));
    fixture.detectChanges();
    expect(screen.queryByText('*.example.org')).toBeNull();
    fireEvent.click(saveButton());
    expect(api.putLinkHosts).toHaveBeenCalledWith({ hosts: ['wiki.other.org'] });
    expect(branding.setWebLinks).toHaveBeenCalledWith(true);
  });

  it('refuses an entry that is no host name or already in the list; Enter adds', async () => {
    const { fixture, component } = await setup();
    const field = screen.getByRole('textbox', { name: 'Host' });
    fireEvent.input(field, { target: { value: 'https://example.org' } });
    fixture.detectChanges();
    expect(screen.getByText('Kein Host-Name.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Host hinzufügen' })).toBeDisabled();
    fireEvent.input(field, { target: { value: '*.EXAMPLE.org' } });
    fixture.detectChanges();
    expect(screen.getByText('Dieser Host steht schon in der Liste.')).toBeInTheDocument();
    fireEvent.keyDown(field, { key: 'Enter' });
    expect(component['draft']().hosts).toEqual(['*.example.org']);
    fireEvent.input(field, { target: { value: 'b.example.net' } });
    fixture.detectChanges();
    fireEvent.keyDown(field, { key: 'Enter' });
    expect(component['draft']().hosts).toEqual(['*.example.org', 'b.example.net']);
  });

  it('discards the changes', async () => {
    const { fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Entfernen: *.example.org' }));
    fixture.detectChanges();
    expect(screen.queryByText('*.example.org')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    fixture.detectChanges();
    expect(screen.getByText('*.example.org')).toBeInTheDocument();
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
