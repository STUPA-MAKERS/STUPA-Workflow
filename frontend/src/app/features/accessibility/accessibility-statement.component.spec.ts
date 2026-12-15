import { signal } from '@angular/core';
import { render, screen } from '@testing-library/angular';
import type { I18nMap } from '@core/api/models';
import { BrandingService } from '@core/branding/branding.service';
import { runAxe } from '../../../testing/a11y';
import { AccessibilityStatementComponent } from './accessibility-statement.component';

const REPORT = 'https://forms.example.org/barriere';

async function setup(statement: I18nMap | undefined, loaded = true, reportUrl = REPORT) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(AccessibilityStatementComponent, {
    providers: [
      {
        provide: BrandingService,
        useValue: {
          loaded: signal(loaded),
          freetexts: signal({ accessibilityStatement: statement }),
          reportUrl: signal(reportUrl),
        },
      },
    ],
  });
  return view;
}

describe('AccessibilityStatementComponent', () => {
  afterEach(() => localStorage.clear());

  /** Spec 000495: the admin text, its `##` headings as h2 below the page h1. */
  it('shows the statement of the page language with its headings', async () => {
    const { container } = await setup({
      de: '## Stand der Vereinbarkeit\n\nDiese Plattform ist **teilweise vereinbar**.',
      en: '## Compliance status',
    });
    expect(screen.getByRole('heading', { level: 1, name: 'Erklärung zur Barrierefreiheit' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: 'Stand der Vereinbarkeit' })).toBeInTheDocument();
    expect(screen.getByText('teilweise vereinbar').tagName).toBe('STRONG');
    expect(await runAxe(container)).toHaveNoViolations();
  });

  /** Spec 003281: "Barriere melden" links to the address of "Problem melden". */
  it('links to the report address', async () => {
    await setup({ de: 'Text' });
    const link = screen.getByRole('link', { name: 'Barriere melden' });
    expect(link).toHaveAttribute('href', REPORT);
    expect(link).toHaveAttribute('target', '_blank');
  });

  it('opens a mailto: address in the same tab', async () => {
    await setup({ de: 'Text' }, true, 'mailto:it@example.org');
    const link = screen.getByRole('link', { name: 'Barriere melden' });
    expect(link).toHaveAttribute('href', 'mailto:it@example.org');
    expect(link).not.toHaveAttribute('target');
  });

  it('says so when the statement is empty', async () => {
    await setup({ de: '  ' });
    expect(screen.getByText('Die Erklärung ist noch nicht ausgefüllt.')).toBeInTheDocument();
  });

  it('shows a skeleton until the config loaded', async () => {
    const { container } = await setup(undefined, false);
    expect(container.querySelector('app-skeleton')).not.toBeNull();
    expect(screen.queryByText('Die Erklärung ist noch nicht ausgefüllt.')).toBeNull();
  });

  /** Spec 003281: without an address the section does not show. */
  it('shows no report section without an address', async () => {
    await setup({ de: 'Text' }, true, '');
    expect(screen.queryByRole('link', { name: 'Barriere melden' })).toBeNull();
    expect(screen.queryByRole('heading', { name: 'Barriere melden' })).toBeNull();
  });
});
