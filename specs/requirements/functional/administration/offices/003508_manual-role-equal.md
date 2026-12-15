---
id: "003508"
title: A manual role acts like a role from an OIDC group
kind: functional
status: replaced
replaced_by:
  - "003522"
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/flow
  - backend/app/modules/notifications
  - backend/app/modules/admin
  - backend/app/shared/guards.py
---

# A manual role acts like a role from an OIDC group

A valid assignment of a role with the source `manual` must give the role in each place that reads global roles:

- The permissions of the role come from the same rights catalog and the same page as for a role with the source `oidc`.
- The flow guards `roleIs` and `applicantRoleIs` are true for a holder.
- The recipient `role` of a flow action and of a mail rule reaches each holder.
- The candidates of a manual transition and the recipient `permission` include each person that has the permission through the role.

One shared query must decide which persons hold a role on a date. It must count a group mapping, the bootstrap and a valid assignment, and it must leave out an account that is not active or that is merged. Each place above must use it. A person can hold roles from both sources, and the permissions add up.

Reason: A role with the source `manual` is a normal global role. A flow can then let only the holders of a role approve a step, and a mail reaches only the holders.

Test: An integration test gives a manual role with one permission to a person and checks the permission, a `roleIs` guard and the addresses of a mail rule with the recipient `role`. A person with a mapped role and a manual role has the permissions of both. A person with a mapped role is an address of the recipient `role`.
