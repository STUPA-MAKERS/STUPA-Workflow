---
id: "003506"
title: A person with admin.offices assigns a manual role on the page of the role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-14
implementation: null
scope:
  - backend/app/modules/admin
  - backend/app/modules/audit
  - backend/app/shared/permissions.py
  - frontend/src/app/pages/admin/roles
---

# A person with admin.offices assigns a manual role on the page of the role

The rights catalog must have the permission `admin.offices` with the name "Ämter vergeben". A person with `admin.roles` or `admin.offices` must be able to open `/admin/roles`. A person with only `admin.offices` must see the roles with the source `manual` and on their pages only the section of the holders. The section of the holders must list the assignments of the role with the person, the start and the end of the term, the current ones first and then the history. A person with `admin.offices` must be able to add an assignment through a searchable picker of the active accounts (name and e-mail), change its term and remove it. Other persons must see the section read-only. An add or a change of an assignment for the own account must get 403, except when the person also has `admin.roles`. The same person must not have two assignments of one role with terms that overlap (409). Each add, change and removal must go into the audit log with the role, the person and the term. A person with `audit.revert` must be able to revert it from the audit log. A revert that breaks the holder limit (spec 003505) or the overlap rule must get 409.

Reason: The organization gives the role itself after its decision, without an admin of the IdP. The audit log shows who gave the role and when. A person with only `admin.offices` cannot give themself the permissions of a role.

Test: An integration test adds, changes and removes an assignment with `admin.offices` and finds three audit entries. Without `admin.offices` each write gets 403. With only `admin.offices`, an assignment for the own account gets 403; with `admin.roles` too, it gets 201. A revert of the removal makes the assignment again. A UI test opens the page with only `admin.offices` and finds only the section of the holders.
