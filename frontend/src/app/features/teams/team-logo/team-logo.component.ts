import { ChangeDetectionStrategy, Component, computed, effect, input, signal } from '@angular/core';
import { variantInitials } from '../../../pages/admin/cd-variants/cd-variants.util';

/**
 * The edge of the square: 40px in a row, 48px in the header, 40px in the phone header, 32px
 * in a hit of the picker (as the avatar `sm`), 22px in a chip (as the avatar `xs`).
 */
export type TeamLogoSize = 'xs' | 'sm' | 'md' | 'lg';

/**
 * The square logo of a team: the square logo of its CD variant
 * (`GET /api/teams/{id}/logo`) on white, else the initials of the team, by the
 * rule of the CD variants page (`variantInitials`: "STUPA" → "ST").
 *
 * The image is decorative: the name of the team stands beside it. A logo that does not
 * load (404, network) falls back to the initials; a new URL tries again.
 */
@Component({
  selector: 'app-team-logo',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    'aria-hidden': 'true',
    '[class.glo--lg]': "size() === 'lg'",
    '[class.glo--sm]': "size() === 'sm'",
    '[class.glo--xs]': "size() === 'xs'",
    '[class.glo--img]': 'showImage()',
  },
  templateUrl: './team-logo.component.html',
  styleUrl: './team-logo.component.scss',
})
export class TeamLogoComponent {
  readonly name = input.required<string>();
  readonly logoUrl = input<string | null>(null);
  readonly size = input<TeamLogoSize>('md');

  private readonly failed = signal(false);

  readonly initials = computed(() => variantInitials(this.name()));
  readonly showImage = computed(() => !!this.logoUrl() && !this.failed());

  constructor() {
    effect(() => {
      this.logoUrl();
      this.failed.set(false);
    });
  }

  onError(): void {
    this.failed.set(true);
  }
}
