---
id: "003257"
title: Each person sees a Nextcloud file only with the own access
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/files.py
  - backend/app/modules/todos/links.py
  - frontend/src/app/features/todos/todos.util.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# Each person sees a Nextcloud file only with the own access

Each read of a Nextcloud end must ask the cloud with the token of the reader whether the reader can see the file with this `fileId`. If the reader can see it, `Verknüpft` must show its name and the icon of its type. If the reader has no linked account for that cloud, or Nextcloud does not find the file for the reader, the end must show as `Nextcloud-Datei (kein Zugriff)` (spec 001405), without name or address. The platform may keep the answer for each reader and file for at most 5 minutes. When the cloud does not answer, the end must show as `Nextcloud-Datei (nicht erreichbar)` and the rest of the page must show (spec 000176).

Reason: The rights of a file live in Nextcloud and change there. Only the cloud knows if a person can open a file now.

Test: A backend unit test reads the same link as a person with access, a person without a linked account and a person whom the fake Nextcloud refuses, and reads it once with a cloud that fails.
