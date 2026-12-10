import { OrdersRefresh } from './orders-refresh';

describe('OrdersRefresh', () => {
  it('tells every listener about a change', () => {
    const refresh = new OrdersRefresh();
    const heard = jest.fn();
    refresh.changed.subscribe(heard);
    refresh.touch();
    refresh.touch();
    expect(heard).toHaveBeenCalledTimes(2);
  });

  it('tells the detail which Bestellung a row changed', () => {
    const refresh = new OrdersRefresh();
    const heard = jest.fn();
    refresh.itemChanged.subscribe(heard);
    refresh.touchItem('o-1');
    expect(heard).toHaveBeenCalledWith('o-1');
  });
});
