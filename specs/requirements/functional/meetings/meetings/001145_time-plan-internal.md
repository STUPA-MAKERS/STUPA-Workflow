---
id: "001145"
title: The time plan stays internal
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-16
tests:
  - "backend/tests/unit/modules/livevote/test_agenda_duration_unit.py:test_the_public_shapes_carry_no_duration"
implementation:
  - frontend/src/app/features/meetings/agenda-pane/agenda-pane.component.ts
scope:
  - backend/app/modules/meetings
  - backend/app/modules/livevote
  - frontend/src/app/features/meetings
  - mcp
---

# The time plan stays internal

The duration and the time plan must show only on the meeting page of a person who may read the Sitzung. The public calendar, the public Sitzung page, the guest view, the beamer, the ICS feed and the protocol PDF must not show them.

Reason: The plan is an estimate for the people who run the Sitzung. A public time would read as a promise. The protocol shows the real times (spec 000871).

Test: Unit test of the public calendar and the protocol snapshot: neither carries a duration.
