---
id: "003348"
title: The protocol has one assignment for the platform
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/
  - frontend/src/app/pages/admin/documents
---

# The protocol has one assignment for the platform

On the page /admin/documents, an admin must be able to set one assignment "Protokoll": an ID, an edition and a title with the limits of (spec 003311). The documents of each protocol (spec 003352) must use this assignment, for each Gremium. Without it, the dataset must have no ID and no edition, and `data.title` must be the text `documents.protocol.title` of the text catalog (spec 003363). The platform must hold no assignment of a protocol for one Gremium.

Reason: The minutes are one kind of paper with one number and one name in an installation. The papers of two Gremien differ in their content: the first page names the Gremium (spec 003349), and the Gremium is the correspondent (spec 003325). One setting needs no selector and no rule for a default.

Test: A backend unit test builds the datasets of two protocols of different Gremien with the assignment and reads the same ID and title in both. Without the assignment it finds no `type` and the title of the text catalog.
