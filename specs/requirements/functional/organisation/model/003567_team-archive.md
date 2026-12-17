---
id: "003567"
title: org.admin.team.manage archives a team and ends its memberships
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

# org.admin.team.manage archives a team and ends its memberships

Only a person with `org.admin.team.manage` must be able to archive a team and to undo the archive (403). The archive must end each membership of the roles of the team that is valid today, with the end date yesterday. It must delete each membership of these roles that starts today or later. The undo must make the team a normal team again. It must not start a membership again. Each archive and each undo must go into the audit log.

Reason: A team that ends its work must stay as history but must give no rights. Only the admins of the organisation decide that a team ends.

Test: An integration test archives a team with a running membership and a membership that starts tomorrow. It finds the first one with the end date yesterday and the second one deleted. A person without `org.admin.team.manage` gets 403. After the undo, the team has no member.
