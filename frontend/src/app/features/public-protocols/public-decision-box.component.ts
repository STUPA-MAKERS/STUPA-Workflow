import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { Translate, TranslationKey } from '@core/i18n/translations';
import { IconComponent } from '@stupa-makers/ui-kit';
import { electionCaption } from '../voting/election.util';
import { voteRulesParts } from '../meetings/meetings-display.util';
import type { PublicDecision } from './public-protocols.models';
import { optionKey, orderedCounts } from './public-protocols.util';

/**
 * One public decision as a box: the question, the counts with the result and the majority
 * rule, or for an election the elected persons. The protocol page (spec 000172) and the
 * decision in the pane of "Beschlüsse" (spec 003503) show the same box.
 */
@Component({
  selector: 'app-public-decision-box',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [IconComponent, TranslatePipe],
  templateUrl: './public-decision-box.component.html',
  styleUrl: './public-decision-box.component.scss',
})
export class PublicDecisionBoxComponent {
  private readonly i18n = inject(I18nService);

  readonly decision = input.required<PublicDecision>();
  /** The box shows no question of its own, because the page names it in its title. */
  readonly hideQuestion = input(false);

  protected counts(d: PublicDecision): { label: string; count: number }[] {
    return orderedCounts(d.counts).map(({ option, count }) => {
      const key = optionKey(option);
      return { label: key ? this.i18n.translate(key) : option, count };
    });
  }

  protected resultKey(d: PublicDecision): TranslationKey | null {
    return d.result ? (`vote.result.${d.result}` as TranslationKey) : null;
  }

  /** "Wahl · 2 Posten" for a personnel election. */
  protected electionLine(d: PublicDecision): string {
    const t: Translate = (key, params) => this.i18n.translate(key, params);
    return electionCaption(d.seats ? { seats: d.seats, candidates: [], secret: d.secret } : null, d.round, t);
  }

  /** "Einfache Mehrheit". */
  protected ruleLine(d: PublicDecision): string {
    const t: Translate = (key, params) => this.i18n.translate(key, params);
    return voteRulesParts({ majorityRule: d.majorityRule }, t).join(' · ');
  }
}
