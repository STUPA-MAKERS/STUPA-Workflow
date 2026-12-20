import { inject } from '@angular/core';
import { type CanMatchFn, Router, type Routes } from '@angular/router';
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
  VOTING_TEAM_PERMISSIONS,
} from './layout/nav.service';

/** Keys that several routes need (spec 003537). */
const INTEGRATION_MANAGE = 'org.admin.integration.manage';
const TEAM_ADMIN = 'org.admin.team.manage';
const MEETING_RUN = 'team.meeting.run';

/**
 * Routing skeleton. `authGuard` protects the OIDC areas. Some areas also need an RBAC
 * permission: a global one (`data.permission`) or a team one in any team
 * (`data.teamPermission`). `data.chrome: false` shows the page without the frame of the
 * shell (no rail and no bars), for the beamer.
 *
 * The beamer route comes before `voting`, because the child `:id` of `voting` would match
 * `beamer` too. Team rights (`team.meeting.run`, `team.vote.cast`) go through
 * `teamPermission`, never through the global `permission` list. The votes guard runs per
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
 * The page of one team is `/protocols?team=<id>` and `/decisions?team=<id>` (`withTeam`,
 * specs 002400, 002401): the list, with the open protocol or decision in the pane at
 * `/protocols/<id>?team=<id>` and `/decisions/<id>?team=<id>` (specs 003502, 003503).
 * `/protocols/:id` without a team matches only an id (`idAt(1)`): the old link to one protocol
 * leads to the address in the list of its team; any other `/protocols/<text>`, for example an
 * old address with a slug, is "Seite nicht gefunden" (spec 002400).
 */
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Match only when the URL segment at `index` is an id. */
const idAt =
  (index: number): CanMatchFn =>
  (_route, segments) =>
    UUID.test(segments[index]?.path ?? '');

/** Match only when the address names one team (`?team=<id>`): the public page of that team. */
const withTeam: CanMatchFn = () =>
  inject(Router).getCurrentNavigation()?.extractedUrl.queryParamMap.getAll('team').length === 1;

/** The guard of each page that needs an account: one list for all routes keeps the first bundle small. */
const SIGNED_IN = [authGuard];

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
        canMatch: [featureMatch('meetings', 'public'), withTeam],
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
        path: 'decisions',
        canMatch: [featureMatch('meetings', 'public')],
        data: { title: 'publicDecisions.title', kind: 'decisions' },
        loadComponent: () =>
          import('./features/public-protocols/public-teams.component').then(
            (m) => m.PublicTeamsComponent,
          ),
      },
      {
        path: 'protocols',
        canMatch: [featureMatch('meetings', 'public'), withTeam],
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
        path: 'protocols',
        canMatch: [featureMatch('meetings', 'public')],
        data: { title: 'publicProtocols.title', kind: 'protocols' },
        loadComponent: () =>
          import('./features/public-protocols/public-teams.component').then(
            (m) => m.PublicTeamsComponent,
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
        canActivate: SIGNED_IN,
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
        canActivate: SIGNED_IN,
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
        data: { title: 'beamer.title', teamPermission: MEETING_RUN, chrome: false },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./features/voting/beamer.component').then((m) => m.BeamerComponent),
      },
      {
        path: 'voting/projector/:id',
        canMatch: [featureMatch('meetings', 'voting')],
        data: { title: 'beamer.title', teamPermission: MEETING_RUN, chrome: false },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./features/voting/beamer.component').then((m) => m.BeamerComponent),
      },
      { path: 'voting/vote/:id', redirectTo: 'voting/:id' },
      { path: 'voting/meeting/:id', redirectTo: 'voting' },
      {
        path: 'voting',
        canMatch: [featureMatch('voting')],
        data: { title: 'nav.voting', teamPermission: VOTING_TEAM_PERMISSIONS, wide: true },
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
              teamPermission: VOTING_TEAM_PERMISSIONS,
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
          permission: ['team.meeting.view', 'team.meeting.edit'],
          teamPermission: MEETING_RUN,
          allowTeamMember: true,
          wide: true,
        },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./features/meetings/meetings.component').then((m) => m.MeetingsComponent),
      },
      {
        path: 'meetings/:id',
        canMatch: [featureMatch('meetings')],
        data: {
          title: 'meetings.detailCrumb',
          parent: ['meetings'],
          permission: ['team.meeting.view', 'team.meeting.edit'],
          teamPermission: MEETING_RUN,
          allowTeamMember: true,
          allowAuthenticated: true,
          wide: true,
        },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./features/meetings/meetings.component').then((m) => m.MeetingsComponent),
      },
      // The tab Teams is the tab Teams (spec 003527): an old link to a Team opens its
      // inherent team, which the list finds by `?team=`.
      {
        path: 'teams',
        data: { title: 'nav.teams', wide: true },
        canActivateChild: [authGuard],
        loadComponent: () =>
          import('./features/teams/teams-page/teams.component').then((m) => m.TeamsComponent),
        children: [
          {
            path: '',
            loadComponent: () =>
              import('./features/teams/teams-none/teams-none.component').then(
                (m) => m.TeamsNoneComponent,
              ),
          },
          {
            path: ':id',
            data: {
              title: 'teams.title',
              parent: ['teams'],
            },
            loadComponent: () =>
              import('./features/teams/team-detail/team-detail.component').then(
                (m) => m.TeamDetailComponent,
              ),
          },
        ],
      },
      {
        path: 'budget',
        canMatch: [featureMatch('budget')],
        data: { title: 'nav.budget', permission: BUDGET_PERMISSIONS, allowScopedBudgetView: true, wide: true },
        canActivate: SIGNED_IN,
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
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./pages/budget/plan/budget-plan.component').then((m) => m.BudgetPlanComponent),
      },
      {
        path: 'expenses',
        canMatch: [featureMatch('budget')],
        data: { title: 'nav.expenses', permission: BUDGET_PERMISSIONS, wide: true },
        canActivate: SIGNED_IN,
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
            data: { permission: ['org.finance.order.manage'] },
            canActivate: SIGNED_IN,
            canDeactivate: [leaveUnsaved],
            loadComponent: () =>
              import('./pages/orders/order-form.component').then((m) => m.OrderFormComponent),
          },
          {
            path: ':id/edit',
            data: { permission: ['org.finance.order.manage'] },
            canActivate: SIGNED_IN,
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
        path: 'staff',
        canMatch: [featureMatch('staff')],
        data: { title: 'nav.staff', wide: true },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./pages/staff/staff-page.component').then((m) => m.StaffPageComponent),
      },
      {
        path: 'staff/employees/:id',
        canMatch: [featureMatch('staff')],
        data: { title: 'nav.staff', parent: ['staff'] },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./pages/staff/staff-employee.component').then((m) => m.StaffEmployeeComponent),
      },
      {
        path: 'documents',
        canMatch: [featureMatch('documents')],
        data: { title: 'nav.documents', wide: true },
        canActivate: SIGNED_IN,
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
            data: { permission: ['org.document.manage'] },
            canActivate: SIGNED_IN,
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
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./pages/invoices/invoices.component').then((m) => m.InvoicesComponent),
      },
      {
        path: 'activity',
        canMatch: [featureMatch('activity')],
        data: { title: 'nav.activity', wide: true, fab: true },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./pages/activity/activity.component').then((m) => m.ActivityComponent),
      },
      {
        /** The graph of the elements and their relations (spec 001420), behind `org.graph.view` (spec 001421). */
        path: 'graph',
        canMatch: [featureMatch('graph')],
        data: { title: 'nav.graph', permission: 'org.graph.view', wide: true },
        canActivate: SIGNED_IN,
        loadComponent: () => import('./pages/graph/graph.component').then((m) => m.GraphComponent),
      },
      {
        path: 'calendar',
        canMatch: [featureMatch('calendar')],
        data: { title: 'nav.calendar', wide: true },
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./features/calendar/calendar.component').then((m) => m.CalendarComponent),
      },
      {
        path: 'todos',
        canMatch: [featureMatch('todos')],
        data: { title: 'nav.todos', wide: true },
        canActivate: SIGNED_IN,
        loadComponent: () => import('./pages/todos/todos.component').then((m) => m.TodosComponent),
      },
      {
        path: 'todos/:boardId',
        canMatch: [featureMatch('todos')],
        data: { title: 'nav.todos', wide: true },
        canActivate: SIGNED_IN,
        loadComponent: () => import('./pages/todos/todos.component').then((m) => m.TodosComponent),
      },
      {
        path: 'admin',
        data: { wide: true, frame: 'admin' },
        canActivate: SIGNED_IN,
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
              permission: 'org.finance.budget.configure',
              parent: ['admin'],
              wide: true,
            },
            canActivate: SIGNED_IN,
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
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/admin-home.component').then((m) => m.AdminHomeComponent),
          },
          {
            path: 'users',
            data: { title: 'admin.users.title', permission: 'org.admin.user.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/users/users.component').then((m) => m.UsersComponent),
          },
          {
            path: 'roles',
            data: { title: 'admin.roles.title', permission: 'org.admin.role.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/roles/roles.component').then((m) => m.AdminRolesComponent),
          },
          {
            path: 'group-mappings',
            data: { title: 'admin.groupMappings.title', permission: 'org.admin.role.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/group-mappings/group-mappings.component').then(
                (m) => m.GroupMappingsComponent,
              ),
          },
          {
            path: 'mail-templates',
            data: { title: 'admin.mailTemplates.title', permission: 'org.admin.notification.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/mail-templates/mail-templates.component').then(
                (m) => m.MailTemplatesComponent,
              ),
          },
          {
            path: 'forms/:id',
            data: {
              title: 'admin.forms.edit',
              permission: 'org.admin.form.manage',
              parent: ['admin', 'admin/forms'],
            },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/forms/form-editor.component').then((m) => m.FormEditorComponent),
          },
          {
            path: 'flow',
            data: {
              title: 'admin.flow.title',
              permission: ['org.admin.flow.manage', 'org.admin.type.manage'],
              parent: ['admin'],
            },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/flow/flow-editor.component').then((m) => m.FlowEditorComponent),
          },
          {
            path: 'forms',
            data: { title: 'admin.forms.listTitle', permission: 'org.admin.form.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/forms/forms-list.component').then((m) => m.FormsListComponent),
          },
          {
            path: 'backups',
            data: { title: 'admin.backups.title', permission: 'org.backup.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/backups/backups.component').then(
                (m) => m.BackupsComponent,
              ),
          },
          {
            path: 'login-settings',
            data: { title: 'admin.loginSettings.title', permission: 'org.admin.user.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/login-settings/login-settings.component').then(
                (m) => m.LoginSettingsComponent,
              ),
          },
          {
            path: 'privacy',
            data: { title: 'admin.privacy.title', permission: ['org.privacy.erase', 'org.privacy.export', 'org.admin.privacy.manage'], parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/privacy/privacy.component').then(
                (m) => m.PrivacyComponent,
              ),
          },
          {
            path: 'teams',
            data: { title: 'admin.teams.title', permission: TEAM_ADMIN, parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/teams/teams.component').then((m) => m.AdminTeamsComponent),
          },
          {
            path: 'teams/new',
            data: { title: 'admin.teams.new', permission: TEAM_ADMIN, parent: ['admin', 'admin/teams'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/teams/team-settings/team-settings.component').then(
                (m) => m.TeamSettingsComponent,
              ),
          },
          {
            path: 'teams/:id',
            data: { title: 'admin.teams.edit', permission: TEAM_ADMIN, parent: ['admin', 'admin/teams'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/teams/team-settings/team-settings.component').then(
                (m) => m.TeamSettingsComponent,
              ),
          },
          {
            path: 'teams/:id/members',
            data: { title: 'admin.teams.membersOf', permission: TEAM_ADMIN, parent: ['admin', 'admin/teams'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/teams/team-members.component').then(
                (m) => m.TeamMembersComponent,
              ),
          },
          {
            path: 'teams/:id/substitutes',
            canMatch: [featureMatch('meetings')],
            data: { title: 'admin.substitutes.title', permission: 'org.admin.office.assign', parent: ['admin', 'admin/teams'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/teams/substitute-pool.component').then(
                (m) => m.SubstitutePoolComponent,
              ),
          },
          {
            path: 'branding',
            data: { title: 'admin.brand.title', permission: 'org.admin.site.manage', parent: ['admin'], section: 'branding' },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/branding/branding-editor.component').then(
                (m) => m.BrandingEditorComponent,
              ),
          },
          {
            path: 'texts',
            data: { title: 'admin.texts.title', permission: 'org.admin.site.manage', parent: ['admin'], section: 'texts' },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/branding/branding-editor.component').then(
                (m) => m.BrandingEditorComponent,
              ),
          },
          {
            path: 'translations',
            data: { title: 'admin.translations.title', permission: 'org.admin.translation.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/translations/translations.component').then(
                (m) => m.AdminTranslationsComponent,
              ),
          },
          {
            path: 'cd-variants',
            data: { title: 'admin.cdVariants.title', permission: 'org.admin.cd_variant.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/cd-variants/cd-variants.component').then(
                (m) => m.AdminCdVariantsComponent,
              ),
          },
          {
            path: 'calendars',
            canMatch: [featureMatch('calendar')],
            data: { title: 'admin.calendars.title', permission: INTEGRATION_MANAGE, parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/calendars/calendars.component').then(
                (m) => m.AdminCalendarsComponent,
              ),
          },
          {
            path: 'webhooks',
            data: { title: 'admin.webhook.title', permission: 'org.admin.webhook.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/webhooks/webhooks.component').then((m) => m.WebhooksComponent),
          },
          {
            path: 'features',
            data: { title: 'admin.features.title', permission: ['org.admin.feature.manage'], parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/features/features.component').then(
                (m) => m.FeaturesComponent,
              ),
          },
          {
            path: 'documents',
            canMatch: [featureMatch('documents')],
            data: { title: 'admin.documents.title', permission: ['org.admin.doc_template.manage'], parent: ['admin'] },
            canActivate: SIGNED_IN,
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
              permission: ['org.admin.doc_template.manage'],
              parent: ['admin', 'admin/documents'],
            },
            canActivate: SIGNED_IN,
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
              permission: ['org.admin.doc_template.manage'],
              parent: ['admin', 'admin/documents'],
            },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/documents/document-assignment.component').then(
                (m) => m.DocumentAssignmentComponent,
              ),
          },
          {
            path: 'staff',
            canMatch: [featureMatch('staff')],
            data: { title: 'admin.staff.title', permission: ['org.admin.staff.manage'], parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/staff/staff-settings.component').then(
                (m) => m.StaffSettingsComponent,
              ),
          },
          {
            path: 'paperless',
            canMatch: [featureMatch('paperless')],
            data: { title: 'admin.paperless.title', permission: INTEGRATION_MANAGE, parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/paperless/paperless.component').then(
                (m) => m.PaperlessComponent,
              ),
          },
          {
            path: 'pretix',
            canMatch: [featureMatch('pretix')],
            data: { title: 'admin.pretix.title', permission: INTEGRATION_MANAGE, parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/pretix/pretix.component').then((m) => m.PretixComponent),
          },
          {
            path: 'mollie',
            canMatch: [featureMatch('mollie')],
            data: { title: 'admin.mollie.title', permission: INTEGRATION_MANAGE, parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/mollie/mollie.component').then((m) => m.MollieComponent),
          },
          {
            path: 'link-hosts',
            data: { title: 'admin.linkHosts.title', permission: INTEGRATION_MANAGE, parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/link-hosts/link-hosts.component').then((m) => m.LinkHostsComponent),
          },
          {
            path: 'help',
            data: { title: 'admin.help.title', permission: 'org.admin.site.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/help/help.component').then((m) => m.HelpComponent),
          },
          {
            path: 'teams/:id/roles',
            data: { title: 'admin.teamRoles.title', permission: 'org.admin.role.manage', parent: ['admin', 'admin/teams'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/team-roles/team-roles.component').then(
                (m) => m.TeamRolesComponent,
              ),
          },
          {
            path: 'oauth-grants',
            data: {
              title: 'admin.oauthGrants.title',
              permission: 'org.admin.user.manage',
              parent: ['admin'],
            },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/oauth-grants/oauth-grants.component').then(
                (m) => m.AdminOAuthGrantsComponent,
              ),
          },
          {
            path: 'audit',
            data: { title: 'admin.audit.title', permission: 'org.audit.view', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/audit/audit-log.component').then((m) => m.AuditLogComponent),
          },
          {
            path: 'forced-status',
            data: { title: 'admin.forced.title', permission: 'org.audit.view', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/forced-status/forced-status.component').then(
                (m) => m.ForcedStatusComponent,
              ),
          },
          {
            path: 'delegations',
            canMatch: [featureMatch('meetings')],
            data: { title: 'admin.deleg.title', permission: 'org.admin.office.assign', parent: ['admin'] },
            canActivate: SIGNED_IN,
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
              permission: 'org.admin.status.manage',
              parent: ['admin'],
              statusList: 'order',
            },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/statuses/statuses.component').then(
                (m) => m.AdminStatusesComponent,
              ),
          },
          {
            path: 'event-statuses',
            data: {
              title: 'admin.statuses.title.event',
              permission: 'org.admin.status.manage',
              parent: ['admin'],
              statusList: 'event',
            },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/statuses/statuses.component').then(
                (m) => m.AdminStatusesComponent,
              ),
          },
          {
            path: 'deadlines',
            data: { title: 'admin.deadlines.title', permission: 'org.admin.deadline.manage', parent: ['admin'] },
            canActivate: SIGNED_IN,
            loadComponent: () =>
              import('./pages/admin/deadlines/deadlines.component').then(
                (m) => m.AdminDeadlinesComponent,
              ),
          },
          {
            path: 'notifications',
            data: {
              title: 'admin.notifications.title',
              permission: 'org.admin.notification.manage',
              parent: ['admin'],
            },
            canActivate: SIGNED_IN,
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
        canActivate: SIGNED_IN,
        loadComponent: () =>
          import('./pages/account/consent.component').then((m) => m.OAuthConsentComponent),
      },
      {
        path: 'account',
        data: { wide: true, frame: 'account' },
        canActivate: SIGNED_IN,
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
