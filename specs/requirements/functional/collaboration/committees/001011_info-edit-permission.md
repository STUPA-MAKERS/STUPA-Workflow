---
id: "001011"
title: Only team.info.edit edits the Info of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/team_pages/test_team_info.py:test_only_info_write_saves"
implementation:
  - backend/app/modules/teams/holders.py
  - backend/app/modules/team_pages/info.py
  - backend/app/modules/auth/oauth.py
  - backend/migrations/versions/9a69ebacd008_gremium_info.py
scope:
  - backend/app/modules/teams
  - backend/app/modules/team_pages
  - frontend/src/app/features/teams
---

# Only team.info.edit edits the Info of a team

Only a holder of `team.info.edit` in a team must be able to change the text and the links of the Info tab of that team. The permission must come from the holder query (spec 003706), so the scope rule applies (spec 003538). The OAuth scope `teams:write` must cap it (spec 003590).

Reason: A separate permission lets a team give the right to the role that owns its standing information, for example a Schriftführung. No other permission of a team gives this right: `team.role.manage` changes the roles of a team and not its content (spec 003583).

Test: A backend test that a holder of `team.info.edit` saves, a member with only `team.role.manage` gets 403 and a person with only the role `admin` gets 403.
