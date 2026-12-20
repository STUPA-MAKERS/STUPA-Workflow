import { type Signal, effect, signal, untracked } from '@angular/core';
import type { LoadSource } from '@stupa-makers/ui-kit';
import type { Observable } from 'rxjs';

/** A read that follows its parameters. */
export interface StaffRead<T> extends LoadSource<T> {
  /**
   * The last answer. It stays while the read runs again, so a list does not fall back to
   * its skeleton after each change. It is `undefined` before the first answer and after an
   * error.
   */
  readonly value: Signal<T | undefined>;
  reload(): void;
}

/**
 * Reads again each time a parameter changes, and drops the answer of an older read. It
 * has the signals that `toLoadState` of the ui-kit reads. The pages of the feature use it
 * and not the resource of Angular, because the resource code would go into the start
 * bundle (spec 002003). Call it in an injection context.
 */
export function reads<P, T>(options: {
  readonly params: () => P;
  readonly stream: (request: { readonly params: P }) => Observable<T>;
}): StaffRead<T> {
  const value = signal<T | undefined>(undefined);
  const isLoading = signal(true);
  const error = signal<unknown>(undefined);
  const turn = signal(0);
  effect((onCleanup) => {
    turn();
    const params = options.params();
    untracked(() => {
      isLoading.set(true);
      error.set(undefined);
      const read = options.stream({ params }).subscribe({
        next: (answer) => {
          value.set(answer);
          isLoading.set(false);
        },
        error: (reason: unknown) => {
          value.set(undefined);
          error.set(reason ?? true);
          isLoading.set(false);
        },
        complete: () => isLoading.set(false),
      });
      onCleanup(() => read.unsubscribe());
    });
  });
  return {
    value: value.asReadonly(),
    isLoading: isLoading.asReadonly(),
    error: error.asReadonly(),
    reload: () => turn.update((count) => count + 1),
  };
}
