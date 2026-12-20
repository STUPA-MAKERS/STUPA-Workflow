import { ChangeDetectionStrategy, Component, computed, inject, input, linkedSignal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { AuthService } from '@core/auth/auth.service';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import { MEDIA, mediaQuery, SegmentedComponent, type SegmentedOption, UnsavedChanges } from '@stupa-makers/ui-kit';
import { map } from 'rxjs';

/** The tab of the area "Rollen": the roles or the OIDC mappings. */
type RolesTab = 'roles' | 'mappings';

/**
 * The tabs "Rollen" and "Zuordnungen" of the admin area "Rollen" (spec 003528), in the head of
 * each of its screens. The tab is the query parameter `tab`; "Zuordnungen" shows only with
 * `org.admin.role.manage`, and with one tab the control does not show. A change of the tab
 * keeps the chosen team. On a phone the
 * tabs stand in a line of their own below the title, so the title is whole.
 */
@Component({
  selector: 'app-roles-tabs',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [SegmentedComponent, TranslatePipe],
  template: `
    @if (shown()) {
      <app-segmented
        [width]="place() === 'line' ? 'fill' : 'equal'"
        [size]="place() === 'line' ? 'compact' : 'control'"
        [ariaLabel]="'admin.roles.tabs' | t"
        [options]="options()"
        [value]="picked()"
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
  private readonly unsaved = inject(UnsavedChanges);
  private readonly phone = mediaQuery(MEDIA.phone);

  /**
   * The place of this control: `head` is beside the title and shows on a wide screen, `line`
   * is the line below the title and shows on a phone, where the title needs the whole head.
   */
  readonly place = input<'head' | 'line'>('head');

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

  /** The control shows with two tabs, in the place that fits the width of the screen. */
  protected readonly shown = computed(
    () => this.options().length > 1 && this.phone() === (this.place() === 'line'),
  );

  /** The tab that the control shows: the open one, or the picked one while the page asks. */
  protected readonly picked = linkedSignal<string | null>(() => this.tab());

  /** Open a tab; with changes that are not saved the page asks first (spec 003528). */
  protected async open(tab: string | null): Promise<void> {
    this.picked.set(tab);
    if (!(await this.unsaved.confirmLeave())) return this.picked.set(this.tab());
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { tab: tab === 'mappings' ? tab : null },
      queryParamsHandling: 'merge',
    });
  }
}
