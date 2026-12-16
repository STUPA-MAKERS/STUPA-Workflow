import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, map, of, switchMap, tap } from 'rxjs';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  ButtonLinkComponent,
  EmptyStateComponent,
  IconComponent,
  MEDIA,
  mediaQuery,
  NoteComponent,
  PageHeaderComponent,
  SkeletonComponent,
} from '@stupa-makers/ui-kit';
import { weekdayDate } from '@shared/date-format';
import { detailStateOf } from '@shared/ui/load-state/detail-state';
import { pageItemTitle } from '../../layout/page-title.service';
import { PublicDecisionBoxComponent } from './public-decision-box.component';
import type { PublicDecision, PublicDecisionRow } from './public-protocols.models';
import { PublicProtocolsService } from './public-protocols.service';
import { decisionQuestion } from './public-protocols.util';

/**
 * One public decision in the pane of the decisions of a Gremium (`/decisions/<slug>/<id>`,
 * no login, spec 003503): the question as the title, the meeting and the day, and the box
 * with the result, the counts and the majority rule, or the elected persons of an election
 * (spec 000926). A decision of a meeting links its protocol. It follows the `id` of its route.
 */
@Component({
  selector: 'app-public-decision-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    PublicDecisionBoxComponent,
    RouterLink,
    TranslatePipe,
    ButtonLinkComponent,
    EmptyStateComponent,
    IconComponent,
    NoteComponent,
    PageHeaderComponent,
    SkeletonComponent,
  ],
  templateUrl: './public-decision-detail.component.html',
  styleUrl: './public-decision-detail.component.scss',
})
export class PublicDecisionDetailComponent {
  private readonly api = inject(PublicProtocolsService);
  private readonly i18n = inject(I18nService);
  private readonly route = inject(ActivatedRoute);

  /** On a phone the page header sits in the bar beside the back arrow, so the pane shows the question itself (spec 003522). */
  protected readonly phone = mediaQuery(MEDIA.phone);
  protected readonly decision = signal<PublicDecisionRow | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal(false);
  protected readonly view = detailStateOf(this.loading, this.notFound, this.error, this.decision);

  /** The box of the decision, in the shape of a decision of a protocol. */
  protected readonly box = computed<PublicDecision | null>(() => {
    const d = this.decision();
    return d
      ? {
          question: d.question,
          counts: d.counts,
          result: d.result,
          majorityRule: d.majorityRule ?? 'simple',
          secret: false,
          kind: d.kind === 'election' ? 'election' : 'motion',
          elected: d.elected ?? [],
        }
      : null;
  });

  constructor() {
    pageItemTitle(() => {
      const d = this.decision();
      return d ? this.question(d) : undefined;
    });
    this.route.paramMap
      .pipe(
        map((params) => String(params.get('id'))),
        tap(() => this.reset()),
        switchMap((id) =>
          this.api.decision(id).pipe(
            map((data) => ({ data, err: null as unknown })),
            catchError((err: unknown) => of({ data: null, err })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe(({ data, err }) => (data ? this.show(data) : this.fail(err)));
  }

  protected question(d: PublicDecisionRow): string {
    return decisionQuestion(d, (key) => this.i18n.translate(key));
  }

  /** "StuPa · 6. Sitzung · Di, 29.09.2026", or "Umlaufverfahren" for a circular decision. */
  protected meta(d: PublicDecisionRow): readonly string[] {
    const where = d.kind === 'circular' ? this.i18n.translate('publicDecisions.circular') : d.meetingTitle;
    return [d.gremium.name, ...(where ? [where] : []), weekdayDate(d.date, this.i18n.formatLocale())];
  }

  private reset(): void {
    this.loading.set(true);
    this.notFound.set(false);
    this.error.set(false);
  }

  private fail(err: unknown): void {
    this.decision.set(null);
    this.loading.set(false);
    if (err instanceof HttpErrorResponse && err.status !== 404) {
      this.error.set(true);
    } else {
      this.notFound.set(true);
    }
  }

  private show(d: PublicDecisionRow): void {
    this.decision.set(d);
    this.loading.set(false);
  }
}
