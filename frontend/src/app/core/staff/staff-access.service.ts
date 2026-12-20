import { HttpClient } from '@angular/common/http';
import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { API_BASE_URL } from '@core/api/api.config';
import type { StaffMe } from '@core/api/staff.service';
import { AuthService } from '@core/auth/auth.service';
import { FeatureService } from '@core/features/feature.service';
import { quietly } from '@stupa-makers/ui-kit';

/**
 * What the signed-in person is in the feature Personal (spec 003632). An employment is no
 * permission, so the navigation asks the server once: `GET /staff/me` answers 404 for a
 * person without an employment and without a key of the feature. The service reads with the
 * HTTP client and not with the API service of the feature, because the navigation is in the
 * first bundle and the API service belongs to the pages of the feature.
 */
@Injectable({ providedIn: 'root' })
export class StaffAccessService {
  private readonly http = inject(HttpClient);
  private readonly url = `${inject(API_BASE_URL)}/staff/me`;
  private readonly auth = inject(AuthService);
  private readonly features = inject(FeatureService);

  private readonly state = signal<StaffMe | null>(null);
  /** What the server answered; `null` before the answer and for a person outside the feature. */
  readonly me = this.state.asReadonly();
  private readonly answered = signal(false);
  /** The server answered, so `me` is what the person is and no longer the value before the read. */
  readonly loaded = this.answered.asReadonly();

  /** The page has a view for the person: an employment, or a key to approve or to manage. */
  readonly hasPage = computed(() => {
    const me = this.state();
    return !!me && (me.employment !== null || me.approves || me.manages);
  });

  constructor() {
    effect(() => {
      const on = this.auth.isAuthenticated() && this.features.isOn('staff');
      untracked(() => (on ? this.reload() : this.state.set(null)));
    });
  }

  private settle(me: StaffMe | null): void {
    this.state.set(me);
    this.answered.set(true);
  }

  /** Read the answer again, after a change of the own employment or of the clock. */
  reload(): void {
    quietly(() =>
      this.http.get<StaffMe>(this.url).subscribe({
        next: (me) => this.settle(me),
        error: () => this.settle(null),
      }),
    );
  }
}
