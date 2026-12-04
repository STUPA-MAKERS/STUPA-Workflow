import { ChangeDetectionStrategy, Component } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';
import { BreadcrumbsComponent } from './breadcrumbs.component';
import { I18nService } from '@core/i18n/i18n.service';
import { PageFrameService } from './page-frame.service';

@Component({ changeDetection: ChangeDetectionStrategy.Eager, standalone: true, template: 'page' })
class StubPage {}

/**
 * Routes that carry the title and parent data the breadcrumbs read. The routes cover these cases: a
 * flat sibling, whose parent the component resolves from the config by path; a leaf whose parent
 * path has no title, so its crumb is skipped; a leaf with a title but no parent, which gives one
 * crumb and a hidden nav; a route without title data, which gives no crumbs; nested children for
 * the recursive config walk and the title-by-path map.
 */
const routes = [
  {
    path: 'budget',
    component: StubPage,
    data: { title: 'nav.budget' as const },
  },
  {
    path: 'budget/pots',
    component: StubPage,
    data: { title: 'nav.expenses' as const, parent: ['budget'] },
  },
  {
    path: 'orphan',
    component: StubPage,
    data: { title: 'nav.tasks' as const, parent: ['does/not/exist'] },
  },
  {
    path: 'solo',
    component: StubPage,
    data: { title: 'nav.dashboard' as const },
  },
  { path: 'untitled', component: StubPage },
  {
    path: 'admin',
    data: { title: 'nav.admin' as const },
    children: [
      {
        path: 'users',
        component: StubPage,
        data: { title: 'nav.applications' as const, parent: ['admin'] },
      },
      {
        path: 'users/roles',
        component: StubPage,
        data: { title: 'nav.tasks' as const, parent: ['admin', 'admin/users'] },
      },
    ],
  },
];

async function setup() {
  const view = await render(BreadcrumbsComponent, {
    providers: [provideRouter(routes)],
  });
  const router = view.fixture.debugElement.injector.get(Router);
  const i18n = view.fixture.debugElement.injector.get(I18nService);
  return { ...view, router, i18n };
}

/** The accessible name of the crumb bar, in either language. */
const BREADCRUMB = /^(Seitenpfad|Breadcrumb)$/;

describe('BreadcrumbsComponent', () => {
  it('renders nothing when there is no titled route', async () => {
    const { router, fixture } = await setup();
    await router.navigateByUrl('/untitled');
    fixture.detectChanges();
    expect(screen.queryByRole('navigation', { name: BREADCRUMB })).not.toBeInTheDocument();
  });

  /** With one crumb the H1 is enough, so the nav stays hidden. */
  it('renders nothing when the current page has no parent (single crumb)', async () => {
    const { router, fixture } = await setup();
    await router.navigateByUrl('/solo');
    fixture.detectChanges();
    expect(screen.queryByRole('navigation', { name: BREADCRUMB })).not.toBeInTheDocument();
  });

  it('prepends a config-resolved parent crumb before the current page', async () => {
    const { router, fixture, i18n } = await setup();
    await router.navigateByUrl('/budget/pots');
    fixture.detectChanges();

    expect(screen.getByRole('navigation', { name: BREADCRUMB })).toBeInTheDocument();
    const parent = screen.getByRole('link', { name: i18n.translate('nav.budget') });
    expect(parent).toHaveAttribute('href', '/budget');
    const current = screen.getByText(i18n.translate('nav.expenses'));
    expect(current).toHaveAttribute('aria-current', 'page');
  });

  /**
   * The parent path "does/not/exist" has no title. No parent crumb appears, so one crumb remains
   * and the nav stays hidden.
   */
  it('skips parent paths that are not declared in the route config', async () => {
    const { router, fixture, i18n } = await setup();
    await router.navigateByUrl('/orphan');
    fixture.detectChanges();
    expect(screen.queryByRole('navigation', { name: BREADCRUMB })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: i18n.translate('nav.tasks') })).not.toBeInTheDocument();
  });

  it('resolves a parent declared on a nested (child) route via the recursive walk', async () => {
    const { router, fixture, i18n } = await setup();
    await router.navigateByUrl('/admin/users');
    fixture.detectChanges();
    expect(screen.getByRole('link', { name: i18n.translate('nav.admin') })).toHaveAttribute(
      'href',
      '/admin',
    );
    expect(screen.getByText(i18n.translate('nav.applications'))).toHaveAttribute(
      'aria-current',
      'page',
    );
  });

  /**
   * A sub-page of the frame loses its frame parents too: the navigation marks them. Another root
   * keeps every crumb.
   */
  it('leaves out the parent that the frame around the page already shows', async () => {
    const { router, fixture, i18n } = await setup();
    const frame = fixture.debugElement.injector.get(PageFrameService);
    frame.crumbRoot.set('admin');
    await router.navigateByUrl('/admin/users');
    fixture.detectChanges();
    expect(screen.queryByRole('navigation', { name: BREADCRUMB })).not.toBeInTheDocument();
    await router.navigateByUrl('/admin/users/roles');
    fixture.detectChanges();
    expect(screen.queryByRole('navigation', { name: BREADCRUMB })).not.toBeInTheDocument();
    frame.crumbRoot.set('budget');
    fixture.detectChanges();
    expect(screen.getByRole('link', { name: i18n.translate('nav.admin') })).toBeInTheDocument();
    frame.crumbRoot.set(null);
  });

  /** A label for another URL does not apply. */
  it('shows the label that the page gives for its own crumb', async () => {
    const { router, fixture, i18n } = await setup();
    const frame = fixture.debugElement.injector.get(PageFrameService);
    await router.navigateByUrl('/budget/pots');
    frame.crumbLabel.set({ url: '/budget/pots', label: 'Topf A' });
    fixture.detectChanges();
    expect(screen.getByText('Topf A')).toHaveAttribute('aria-current', 'page');
    expect(screen.queryByText(i18n.translate('nav.expenses'))).not.toBeInTheDocument();
    frame.crumbLabel.set({ url: '/elsewhere', label: 'Stale' });
    fixture.detectChanges();
    expect(screen.queryByText('Stale')).not.toBeInTheDocument();
    expect(screen.getByText(i18n.translate('nav.expenses'))).toBeInTheDocument();
    frame.crumbLabel.set(null);
  });

  it('refreshes the crumbs on every navigation', async () => {
    const { router, fixture, i18n } = await setup();
    await router.navigateByUrl('/budget/pots');
    fixture.detectChanges();
    expect(screen.getByText(i18n.translate('nav.expenses'))).toBeInTheDocument();

    await router.navigateByUrl('/untitled');
    fixture.detectChanges();
    expect(screen.queryByRole('navigation', { name: BREADCRUMB })).not.toBeInTheDocument();

    await router.navigateByUrl('/admin/users');
    fixture.detectChanges();
    expect(screen.getByText(i18n.translate('nav.applications'))).toBeInTheDocument();
  });

  it('puts a chevron between the crumbs and none after the current page', async () => {
    const { router, fixture, container } = await setup();
    await router.navigateByUrl('/budget/pots');
    fixture.detectChanges();
    const entries = container.querySelectorAll('li.bc__entry');
    expect(entries).toHaveLength(2);
    expect(entries[0].querySelector('app-icon.bc__sep')).not.toBeNull();
    expect(entries[1].querySelector('app-icon.bc__sep')).toBeNull();
  });
});

describe('paneBack', () => {
  /** Spec 003138: the arrow leads to the nearest parent below the root of the frame. */
  it('shows the back arrow to the parent inside the frame, and none at the root or outside a frame', async () => {
    const view = await render('<app-breadcrumbs mode="back" />', {
      imports: [BreadcrumbsComponent],
      providers: [provideRouter(routes)],
    });
    const router = view.fixture.debugElement.injector.get(Router);
    const i18n = view.fixture.debugElement.injector.get(I18nService);
    const frame = view.fixture.debugElement.injector.get(PageFrameService);
    await router.navigateByUrl('/admin/users/roles');
    view.fixture.detectChanges();
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
    frame.crumbRoot.set('admin');
    view.fixture.detectChanges();
    const name = i18n.translate('shell.backTo', { page: i18n.translate('nav.applications') });
    expect(screen.getByRole('link', { name })).toHaveAttribute('href', '/admin/users');
    await router.navigateByUrl('/admin/users');
    view.fixture.detectChanges();
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
    frame.crumbRoot.set(null);
  });
});
