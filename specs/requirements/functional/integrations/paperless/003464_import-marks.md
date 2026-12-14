---
id: "003464"
title: The platform marks each processed scan in Paperless
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_an_unknown_revision_is_refused_with_its_note"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/document_store/service.py
scope:
  - backend/app/
---

# The platform marks each processed scan in Paperless

After the platform accepts a scan (spec 003463), it must add the tag `Tag übernommen` to the Paperless document. After it refuses a scan, it must add the tag `Tag abgelehnt` and a note. The note must hold only the code and the case, in the form `<code>: <case>`, for example `document_not_recognized: no_revision`. The cases (spec 003330) are `no_file`, `no_source`, `no_name`, `no_type`, `no_revision`, `no_document`, `wrong_document` and `no_form`. The platform must not remove the tag `Tag zu übernehmen`. It must not change any other value of the document.

Reason: An archivist must see in Paperless which scans the platform took and must filter the refused ones. The code is the same in each language, and no text comes from the code of the platform.

Test: An integration test imports one scan that matches and one with an unknown revision. The stub sees the tag `Tag übernommen` on the first. On the second it sees the tag `Tag abgelehnt` and the note `document_not_recognized: no_revision`. It finds no version of the second.
