import { linkedSignal, type ResourceRef, type Signal } from '@angular/core';

/**
 * The value of a resource that stays while the resource reads again, so a list does not
 * fall back to its skeleton after each change. It is `undefined` before the first answer
 * and after an error. A resource in the error state throws on `value()`, so a view reads
 * this signal instead.
 */
export function kept<T>(resource: ResourceRef<T | undefined>): Signal<T | undefined> {
  return linkedSignal<{ readonly value: T | undefined; readonly loading: boolean }, T | undefined>({
    source: () => ({
      value: resource.hasValue() ? resource.value() : undefined,
      loading: resource.isLoading(),
    }),
    computation: (now, previous) =>
      now.value !== undefined ? now.value : now.loading ? previous?.value : undefined,
  });
}
