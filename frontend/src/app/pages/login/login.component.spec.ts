import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { render, screen, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApiClient } from '@core/api/api-client.service';
import { AuthService } from '@core/auth/auth.service';
import { AltchaService } from '../../features/apply/altcha.service';
import { LoginComponent } from './login.component';

import { MEDIA } from '@stupa-makers/ui-kit';
import { matchMediaQueries } from '../../../testing/meeting-fixtures';

async function setup(request: jest.Mock = jest.fn(() => of(undefined)), query: Record<string, string> = {}) {
  localStorage.setItem('ap.locale', 'de');
  const auth = { login: jest.fn() };
  const view = await render(LoginComponent, {
    providers: [
      provideRouter([]),
      { provide: ApiClient, useValue: { requestEmailLogin: request } },
      { provide: AuthService, useValue: auth },
      { provide: AltchaService, useValue: { solve: jest.fn(() => Promise.resolve('sol')) } },
      { provide: ActivatedRoute, useValue: { snapshot: { queryParamMap: convertToParamMap(query) } } },
    ],
  });
  return { ...view, comp: view.fixture.componentInstance, auth, request };
}

/** F/public/public-pages/000589. */
describe('LoginComponent', () => {
  afterEach(() => localStorage.clear());

  it('offers the account login and the e-mail link, the account named by login.accountName', async () => {
    const { auth } = await setup();
    expect(screen.getByRole('heading', { level: 1, name: 'Anmelden' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Mit Konto' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Per E-Mail-Link' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /Mit SSO anmelden/ }));
    expect(auth.login).toHaveBeenCalledTimes(1);
    expect(auth.login).toHaveBeenCalledWith('/activity');
  });

  it('makes the tile of the account login one control, and the other tile keeps the form (spec 003499)', async () => {
    const { auth } = await setup();
    const [sso, mail] = Array.from(document.querySelectorAll<HTMLElement>('.lg__tiles > .lg__card'));
    expect(sso).toHaveClass('lg__card--link');
    const controls = within(sso).getAllByRole('button');
    expect(controls).toHaveLength(1);
    await userEvent.click(controls[0]);
    expect(auth.login).toHaveBeenCalledTimes(1);
    expect(mail).not.toHaveClass('lg__card--link');
    expect(within(mail).getByRole('textbox')).toBeInTheDocument();
    expect(within(mail).getByRole('button', { name: 'Link senden' })).toBeInTheDocument();
  });

  /** Spec 003499, github.com/STUPA-MAKERS/ui-kit:003493: the path names the page above a phone. */
  it('keeps the title only for a screen reader above a phone', async () => {
    await setup();
    expect(screen.getByRole('heading', { level: 1, name: 'Anmelden' })).toHaveClass('sr-only');
  });

  it('shows the title on a phone', async () => {
    const restore = matchMediaQueries(MEDIA.phone);
    try {
      await setup();
      expect(screen.getByRole('heading', { level: 1, name: 'Anmelden' })).not.toHaveClass('sr-only');
    } finally {
      restore();
    }
  });

  it('sends only a well-formed address with a solved ALTCHA', async () => {
    const { comp, request } = await setup();
    comp.email.set('kein-at');
    comp.altchaSolution.set('sol');
    comp.send();
    expect(request).not.toHaveBeenCalled();
    comp.email.set('lena@example.org');
    comp.altchaSolution.set(null);
    comp.send();
    expect(request).not.toHaveBeenCalled();
    comp.onAltchaUnavailable();
    comp.send();
    expect(request).toHaveBeenCalledWith({ email: 'lena@example.org', altcha: null });
  });

  it('shows the same confirmation for every answer 202 and goes back for another address', async () => {
    const { comp, fixture, request } = await setup();
    comp.email.set(' lena@example.org ');
    comp.onAltchaSolved('sol');
    comp.send();
    fixture.detectChanges();
    expect(request).toHaveBeenCalledWith({ email: 'lena@example.org', altcha: 'sol' });
    expect(screen.getByRole('heading', { name: 'Schau in dein Postfach' })).toBeInTheDocument();
    expect(screen.getByText(/lena@example\.org/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Andere Adresse eingeben' }));
    expect(comp.phase()).toBe('form');
    expect(comp.altchaSolution()).toBeNull();
  });

  it('names a failed request and asks for a new ALTCHA', async () => {
    const { comp, fixture } = await setup(jest.fn(() => throwError(() => ({ status: 429 }))));
    comp.email.set('lena@example.org');
    comp.onAltchaSolved('sol');
    comp.send();
    fixture.detectChanges();
    expect(comp.phase()).toBe('error');
    expect(comp.altchaSolution()).toBeNull();
    expect(screen.getByRole('alert')).toBeInTheDocument();
  });

  it('says why after an invalid link', async () => {
    await setup(undefined, { link: 'invalid' });
    expect(screen.getByText(/Dieser Link ist abgelaufen/)).toBeInTheDocument();
  });
});
