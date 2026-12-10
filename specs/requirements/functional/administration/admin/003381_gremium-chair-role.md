---
id: "003381"
title: A Gremium can name its Vorsitz role
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/gremien
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/committees
---

# A Gremium can name its Vorsitz role

On the edit page of a Gremium, an admin must be able to choose one role of this Gremium as the Vorsitz role, or no role. The Gremium must store the choice as a reference to the role. A role of a different Gremium must get 422. When an admin deletes the role, the Gremium must have no Vorsitz role. The platform must not set a Vorsitz role itself. The change must go into the audit log like the other settings of a Gremium.

Reason: The roles of a Gremium are its own configuration, and each Gremium has its own name and key for its Vorsitz. Only the Gremium can say which of its roles is the Vorsitz. The members of the role come from the OIDC groups, so the holder stays current without a change by hand.

Test: An integration test sets a role of the Gremium as the Vorsitz role and reads it back. A role of a different Gremium gets 422. After the delete of the role, the Gremium has no Vorsitz role.
