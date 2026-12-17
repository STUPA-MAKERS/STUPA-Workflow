---
id: "003625"
title: "A document of the feature opens only by the read rule of the feature"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# A document of the feature opens only by the read rule of the feature

A document of the feature must open only for a person who reads its request or its month (spec 003602). The permissions `org.document.view` and `org.document.manage` must not open it, must not show it in the list of the documents and must not change it, delete it or make an earlier version the current one. A holder of `org.staff.manage` must be able to do these actions for a document of the feature of a different person. The rule of (spec 003304) names this case.

Reason: `org.document.view` is a wide permission. A month record holds the working time of one person.

Test: A backend unit test reads a month record as a holder of `org.document.view` without a key of the feature and gets 404. The list of the documents does not hold it.
