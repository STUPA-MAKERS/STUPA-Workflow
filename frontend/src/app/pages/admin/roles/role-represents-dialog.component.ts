import { ChangeDetectionStrategy, Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { of } from 'rxjs';
import { AvatarComponent, ChipComponent, DialogBodyDirective, DialogComponent, ToastService } from '@stupa-makers/ui-kit';
import { I18nService } from '@core/i18n/i18n.service';
import { TranslatePipe } from '@core/i18n/translate.pipe';
import {
  type PickerHit,
  type PickerPerson,
  TeamPersonPickerComponent,
} from '../../../features/teams/team-person-picker/team-person-picker.component';
import { AdminApiService } from '../admin-api.service';
import type { RoleMembership, RolePerson } from '../admin.models';
import { roleError } from './role-terms';

const person = (p: RolePerson): PickerPerson => ({ id: p.principalId, name: p.displayName ?? '' });

/**
 * The dialog "Vertritt" of a substitute membership (spec 003563): the voting members of the
 * team that the substitute represents, or none for each of them.
 */
@Component({
  selector: 'app-role-represents-dialog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [AvatarComponent, ChipComponent, DialogBodyDirective, DialogComponent, TeamPersonPickerComponent, TranslatePipe],
  templateUrl: './role-represents-dialog.component.html',
  styleUrl: './role-represents-dialog.component.scss',
})
export class RoleRepresentsDialogComponent {
  private readonly api = inject(AdminApiService);
  private readonly i18n = inject(I18nService);
  private readonly toast = inject(ToastService);

  /** The membership of the open dialog; `null` closes it. */
  readonly membership = input<RoleMembership | null>(null);
  readonly closed = output<void>();
  /** The server took the list. */
  readonly saved = output<void>();

  protected readonly busy = signal(false);
  protected readonly chosen = signal<readonly PickerPerson[]>([]);
  protected readonly taken = computed(() => this.chosen().map((p) => p.id));
  private readonly members = signal<readonly PickerPerson[]>([]);
  protected readonly find = (q: string) =>
    of(this.members().filter((m) => m.name.toLocaleLowerCase().includes(q.trim().toLocaleLowerCase())));

  constructor() {
    effect((onCleanup) => {
      const m = this.membership();
      this.chosen.set(m?.represents.map(person) ?? []);
      this.members.set([]);
      if (!m) return;
      const load = this.api.listVotingMembers(m.roleId).subscribe({
        next: (list) => this.members.set(list.filter((p) => p.principalId !== m.principalId).map(person)),
        error: (err: unknown) => this.refused(err),
      });
      onCleanup(() => load.unsubscribe());
    });
  }

  protected add(hit: PickerHit): void {
    this.chosen.update((list) => [...list, { id: hit.id, name: hit.name }]);
  }

  protected remove(id: string): void {
    this.chosen.update((list) => list.filter((p) => p.id !== id));
  }

  protected save(): void {
    const m = this.membership();
    if (!m || this.busy()) return;
    this.busy.set(true);
    this.api.setRepresents(m.id, this.taken()).subscribe({
      next: () => {
        this.busy.set(false);
        this.toast.show(this.i18n.translate('admin.common.saved'), 'success');
        this.closed.emit();
        this.saved.emit();
      },
      error: (err: unknown) => this.refused(err),
    });
  }

  private refused(err: unknown): void {
    this.busy.set(false);
    this.toast.show(this.i18n.translate(roleError(err)), 'error');
  }
}
