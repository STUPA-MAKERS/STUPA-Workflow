---
id: "002766"
title: The link search finds Paperless documents
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/todos/test_paperless_links.py:test_an_outage_keeps_the_stored_title_and_the_other_hits"
  - "frontend/src/app/features/todos/link-picker/todo-link-picker.component.spec.ts:TodoLinkPickerComponent"
implementation:
  - backend/app/modules/todos/links.py
  - backend/app/modules/todos/links_router.py
  - frontend/src/app/features/todos/link-picker/todo-link-picker.component.ts
scope:
  - backend/app/
  - frontend/src/app/
---

# The link search finds Paperless documents

The search of `Verknüpfen` (spec 001408) must have the kind `Paperless` for a person with `org.integration.paperless.use` while the links are on (spec 002762). With that kind chosen, the search must ask Paperless as the Paperless search does (spec 002529, 002534): title and content, at most 20 hits, and the newest documents without a search term. The search over all kinds must add the hits of Paperless as the last group. When Paperless fails, the search must show the hits of the other kinds, and the group must show `Paperless ist nicht erreichbar`.

Reason: One picker for every kind (spec 001408). An outage of the archive must not block the links between elements of the platform.

Test: A frontend unit test picks the kind and links a hit. A backend unit test lets Paperless fail and gets the hits of the other kinds.
