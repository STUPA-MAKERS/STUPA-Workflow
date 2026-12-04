---
id: "003259"
title: The link search finds files in the own Nextcloud
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation:
  - backend/app/modules/nextcloud/files.py
  - backend/app/modules/todos/links.py
  - backend/app/modules/todos/links_router.py
  - frontend/src/app/core/api/todos.service.ts
  - frontend/src/app/features/todos/link-picker/todo-link-picker.component.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# The link search finds files in the own Nextcloud

The search of `Verknüpfen` (spec 001408) must have the kind `Nextcloud` for a person with at least one linked account. With that kind chosen, the search must ask each linked cloud with the token of the person for files and folders whose name holds the term, with at most 20 hits for each cloud, and the files that the person changed last without a term. A pasted address of the form `<url>/f/<fileId>` or `<url>/index.php/f/<fileId>` of a cloud of (spec 003252) must give that one file as the hit. The search over all kinds must add the hits of Nextcloud as the last group. When a cloud fails, the search must show the other hits, and the group must show `Nextcloud ist nicht erreichbar`.

Reason: A person does not know the `fileId` of a file. One picker serves every kind (spec 001408).

Test: A frontend unit test picks the kind, pastes an address and links the hit. A backend unit test lets the fake Nextcloud fail and gets the hits of the other kinds.
