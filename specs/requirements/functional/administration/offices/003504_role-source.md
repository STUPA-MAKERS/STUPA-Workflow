---
id: "003504"
title: A role has the source oidc or manual
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/auth
  - backend/app/modules/admin
  - frontend/src/app/pages/admin/roles
---

# A role has the source oidc or manual

Each role of each team (spec 003517) must have a source: `oidc` or `manual`. The holders of a role with the source `oidc` must come from OIDC mappings (spec 003704). The holders of a role with the source `manual` must come from a decision in the platform (spec 003506). The source is set when the role is made (spec 003546). The page of the role must show the source.

Reason: A role with the source `manual` goes from person to person by a decision in the platform, not by a group in the IdP. The source keeps the two ways apart, so a role never gets holders from two places.

Test: An integration test makes a role with the source `manual` and reads it back. An OIDC mapping to it gets 422. A membership by hand for a role with the source `oidc` gets 422.
