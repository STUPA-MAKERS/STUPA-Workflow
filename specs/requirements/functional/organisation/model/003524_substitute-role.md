---
id: "003524"
title: A substitute holds a role with delegation.substitute
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "000112"
  - "000114"
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A substitute holds a role with delegation.substitute

A person must be a substitute of a team when the person holds `delegation.substitute` in the team and the feature `substitutes` of the team is on. While `substitutes` is off, `delegation.substitute` must give nothing. The substitutes of a team are its substitute pool. The platform must not have a separate list of substitutes and no second kind of substitute group. The rules of the pool (spec 000113, 000420, 000938) must read the substitutes from the holder query (spec 003706). A substitute is a member of the team (spec 003519) and must have only the permissions of the roles of the person.

Reason: The substitute pool is a list of persons with one behaviour, so it is a role. It then comes from the IdP or from the platform, with a term, like each role.

Test: An integration test gives a person a role with `delegation.substitute` and finds the person in the pool of the team. With `substitutes` off, the person can take no pool seat. The person reads the meetings of the team like a member and has no `vote.cast`.
