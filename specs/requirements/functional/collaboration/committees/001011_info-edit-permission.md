---
id: "001011"
title: Only info.write edits the Info of a team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
tests:
  - "backend/tests/integration/modules/gremien/test_gremium_info.py:test_only_info_write_saves"
implementation:
  - backend/app/modules/gremien/gremium_roles.py
  - backend/app/modules/gremien_overview/info.py
  - backend/app/modules/auth/oauth.py
  - backend/migrations/versions/9a69ebacd008_gremium_info.py
scope:
  - backend/app/modules/gremien
  - backend/app/modules/gremien_overview
  - frontend/src/app/features/gremien
---

# Only info.write edits the Info of a team

Only a holder of `info.write` in a team must be able to change the text and the links of the Info tab of that team. The permission must come from the holder query (spec 003522), so the scope rule applies (spec 003538). The OAuth scope `committees:write` must cap it.

Reason: A separate permission lets a team give the right to the role that owns its standing information, for example a Schriftführung. `team.manage` changes the settings of a team and not its content (spec 003583).

Test: A backend test that a holder of `info.write` saves, a member with only `team.manage` gets 403 and a person with only the role `admin` gets 403.
