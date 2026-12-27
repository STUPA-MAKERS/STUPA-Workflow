import { inject } from '@angular/core';
import type { CanMatchFn, Routes } from '@angular/router';
import { authGuard } from '@core/auth/auth.guard';
import { homeRedirectGuard } from '@core/auth/home-redirect.guard';
import { featureMatch } from '@core/features/feature.guard';
import { FeatureService } from '@core/features/feature.service';
import { leaveUnsaved } from '@stupa-makers/ui-kit';
import { ShellComponent } from './layout/shell.component';
import { eventAddress } from './pages/events/event-address.guard';
import { orderAddress } from './pages/orders/order-address.guard';
import {
  ADMIN_AREA_PERMISSIONS,
  BUDGET_PERMISSIONS,
  ORDER_PERMISSIONS,
  VOTING_GREMIUM_PERMISSIONS,
} from './layout/nav.service';

/**
 * Routing skeleton. `authGuard` protects the OIDC areas. Some areas also need an RBAC
 * permission: a global one (`data.permission`) or a gremium one in any gremium
 * (`data.gremiumPermission`). `data.chrome: false` shows the page without the frame of the
 * shell (no rail and no bars), for the beamer.
 *
 * The beamer route comes before `voting`, because the child `:id` of `voting` would match
 * `beamer` too. Gremium rights (`session.manage`, `vote.cast`) go through
 * `gremiumPermission`, never through the global `permission` list. The votes guard runs per
 * child, because `:id` admits more people than the list, and the list stays open to them,
 * or the way back from a vote ends on /forbidden. A route without a gate (applications,
 * tasks, the meetings of a delegation recipient) relies on the server, which filters by
 * owner and scope. The flow
 * editor lists both permission keys, because the save accepts either. The `frame` mode is
 * route data, because route data wins over a `?frame=` query parameter in the input
 * binding. The redirects keep old bookmarks and shared links working. The old German URLs
 * (spec 000592) have no route here: `LegacyUrlSerializer` reads them as their English URLs.
 * `/apply/<type>` (spec 001170) is a child without a component of `apply`, so the wizard
 * stays the same instance while "Weiter" and the browser buttons change the type, and keeps
 * its answers and files. `apply/confirmation` comes first, or `:type` would match it.
 * A route of a feature with a switch has `featureMatch`: while the feature is off, the route
 * does not match and the catch-all route shows "Seite nicht gefunden".
 * `/protocols/:id` matches only an id (`idAt(1)`), so `/protocols/<slug>` is the page of a
 * Gremium (spec 002400); the old link to one protocol leads to `/protocols/<slug>/<id>`
 * (spec 003502).
 */
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Match only when the URL segment at `index` is an id. */
const idAt =
  (index: number): CanMatchFn =>
  (_route, segments) =>
    UUID.test(segments[index]?.path ?? '');

export const routes: Routes = [
  {
    path: '',
    component: ShellComponent,
    children: [
      {
        path: '',
        canActivate: [homeRedirectGuard],
        loadComponent: () => import('./pages/home.component').then((m) => m.HomeComponent),
      },
      {
        path: 'apply/confirmation',
        data: { title: 'apply.confirm.heading', contextual: true },
        loadComponent: () =>
          import('./features/apply/apply-confirmation.component').then(
            (m) => m.ApplyConfirmationComponent,
          ),
      },
      {
        path: 'apply',
        data: { title: 'apply.title', wide: true },
        loadComponent: () =>
          import('./features/apply/apply-wizard.component').then((m) => m.ApplyWizardComponent),
        children: [
          { path: '', children: [] },
          { path: ':type', children: [] },
        ],
      },
      {
        path: 'login',
        canActivate: [homeRedirectGuard],
        data: { title: 'login.heading' },
        loadComponent: () => import('./pages/login/login.component').then((m) => m.LoginComponent),
      },
      {
        path: 'my-applications',
        data: { title: 'myApps.heading', wide: true },
        loadComponent: () =>
          import('./features/apply/my-applications.component').then(
            (m) => m.MyApplicationsComponent,
          ),
        children: [
          {
            path: '',
            loadComponent: () =>
              import('./features/apply/my-applications-none.component').then(
                (m) => m.MyApplicationsNoneComponent,
              ),
          },
          {
            path: ':id',
            data: { title: 'status.heading', parent: ['my-applications'] },
            loadComponent: () =>
              import('./features/apply/status-timeline.component').then(
                (m) => m.StatusTimelineComponent,
              ),
          },
        ],
      },
      {
        path: 'stop-observing',
        data: { title: 'observers.end.title' },
        loadComponent: () =>
          import('./features/apply/stop-observing/stop-observing.component').then(
            (m) => m.StopObservingComponent,
          ),
      },
      {
        path: 'decisions',
        canMatch: [featureMatch('meetings', 'public')],
        data: { title: 'publicDecisions.title', kind: 'decisions' },
        loadComponent: () =>
          import('./features/public-protocols/public-gremien.component').then(
            (m) => m.PublicGremienComponent,
          ),
      },
      {
        path: 'decisions/:committee',
        canMatch: [featureMatch('meetings', 'public')],
        data: { title: 'publicDecisions.title' },
        loadComponent: () =>
          import('./features/public-protocols/public-decisions.component').then(
            (m) => m.PublicDecisionsComponent,
          ),
        children: [
          { path: '', children: [] },
          {
            path: ':id',
            loadComponent: () =>
              import('./features/public-protocols/public-decision-detail.component').then(
                (m) => m.PublicDecisionDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'protocols',
        canMatch: [featureMatch('meetings', 'public')],
        data: { title: 'publicProtocols.title', kind: 'protocols' },
        loadComponent: () =>
          import('./features/public-protocols/public-gremien.component').then(
            (m) => m.PublicGremienComponent,
          ),
      },
      {
        path: 'protocols/:id',
        canMatch: [featureMatch('meetings', 'public'), idAt(1)],
        data: { title: 'publicProtocols.title' },
        loadComponent: () =>
          import('./features/public-protocols/public-protocol-detail.component').then(
            (m) => m.PublicProtocolDetailComponent,
          ),
      },
      {
        path: 'protocols/:committee',
        canMatch: [featureMatch('meetings', 'public')],
        data: { title: 'publicProtocols.title' },
        loadComponent: () =>
          import('./features/public-protocols/public-protocols.component').then(
            (m) => m.PublicProtocolsComponent,
          ),
        children: [
          { path: '', children: [] },
          {
            path: ':id',
            loadComponent: () =>
              import('./features/public-protocols/public-protocol-detail.component').then(
                (m) => m.PublicProtocolDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'public-calendar',
        canMatch: [featureMatch('calendar', 'public')],
        data: { title: 'calendar.public.title', wide: true, public: true },
        loadComponent: () =>
          import('./features/calendar/calendar.component').then((m) => m.CalendarComponent),
      },
      {
        path: 'accessibility',
        data: { title: 'a11yStatement.title' },
        loadComponent: () =>
          import('./features/accessibility/accessibility-statement.component').then(
            (m) => m.AccessibilityStatementComponent,
          ),
      },
      {
        path: 'j/:code',
        canMatch: [featureMatch('meetings')],
        data: { title: 'guests.page.routeTitle', chrome: false },
        loadComponent: () =>
          import('./features/public-meeting/public-meeting.component').then(
            (m) => m.PublicMeetingComponent,
          ),
      },
      {
        /** The old start page; the start page is the activity now (spec 001300, 000758). */
        path: 'dashboard',
        pathMatch: 'full',
        redirectTo: () => inject(FeatureService).home(),
      },
      {
        path: 'applications',
        data: { title: 'nav.applications', wide: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/applications/applications-list.component').then(
            (m) => m.ApplicationsListComponent,
          ),
        children: [
          {
            path: '',
            data: { fab: true },
            loadComponent: () =>
              import('./pages/applications/applications-none.component').then(
                (m) => m.ApplicationsNoneComponent,
              ),
          },
          {
            path: ':id',
            data: { title: 'applications.detail.crumb', parent: ['applications'] },
            loadComponent: () =>
              import('./pages/applications/applications-detail.component').then(
                (m) => m.ApplicationsDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'tasks',
        data: { title: 'nav.tasks', wide: true },
        canActivate: [authGuard],
        loadComponent: () => import('./pages/tasks/tasks.component').then((m) => m.TasksComponent),
        children: [
          {
            path: '',
            loadComponent: () =>
              import('./pages/tasks/tasks-none.component').then((m) => m.TasksNoneComponent),
          },
          {
            path: 'todo/:cardId',
            canMatch: [featureMatch('todos')],
            data: { title: 'todos.card.pageTitle', parent: ['tasks'] },
            loadComponent: () =>
              import('./pages/tasks/task-todo.component').then((m) => m.TaskTodoComponent),
          },
          {
            path: ':id',
            data: { title: 'applications.detail.crumb', parent: ['tasks'] },
            loadComponent: () =>
              import('./pages/applications/applications-detail.component').then(
                (m) => m.ApplicationsDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'voting/projector',
        canMatch: [featureMatch('meetings', 'voting')],
        data: { title: 'beamer.title', gremiumPermission: 'session.manage', chrome: false },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./features/voting/beamer.component').then((m) => m.BeamerComponent),
      },
      {
        path: 'voting/projector/:id',
        canMatch: [featureMatch('meetings', 'voting')],
        data: { title: 'beamer.title', gremiumPermission: 'session.manage', chrome: false },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./features/voting/beamer.component').then((m) => m.BeamerComponent),
      },
      { path: 'voting/vote/:id', redirectTo: 'voting/:id' },
      { path: 'voting/meeting/:id', redirectTo: 'voting' },
      {
        path: 'voting',
        canMatch: [featureMatch('voting')],
        data: { title: 'nav.voting', gremiumPermission: VOTING_GREMIUM_PERMISSIONS, wide: true },
        canActivateChild: [authGuard],
        loadComponent: () =>
          import('./features/voting/voting-page/voting.component').then((m) => m.VotingComponent),
        children: [
          {
            path: '',
            data: { allowAuthenticated: true },
            loadComponent: () =>
              import('./features/voting/voting-page/voting-none.component').then(
                (m) => m.VotingNoneComponent,
              ),
          },
          {
            path: ':id',
            data: {
              title: 'voting.cast.heading',
              parent: ['voting'],
              gremiumPermission: VOTING_GREMIUM_PERMISSIONS,
              allowAuthenticated: true,
            },
            loadComponent: () =>
              import('./features/voting/vote-cast.component').then((m) => m.VoteCastComponent),
          },
        ],
      },
      {
        path: 'meetings',
        canMatch: [featureMatch('meetings')],
        data: {
          title: 'nav.meetings',
          permission: ['meeting.view_all', 'meeting.edit_all'],
          gremiumPermission: ['session.manage'],
          allowCommitteeMember: true,
          wide: true,
        },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./features/meetings/meetings.component').then((m) => m.MeetingsComponent),
      },
      {
        path: 'meetings/:id',
        canMatch: [featureMatch('meetings')],
        data: {
          title: 'meetings.detailCrumb',
          parent: ['meetings'],
          permission: ['meeting.view_all', 'meeting.edit_all'],
          gremiumPermission: ['session.manage'],
          allowCommitteeMember: true,
          allowAuthenticated: true,
          wide: true,
        },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./features/meetings/meetings.component').then((m) => m.MeetingsComponent),
      },
      // The tab Gremien is the tab Teams (spec 003072): an old link to a Gremium opens its
      // inherent team, which the list finds by `?gremium=`.
      { path: 'committees', pathMatch: 'full', redirectTo: 'teams' },
      {
        path: 'committees/:id',
        redirectTo: ({ params }) => `/teams?gremium=${encodeURIComponent(params['id'] ?? '')}`,
      },
      {
        path: 'teams',
        data: {
          title: 'nav.gremien',
          permission: ['gremium.view_all', 'team.create'],
          allowTeamMember: true,
          wide: true,
        },
        canActivateChild: [authGuard],
        loadComponent: () =>
          import('./features/gremien/gremien-page/gremien.component').then((m) => m.GremienComponent),
        children: [
          {
            path: '',
            data: { permission: ['gremium.view_all', 'team.create'], allowTeamMember: true },
            loadComponent: () =>
              import('./features/gremien/gremien-none/gremien-none.component').then(
                (m) => m.GremienNoneComponent,
              ),
          },
          {
            path: ':id',
            data: {
              title: 'gremien.title',
              parent: ['teams'],
              permission: ['gremium.view_all', 'team.create'],
              allowTeamMember: true,
            },
            loadComponent: () =>
              import('./features/gremien/gremium-detail/gremium-detail.component').then(
                (m) => m.GremiumDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'budget',
        canMatch: [featureMatch('budget')],
        data: { title: 'nav.budget', permission: BUDGET_PERMISSIONS, allowScopedBudgetView: true, wide: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/budget/budget-dashboard.component').then(
            (m) => m.BudgetDashboardComponent,
          ),
      },
      {
        path: 'budget/plan',
        canMatch: [featureMatch('budget')],
        data: {
          title: 'budget.view.plan',
          permission: BUDGET_PERMISSIONS,
          allowScopedBudgetView: true,
          parent: ['budget'],
          wide: true,
        },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/budget/plan/budget-plan.component').then((m) => m.BudgetPlanComponent),
      },
      {
        path: 'expenses',
        canMatch: [featureMatch('budget')],
        data: { title: 'nav.expenses', permission: BUDGET_PERMISSIONS, wide: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/expenses/expenses.component').then((m) => m.ExpensesComponent),
      },
      {
        path: 'orders',
        canMatch: [featureMatch('orders')],
        data: { title: 'nav.orders', permission: ORDER_PERMISSIONS, wide: true },
        canActivate: [authGuard, orderAddress],
        loadComponent: () =>
          import('./pages/orders/orders-page.component').then((m) => m.OrdersPageComponent),
        children: [
          {
            path: '',
            pathMatch: 'full',
            data: { none: { icon: 'package', heading: '', emptyHeading: '' } },
            loadComponent: () =>
              import('./pages/orders/order-none').then((m) => m.OrderNoneComponent),
          },
          {
            path: 'new',
            data: { permission: ['order.manage'] },
            canActivate: [authGuard],
            canDeactivate: [leaveUnsaved],
            loadComponent: () =>
              import('./pages/orders/order-form.component').then((m) => m.OrderFormComponent),
          },
          {
            path: ':id/edit',
            data: { permission: ['order.manage'] },
            canActivate: [authGuard],
            canDeactivate: [leaveUnsaved],
            loadComponent: () =>
              import('./pages/orders/order-form.component').then((m) => m.OrderFormComponent),
          },
          {
            path: ':id',
            loadComponent: () =>
              import('./pages/orders/order-detail.component').then((m) => m.OrderDetailComponent),
          },
        ],
      },
      {
        path: 'documents',
        canMatch: [featureMatch('documents')],
        data: { title: 'nav.documents', wide: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/documents/documents-page.component').then((m) => m.DocumentsPageComponent),
        children: [
          {
            path: '',
            pathMatch: 'full',
            data: { none: { icon: 'file', heading: '', emptyHeading: '' } },
            loadComponent: () =>
              import('./pages/documents/document-none').then((m) => m.DocumentNoneComponent),
          },
          {
            path: 'new',
            data: { permission: ['document.manage'] },
            canActivate: [authGuard],
            canDeactivate: [leaveUnsaved],
            loadComponent: () =>
              import('./pages/documents/document-form.component').then((m) => m.DocumentFormComponent),
          },
          {
            path: ':id',
            loadComponent: () =>
              import('./pages/documents/document-detail.component').then((m) => m.DocumentDetailComponent),
          },
        ],
      },
      {
        path: 'events',
        canMatch: [featureMatch('events')],
        data: { title: 'nav.events', wide: true },
        canActivate: [authGuard, eventAddress],
        loadComponent: () =>
          import('./pages/events/events-page.component').then((m) => m.EventsPageComponent),
        children: [
          {
            path: '',
            pathMatch: 'full',
            data: { none: { icon: 'mappin', heading: '', emptyHeading: '' } },
            loadComponent: () =>
              import('./pages/events/event-none').then((m) => m.EventNoneComponent),
          },
          {
            path: 'new',
            canDeactivate: [leaveUnsaved],
            loadComponent: () =>
              import('./pages/events/event-form.component').then((m) => m.EventFormComponent),
          },
          {
            path: ':id/edit',
            canDeactivate: [leaveUnsaved],
            loadComponent: () =>
              import('./pages/events/event-form.component').then((m) => m.EventFormComponent),
          },
          {
            path: ':id',
            loadComponent: () =>
              import('./pages/events/event-detail.component').then((m) => m.EventDetailComponent),
          },
        ],
      },
      {
        path: 'invoices',
        canMatch: [featureMatch('invoices')],
        data: { title: 'nav.invoices', permission: BUDGET_PERMISSIONS, wide: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/invoices/invoices.component').then((m) => m.InvoicesComponent),
      },
      {
        path: 'activity',
        canMatch: [featureMatch('activity')],
        data: { title: 'nav.activity', wide: true, fab: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/activity/activity.component').then((m) => m.ActivityComponent),
      },
      {
        /** The graph of the elements and their relations (spec 001420), behind `graph.view` (spec 001421). */
        path: 'graph',
        canMatch: [featureMatch('graph')],
        data: { title: 'nav.graph', permission: 'graph.view', wide: true },
        canActivate: [authGuard],
        loadComponent: () => import('./pages/graph/graph.component').then((m) => m.GraphComponent),
      },
      {
        path: 'calendar',
        canMatch: [featureMatch('calendar')],
        data: { title: 'nav.calendar', wide: true },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./features/calendar/calendar.component').then((m) => m.CalendarComponent),
      },
      {
        path: 'todos',
        canMatch: [featureMatch('todos')],
        data: { title: 'nav.todos', wide: true },
        canActivate: [authGuard],
        loadComponent: () => import('./pages/todos/todos.component').then((m) => m.TodosComponent),
      },
      {
        path: 'todos/:boardId',
        canMatch: [featureMatch('todos')],
        data: { title: 'nav.todos', wide: true },
        canActivate: [authGuard],
        loadComponent: () => import('./pages/todos/todos.component').then((m) => m.TodosComponent),
      },
      {
        path: 'admin',
        data: { wide: true, frame: 'admin' },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/admin/admin-list/admin-list.component').then(
            (m) => m.AdminListComponent,
          ),
        children: [
          {
            path: 'budgets',
            canMatch: [featureMatch('budget')],
            data: {
              title: 'admin.budgets.title',
              permission: 'budget.structure',
              parent: ['admin'],
              wide: true,
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/budgets/admin-budgets.component').then((m) => m.AdminBudgetsComponent),
          },
          { path: 'cost-centres', redirectTo: 'budgets', pathMatch: 'full' },
          { path: 'budget-pots', redirectTo: 'budgets', pathMatch: 'full' },
          {
            path: '',
            pathMatch: 'full',
            data: {
              title: 'nav.admin',
              permission: ADMIN_AREA_PERMISSIONS,
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/admin-home.component').then((m) => m.AdminHomeComponent),
          },
          {
            path: 'users',
            data: { title: 'admin.users.title', permission: 'admin.users', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/users/users.component').then((m) => m.UsersComponent),
          },
          {
            path: 'roles',
            data: { title: 'admin.roles.title', permission: 'admin.roles', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/roles/roles.component').then((m) => m.AdminRolesComponent),
          },
          {
            path: 'group-mappings',
            data: { title: 'admin.groupMappings.title', permission: 'admin.group_mappings', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/group-mappings/group-mappings.component').then(
                (m) => m.GroupMappingsComponent,
              ),
          },
          {
            path: 'mail-templates',
            data: { title: 'admin.mailTemplates.title', permission: 'admin.notifications', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/mail-templates/mail-templates.component').then(
                (m) => m.MailTemplatesComponent,
              ),
          },
          {
            path: 'forms/:id',
            data: {
              title: 'admin.forms.edit',
              permission: 'form.configure',
              parent: ['admin', 'admin/forms'],
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/forms/form-editor.component').then((m) => m.FormEditorComponent),
          },
          {
            path: 'flow',
            data: {
              title: 'admin.flow.title',
              permission: ['flow.configure', 'admin.types'],
              parent: ['admin'],
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/flow/flow-editor.component').then((m) => m.FlowEditorComponent),
          },
          {
            path: 'forms',
            data: { title: 'admin.forms.listTitle', permission: 'form.configure', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/forms/forms-list.component').then((m) => m.FormsListComponent),
          },
          {
            path: 'backups',
            data: { title: 'admin.backups.title', permission: 'backup.manage', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/backups/backups.component').then(
                (m) => m.BackupsComponent,
              ),
          },
          {
            path: 'login-settings',
            data: { title: 'admin.loginSettings.title', permission: 'admin.users', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/login-settings/login-settings.component').then(
                (m) => m.LoginSettingsComponent,
              ),
          },
          {
            path: 'privacy',
            data: { title: 'admin.privacy.title', permission: 'privacy.manage', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/privacy/privacy.component').then(
                (m) => m.PrivacyComponent,
              ),
          },
          {
            path: 'committees',
            data: { title: 'admin.gremien.title', permission: 'admin.gremien', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/committees/gremien.component').then((m) => m.AdminGremienComponent),
          },
          {
            path: 'committees/:id/members',
            data: { title: 'admin.gremien.membersOf', permission: 'admin.gremien', parent: ['admin', 'admin/committees'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/committees/gremium-members.component').then(
                (m) => m.GremiumMembersComponent,
              ),
          },
          {
            path: 'committees/:id/substitutes',
            canMatch: [featureMatch('meetings')],
            data: { title: 'admin.substitutes.title', permission: 'admin.delegations', parent: ['admin', 'admin/committees'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/committees/substitute-pool.component').then(
                (m) => m.SubstitutePoolComponent,
              ),
          },
          {
            path: 'branding',
            data: { title: 'admin.brand.title', permission: 'admin.site', parent: ['admin'], section: 'branding' },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/branding/branding-editor.component').then(
                (m) => m.BrandingEditorComponent,
              ),
          },
          {
            path: 'texts',
            data: { title: 'admin.texts.title', permission: 'admin.site', parent: ['admin'], section: 'texts' },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/branding/branding-editor.component').then(
                (m) => m.BrandingEditorComponent,
              ),
          },
          {
            path: 'translations',
            data: { title: 'admin.translations.texts', permission: 'admin.translations', parent: ['admin'], part: 'texts' },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/translations/translations.component').then(
                (m) => m.AdminTranslationsComponent,
              ),
          },
          {
            path: 'translations/languages',
            data: {
              title: 'admin.translations.languages',
              permission: 'admin.translations',
              parent: ['admin'],
              part: 'languages',
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/translations/translations.component').then(
                (m) => m.AdminTranslationsComponent,
              ),
          },
          {
            path: 'cd-variants',
            data: { title: 'admin.cdVariants.title', permission: 'admin.cd_variants', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/cd-variants/cd-variants.component').then(
                (m) => m.AdminCdVariantsComponent,
              ),
          },
          {
            path: 'calendars',
            canMatch: [featureMatch('calendar')],
            data: { title: 'admin.calendars.title', permission: 'admin.calendars', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/calendars/calendars.component').then(
                (m) => m.AdminCalendarsComponent,
              ),
          },
          {
            path: 'webhooks',
            data: { title: 'admin.webhook.title', permission: 'webhook.manage', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/webhooks/webhooks.component').then((m) => m.WebhooksComponent),
          },
          {
            path: 'features',
            data: { title: 'admin.features.title', permission: ['admin.features'], parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/features/features.component').then(
                (m) => m.FeaturesComponent,
              ),
          },
          {
            path: 'documents',
            canMatch: [featureMatch('documents')],
            data: {
              title: 'admin.documents.assignments',
              permission: ['admin.documents'],
              parent: ['admin'],
              part: 'assignments',
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/documents/documents-admin.component').then(
                (m) => m.DocumentsAdminComponent,
              ),
          },
          {
            path: 'documents/forms',
            canMatch: [featureMatch('documents')],
            data: { title: 'admin.documents.forms', permission: ['admin.documents'], parent: ['admin'], part: 'forms' },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/documents/documents-admin.component').then(
                (m) => m.DocumentsAdminComponent,
              ),
          },
          {
            path: 'documents/forms/:id',
            canMatch: [featureMatch('documents')],
            data: {
              title: 'admin.documents.formTitle',
              permission: ['admin.documents'],
              parent: ['admin', 'admin/documents/forms'],
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/documents/document-form-editor.component').then(
                (m) => m.DocumentFormEditorComponent,
              ),
          },
          {
            path: 'documents/assignments/:typeId',
            canMatch: [featureMatch('documents')],
            data: {
              title: 'admin.documents.assignmentTitle',
              permission: ['admin.documents'],
              parent: ['admin', 'admin/documents'],
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/documents/document-assignment.component').then(
                (m) => m.DocumentAssignmentComponent,
              ),
          },
          {
            path: 'paperless',
            canMatch: [featureMatch('paperless')],
            data: { title: 'admin.paperless.title', permission: ['admin.paperless'], parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/paperless/paperless.component').then(
                (m) => m.PaperlessComponent,
              ),
          },
          {
            path: 'paperless/refused',
            canMatch: [featureMatch('paperless')],
            data: { title: 'admin.paperless.refusals', permission: ['admin.paperless'], parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/paperless/paperless-refused.component').then(
                (m) => m.PaperlessRefusedComponent,
              ),
          },
          {
            path: 'pretix',
            canMatch: [featureMatch('pretix')],
            data: { title: 'admin.pretix.title', permission: ['admin.pretix'], parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/pretix/pretix.component').then((m) => m.PretixComponent),
          },
          {
            path: 'pretix/failed',
            canMatch: [featureMatch('pretix')],
            data: { title: 'admin.pretix.failed', permission: ['admin.pretix'], parent: ['admin'], source: 'pretix' },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/sales-failed/sales-failed.component').then((m) => m.SalesFailedComponent),
          },
          {
            path: 'mollie',
            canMatch: [featureMatch('mollie')],
            data: { title: 'admin.mollie.title', permission: ['admin.mollie'], parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/mollie/mollie.component').then((m) => m.MollieComponent),
          },
          {
            path: 'mollie/failed',
            canMatch: [featureMatch('mollie')],
            data: { title: 'admin.mollie.failed', permission: ['admin.mollie'], parent: ['admin'], source: 'mollie' },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/sales-failed/sales-failed.component').then((m) => m.SalesFailedComponent),
          },
          {
            path: 'link-hosts',
            data: { title: 'admin.linkHosts.title', permission: ['admin.link_hosts'], parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/link-hosts/link-hosts.component').then((m) => m.LinkHostsComponent),
          },
          {
            path: 'help',
            data: { title: 'admin.help.title', permission: 'admin.site', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/help/help.component').then((m) => m.HelpComponent),
          },
          {
            path: 'committees/:id/roles',
            data: { title: 'admin.gremiumRoles.title', permission: 'gremien.gremium_roles', parent: ['admin', 'admin/committees'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/gremium-roles/gremium-roles.component').then(
                (m) => m.GremiumRolesComponent,
              ),
          },
          {
            path: 'oauth-grants',
            data: {
              title: 'admin.oauthGrants.title',
              permission: 'admin.users',
              parent: ['admin'],
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/oauth-grants/oauth-grants.component').then(
                (m) => m.AdminOAuthGrantsComponent,
              ),
          },
          {
            path: 'audit',
            data: { title: 'admin.audit.title', permission: 'audit.read', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/audit/audit-log.component').then((m) => m.AuditLogComponent),
          },
          {
            path: 'forced-status',
            data: { title: 'admin.forced.title', permission: 'audit.read', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/forced-status/forced-status.component').then(
                (m) => m.ForcedStatusComponent,
              ),
          },
          {
            path: 'delegations',
            canMatch: [featureMatch('meetings')],
            data: { title: 'admin.deleg.title', permission: 'admin.delegations', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/delegations/delegations.component').then(
                (m) => m.DelegationsComponent,
              ),
          },
          {
            path: 'order-statuses',
            canMatch: [featureMatch('orders')],
            data: {
              title: 'admin.statuses.title.order',
              permission: 'admin.order_statuses',
              parent: ['admin'],
              statusList: 'order',
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/statuses/statuses.component').then(
                (m) => m.AdminStatusesComponent,
              ),
          },
          {
            path: 'event-statuses',
            data: {
              title: 'admin.statuses.title.event',
              permission: 'admin.event_statuses',
              parent: ['admin'],
              statusList: 'event',
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/statuses/statuses.component').then(
                (m) => m.AdminStatusesComponent,
              ),
          },
          {
            path: 'deadlines',
            data: { title: 'admin.deadlines.title', permission: 'admin.deadlines', parent: ['admin'] },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/deadlines/deadlines.component').then(
                (m) => m.AdminDeadlinesComponent,
              ),
          },
          {
            path: 'notifications',
            data: {
              title: 'admin.notifications.title',
              permission: 'admin.notifications',
              parent: ['admin'],
            },
            canActivate: [authGuard],
            loadComponent: () =>
              import('./pages/admin/notifications/notification-settings.component').then(
                (m) => m.NotificationSettingsComponent,
              ),
          },
        ],
      },
      {
        path: 'oauth/consent',
        data: { title: 'account.consent.title' },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/account/consent.component').then((m) => m.OAuthConsentComponent),
      },
      {
        path: 'account',
        data: { wide: true, frame: 'account' },
        canActivate: [authGuard],
        loadComponent: () =>
          import('./pages/admin/admin-list/admin-list.component').then(
            (m) => m.AdminListComponent,
          ),
        children: [
          {
            path: '',
            pathMatch: 'full',
            data: { title: 'account.frame.title' },
            loadComponent: () =>
              import('./pages/account/account-none.component').then(
                (m) => m.AccountNoneComponent,
              ),
          },
          {
            path: 'profile',
            data: { title: 'account.profile.title' },
            loadComponent: () =>
              import('./pages/account/profile.component').then((m) => m.AccountProfileComponent),
          },
          {
            path: 'notifications',
            data: { title: 'account.notifications.title' },
            loadComponent: () =>
              import('./pages/account/notifications.component').then(
                (m) => m.AccountNotificationsComponent,
              ),
          },
          {
            path: 'grants',
            data: { title: 'account.grants.title' },
            loadComponent: () =>
              import('./pages/account/grants.component').then((m) => m.AccountGrantsComponent),
          },
          {
            path: 'nextcloud',
            canMatch: [featureMatch('nextcloud')],
            data: { title: 'account.nextcloud.title' },
            loadComponent: () =>
              import('./pages/account/nextcloud.component').then((m) => m.AccountNextcloudComponent),
          },
          {
            path: 'calendar',
            redirectTo: '/calendar',
            pathMatch: 'full',
          },
        ],
      },
      {
        path: 'forbidden',
        data: { title: 'forbidden.heading' },
        loadComponent: () =>
          import('./pages/forbidden.component').then((m) => m.ForbiddenComponent),
      },
      {
        path: '**',
        loadComponent: () =>
          import('./pages/not-found.component').then((m) => m.NotFoundComponent),
      },
    ],
  },
];
