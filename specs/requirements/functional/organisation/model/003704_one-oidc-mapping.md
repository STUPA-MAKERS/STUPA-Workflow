---
id: "003704"
title: One kind of OIDC mapping links an OIDC group to a role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# One kind of OIDC mapping links an OIDC group to a role

The platform must have one kind of OIDC mapping: one OIDC group to one role with the source `oidc`, of any team. An OIDC mapping to a role with the source `manual` must get 422. A second OIDC mapping of the same group to the same role must get 409 `oidc_mapping_exists`. Several groups can map to one role, and one group can map to several roles. Only a person with `org.admin.role.manage` must be able to make and delete an OIDC mapping. An OIDC mapping must hold only its group and its role, so the OIDC sync (spec 003555) gives the role to each person with the group. Each of these changes must go into the audit log.

Reason: Three kinds of mappings linked a group to a global role, a Gremium membership and a Gremium role. One kind is enough, because a membership in a team is a role of the team.

Test: An integration test makes an OIDC mapping to a role with the source `oidc` and gets 201. A mapping to a role with the source `manual` gets 422, and the same mapping a second time gets 409. A person without `org.admin.role.manage` gets 403.
