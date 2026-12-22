import type { Routes } from '@angular/router';
import { authGuard } from '@core/auth/auth.guard';

const SETTINGS = ['org.admin.staff.manage'];
const MANAGE = ['org.staff.manage'];

/**
 * The pages of the section "Personal" of the administration (spec 003905). They load as one
 * part, apart from the first bundle. The parent route holds the switch of the feature.
 */
const routes: Routes = [
  {
    path: 'employments',
    data: { title: 'admin.nav.staffEmployments', permission: MANAGE, parent: ['admin'] },
    canActivate: [authGuard],
    loadComponent: () => import('./staff-employments.component').then((m) => m.StaffEmploymentsComponent),
  },
  {
    path: 'employments/:id',
    data: { title: 'admin.nav.staffEmployments', permission: MANAGE, parent: ['admin', 'admin/employments'] },
    canActivate: [authGuard],
    loadComponent: () => import('./staff-employment.component').then((m) => m.StaffEmploymentComponent),
  },
  {
    path: 'absence-kinds',
    data: { title: 'admin.nav.staffKinds', permission: SETTINGS, parent: ['admin'] },
    canActivate: [authGuard],
    loadComponent: () => import('./staff-kinds.component').then((m) => m.StaffKindsComponent),
  },
  {
    path: 'free-days',
    data: { title: 'admin.nav.staffFreeDays', permission: SETTINGS, parent: ['admin'] },
    canActivate: [authGuard],
    loadComponent: () => import('./staff-free-days.component').then((m) => m.StaffFreeDaysComponent),
  },
  {
    path: 'staff-rules',
    data: { title: 'admin.nav.staffRules', permission: SETTINGS, parent: ['admin'] },
    canActivate: [authGuard],
    loadComponent: () => import('./staff-settings.component').then((m) => m.StaffSettingsComponent),
  },
];

export default routes;
