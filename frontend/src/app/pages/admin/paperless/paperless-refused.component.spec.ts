import { render, screen } from '@testing-library/angular';
import { provideRouter } from '@angular/router';
import { NEVER, of, throwError } from 'rxjs';
import { AdminApiService } from '../admin-api.service';
import type { PaperlessImportState } from '../admin.models';
import { PaperlessRefusedComponent } from './paperless-refused.component';

const RUN: PaperlessImportState = {
  startedAt: '2026-12-13T21:40:00Z',
  accepted: 3,
  refused: 1,
  error: null,
  refusals: [
    {
      paperlessId: 3417,
      code: 'document_not_recognized: no_revision',
      processedAt: '2026-12-13T21:40:04Z',
      url: 'https://paperless.example.org/documents/3417/details',
    },
    { paperlessId: 3418, code: null, processedAt: '2026-12-13T21:40:05Z', url: 'https://paperless.example.org/documents/3418/details' },
  ],
};

async function setup(read: ReturnType<AdminApiService['getPaperlessImport']>) {
  localStorage.setItem('ap.locale', 'de');
  const api = { getPaperlessImport: jest.fn(() => read) };
  const view = await render(PaperlessRefusedComponent, {
    providers: [provideRouter([]), { provide: AdminApiService, useValue: api }],
  });
  return { ...view, api };
}

describe('PaperlessRefusedComponent (spec 003912, 003473)', () => {
  it('lists the refused scans with a link to Paperless, the code and the time, without a heading', async () => {
    await setup(of(RUN));
    expect(screen.getByRole('heading', { level: 1, name: 'Abgelehnte Scans' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 2 })).toBeNull();
    const row = screen.getByRole('link', { name: /Paperless 3417/ });
    expect(row).toHaveAttribute('href', RUN.refusals[0].url);
    expect(screen.getByText(/document_not_recognized: no_revision · /)).toBeInTheDocument();
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
  });

  it('shows the empty state while the import refused no scan', async () => {
    await setup(of({ ...RUN, refusals: [] }));
    expect(screen.getByText('Keine abgelehnten Scans')).toBeInTheDocument();
    expect(screen.queryByRole('listitem')).toBeNull();
  });

  it('shows the load error and reads again', async () => {
    const { api, fixture } = await setup(throwError(() => ({ status: 500 })));
    expect(screen.getByText('Die abgelehnten Scans konnten nicht geladen werden.')).toBeInTheDocument();
    api.getPaperlessImport.mockReturnValue(of(RUN));
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (fixture.componentInstance as any).state().retry();
    fixture.detectChanges();
    expect(await screen.findByRole('link', { name: /Paperless 3417/ })).toBeInTheDocument();
  });

  it('shows the loading state while the read runs', async () => {
    const { fixture } = await setup(NEVER);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect((fixture.componentInstance as any).state().state).toBe('loading');
    expect(screen.queryByRole('listitem')).toBeNull();
  });
});
