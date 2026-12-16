---
id: "000592"
title: An old German URL redirects to its English URL
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
tests:
  - "frontend/src/app/core/routing/legacy-url.serializer.spec.ts:LegacyUrlSerializer"
  - "backend/tests/unit/test_legacy_paths.py:test_the_old_path_answers_like_the_new_path"
implementation:
  - frontend/src/app/core/routing/legacy-url.serializer.ts
  - frontend/src/app/app.config.ts
  - backend/app/middleware.py
  - deploy/web/nginx.conf
scope:
  - frontend/src/app/
  - backend/app/
  - mcp/
  - deploy/web/
---

# An old German URL redirects to its English URL

An old German URL must keep working. The frontend must redirect an old route to its new route and keep the ID, the query and the fragment. The API must answer an old path like its new path. The frontend must read an old query key or value like its new one. When a new route of the table has moved again (spec 003527, 003573), the redirect must lead to the place of today. The old link of one Antrag must open the Antrag in the list of the own Anträge with its fragment, because the e-mail login replaces the view of one Antrag by link (spec 000588).

| Old | New |
|---|---|
| `/antrag/<id>` (old link of one Antrag) | `/my-applications/<id>` |
| `/protokolle`, `/protokolle/<id>` | `/protocols`, `/protocols/<id>` |
| `/barrierefreiheit` | `/accessibility` |
| `/gremien`, `/gremien/<id>`, `/committees`, `/committees/<id>` | `/teams`, `/teams/<id>` |
| `/admin/gremien`, `/admin/gremien/<id>/members`, `/admin/gremien/<id>/roles` | the places of `/admin/committees`, `/admin/committees/<id>/members` and `/admin/committees/<id>/roles` in (spec 003573) |
| `?tab=sitzungen`, `mitglieder`, `anwesenheit`, `beschluesse` | `?tab=meetings`, `members`, `attendance`, `decisions` |
| `?gremium=<id>`, `?committee=<id>` | `?team=<id>` |
| `/budget?ks=<id>` | `/budget?costCentre=<id>` |
| `/api/admin/privacy/auskunft` | `/api/admin/privacy/export` |
| `/voting/beamer`, `/voting/beamer/<id>` | `/voting/projector`, `/voting/projector/<id>` |
| `/api/meetings/<id>/protokollant-handover` | `/api/meetings/<id>/minute-taker-handover` |
| `/api/ws/meetings/<id>/beamer` | `/api/ws/meetings/<id>/projector` |
| `/status?app=<id>&t=<token>` | `/my-applications/<id>#t=<token>` |

An old API path below `/api/gremien`, `/api/admin/gremien`, `/api/meetings/gremien`, `/api/public/gremien`, `/api/admin/gremium-roles`, `/api/admin/gremium-membership-mappings` or `/api/admin/gremium-role-mappings` must get 404, like its English path with `committees` (spec 003074). The frontend must hold each old page address in one table in `frontend/src/app/core/routing`, also the old addresses of (spec 003573). This table must be the only code of the frontend that names `gremien`, `gremium` or `committee`.

Reason: Mails, bookmarks and printed QR codes hold the old URLs. A broken magic link locks a guest applicant out of the Antrag. The API of the teams has new fields, so an old client of it fails with an old path too, and a 404 says so at once.

Test: `frontend/src/app/core/routing/legacy-url.serializer.spec.ts`: every old URL reads as its new URL with the same ID, query and fragment. `backend/tests/unit/test_legacy_paths.py`:
every old API path of the table answers like its new path, and each old path of a team gets 404.
