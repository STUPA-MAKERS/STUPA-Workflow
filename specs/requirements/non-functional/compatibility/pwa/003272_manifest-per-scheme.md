---
id: "003272"
title: The API serves the manifest in three colour schemes
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - backend/app/modules/admin
scope:
  - backend/app/modules
---

# The API serves the manifest in three colour schemes

The API must serve the manifest of the app in three colour schemes: light, dark (`?scheme=dark`) and "Hoher Kontrast" (`?scheme=contrast`), with the colours of (spec github.com/STUPA-MAKERS/ui-kit:000221).

Reason: A manifest has no variant per colour scheme, so the app links the manifest of the scheme in effect.

Test: `backend/tests/unit/modules/admin/test_admin_extra_cov.py`.
