import { render, screen } from '@testing-library/angular';
import { NEVER, of, throwError } from 'rxjs';
import { SalesApiService } from '@core/api/sales.service';
import { MOCK_PRETIX_FAILED } from '@core/api/mock-sales';
import { type SalesSource, SalesFailedComponent } from './sales-failed.component';

const MOLLIE = [{ source: 'settlement', key: 'stl_1', error: 'no_actor', at: '2026-11-27T10:00:00Z' }];

function makeApi() {
  return {
    pretixFailed: jest.fn(() => of({ items: MOCK_PRETIX_FAILED })),
    mollieFailed: jest.fn(() => of({ items: MOLLIE })),
  };
}

async function setup(source: SalesSource, api = makeApi()) {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(SalesFailedComponent, {
    inputs: { source },
    providers: [{ provide: SalesApiService, useValue: api }],
  });
  return { ...view, api };
}

describe('SalesFailedComponent (spec 003913)', () => {
  it('lists the failed bookings of pretix with their cause, without a heading', async () => {
    const { api } = await setup('pretix');
    expect(screen.getByRole('heading', { level: 1, name: 'Fehlgeschlagene Buchungen' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 2 })).toBeNull();
    expect(screen.getByText('ABC12-P1')).toBeInTheDocument();
    expect(screen.getByText(/Das Haushaltsjahr ist abgeschlossen\./)).toBeInTheDocument();
    expect(api.mollieFailed).not.toHaveBeenCalled();
  });

  it('lists the failed bookings of Mollie', async () => {
    const { api } = await setup('mollie');
    expect(screen.getByText('stl_1')).toBeInTheDocument();
    expect(screen.getByText(/Niemand ist als Verknüpfer/)).toBeInTheDocument();
    expect(api.pretixFailed).not.toHaveBeenCalled();
  });

  it('shows the empty state while no booking failed', async () => {
    const api = makeApi();
    api.mollieFailed.mockReturnValueOnce(of({ items: [] }));
    await setup('mollie', api);
    expect(screen.getByText('Keine fehlgeschlagenen Buchungen')).toBeInTheDocument();
  });

  it('says when the failed bookings cannot be read, and reads again', async () => {
    const api = makeApi();
    api.pretixFailed.mockReturnValueOnce(throwError(() => new Error('x')));
    const { fixture } = await setup('pretix', api);
    expect(screen.getByText('Die fehlgeschlagenen Buchungen konnten nicht geladen werden.')).toBeInTheDocument();
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (fixture.componentInstance as any).state().retry();
    fixture.detectChanges();
    expect(await screen.findByText('ABC12-P1')).toBeInTheDocument();
  });

  it('shows the loading state while the read runs', async () => {
    const api = makeApi();
    api.mollieFailed.mockReturnValueOnce(NEVER);
    const { fixture } = await setup('mollie', api);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((fixture.componentInstance as any).state().state).toBe('loading');
    expect(screen.queryByText('stl_1')).toBeNull();
  });
});
