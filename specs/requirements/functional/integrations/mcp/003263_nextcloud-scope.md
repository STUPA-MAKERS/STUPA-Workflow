---
id: "003263"
title: The scope nextcloud:use reaches Nextcloud links
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/auth/oauth.py
  - backend/app/modules/auth/oauth_router.py
  - mcp/antragsplattform_mcp/config.py
scope:
  - backend/app/
  - frontend/src/app/
  - mcp/
---

# The scope nextcloud:use reaches Nextcloud links

The OAuth scope `nextcloud:use` must let a token act with the linked Nextcloud accounts of its owner, under the rules of (spec 003257) and (spec 003258). The default scope of the MCP must hold it. The consent page must show it with its own text in German and English, unticked, so the person gives it on purpose. A token with the scope must reach `POST /api/links`, `GET /api/links` and `DELETE /api/links/{id}` with a Nextcloud end and `GET /api/links/targets?kind=nextcloud`. A token without the scope must see a Nextcloud end as `kein Zugriff` and must get 403 `link_forbidden` on the add. No token must reach the routes of (spec 003254).

Reason: An agent works with the Anträge and cards of a person and needs the same links (spec 001200). The files of a person are personal, so the person gives the scope on purpose.

Test: An integration test adds a Nextcloud link with a token with and without the scope, and a frontend test shows the scope unticked.
