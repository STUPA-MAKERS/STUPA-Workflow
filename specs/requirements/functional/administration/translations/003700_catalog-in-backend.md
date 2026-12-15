---
id: "003700"
title: The backend holds the UI texts and serves them
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
replaces:
  - "000164"
  - "000336"
implementation:
  - backend/app/modules/translations/catalog.py
  - backend/app/modules/translations/router.py
  - frontend/src/app/core/i18n/translations.ts
  - frontend/ngsw-config.json
scope:
  - backend/app/modules/translations
  - frontend/src/app/core/i18n
---

# The backend holds the UI texts and serves them

The built-in UI texts must be only in `backend/app/modules/translations/catalog/de.json` and `en.json`. These files must be package data of the backend, so that each backend image (api and worker) holds them. The database must hold only the overrides of an admin.

The backend must serve the built-in texts of one locale at the public endpoint `GET /api/i18n/catalog/{locale}`, with `de` and `en` as the locales. The answer must have a strong `ETag` and `Cache-Control: no-cache`. A request with a matching `If-None-Match` must get `304` without a body. The endpoint must not merge the overrides. The overrides stay at `GET /api/i18n`, and the frontend merges them.

The frontend bundle must hold no UI text. The frontend must load the catalog from the endpoint before its first render. The service worker must keep the last catalog for offline use and must ask the network first.

Reason: The backend renders documents with the texts (spec 003363) and must not read the frontend source. A text then has one place, and each container that needs it has it.

Test: A backend unit test reads the catalog in an installed package without a source tree. A backend test gets `304` for a matching `If-None-Match`. A frontend test finds no catalog text in the build output.
