/**
 * The versions of the application detail page: the old and the new version in
 * "Verknüpft" and "Ersetzt durch" in the head (spec 001721).
 *
 * Its own spec file, like the comments: the base spec of the component is already large.
 */
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { BehaviorSubject } from 'rxjs';
import { ApplicationsDetailComponent } from './applications-detail.component';
import { ApplicationsPageService } from './applications-page.service';
import { RailStatusService } from '../../layout/rail-status.service';
import { AuthService } from '@core/auth/auth.service';
import { USE_MOCK_API } from '@core/api/api.config';
import { ToastService } from '@stupa-makers/ui-kit';
import type {
  ApplicationLinksWire,
  ApplicationOutWire,
  StateOutWire,
} from '@core/api/models';
import { NO_LINKED_TODOS } from '../../../testing/todo-fixtures';
import { NO_ORDERS } from '../../../testing/order-fixtures';

const SUBMITTED: StateOutWire = {
  id: 's1',
  key: 'submitted',
  label: { de: 'Eingereicht', en: 'Submitted' },
  color: '#4a90d9',
  editAllowed: true,
};

function appWire(canEdit: boolean): ApplicationOutWire {
  return {
    id: 'app-1',
    typeId: 't1',
    state: SUBMITTED,
    teamId: null,
    budgetId: null,
    amount: '250.00',
    currency: 'EUR',
    data: { title: 'Förderung Fest' },
    version: 1,
    lang: 'de',
    createdAt: '2026-06-05T10:00:00Z',
    updatedAt: '2026-06-05T11:00:00Z',
    canEdit,
    applicant: { email: 'a@stupa', name: 'Mia', anonymized: false },
  };
}

const EMPTY: ApplicationLinksWire = {};

function fakeAuth(permissions: string[]): Partial<AuthService> {
  return {
    can: (p: string) => permissions.includes(p),
    roles: (() => []) as unknown as AuthService['roles'],
    isAuthenticated: (() => true) as unknown as AuthService['isAuthenticated'],
  };
}

function splitPage(): ApplicationsPageService {
  const page = new ApplicationsPageService();
  page.split.set(true);
  return page;
}

const url = (suffix: string) => (r: { url: string }) => r.url === `/api/applications/app-1${suffix}`;

/** Load the page and answer every request of the load; `/links` answers with `links`. */
async function loaded(links: ApplicationLinksWire, canEdit = true) {
  const view = await render(ApplicationsDetailComponent, {
    providers: [
      NO_LINKED_TODOS,
      NO_ORDERS,
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: USE_MOCK_API, useValue: false },
      { provide: AuthService, useValue: fakeAuth(['org.application.view']) },
      { provide: RailStatusService, useValue: { refresh: jest.fn() } },
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: new BehaviorSubject(convertToParamMap({ id: 'app-1' })),
          fragment: new BehaviorSubject<string | null>(null),
          snapshot: { fragment: null },
        },
      },
      { provide: ApplicationsPageService, useFactory: splitPage },
    ],
  });
  const http = view.fixture.debugElement.injector.get(HttpTestingController);
  const toast = view.fixture.debugElement.injector.get(ToastService);
  const cmp = view.fixture.componentInstance;
  const rest = () => {
    for (const req of http.match((r) => r.method === 'GET' && r.url === '/api/application-types')) {
      req.flush({ items: [], total: 0, limit: 20, offset: 0 });
    }
    for (const req of http.match((r) => r.method === 'GET' && r.url === '/api/budgets')) req.flush([]);
    for (const req of http.match((r) => r.method === 'GET' && /\/(attachments|timeline|mentionable|versions|comments)$/.test(r.url))) {
      req.flush([]);
    }
    for (const req of http.match(url('/form'))) req.flush({ applicationTypeId: 't1', formVersionId: 'fv1', sections: [] });
  };
  rest();
  http.expectOne(url('')).flush(appWire(canEdit));
  rest();
  view.detectChanges();
  rest();
  for (const req of http.match(url('/links'))) req.flush(links);
  view.detectChanges();
  rest();
  view.detectChanges();
  return { ...view, http, toast, cmp };
}

describe('ApplicationsDetailComponent — versions', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => localStorage.clear());

  it('shows the old and the new version in "Verknüpft" and "Ersetzt durch" in the head (spec 001721)', async () => {
    await loaded({
      ...EMPTY,
      replaces: { id: 'old-1', title: 'Fest (alt)', createdAt: '2026-05-01T10:00:00Z' },
      replacedBy: [{ id: 'new-1', title: 'Fest (neu)', createdAt: '2026-07-01T10:00:00Z' }],
    });
    const rows = screen.getAllByTestId('tl-row');
    expect(rows.map((r) => r.textContent?.replace(/\s+/g, ' ').trim())).toEqual([
      'Fest (alt)Neue Fassung von',
      'Fest (neu)Ersetzt durch',
    ]);
    const head = screen.getByTestId('replaced-by');
    expect(head).toHaveTextContent('Ersetzt durch');
    expect(head.querySelector('a')).toHaveAttribute('href', '/applications/new-1');
  });
});
