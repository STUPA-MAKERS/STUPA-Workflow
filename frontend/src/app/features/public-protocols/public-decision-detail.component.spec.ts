import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, TitleStrategy, convertToParamMap, provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { PageTitleService } from '../../layout/page-title.service';
import { render, screen, within } from '@testing-library/angular';
import { of, throwError, type Observable } from 'rxjs';
import type { PublicDecisionRow } from './public-protocols.models';
import { PublicDecisionDetailComponent } from './public-decision-detail.component';
import { PublicProtocolsService } from './public-protocols.service';
import { decisionRowFixture } from './public-protocols.fixtures';

async function setup(reply: Observable<PublicDecisionRow> = of(decisionRowFixture({ majorityRule: 'simple' }))) {
  const api = { decision: jest.fn(() => reply) };
  const paramMap = convertToParamMap({ id: 'p-1-1' });
  await render(PublicDecisionDetailComponent, {
    providers: [
      provideRouter([]),
      { provide: PublicProtocolsService, useValue: api },
      { provide: ActivatedRoute, useValue: { snapshot: { paramMap }, paramMap: of(paramMap) } },
      { provide: TitleStrategy, useExisting: PageTitleService },
    ],
  });
  return { api };
}

/** The pane of "Beschlüsse" (spec 003503). */
describe('PublicDecisionDetailComponent', () => {
  beforeEach(() => localStorage.setItem('ap.locale', 'de'));
  afterEach(() => localStorage.clear());

  it('shows the question, the meeting, the result, the counts and the rule, and links the protocol', async () => {
    const { api } = await setup();
    expect(api.decision).toHaveBeenCalledWith('p-1-1');
    expect(screen.getByRole('heading', { level: 1, name: 'Zuschuss für das Sommerfest' })).toBeInTheDocument();
    expect(screen.getByText('Studierendenparlament · 34. Sitzung des Studierendenparlaments · Di, 29.09.2026')).toBeInTheDocument();
    const box = screen.getByRole('figure');
    expect(box.textContent?.replace(/\s+/g, '')).toContain('Ja5Nein1Enthaltung0');
    expect(box).toHaveTextContent('Angenommen');
    expect(box).toHaveTextContent('Einfache Mehrheit');
    expect(within(box).queryByText('Zuschuss für das Sommerfest')).toBeNull();
    // Spec 003522: the box of the pane has no head "Beschluss"; the action sits in the page header.
    expect(within(box).queryByText('Beschluss')).toBeNull();
    const link = screen.getByRole('link', { name: /Protokoll/ });
    expect(link).toHaveAttribute('href', '/protocols/p-1?team=g-1');
    expect(link.closest('app-page-header')).not.toBeNull();
  });

  /** Spec 000926: an election names the elected persons and no one else. */
  it('names the elected persons of an election', async () => {
    await setup(
      of(
        decisionRowFixture({
          kind: 'election',
          question: 'Wahl des Vorsitzes',
          meetingTitle: null,
          result: null,
          counts: {},
          elected: ['Erika Musterfrau'],
        }),
      ),
    );
    const box = screen.getByRole('figure');
    expect(box).toHaveTextContent('Erika Musterfrau');
    expect(box).not.toHaveTextContent('Angenommen');
  });

  it('names a circular decision and links no protocol', async () => {
    await setup(of(decisionRowFixture({ id: 'v-1', kind: 'circular', protocolId: null, meetingTitle: null })));
    expect(screen.getByText(/Umlaufverfahren/)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Protokoll/ })).toBeNull();
  });

  it('gives the question to the page title, and nothing while it loads or fails', async () => {
    const set = jest.spyOn(PageTitleService.prototype, 'setItem');
    await setup();
    expect(set).toHaveBeenCalledWith(expect.anything(), 'Zuschuss für das Sommerfest');
    set.mockClear();
    TestBed.resetTestingModule();
    await setup(throwError(() => new HttpErrorResponse({ status: 404 })));
    expect(set).toHaveBeenCalledWith(expect.anything(), null);
    set.mockRestore();
  });

  it('says that a decision is not found', async () => {
    await setup(throwError(() => new HttpErrorResponse({ status: 404 })));
    expect(screen.getByText('Beschluss nicht gefunden')).toBeInTheDocument();
  });

  it('reports a failure other than 404 as an error', async () => {
    await setup(throwError(() => new HttpErrorResponse({ status: 500 })));
    expect(screen.getByRole('alert')).toHaveTextContent('nicht geladen');
  });
});
