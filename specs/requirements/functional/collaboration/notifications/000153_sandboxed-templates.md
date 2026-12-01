---
id: "000153"
title: Mail placeholders use camelCase
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-06
implementation:
  - backend/app/modules/notifications/templating.py
  - backend/app/modules/notifications/templates_catalogue.py
scope:
  - backend/app/modules/notifications
---

# Mail placeholders use camelCase

A placeholder in a mail template must use camelCase. (spec 000184) holds the sandbox rule.
