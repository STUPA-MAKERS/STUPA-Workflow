import { NEVER, of, throwError } from 'rxjs';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { type NextcloudAccount, NextcloudService } from '@core/api/nextcloud.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { createLocationMock, provideLocationMock } from '../../../testing/location-mock';
import { runAxe } from '../../../testing/a11y';
import { AccountNextcloudComponent } from './nextcloud.component';

const ACCOUNTS: NextcloudAccount[] = [
  { cloudKey: 'stupa', cloudName: 'StuPa-Cloud', cloudUrl: 'https://cloud.example.org', linked: true, userId: 'bea', displayName: 'Bea', reconnect: false },
  { cloudKey: 'asta', cloudName: 'AStA-Cloud', cloudUrl: 'https://asta.example.org', linked: false, userId: null, displayName: null, reconnect: false },
  { cloudKey: 'hs', cloudName: 'Hochschul-Cloud', cloudUrl: 'https://hs.example.org', linked: true, userId: 'bea', displayName: null, reconnect: true },
];

async function setup(opts: { rows?: NextcloudAccount[]; fail?: boolean } = {}) {
  const api = {
    load: jest.fn(() => (opts.fail ? throwError(() => new Error('x')) : of(opts.rows ?? ACCOUNTS))),
    connect: jest.fn(() => of('https://cloud.example.org/index.php/apps/oauth2/authorize?x=1')),
    unlink: jest.fn(() => of(undefined)),
  };
  const location = createLocationMock();
  const view = await render(AccountNextcloudComponent, {
    providers: [
      provideRouter([]),
      provideLocationMock(location),
      { provide: NextcloudService, useValue: api },
      { provide: ToastService, useValue: { show: jest.fn(() => 1), dismiss: jest.fn() } },
    ],
  });
  return { ...view, api, location };
}

describe('AccountNextcloudComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  it('lists each cloud with its account and the button that fits (spec 003254)', async () => {
    await setup();
    const rows = screen.getAllByRole('listitem');
    expect(rows).toHaveLength(3);
    expect(within(rows[0]).getByRole('link', { name: 'StuPa-Cloud' })).toHaveAttribute('href', 'https://cloud.example.org');
    expect(within(rows[0]).getByText('Verbunden als Bea')).toBeInTheDocument();
    expect(within(rows[0]).getByRole('button', { name: 'Trennen: StuPa-Cloud' })).toBeInTheDocument();
    expect(within(rows[1]).getByText('Nicht verbunden')).toBeInTheDocument();
    expect(within(rows[1]).getByRole('button', { name: 'Verbinden: AStA-Cloud' })).toBeInTheDocument();
    expect(within(rows[2]).getByText('Verbindung abgelaufen')).toBeInTheDocument();
    expect(within(rows[2]).getByRole('button', { name: 'Neu verbinden: Hochschul-Cloud' })).toBeInTheDocument();
  });

  it('goes to the consent page of the cloud on "Verbinden"', async () => {
    const { api, location } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Verbinden: AStA-Cloud' }));
    expect(api.connect).toHaveBeenCalledWith('asta');
    expect(location.assign).toHaveBeenCalledWith('https://cloud.example.org/index.php/apps/oauth2/authorize?x=1');
  });

  it('unlinks on "Trennen" and loads the list again', async () => {
    const { api } = await setup();
    await userEvent.click(screen.getByRole('button', { name: 'Trennen: StuPa-Cloud' }));
    expect(api.unlink).toHaveBeenCalledWith('stupa');
    expect(api.load).toHaveBeenCalledTimes(2);
  });

  it('says when a connect or an unlink fails', async () => {
    const { api } = await setup();
    api.connect.mockReturnValue(throwError(() => new Error('x')));
    await userEvent.click(screen.getByRole('button', { name: 'Verbinden: AStA-Cloud' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Die Verbindung konnte nicht gestartet werden.');
    api.unlink.mockReturnValue(throwError(() => new Error('x')));
    await userEvent.click(screen.getByRole('button', { name: 'Trennen: StuPa-Cloud' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Das Konto konnte nicht getrennt werden.');
  });

  it('shows the empty state without a cloud', async () => {
    await setup({ rows: [] });
    expect(screen.getByText('Keine Nextcloud eingerichtet')).toBeInTheDocument();
  });

  it('shows an error when the list fails', async () => {
    await setup({ fail: true });
    expect(screen.getByText('Die Clouds konnten nicht geladen werden.')).toBeInTheDocument();
  });

  it('names the account by its user id, or by nothing, without a display name', async () => {
    await setup({
      rows: [
        { ...ACCOUNTS[0], displayName: null },
        { ...ACCOUNTS[0], cloudKey: 'zwei', cloudName: 'Zweite Cloud', displayName: null, userId: null },
      ],
    });
    const rows = screen.getAllByRole('listitem');
    expect(within(rows[0]).getByText('Verbunden als bea')).toBeInTheDocument();
    expect(within(rows[1]).getByText(/^Verbunden als\s*$/)).toBeInTheDocument();
  });

  it('starts one action at a time', async () => {
    const { api } = await setup();
    api.connect.mockReturnValue(NEVER);
    await userEvent.click(screen.getByRole('button', { name: 'Verbinden: AStA-Cloud' }));
    await userEvent.click(screen.getByRole('button', { name: 'Neu verbinden: Hochschul-Cloud' }));
    await userEvent.click(screen.getByRole('button', { name: 'Trennen: StuPa-Cloud' }));
    expect(api.connect).toHaveBeenCalledTimes(1);
    expect(api.unlink).not.toHaveBeenCalled();
  });

  it('loads the list again on the retry of the error state', async () => {
    const { api, fixture } = await setup({ fail: true });
    const failed = fixture.componentInstance.screenState();
    expect(failed.state).toBe('error');
    api.load.mockReturnValue(of(ACCOUNTS));
    if (failed.state === 'error') failed.retry?.();
    fixture.detectChanges();
    expect(api.load).toHaveBeenCalledTimes(2);
    expect(fixture.componentInstance.screenState().state).toBe('ready');
  });

  it('has no axe violations', async () => {
    const { container } = await setup();
    expect(await runAxe(container)).toHaveNoViolations();
  });
});

describe('AccountNextcloudComponent callback', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));

  async function back(query: string) {
    const api = {
      load: jest.fn(() => of(ACCOUNTS)),
      connect: jest.fn(),
      unlink: jest.fn(),
    };
    const toast = { show: jest.fn() };
    const view = await render(AccountNextcloudComponent, {
      providers: [
        provideLocationMock(createLocationMock()),
        { provide: NextcloudService, useValue: api },
        { provide: ToastService, useValue: toast },
      ],
      routes: [{ path: 'account/nextcloud', component: AccountNextcloudComponent }],
      initialRoute: `/account/nextcloud?${query}`,
    });
    return { ...view, toast };
  }

  it('names the linked cloud and takes the query off the address', async () => {
    const { toast } = await back('linked=stupa');
    const router = TestBed.inject(Router);
    expect(toast.show).toHaveBeenCalledWith('Mit StuPa-Cloud verbunden', 'success');
    await new Promise((r) => setTimeout(r));
    expect(router.url).toBe('/account/nextcloud');
  });

  it('names a refused connection and an old or wrong state', async () => {
    await back('error=refused&cloud=asta');
    expect(screen.getAllByRole('alert')[0]).toHaveTextContent('AStA-Cloud hat die Verbindung abgelehnt.');
  });

  it('names a refused cloud that the list does not hold by its key', async () => {
    await back('error=refused&cloud=fremd');
    expect(screen.getAllByRole('alert')[0]).toHaveTextContent('fremd hat die Verbindung abgelehnt.');
  });

  it('names an old or wrong state', async () => {
    await back('error=state');
    expect(screen.getAllByRole('alert')[0]).toHaveTextContent('Die Verbindung wurde nicht hergestellt.');
  });
});
