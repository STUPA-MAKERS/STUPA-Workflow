import { readdirSync, readFileSync } from 'node:fs';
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
    expect(screen.getByText('Druckkosten')).toHaveClass('form-head__subtitle');
    expect(container.querySelector('header.ff__head')).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(closed).toHaveBeenCalledTimes(1);
    expect(await runAxe(container)).toHaveNoViolations();
  });

  it('shows no subtitle line without a subtitle', async () => {
    const { container } = await render(`<header appPaneFormHead heading="Neu"></header>`, {
      imports: [PaneFormHeadComponent],
    });
    expect(container.querySelector('.form-head__subtitle')).toBeNull();
  });

  it('docks in the bar of the one-view layout and gives the task back when it ends', async () => {
    const nav = new ListDetailNav();
    nav.active.set(true);
    const closed = jest.fn();
    const { container, fixture } = await render(
      `<header appPaneFormHead heading="Buchung hinzufügen" headingId="f-t" (closed)="closed()"></header>`,
      { imports: [PaneFormHeadComponent], componentProperties: { closed }, providers: [{ provide: ListDetailNav, useValue: nav }] },
    );
    expect(container.querySelector('app-form-head')).toHaveClass('form-head--docked');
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
    const icon = container.querySelector('app-icon.form-head__icon');
    expect(icon).toBeTruthy();
    expect(icon?.nextElementSibling?.textContent).toContain('Umschichtung buchen');
  });
});

/**
 * Spec github.com/STUPA-MAKERS/ui-kit:003291: every form head is the kit component
 * `app-form-head`; no page draws a form head of its own.
 */
describe('FormHead', () => {
  const read = (path: string): string => readFileSync(join(__dirname, path), 'utf8');
  const app = join(__dirname, '../../..');

  const files = (dir: string): string[] =>
    readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
      e.isDirectory() ? files(join(dir, e.name)) : [join(dir, e.name)],
    );

  it('is the kit head in the pane forms and in "Antrag bearbeiten"', () => {
    expect(read('pane-form-head.component.html')).toContain('<app-form-head');
    expect(read('../../../pages/applications/applications-detail.component.html')).toMatch(
      /<app-form-head\s+class="ad__editBar"/,
    );
  });

  it('has no copy of the form head bar in the app', () => {
    const own = files(app)
      .filter((f) => f.endsWith('.scss'))
      .filter((f) => /@use '[^']*form-bar'|\.pfh__|fb\.bar\(/.test(readFileSync(f, 'utf8')));
    expect(own).toEqual([]);
  });
});
