import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { render, screen } from '@testing-library/angular';
import { ListDetailNav } from '@stupa-makers/ui-kit';
import userEvent from '@testing-library/user-event';
import { runAxe } from '../../../../testing/a11y';
import { PaneFormHeadComponent } from './pane-form-head.component';

describe('PaneFormHeadComponent', () => {
  it('shows the title, the subtitle and cancels', async () => {
    const closed = jest.fn();
    const { container } = await render(
      `<form aria-labelledby="f-t"><header class="ff__head" appPaneFormHead heading="Buchung bearbeiten" headingId="f-t" subtitle="Druckkosten" (closed)="closed()"></header></form>`,
      { imports: [PaneFormHeadComponent], componentProperties: { closed } },
    );
    expect(screen.getByRole('heading', { level: 2, name: 'Buchung bearbeiten' })).toHaveAttribute('id', 'f-t');
    expect(screen.getByText('Druckkosten')).toHaveClass('pfh__subtitle');
    expect(container.querySelector('header.ff__head')).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(closed).toHaveBeenCalledTimes(1);
    expect(await runAxe(container)).toHaveNoViolations();
  });

  it('shows no subtitle line without a subtitle', async () => {
    const { container } = await render(`<header appPaneFormHead heading="Neu"></header>`, {
      imports: [PaneFormHeadComponent],
    });
    expect(container.querySelector('.pfh__subtitle')).toBeNull();
  });

  it('docks in the bar of the one-view layout and gives the task back when it ends', async () => {
    const nav = new ListDetailNav();
    nav.active.set(true);
    const closed = jest.fn();
    const { container, fixture } = await render(
      `<header appPaneFormHead heading="Buchung hinzufügen" headingId="f-t" (closed)="closed()"></header>`,
      { imports: [PaneFormHeadComponent], componentProperties: { closed }, providers: [{ provide: ListDetailNav, useValue: nav }] },
    );
    expect(container.querySelector('header')).toHaveClass('pfh--docked');
    expect(screen.queryByRole('button', { name: 'Abbrechen' })).toBeNull();
    expect(screen.getByRole('heading', { level: 2, name: 'Buchung hinzufügen' })).toBeInTheDocument();
    const task = nav.task();
    expect(task).toMatchObject({ title: 'Buchung hinzufügen', cancelLabel: 'Abbrechen' });
    task?.cancel();
    expect(closed).toHaveBeenCalledTimes(1);
    nav.active.set(false);
    fixture.detectChanges();
    expect(nav.task()).toBeNull();
    expect(screen.getByRole('button', { name: 'Abbrechen' })).toBeInTheDocument();
    nav.active.set(true);
    fixture.detectChanges();
    expect(nav.task()).not.toBeNull();
    fixture.destroy();
    expect(nav.task()).toBeNull();
  });

  it('shows the icon of a new thing before the title', async () => {
    const { container } = await render(`<header appPaneFormHead icon="repeat" heading="Umschichtung buchen"></header>`, {
      imports: [PaneFormHeadComponent],
    });
    const icon = container.querySelector('app-icon.pfh__icon');
    expect(icon).toBeTruthy();
    expect(icon?.nextElementSibling?.textContent).toContain('Umschichtung buchen');
  });
});

/**
 * Spec 001890 and 003290: the bar of a form that takes the place of a detail is the bar of
 * "Antrag bearbeiten", and the glyph of the X ends at the side inset of the icon.
 */
describe('FormBar', () => {
  const read = (path: string): string => readFileSync(join(__dirname, path), 'utf8');

  it('ends the glyph of the X at the side inset', () => {
    const bar = read('../_form-bar.scss');
    expect(bar).toContain('$close-pad: calc((var(--control-height) - 20px) / 2);');
    expect(bar).toContain('padding-inline: $side calc(#{$side} - #{$close-pad});');
  });

  it('is the same bar for the pane forms and for "Antrag bearbeiten"', () => {
    expect(read('pane-form-head.component.scss')).toContain('@include fb.bar(fb.$corner);');
    const detail = read('../../../pages/applications/applications-detail.component.scss');
    expect(detail).toContain('@include fb.bar(var(--ad-bar-side, var(--ad-gutter)));');
    expect(detail).toMatch(/\.ad--split \.ad__editBar \{\s*--ad-gutter: var\(--space-6\);\s*--ad-bar-side: #\{fb\.\$corner\};/);
  });

  // Spec github.com/STUPA-MAKERS/ui-kit:003290: in a pane the icon stands as far from the side as from the top.
  it('puts the icon of the bar in the corner of a pane', () => {
    const bar = read('../_form-bar.scss');
    expect(bar).toContain('$corner: calc((#{$height} - #{$icon}) / 2);');
    expect(bar).toContain('min-height: $height;');
    expect(bar).toContain('gap: var(--space-3);');
  });
});
