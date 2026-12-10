import { render } from '@testing-library/angular';
import { of, throwError } from 'rxjs';
import { OrdersApiService } from '@core/api/orders.service';
import { order } from '../../../testing/order-fixtures';
import { BudgetTreeApi } from '../budget/budget-tree.api';
import { OrderInvoiceDialogComponent } from './order-invoice-dialog.component';

async function setup() {
  localStorage.setItem('ap.locale', 'de');
  const api = { setInvoice: jest.fn(() => of(order({ invoiceId: 'i-1' }))) };
  const budget = { listInvoicesPaged: jest.fn(() => of({ items: [], total: 0 })) };
  const view = await render(OrderInvoiceDialogComponent, {
    providers: [
      { provide: OrdersApiService, useValue: api },
      { provide: BudgetTreeApi, useValue: budget },
    ],
  });
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const cmp = view.fixture.componentInstance as any;
  return { cmp, api, budget };
}

describe('OrderInvoiceDialogComponent', () => {
  it('closes without a link and takes one link at a time', async () => {
    const { cmp, api } = await setup();
    cmp.link('i-1');
    expect(api.setInvoice).not.toHaveBeenCalled();
    cmp.start(order({ id: 'o-1', invoiceId: null }));
    cmp.close(true);
    expect(cmp.order()).not.toBeNull();
    cmp.close(false);
    expect(cmp.order()).toBeNull();
    cmp.start(order({ id: 'o-1' }));
    cmp.busy.set(true);
    cmp.link('i-1');
    expect(api.setInvoice).not.toHaveBeenCalled();
  });

  it('emits the saved Bestellung or the failure', async () => {
    const { cmp, api } = await setup();
    const saved = jest.fn();
    const failed = jest.fn();
    cmp.saved.subscribe(saved);
    cmp.failed.subscribe(failed);
    cmp.start(order({ id: 'o-1', version: 2 }));
    cmp.link('i-1');
    expect(api.setInvoice).toHaveBeenCalledWith('o-1', 'i-1', 2);
    expect(saved).toHaveBeenCalled();
    api.setInvoice.mockReturnValueOnce(throwError(() => ({ error: { code: 'x' } })));
    cmp.start(order({ id: 'o-1', version: undefined }));
    cmp.link('i-1');
    expect(api.setInvoice).toHaveBeenLastCalledWith('o-1', 'i-1', 1);
    expect(failed).toHaveBeenCalledWith({ error: { code: 'x' } });
    expect(cmp.order()).toBeNull();
  });
});
