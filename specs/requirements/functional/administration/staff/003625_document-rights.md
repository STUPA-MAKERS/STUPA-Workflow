---
id: "003625"
title: "The documents of the feature open only by the rules of the feature"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The documents of the feature open only by the rules of the feature

A document of the feature must open only for a person who reads its request or its month (spec 003602). The rights `document.view` and `document.manage` must not open it. This is an exception to (spec 003304). The list of the page "Dokumente" must not show it to other persons.

Reason: `document.view` is a wide right. A month record holds the times of one person.

Test: A backend unit test reads a month record as a holder of `document.view` without a right of the feature and gets 404.
