---
id: "003102"
title: A token reads the pretix and Mollie sums only through the Event
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-25
implementation:
  - mcp/antragsplattform_mcp/tools/events.py
  - backend/app/modules/event_sales/router.py
scope:
  - backend/app/
  - frontend/src/app/
  - mcp/
---
# A token reads the pretix and Mollie sums only through the Event

An MCP tool that reads an Event must give the sums of (spec 003084) and (spec 003096) when the person reads the Event. No OAuth scope must give the link of (spec 003083) or a call to pretix or Mollie.

Reason: An agent needs the numbers of an Event for a report. A link acts in an external system, and a person does this in the UI.

Test: A backend unit test reads an Event with a token and finds the sums, and gets 403 for the link with a token.
