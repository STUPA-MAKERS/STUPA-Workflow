---
id: "003287"
title: A stored cost centre follows its successor in a new fiscal year
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - backend/app/modules/budget/plan_rules.py
  - backend/app/modules/budget/tree/stored.py
  - backend/app/modules/event_sales/booking.py
  - backend/app/modules/flow/context.py
  - backend/app/modules/flow/extras_dispatcher.py
  - frontend/src/app/pages/budget/stored-cost-centre/stored-cost-centres.ts
scope:
  - backend/app/modules/budget
  - backend/app/modules/event_sales
  - backend/app/modules/flow
  - frontend/src/app/pages/admin
  - frontend/src/app/pages/events
---

# A stored cost centre follows its successor in a new fiscal year

A **stored cost centre** is a cost centre that a setting holds and that the platform uses later on its own. These settings hold one:

- Mollie: "Gebühren-Kostenstelle" and the cost centre of the payments without an Event (spec 003097, 003103).
- pretix: the "Einnahmen-Kostenstelle" of an Event (spec 003086).
- Ablauf: the actions "Kostenstelle setzen", "Kostenstelle aus Zuordnung" (each row) and "Kostenstelle aus Gremium" (the subtree), and the guard "Kostenstelle ist".

**The year of a use.** A booking of pretix or Mollie must go into the fiscal year of the top-level budget that holds the day of the payment. When that year is closed, the booking must fail. An action of the Ablauf must use the current fiscal year of the application, as today.

**The cost centre of a use.** In the year of a use, the platform must resolve the stored cost centre S like this:

1. S is used when the year has no plan in force, or when the plan in force of the year has a line for S. S must also be active.
2. Else the platform follows the Vorgänger (spec 001040) forward: the line of the plan in force of the next year that names S as its Vorgänger, then the line that names that one, up to the year of the use. The cost centre at the end is used. When more than one line of a year names the same Vorgänger, the use fails.
3. Else the use fails.

The stored value does not change: each use resolves it again. A guard "Kostenstelle ist" also holds when its stored cost centre is the cost centre of the application itself, active or not. A resolved cost centre must also pass the rules of the use, for example a leaf (spec 001031) and not income in the year for an expense (spec 001030).

**A failed use is visible.**

- A booking of pretix or Mollie that fails is a failed booking of its page (/admin/pretix, /admin/mollie) with the cause "Die Kostenstelle gilt im Haushaltsjahr <Jahr> nicht", and the next run tries again.
- An action of the Ablauf that fails writes an entry in the Verlauf of the application: "Keine Kostenstelle zugewiesen: <Grund>". A guard "Kostenstelle ist" with a stored cost centre that does not resolve is false.

**A hint at the setting.** Each place where a person sets a stored cost centre must show, for the current fiscal year:

- nothing when S is used as is,
- "Gilt im Haushaltsjahr <Jahr> als <Schlüssel Name>" when a successor is used,
- "Gilt im Haushaltsjahr <Jahr> nicht" as an error when the use fails.

These places are /admin/mollie, the Veranstaltung form and the detail of a transition in the Ablauf editor. The picker of a setting offers the cost centres of the current fiscal year (`fiscalYearId` of spec 000138) and still names the stored cost centre.

**Delete.** The delete of a cost centre that a setting names as its stored cost centre must answer 409 `budget_in_settings` and name each such setting. The setting must change first.

**Kostenstelle setzen.** The action "Kostenstelle setzen" must pick its cost centre with `app-cost-centre-select` (spec 000138), not with a text field for the id.

Reason: Kostenstellen change from year to year. Today a setting keeps an old cost centre without a word, books a December payment into the next year, and the Ablauf skips an assignment with only a line in the server log.

Test: Backend tests of the resolution (as is, one and two Vorgänger steps, no plan in force, inactive, no successor, two successors), of the guard with the inactive cost centre of the application, of the booking year from the payment day (open and closed year), of the failed booking cause, and of the Verlauf entry of a failed action. Component tests of the hint at each setting and of the picker of "Kostenstelle setzen".
