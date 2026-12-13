---
id: "003461"
title: An admin picks the three tags of the import
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless/test_paperless.py:test_the_tags_of_the_import_must_differ_and_come_from_paperless"
  - "frontend/src/app/pages/admin/paperless/paperless.component.spec.ts:PaperlessComponent"
implementation:
  - backend/app/modules/paperless/connection.py
  - backend/app/modules/paperless/router.py
  - frontend/src/app/pages/admin/paperless
scope:
  - backend/app/
  - frontend/src/app/
---

# An admin picks the three tags of the import

The admin page `Paperless` must have three fields for the import: `Tag zu übernehmen`, `Tag übernommen` and `Tag abgelehnt`. Each field must offer the tags that `GET /api/tags/` of Paperless answers. The platform must store the ID of the tag and not its name. The three fields must hold three different tags. The platform must not create a tag in Paperless.

Reason: Each archive names its tags in its own way, so the platform must not fix a name. An ID stays the same when a person renames the tag in Paperless.

Test: An integration test reads the tag list of the stub, saves three tag IDs and reads them back. It saves the same ID in two fields and gets 422 `paperless_tags_not_distinct`. The stub sees no POST to `/api/tags/`.
