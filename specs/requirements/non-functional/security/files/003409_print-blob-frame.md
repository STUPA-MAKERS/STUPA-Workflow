---
id: "003409"
title: The SPA may frame a blob for the print of the file viewer
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-10
tests:
  - "backend/tests/unit/test_nginx_csp.py:test_spa_frames_only_its_origin_and_blobs"
implementation:
  - deploy/web/nginx.conf
scope:
  - deploy/web/nginx.conf
---

# The SPA may frame a blob for the print of the file viewer

Every CSP of the SPA in the nginx configuration must have the directive `frame-src 'self' blob:`. It must allow no other source for frames.

The print button of the file viewer (spec github.com/STUPA-MAKERS/ui-kit:003408) may frame a blob only when the page made the blob itself from a fetched file of its own origin. A PDF blob must have the type `application/pdf`, set by the page and never taken from the answer, and the file must start with a `%PDF-` header within its first 1024 bytes.

Reason: The preview of a file is sandboxed (spec 001083), so the page cannot call `print()` in the frame of the viewer. Without `frame-src`, the CSP falls back to `default-src 'self'` and refuses a blob frame. Only a script of the page can make a blob URL. A blob with a fixed PDF type renders in the PDF viewer of the browser and is never sniffed as HTML, so a polyglot cannot run as a page.

Test: Unit test of the nginx configuration: every CSP of the SPA has `frame-src 'self' blob:` and keeps `frame-ancestors 'none'`.
