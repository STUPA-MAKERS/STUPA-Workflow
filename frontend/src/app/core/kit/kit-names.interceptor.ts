import { HttpResponse, type HttpInterceptorFn } from '@angular/common/http';
import { map } from 'rxjs';
import { withKitNames } from './kit-names';

/**
 * Give each JSON answer of the API the field names of the ui-kit next to the names of the
 * app (`withKitNames`), so the views of the kit read their own names (spec 003702). It sits
 * innermost, so the cache and every reader see the same answer. Delete it with
 * `kit-names.ts` once the ui-kit uses the new names.
 */
export const kitNamesInterceptor: HttpInterceptorFn = (req, next) =>
  next(req).pipe(
    map((event) =>
      event instanceof HttpResponse && event.body !== null && typeof event.body === 'object'
        ? event.clone({ body: withKitNames(event.body) })
        : event,
    ),
  );
