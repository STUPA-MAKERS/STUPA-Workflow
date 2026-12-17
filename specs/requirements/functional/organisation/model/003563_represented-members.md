---
id: "003563"
title: A substitute membership can name the voting members that it represents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A substitute membership can name the voting members that it represents

A membership of a role that holds `team.vote.substitute` can name a list of persons whom the substitute represents. With an empty list, the substitute represents each voting member of the team (spec 003543). A person with `org.admin.office.assign` must be able to set the list on the page of the role, for a membership of each source. No other person must be able to set it (403). A person in the list who is no voting member of the team on the day of the request must get 422. A person in the list who is no voting member on a later day must stay in the list, and the substitute must not represent this person on that day. A new membership must start with an empty list.

Reason: Some statutes elect a substitute for one member and some for the whole Gremium. The list belongs to a decision of the organisation, so the same person sets it who gives the manual roles.

Test: An integration test gives a person a role with `team.vote.substitute` for two voting members and finds the person as a pool substitute of only these two. A person who is no voting member gets 422 in the list. A person with only `team.role.manage` gets 403. The list of a membership with the source `oidc` can be set.
