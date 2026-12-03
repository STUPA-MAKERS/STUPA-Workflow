import { provideTestStatuses } from '@core/api/statuses.service';
import { render, screen } from '@testing-library/angular';
import { of } from 'rxjs';
import { runAxe } from '../../../../testing/a11y';
import { BULK_DELETE_MAX, BulkActionsComponent, bulkActions } from './bulk-actions.component';

async function setup() {
  localStorage.setItem('ap.locale', 'de');
  const calls = { setStatus: jest.fn(() => of({})), remove: jest.fn(() => of(undefined)) };
  const view = await render(BulkActionsComponent, {
    inputs: { kind: 'order', calls },
    providers: [provideTestStatuses()],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  return { ...view, cmp, calls };
}

describe('BulkActionsComponent', () => {
  afterEach(() => localStorage.clear());

  /** (spec 003284): the two actions of the selection bar. */
  it('offers "Status setzen" and "Löschen"', () => {
    const t = (key: string) => key;
    expect(bulkActions(t as never).map((a) => a.key)).toEqual(['bulkStatus', 'bulkDelete']);
    expect(BULK_DELETE_MAX).toBe(5);
  });

  it('takes only its own keys and nothing without a selection', async () => {
    const { cmp } = await setup();
    expect(cmp.open('export', ['a'], 3)).toBe(false);
    expect(cmp.open('bulkStatus', undefined, 3)).toBe(true);
    expect(cmp.mode()).toBeNull();
  });

  it('shows the statuses of the list in the dialog', async () => {
    const { cmp, fixture } = await setup();
    cmp.open('bulkStatus', ['a'], 3);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(screen.getByRole('dialog', { name: 'Status setzen' })).toBeInTheDocument();
    expect(cmp.statusOptions().map((o: { value: string }) => o.value)).toContain('planned');
    cmp.close();
    expect(cmp.mode()).toBeNull();
  });

  // (spec github.com/STUPA-MAKERS/ui-kit:000493)
  it('has no axe violations in the status dialog', async () => {
    const { cmp, fixture } = await setup();
    cmp.open('bulkStatus', ['a'], 3);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(await runAxe(document.body)).toHaveNoViolations();
  });
});
