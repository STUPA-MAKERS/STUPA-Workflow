---
id: "003460"
title: The scan import has its own switch
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-13
tests:
  - "backend/tests/integration/modules/paperless_import/test_import.py:test_the_switch_and_each_tag_gate_each_call"
  - "frontend/src/app/pages/admin/paperless/paperless.component.spec.ts:PaperlessComponent"
implementation:
  - backend/worker/paperless_import.py
  - backend/app/modules/paperless/connection.py
  - frontend/src/app/pages/admin/paperless
scope:
  - backend/app/
  - frontend/src/app/
---

# The scan import has its own switch

The admin page `Paperless` must have the switch `Scans übernehmen`. The switch must start off. While the switch is off, the platform must not call Paperless for the import (spec 003463). The platform must also not call Paperless for the import while the connection has no address or no token. The same applies while a tag of the import (spec 003461) is not set. The import must not depend on the switch `Aus Paperless einfügen` (spec 002512).

Reason: An integration has a switch per feature (spec 000176). Each instance has its own database, so a test instance stays off until an admin turns the import on there. A test instance must not take a scan away from the production instance.

Test: An integration test runs the import job with the switch off and expects no call of the Paperless stub. It turns the switch on with one tag not set and expects no call again.
