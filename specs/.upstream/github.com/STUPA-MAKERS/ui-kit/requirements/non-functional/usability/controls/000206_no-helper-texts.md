---
id: "000206"
title: The UI has no helper texts
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation: null
scope:
  - src/lib
---

# The UI has no helper texts

The code must not bring a hint text. The UI must not show a hint line under a field or a section, a dialog subtitle, a key hint or a note such as "N people see this" whose text comes from the code. The label carries the meaning.

A text that an admin sets in the configuration can show in such a place, and it can hold placeholders for values that the platform inserts, for example a sum. Without such a text, the place shows nothing. An error message and a message about a state, for example offline, saved or a failed load, stay allowed.

Reason: A hint from the code says the same thing in every installation and pushes the content down. An installation that needs a hint writes it in its configuration.

Test: Review.
