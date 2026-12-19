---
id: "003710"
title: An OIDC mapping can need a second group and can name groups that stop it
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

# An OIDC mapping can need a second group and can name groups that stop it

An OIDC mapping (spec 003704) can hold two lists of OIDC groups: `requiredGroups` and `excludedGroups`. Both lists of a new mapping must be empty when the request does not set them. For the OIDC sync (spec 003555), a group of a person maps to a role only through a mapping for which both sentences are true:

- `requiredGroups` is empty, or the person has at least one group of it.
- The person has no group of `excludedGroups`.

The platform must remove the spaces at the start and the end of each group name of the two lists. A request must get 422 when a name is empty, when a name starts with `vote:`, when a group is in both lists, when `excludedGroups` holds the group of the mapping, or when a list holds more than 50 groups. A change request that changes no list must write no audit entry and must start no sync.

The tab "Zuordnungen" (spec 003528) must show both lists. A person with `org.admin.role.manage` must be able to change them, and a change is a change of the mapping (spec 003556).

Reason: In the old model, a role group gave a role only to a person who was also in a member group of the Gremium, and a person had one role in each Gremium. A mapping from one group to one role cannot say that. With the two lists it can, and a mapping with two empty lists acts as before.

Test: An integration test makes a mapping of the group `g` with `requiredGroups` `m`. A person with only `g` gets no membership, and a person with `g` and `m` gets one. A second mapping of `g` has `excludedGroups` `x`: a person with `g` and `x` gets no membership, and gets one at the first sync after `x` goes. A request with the group ` m ` stores `m`. A request with one group in both lists gets 422, and so does a list of 51 groups. A change request with the stored lists writes no audit entry.
