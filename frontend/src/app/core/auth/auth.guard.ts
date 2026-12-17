import { inject } from '@angular/core';
import { type CanActivateFn, Router } from '@angular/router';
import { map } from 'rxjs/operators';
import { ToastService } from '@stupa-makers/ui-kit';
import { I18nService } from '@core/i18n/i18n.service';
import { AuthService } from './auth.service';

/**
 * Protects OIDC routes. The flow:
 * 1. The guard loads the principal once through `ensureLoaded`. It then decides
 *    synchronously.
 * 2. If there is no session, the guard starts the OIDC login with a full redirect
 *    and cancels the navigation. The login returns to the URL of that navigation.
 * 3. If `route.data.permission` (global) or `route.data.teamPermission` (a
 *    team permission in any team, or the admin role) is set and the
 *    principal holds none of them, the guard sends the user to the 403 page
 *    (`/forbidden`).
 *
 * RBAC here is only UX. The server stays authoritative. The guard decides after it
 * loads the real principal. It never rejects before it checks the permissions.
 *
 * A login that just came back without a session goes home, so the guard does not loop. A team
 * member may see the meetings of that team without team.meeting.run or team.protocol.edit; the server
 * also scopes and authorizes. A member of a team with an assigned cost center sees the budget
 * tab without global org.finance.* permissions; the server returns only the assigned subtrees. A
 * delegation recipient can be an external user with no permission and no team, so some routes
 * let any authenticated user through; the server returns the content or a 403.
 */
export const authGuard: CanActivateFn = (route, state) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const toast = inject(ToastService);
  const i18n = inject(I18nService);

  return auth.ensureLoaded().pipe(
    map((principal) => {
      if (!principal) {
        if (auth.loginJustFailed()) {
          toast.show(i18n.translate('auth.loginFailed'), 'error');
          return router.createUrlTree(['/']);
        }
        auth.login(state?.url);
        return false;
      }
      const permission = route.data['permission'] as string | string[] | undefined;
      const required = permission === undefined ? [] : ([] as string[]).concat(permission);
      const teamPermission = route.data['teamPermission'] as string | string[] | undefined;
      const teamRequired =
        teamPermission === undefined ? [] : ([] as string[]).concat(teamPermission);
      const gated = required.length > 0 || teamRequired.length > 0;
      const allowed =
        (required.length > 0 && auth.canAny(...required)) ||
        teamRequired.some((p) => auth.canInAnyTeam(p));
      if (gated && !allowed) {
        const allowTeam = route.data['allowTeamMember'] === true;
        if (allowTeam && auth.teams().length > 0) {
          return true;
        }
        if (route.data['allowTeamMember'] === true && auth.inAnyTeam()) {
          return true;
        }
        if (
          route.data['allowScopedBudgetView'] === true &&
          auth.hasScopedBudgetView()
        ) {
          return true;
        }
        if (route.data['allowAuthenticated'] === true) {
          return true;
        }
        toast.show(i18n.translate('rbac.forbidden'), 'error');
        return router.createUrlTree(['/forbidden']);
      }
      return true;
    }),
  );
};
