import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { render } from '@testing-library/angular';
import { RowChevronComponent } from './row-chevron.component';
import { runAxe } from '../../../../testing/a11y';

describe('RowChevronComponent', () => {
  it('is a decorative right arrow, 17px by default', async () => {
    const { container } = await render(`<app-row-chevron />`, { imports: [RowChevronComponent] });
    const icon = container.querySelector('app-row-chevron app-icon') as HTMLElement;
    expect(icon.style.getPropertyValue('--icon-size')).toBe('17px');
    expect(container.querySelector('app-row-chevron')?.textContent?.trim()).toBe('');
  });

  it('takes another size', async () => {
    const { container } = await render(`<app-row-chevron [size]="16" />`, {
      imports: [RowChevronComponent],
    });
    expect(
      (container.querySelector('app-icon') as HTMLElement).style.getPropertyValue('--icon-size'),
    ).toBe('16px');
  });

  it('is quiet and pulls into the end padding of the row', () => {
    const scss = readFileSync(join(__dirname, 'row-chevron.component.scss'), 'utf8');
    expect(scss).toContain('margin-inline-end: calc(-1 * var(--space-2))');
    expect(scss).toContain('color: var(--color-text-muted)');
  });

  it('points down for a row that opens in place and turns while it is open (spec github.com/STUPA-MAKERS/ui-kit:001962)', async () => {
    const { container, rerender } = await render(`<app-row-chevron [open]="open" />`, {
      imports: [RowChevronComponent],
      componentProperties: { open: false },
    });
    const host = container.querySelector('app-row-chevron') as HTMLElement;
    expect(host.querySelector('svg')).toHaveAttribute('data-icon', 'down');
    expect(host).toHaveClass('rch--expand');
    expect(host).not.toHaveClass('rch--open');
    await rerender({ componentProperties: { open: true } });
    expect(host).toHaveClass('rch--open');
    const scss = readFileSync(join(__dirname, 'row-chevron.component.scss'), 'utf8');
    expect(scss).toMatch(/:host\(\.rch--open\) \{\s*transform: rotate\(180deg\);/);
  });

  /** (spec github.com/STUPA-MAKERS/ui-kit:000493) */
  it('has no axe violations', async () => {
    const { container } = await render(`<app-row-chevron />`, { imports: [RowChevronComponent] });
    expect(await runAxe(container)).toHaveNoViolations();
  });
});
