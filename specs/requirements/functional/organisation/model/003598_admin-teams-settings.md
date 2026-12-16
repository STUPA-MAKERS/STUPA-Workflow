---
id: "003598"
title: The own page of a team in the Verwaltung changes each setting of the team
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - frontend/src/app/pages/admin
  - backend/app/modules/teams
---

# The own page of a team in the Verwaltung changes each setting of the team

Each team must have its own page in the Verwaltung at `/admin/teams/<team id>`, under the page Teams (spec 003597). Only a person with `admin.teams` must be able to open it. The page must have a way back to the list. The page must show and change these settings of the team:

| Setting | For which team |
| --- | --- |
| The name, the slug (spec 003531) and the parent team (spec 003530) | Each team. The root team has no parent (spec 003529). |
| The features `meetings`, `substitutes`, `board`, `info` and `calendar` (spec 003515) | Each team |
| The language and the CD variant (spec 000359) | Each team |
| The Vorsitz role (spec 003381) | A team with `meetings` on |
| The meeting settings: the start month of the term (spec 000948), the public protocols and the ballot of guests (spec 000904) | A team with `meetings` on |
| The delegation settings: the vote delegation (spec 000110), the lead time, the external delegates (spec 000461), the limit of a delegate (spec 000909) and the delegation in an election (spec 000910) | A team with `meetings` on |
| The quorum settings: the quorum in percent, the least number of present members (spec 000901) and the quorum of a Wiederholungssitzung (spec 000902) | A team with `meetings` on |
| The extra recipients of the protocol mail (spec 000358) | A team with `meetings` on |

An unknown team id must show the page "not found". The page must show the cause when the API refuses a save, and must keep the typed values. The page must not change a setting of an archived team (spec 003568).

Reason: A person with `admin.teams` can change each of these settings (spec 003526). One page per team shows them together, so the person does not search for them on more than one page, and the list stays short.

Test: A frontend unit test opens `/admin/teams/<id>` of a team with `meetings` on and finds each setting of the table. It opens the page of a team with `meetings` off and finds only the settings of each team. A save sends the changed values to the routes of `/api/teams`, and a 409 shows its cause. An unknown id shows "not found".
