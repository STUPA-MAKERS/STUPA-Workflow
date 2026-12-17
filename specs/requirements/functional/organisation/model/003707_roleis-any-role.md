---
id: "003707"
title: The guards roleIs and applicantRoleIs check a role of any team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
structures:
  - "003513"
implementation: null
scope:
  - backend/app/modules/teams
  - backend/app/modules/auth
---

# The guards roleIs and applicantRoleIs check a role of any team

The flow guard `roleIs` must take the id of a role of any team. It must be true when the actor holds the role on the day of the transition (spec 003706), in the time zone of the setting `local_timezone`. The guard `applicantRoleIs` must follow the same rule for the applicant. A key without a team must stay valid and must mean the role with this key of the root team. The save of a flow with a role id or a key that names no role must get 422. At run time, a guard whose role does not exist must be false. The guards stay gates of manual transitions (spec 000230).

Reason: A flow can then say "only the Vorsitz of this team approves" without a new guard. The flows that exist name roles of the organisation by their key and must work as before.

Test: A unit test evaluates `roleIs` and `applicantRoleIs` with the id of a role of a team for a holder and a person without it. A flow with a key of a role of the root team works as before. The save of a flow with an unknown role id gets 422.
