import { render, screen } from '@testing-library/angular';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { MOCK_MOLLIE } from '@core/api/mock-sales';
import { type MollieConnection, type MollieConnectionIn, SalesApiService } from '@core/api/sales.service';
import { AuthService } from '@core/auth/auth.service';
import { ToastService } from '@stupa-makers/ui-kit';
import { toastWith } from '../../../../testing/load-error';
import { BudgetTreeApi } from '../../budget/budget-tree.api';
import { node } from '../../budget/plan/budget-plan.fixtures';
import type { StoredCostCentre } from '../../budget/budget-tree.api';
import { NOT_IN_YEAR, SUCCESSOR, storedApi } from '../../../../testing/stored-cost-centres';
import { MollieComponent } from './mollie.component';

function makeApi(stored: MollieConnection = MOCK_MOLLIE) {
  return {
    getMollie: jest.fn(() => of({ ...stored })),
    putMollie: jest.fn((b: MollieConnectionIn) => of({ ...stored, ...b, tokenSet: stored.tokenSet || !!b.token })),
    testMollie: jest.fn(() => of({ ok: true, error: null as string | null, name: 'Studierendenschaft' as string | null })),
    mollieFailed: jest.fn(() => of({ items: [{ source: 'settlement', key: 'stl_1', error: 'no_actor', at: '2026-11-27T10:00:00Z' }] })),
  };
}

interface Page {
  act(key: string): void;
  save(): void;
  discard(): void;
  patch(change: Record<string, unknown>): void;
  groups(): { key: string; rows: { key: string; label?: string; disabled?: boolean; value?: unknown }[] }[];
  textsInvalid(): boolean;
  screenState(): { state: string };
  notice(): unknown;
}

async function setup(
  opts: { api?: ReturnType<typeof makeApi>; perms?: string[]; treeFails?: boolean; stored?: StoredCostCentre[] } = {},
) {
  localStorage.setItem('ap.locale', 'de');
  const api = opts.api ?? makeApi();
  const perms = new Set(opts.perms ?? ['org.admin.integration.manage', 'org.finance.booking.manage']);
  const toast = { success: jest.fn(), error: jest.fn() };
  const tree = jest.fn(() =>
    opts.treeFails ? throwError(() => new Error('x')) : of([node({ id: 'fees', name: 'Gebühren' })]),
  );
  const storedCostCentres = storedApi(opts.stored);
  const view = await render(MollieComponent, {
    providers: [
      provideRouter([]),
      { provide: SalesApiService, useValue: api },
      { provide: BudgetTreeApi, useValue: { tree, storedCostCentres } },
      { provide: AuthService, useValue: { can: (p: string) => perms.has(p) } },
      { provide: ToastService, useFactory: () => toastWith(toast) },
    ],
  });
  await view.fixture.whenStable();
  view.fixture.detectChanges();
  return { ...view, api, toast, tree, storedCostCentres, page: view.fixture.componentInstance as unknown as Page };
}

const status = (page: Page) => page.groups().find((g) => g.key === 'status')?.rows ?? [];

describe('MollieComponent', () => {
  it('shows the token field, both cost centres, the status and the failed bookings', async () => {
    const { page } = await setup();
    expect(screen.getByLabelText(/Neuer Zugriffstoken/)).toBeTruthy();
    expect(screen.getByText('Kostenstelle der Gebühren')).toBeTruthy();
    expect(screen.getByText('Kostenstelle ohne Veranstaltung')).toBeTruthy();
    expect(screen.getByText('stl_1')).toBeTruthy();
    expect(screen.getByText(/Niemand ist als Verknüpfer/)).toBeTruthy();
    expect(status(page).map((r) => r.key)).toEqual(['organization', 'readOk']);
    expect(status(page)[0].value).toBe('Studierendenschaft Hochschule Reutlingen');
  });

  it('saves a new token and the cost centres, and clears an empty pick', async () => {
    const { page, api } = await setup();
    page.patch({ token: 'live_x', feeBudgetId: 'fees', unassignedBudgetId: '' });
    page.save();
    expect(api.putMollie).toHaveBeenCalledWith({
      token: 'live_x',
      feeBudgetId: 'fees',
      unassignedBudgetId: null,
      textFees: 'Mollie-Gebühren {reference}', textUnassigned: null, textRefund: null, textChargeback: null,
    });
    page.patch({ feeBudgetId: '' });
    page.discard();
    page.save();
    expect(api.putMollie).toHaveBeenCalledTimes(1);
  });

  it('shows each part of the last read that failed and no time without a read', async () => {
    const readErrors = [
      { part: 'fees', cause: 'unauthorized' },
      { part: 'other', cause: 'status' },
    ];
    const { page } = await setup({
      api: makeApi({ ...MOCK_MOLLIE, organization: null, readOkAt: null, readErrors, tokenSet: false }),
    });
    expect(status(page).map((r) => [r.label, r.value])).toEqual([
      ['Organisation', '–'],
      ['Zuletzt gelesen', '–'],
      ['Fehler: Gebühren', 'Der Dienst lehnt den Token ab.'],
      ['Fehler: other', 'Der Dienst antwortet mit einem Fehler.'],
    ]);
    expect(page.groups().find((g) => g.key === 'actions')?.rows[0].disabled).toBe(true);
    expect(screen.getByLabelText(/^Zugriffstoken/)).toBeTruthy();
  });

  it('tests the connection and names the organization', async () => {
    const { page, toast, api } = await setup();
    page.act('test');
    expect(toast.success).toHaveBeenCalledWith('Die Verbindung zu Mollie steht: Studierendenschaft');
    page.act('other');
    expect(api.testMollie).toHaveBeenCalledTimes(1);
  });

  it('says when the failed bookings cannot be read', async () => {
    const api = makeApi();
    api.mollieFailed.mockReturnValueOnce(throwError(() => new Error('x')));
    const { page } = await setup({ api, treeFails: true });
    expect(page.notice()).toEqual({ kind: 'error', text: 'Die fehlgeschlagenen Buchungen konnten nicht geladen werden.' });
  });

  it('reads nothing without the right', async () => {
    const { page, api, tree } = await setup({ perms: [] });
    expect(page.screenState()).toEqual({ state: 'forbidden', message: 'Dir fehlt das Recht „Mollie verwalten“.' });
    expect(api.mollieFailed).not.toHaveBeenCalled();
    expect(tree).not.toHaveBeenCalled();
  });

  it('starts without cost centres', async () => {
    const api = makeApi({ ...MOCK_MOLLIE, feeBudgetId: 'fees', unassignedBudgetId: null });
    const { page } = await setup({ api });
    page.patch({ unassignedBudgetId: 'fees' });
    page.save();
    expect(api.putMollie).toHaveBeenCalledWith({
      feeBudgetId: 'fees',
      unassignedBudgetId: 'fees',
      textFees: 'Mollie-Gebühren {reference}', textUnassigned: null, textRefund: null, textChargeback: null,
    });
  });

  it('saves the booking texts and refuses an unknown placeholder (spec 003243)', async () => {
    const { page, api } = await setup();
    expect(screen.getByLabelText('Text der Rückbuchung')).toBeTruthy();
    page.patch({ textChargeback: '{betrag}' });
    expect(page.textsInvalid()).toBe(true);
    page.save();
    expect(api.putMollie).not.toHaveBeenCalled();
    page.patch({ textChargeback: 'Rückbuchung {id}' });
    page.save();
    expect(api.putMollie).toHaveBeenCalledWith(expect.objectContaining({ textChargeback: 'Rückbuchung {id}' }));
  });

  it('shows the cost centres read-only without org.finance.booking.manage (spec 003251)', async () => {
    const api = makeApi({
      ...MOCK_MOLLIE,
      feeBudgetId: 'fees',
      feeBudgetName: 'Gebühren',
      unassignedBudgetId: null,
      unassignedBudgetName: null,
    });
    const { page, tree } = await setup({ api, perms: ['org.admin.integration.manage'] });
    const rows = page.groups().find((g) => g.key === 'budgetsRead')?.rows ?? [];
    expect(rows.map((r) => [r.key, r.value])).toEqual([
      ['feeBudget', 'Gebühren'],
      ['unassignedBudget', 'Keine'],
    ]);
    expect(page.groups().some((g) => g.key === 'budgets')).toBe(false);
    expect(screen.getByText('Gebühren')).toBeTruthy();
    expect(tree).not.toHaveBeenCalled();
    page.patch({ textFees: 'Kosten' });
    page.save();
    expect(api.putMollie).toHaveBeenCalledWith(expect.objectContaining({ feeBudgetId: 'fees', unassignedBudgetId: null }));
  });

  /** (spec 003287): the hint of each stored cost centre in the fiscal year of today. */
  it('shows the successor of a cost centre and says when one does not apply', async () => {
    const { storedCostCentres } = await setup({
      api: makeApi({ ...MOCK_MOLLIE, feeBudgetId: 'fees', unassignedBudgetId: 'old' }),
      stored: [SUCCESSOR('fees'), NOT_IN_YEAR('old')],
    });
    expect(storedCostCentres).toHaveBeenCalledWith(['fees', 'old']);
    expect(screen.getByText('Gilt im Haushaltsjahr 2027 als 2.1 Einnahmen')).toBeTruthy();
    expect(screen.getByRole('alert').textContent).toContain('Gilt im Haushaltsjahr 2027 nicht');
  });

  it('shows no hint for a cost centre that applies as it is', async () => {
    await setup({ api: makeApi({ ...MOCK_MOLLIE, feeBudgetId: 'fees' }) });
    expect(screen.queryByText(/Gilt im Haushaltsjahr/)).toBeNull();
  });

  it('reads no hint without org.finance.booking.manage', async () => {
    const { storedCostCentres } = await setup({ perms: ['org.admin.integration.manage'] });
    expect(storedCostCentres).not.toHaveBeenCalled();
  });
});
