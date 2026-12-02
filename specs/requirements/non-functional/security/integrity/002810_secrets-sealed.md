---
id: "002810"
title: A secret of an integration is sealed in the database
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/shared
  - backend/app/modules/paperless/models.py
  - backend/app/modules/webhooks/models.py
  - backend/app/modules/notifications/push_models.py
  - backend/app/modules/auth/models.py
scope:
  - backend/app/shared
  - backend/app/modules
  - backend/migrations
---

# A secret of an integration is sealed in the database

The database must hold each secret of an integration only sealed: the Paperless token, the secret of a webhook, the private VAPID key and the calendar token of a person. The platform must seal with AES-256-GCM under the key `SECRETS_KEY` and must put the version of the key in front of each sealed value. One shared column type in `app/shared/` must do the sealing, and a module must not seal by itself. A migration must seal each value that is already stored. The feed must find a person by the sha256 of the calendar token, because a sealed value differs at each write. A value of an unknown key must read as empty and must be logged, so a copy of the database on another instance does not stop a page.

Reason: Without the seal, a read of the database is enough to read the archive in Paperless, and to forge webhook signatures and push messages. A dump, a restored backup or a leak of a query result must not give these accounts away (spec 002515).

Test: A unit test stores each of the four secrets and reads the raw column, and expects no plain value in it. An integration test runs the migration on plain rows and expects sealed rows that open to the old values.
