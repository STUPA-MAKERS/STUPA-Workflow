import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { SegmentedComponent, type SegmentedOption } from '@stupa-makers/ui-kit';
import { map } from 'rxjs';

/** The tab of the area "Rollen": the roles or the OIDC mappings. */
export type RolesTab = 'roles' | 'mappings';

/**
 * The tabs "Rollen" and "Zuordnungen" of the admin area "Rollen" (spec 003528), in the head of
 * each of its screens. The tab is the query parameter `tab`; "Zuordnungen" shows only with
 * `org.admin.role.manage`, and with one tab the control does not show.
 */
@Component({
  selector: 'app-roles-tabs',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [SegmentedComponent, TranslatePipe],
  template: `
    @if (options().length > 1) {
      <app-segmented
        width="equal"
        size="control"
        [ariaLabel]="'admin.roles.tabs' | t"
        [options]="options()"
        [value]="tab()"
        (valueChange)="open($event)"
      />
    }
  `,
})
export class RolesTabsComponent {
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly auth = inject(AuthService);
  private readonly i18n = inject(I18nService);

  protected readonly tab = toSignal(
    this.route.queryParamMap.pipe(map((q): RolesTab => (q.get('tab') === 'mappings' ? 'mappings' : 'roles'))),
    { initialValue: 'roles' as RolesTab },
  );

  protected readonly options = computed<readonly SegmentedOption[]>(() => [
    { value: 'roles', label: this.i18n.translate('admin.roles.tab.roles') },
    ...(this.auth.can('org.admin.role.manage')
      ? [{ value: 'mappings', label: this.i18n.translate('admin.roles.tab.mappings') }]
      : []),
  ]);

  protected open(tab: string | null): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: tab === 'mappings' ? { tab } : {},
    });
  }
}
