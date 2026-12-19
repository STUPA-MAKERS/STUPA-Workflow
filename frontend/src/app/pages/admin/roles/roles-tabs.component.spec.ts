import { provideRouter, Router } from '@angular/router';
import { render } from '@testing-library/angular';
import { AuthService } from '@core/auth/auth.service';
import { MEDIA } from '@stupa-makers/ui-kit';
import { RolesTabsComponent } from './roles-tabs.component';
import { matchMediaQueries } from '../../../../testing/meeting-fixtures';

async function setup(can: boolean, url = '/admin/roles', place: 'head' | 'line' = 'head') {
  localStorage.setItem('ap.locale', 'de');
  const view = await render(RolesTabsComponent, {
    providers: [provideRouter([{ path: '**', component: RolesTabsComponent }]), { provide: AuthService, useValue: { can: () => can } }],
    initialRoute: url,
    inputs: { place },
  });
  const router = view.fixture.debugElement.injector.get(Router);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return { ...view, router, cmp: view.fixture.componentInstance as any };
}

describe('RolesTabsComponent (spec 003528)', () => {
  let restore = (): void => undefined;
  afterEach(() => restore());

  it.each([
    [false, 'head', true],
    [false, 'line', false],
    [true, 'head', false],
    [true, 'line', true],
  ] as const)('on a phone (%s) the place %s shows the tabs: %s', async (phone, place, shown) => {
    restore = matchMediaQueries(...(phone ? [MEDIA.phone] : []));
    const { container } = await setup(true, '/admin/roles', place);
    expect(!!container.querySelector('app-segmented')).toBe(shown);
  });

  it('has the tabs Rollen and Zuordnungen with org.admin.role.manage', async () => {
    const { cmp } = await setup(true);
    expect(cmp.options()).toEqual([
      { value: 'roles', label: 'Rollen' },
      { value: 'mappings', label: 'Zuordnungen' },
    ]);
    expect(cmp.tab()).toBe('roles');
  });

  it('shows no control without the permission of the mappings', async () => {
    const { cmp, container } = await setup(false);
    expect(cmp.options()).toHaveLength(1);
    expect(container.querySelector('app-segmented')).toBeNull();
  });

  it('opens a tab through the query parameter tab', async () => {
    const { cmp, router, fixture } = await setup(true);
    const go = jest.spyOn(router, 'navigate').mockResolvedValue(true);
    cmp.open('mappings');
    expect(go.mock.calls[0][1]).toMatchObject({ queryParams: { tab: 'mappings' }, queryParamsHandling: 'merge' });
    cmp.open('roles');
    expect(go.mock.calls[1][1]).toMatchObject({ queryParams: { tab: null } });
    go.mockRestore();
    await router.navigateByUrl('/admin/roles?tab=mappings');
    fixture.detectChanges();
    expect(cmp.tab()).toBe('mappings');
  });

  it('keeps the chosen team when the tab changes', async () => {
    const { cmp, router } = await setup(true, '/admin/roles?team=t1');
    cmp.open('mappings');
    await new Promise((done) => setTimeout(done));
    expect(router.url).toBe('/admin/roles?team=t1&tab=mappings');
    cmp.open('roles');
    await new Promise((done) => setTimeout(done));
    expect(router.url).toBe('/admin/roles?team=t1');
  });
});
