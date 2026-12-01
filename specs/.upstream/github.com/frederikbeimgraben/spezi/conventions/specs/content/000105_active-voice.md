---
id: "000105"
title: A spec uses the active voice
kind: convention
status: approved
owner: frederikbeimgraben
updated: 2026-11-30
implementation:
  - specs/
scope:
  - specs/
---

# A spec uses the active voice

A spec must use the active voice.

Reason: The active voice names who does the action (spec 000025).

Test: `spezi check` gives a warning for a possible passive voice.
