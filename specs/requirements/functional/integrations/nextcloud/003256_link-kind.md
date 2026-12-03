---
id: "003256"
title: A Nextcloud file is a kind of link end
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/files.py
  - backend/app/modules/todos/models.py
  - backend/app/modules/todos/link_service.py
  - backend/migrations/versions/14001888ca9a_nextcloud_files.py
  - frontend/src/app/features/todos/todos.util.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# A Nextcloud file is a kind of link end

A link (spec 001400) must be able to connect an element of the platform with a file or a folder of a Nextcloud. The kind must be `nextcloud`, with the name `Nextcloud-Datei`, and it must be the last kind in the order of (spec 001400). Two Nextcloud ends must not link to each other. The platform must store each linked file once, with the key of its cloud and its `fileId`, and must not store its name, path or content (spec 000177). The link must point to that row (spec 001402).

Reason: A file in the cloud belongs to an Antrag, a TOP or a card. The link shows that relation without a copy of the file. The `fileId` stays the same when a person moves or renames the file.

Test: A backend unit test links an Antrag to a file, refuses a link between two files, and stores the same file once for two links.
