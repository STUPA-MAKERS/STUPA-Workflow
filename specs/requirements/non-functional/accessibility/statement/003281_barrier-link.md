---
id: "003281"
title: Barriere melden opens the address of Problem melden
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
replaces:
  - "000497"
tests:
  - "frontend/src/app/features/accessibility/accessibility-statement.component.spec.ts:AccessibilityStatementComponent"
implementation: null
scope:
  - frontend/src/app/features/accessibility
  - frontend/src/app/layout
---

# Barriere melden opens the address of Problem melden

The accessibility statement must show `Barriere melden` as a link to the address of `Problem melden` (spec 003280). In the framework shell, the app must give this address to `reportBarrier` (spec github.com/STUPA-MAKERS/ui-kit:002292). While the address is empty, the statement and the accessibility menu must not show `Barriere melden`.

Reason: The law requires a feedback route for barriers. The report address of the platform already is such a route, so a second address is not necessary.

Test: A frontend unit test of the statement expects the link with an address and no link with an empty address.
