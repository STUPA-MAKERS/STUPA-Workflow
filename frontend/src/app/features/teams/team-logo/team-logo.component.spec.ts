import { fireEvent, render } from '@testing-library/angular';
import { TeamLogoComponent } from './team-logo.component';

describe('TeamLogoComponent', () => {
  it('shows the initials without a logo', async () => {
    const { container } = await render(TeamLogoComponent, { inputs: { name: 'Studierendenparlament' } });
    const host = container as HTMLElement;
    expect(host.querySelector('img')).toBeNull();
    expect(host.textContent?.trim()).toBe('ST');
    expect(host.getAttribute('aria-hidden')).toBe('true');
    expect(host.classList.contains('glo--lg')).toBe(false);
  });

  /** A new URL gets a new try. */
  it('shows the logo on white and falls back to the initials when it fails', async () => {
    const view = await render(TeamLogoComponent, {
      inputs: { name: 'Wahlausschuss', logoUrl: '/api/teams/g-1/logo', size: 'lg' },
    });
    const host = view.container as HTMLElement;
    const img = host.querySelector('img');
    expect(img?.getAttribute('src')).toBe('/api/teams/g-1/logo');
    expect(img?.getAttribute('alt')).toBe('');
    expect(host.classList.contains('glo--img')).toBe(true);
    expect(host.classList.contains('glo--lg')).toBe(true);

    fireEvent.error(img as HTMLImageElement);
    view.fixture.detectChanges();
    expect(host.querySelector('img')).toBeNull();
    expect(host.textContent?.trim()).toBe('WA');

    view.fixture.componentRef.setInput('logoUrl', '/api/teams/g-2/logo');
    view.fixture.detectChanges();
    expect(host.querySelector('img')?.getAttribute('src')).toBe('/api/teams/g-2/logo');
  });
});
