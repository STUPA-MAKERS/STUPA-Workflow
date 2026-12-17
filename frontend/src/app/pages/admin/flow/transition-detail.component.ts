import { StatusCatalog } from '@core/api/statuses.service';
import { FeatureService } from '@core/features/feature.service';
import { ChangeDetectionStrategy, Component, computed, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import type { TranslationKey } from '@core/i18n/translations';
import {
  ButtonComponent,
  ButtonGroupComponent,
  EmptyStateComponent,
  ErrorTextComponent,
  IconComponent,
  InputComponent,
  SelectFieldComponent,
  type SelectOption,
} from '@stupa-makers/ui-kit';
import type { BudgetTreeNode } from '../../budget/budget-tree.api';
import {
  ACTION_TYPES,
  ASSIGN_BUDGET_ACTIONS,
  NOTIFY_RECIPIENT_KINDS,
  type ActionDef,
  type Guard,
  type NotifyRecipient,
  type TransitionDef,
} from '../admin.models';
import { CostCentreSelectComponent } from '../../budget/cost-centre-select/cost-centre-select.component';
import { findBudgetNode } from '../../budget/expense-display.util';
import { storedCostCentres } from '../../budget/stored-cost-centre/stored-cost-centres';
import { GuardEditorViewComponent } from '@stupa-makers/ui-kit/views/flow-editor';
import { actionParamOf, recipientNeedsRef, recipientsOf } from './flow-guard.util';
import type {
  ActionDef as KitActionDef,
} from '@stupa-makers/ui-kit/views/flow-editor';
import { asKit, kitRecipientKind } from '@core/kit/kit-names';
import { appGuard, kitGuard } from '@core/kit/kit-guards';

/**
 * Guard and actions of the selected transition. They follow the transition settings in
 * the inspector: the guard builder, one card per action with its parameters, and
 * "Aktion hinzufügen" (choose the kind, then "Hinzufügen").
 */
@Component({
  selector: 'app-transition-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [
    EmptyStateComponent,
    ErrorTextComponent,
    FormsModule,
    TranslatePipe,
    ButtonComponent,
    ButtonGroupComponent,
    IconComponent,
    InputComponent,
    SelectFieldComponent,
    GuardEditorViewComponent,
    CostCentreSelectComponent,
  ],
  templateUrl: './transition-detail.component.html',
  styleUrl: './transition-detail.component.scss',
})
export class TransitionDetailComponent {
  private readonly i18n = inject(I18nService);
  private readonly statuses = inject(StatusCatalog);
  private readonly features = inject(FeatureService);

  readonly transition = input.required<TransitionDef>();
  readonly roleOptions = input.required<SelectOption[]>();
  readonly teamOptions = input.required<SelectOption[]>();
  /** The cost-center tree for the cost-center pickers of the budget actions. */
  readonly budgetTree = input<BudgetTreeNode[]>([]);
  /** The target is a vote state that takes its team from the cost center. The
   *  cost-center actions are then not on offer (the backend refuses them there). */
  readonly targetBudgetVote = input<boolean>(false);

  readonly guardChange = output<Guard | null>();

  /** The guard with the operator names of the kit guard editor (spec 003702). */
  protected readonly kitGuardValue = computed(() => kitGuard(this.transition().guard ?? null));

  /** A guard of the kit guard editor with the operator names of the app. */
  protected appGuardOf(g: Guard | null): Guard | null {
    return appGuard(g);
  }
  /** The status of a Bestellung that offers the transition, or '' for none. */
  readonly orderOfferChange = output<string>();
  readonly actionAdd = output<string>();
  readonly actionRemove = output<number>();
  readonly actionParamChange = output<{ ai: number; key: string; value: string }>();
  readonly actionMapChange = output<{ ai: number; map: Record<string, string> }>();
  readonly recipientAdd = output<number>();
  readonly recipientRemove = output<{ ai: number; ri: number }>();
  readonly recipientKindChange = output<{ ai: number; ri: number; kind: string }>();
  readonly recipientRefChange = output<{ ai: number; ri: number; ref: string }>();

  /**
   * The stored cost centres of the transition in the fiscal year of today (spec 003287):
   * the cost centres of the actions and of each guard "Kostenstelle ist".
   */
  protected readonly stored = storedCostCentres(() => storedBudgetIds(this.transition()));

  /** The hint of each guard "Kostenstelle ist" whose cost centre does not apply as it is. */
  protected readonly guardHints = computed(() =>
    guardBudgetIds(this.transition().guard ?? null).flatMap((id) => {
      const { hint, error } = this.stored.hint(id);
      if (!hint && !error) return [];
      const node = findBudgetNode(this.budgetTree(), id);
      const name = node ? `${node.pathKey} ${node.name}` : this.i18n.translate('admin.flow.ccUnknown');
      return [
        {
          id,
          error: !!error,
          text: this.i18n.translate('admin.flow.guardBudgetHint', { name, hint: error || hint }),
        },
      ];
    }),
  );

  /** The action kind chosen in "Aktion hinzufügen", until "Hinzufügen" adds it. */
  protected readonly pendingAction = signal('');

  /** Add the chosen action kind and clear the choice. */
  protected addPending(): void {
    const type = this.pendingAction();
    if (!type) return;
    this.actionAdd.emit(type);
    this.pendingAction.set('');
  }

  /** The offer after a Bestellung shows only while the feature `Bestellungen` is on. */
  protected ordersOn(): boolean {
    return this.features.isOn('orders');
  }

  /** The statuses of a Bestellung that can offer a transition of the Antrag (spec 002931). */
  protected orderOfferOptions(): SelectOption[] {
    return this.statuses.list('order')().map((status) => ({
      value: status.key,
      label: this.statuses.name(status),
    }));
  }

  protected actionOptions(): SelectOption[] {
    const blocked: readonly string[] = [
      ...(this.targetBudgetVote() || !this.features.isOn('budget') ? ASSIGN_BUDGET_ACTIONS : []),
      ...(this.features.isOn('meetings') ? [] : ['addToNextSession']),
    ];
    return ACTION_TYPES.filter((a) => !blocked.includes(a)).map((a) => ({
      value: a,
      label: this.i18n.translate(`admin.flow.actionType.${a}` as TranslationKey),
    }));
  }

  protected actionLabel(type: string): string {
    return this.i18n.translate(`admin.flow.actionType.${type}` as TranslationKey);
  }

  protected recipientKindOptions(): SelectOption[] {
    return NOTIFY_RECIPIENT_KINDS.map((k) => ({
      value: k,
      label: this.i18n.translate(`admin.flow.recipientKind.${k}` as TranslationKey),
    }));
  }

  /** The value → cost center rows of an `assignBudgetFromMap` action, in map order. */
  protected mapRows(act: ActionDef): { value: string; budgetId: string }[] {
    return Object.entries(mapOf(act)).map(([value, budgetId]) => ({ value, budgetId }));
  }

  /** A row with an empty value exists: add one more only after it got a value. */
  protected hasBlankMapRow(act: ActionDef): boolean {
    return '' in mapOf(act);
  }

  protected addMapRow(ai: number, act: ActionDef): void {
    if (this.hasBlankMapRow(act)) return;
    this.actionMapChange.emit({ ai, map: { ...mapOf(act), '': '' } });
  }

  protected removeMapRow(ai: number, act: ActionDef, index: number): void {
    const rows = this.mapRows(act).filter((_, i) => i !== index);
    this.actionMapChange.emit({ ai, map: fromRows(rows) });
  }

  protected setMapValue(ai: number, act: ActionDef, index: number, value: string): void {
    const rows = this.mapRows(act).map((r, i) => (i === index ? { ...r, value } : r));
    this.actionMapChange.emit({ ai, map: fromRows(rows) });
  }

  protected setMapBudget(ai: number, act: ActionDef, index: number, budgetId: string): void {
    const rows = this.mapRows(act).map((r, i) => (i === index ? { ...r, budgetId } : r));
    this.actionMapChange.emit({ ai, map: fromRows(rows) });
  }

  protected recipientsOf(act: ActionDef): readonly NotifyRecipient[] {
    return asKit<readonly NotifyRecipient[]>(recipientsOf(asKit<KitActionDef>(act)));
  }

  protected actionParam(act: ActionDef, key: string): string {
    return actionParamOf(asKit<KitActionDef>(act), key);
  }

  protected recipientNeedsRef(kind: string): boolean {
    return recipientNeedsRef(kitRecipientKind(kind));
  }
}

/** The `map` of an `assignBudgetFromMap` action; anything else reads as empty. */
function mapOf(act: ActionDef): Record<string, string> {
  const m = act['map'];
  return typeof m === 'object' && m !== null && !Array.isArray(m)
    ? (m as Record<string, string>)
    : {};
}

/** Rows back to a map. Two rows with the same value keep the later cost center. */
function fromRows(
  rows: readonly { readonly value: string; readonly budgetId: string }[],
): Record<string, string> {
  return Object.fromEntries(rows.map((r) => [r.value, r.budgetId]));
}

/** The values of each `budgetIs` in a guard tree, in tree order (spec 003287). */
export function guardBudgetIds(guard: Guard | null): readonly string[] {
  const entries = guard ? Object.entries(guard) : [];
  if (entries.length !== 1) return [];
  const [op, value] = entries[0];
  if (op === 'and' || op === 'or' || op === 'not') {
    const children: readonly unknown[] = Array.isArray(value) ? value : [value];
    return children.flatMap((c) =>
      typeof c === 'object' && c !== null && !Array.isArray(c) ? guardBudgetIds(c as Guard) : [],
    );
  }
  return op === 'budgetIs' && typeof value === 'string' && value ? [value] : [];
}

/** The stored cost centres of the actions of a transition (spec 003287). */
function actionBudgetIds(act: ActionDef): readonly string[] {
  switch (act.type) {
    case 'assignBudget':
      return [actionParamOf(asKit<KitActionDef>(act), 'budgetId')];
    case 'assignBudgetFromApplicantTeam':
      return [actionParamOf(asKit<KitActionDef>(act), 'parentId')];
    case 'assignBudgetFromMap':
      return Object.values(mapOf(act));
    default:
      return [];
  }
}

/** Every stored cost centre of a transition: of its actions and of its guard. */
export function storedBudgetIds(t: TransitionDef): readonly string[] {
  return [...(t.actions ?? []).flatMap(actionBudgetIds), ...guardBudgetIds(t.guard ?? null)].filter(
    (id) => !!id,
  );
}
