---
id: "003563"
title: A substitute membership can name the voting members that it represents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-23
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# A substitute membership can name the voting members that it represents

A membership of a role that holds `team.vote.substitute` can name a list of persons whom the substitute represents. With an empty list, the substitute represents each voting member of the team (spec 003543). A person with `org.admin.office.assign` must be able to set the list on the page of the holders of the role (spec 003549), for a membership of each source. No other person must be able to set it (403). A person in the list who is no voting member of the team on the day of the request must get 422. A person in the list who is no voting member on a later day must stay in the list, and the substitute must not represent this person on that day. A new membership must start with an empty list.

When an erasure (spec 003558) or a merge of accounts (spec 003511) removes the last person from a list, the platform must end the membership on that day with the rule of the removal (spec 003552). The membership must stay as history. The OIDC sync (spec 003555) must not start a membership of this role for this person again after such an end. A person with `org.admin.office.assign` must be able to start it again with a new list. A list that no erasure and no merge made empty keeps the meaning of the empty list.

Reason: Some statutes elect a substitute for one member and some for the whole Gremium. The list belongs to a decision of the organisation, so the same person sets it who gives the manual roles. A substitute whom the organisation elected for one member must not become the substitute of each member because that member goes.

Test: An integration test gives a person a role with `team.vote.substitute` for two voting members and finds the person as a pool substitute of only these two. A person who is no voting member gets 422 in the list. A person with only `team.role.manage` gets 403. The list of a membership with the source `oidc` can be set. An integration test erases the only person of a list and finds the membership ended, in the history of the role, and the substitute in the pool of no member. A membership with the source `oidc` that ended so does not start again at the next sync, while the person still has the group. A membership whose list was always empty still represents each voting member.
