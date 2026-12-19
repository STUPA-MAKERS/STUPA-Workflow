---
id: "003642"
title: "A month closes from the panel of the month and from its row of the year"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-19
implementation: null
scope:
  - frontend/src/app/
---

# A month closes from the panel of the month and from its row of the year

The action "Monat abschließen" (spec 003619) must be at two places: in the block State of the panel (spec 003640) below the sums, and at the end of the row of that month on the level `Jahr` (spec 003639). Both places must show the action only for an open month after its last day and only to a person who can close it. A month that the approver returned (spec 003620) must show the reason of the return in the block State.

A month with the mark of (spec 003603) must show the mark at both places. The phone list of the level `Jahr` must show the state and no action: there the month closes in its panel.

Reason: A person closes the month where the month is in view: after a look at its days or after a look at the year.

Test: A frontend unit test opens November on 18 December and finds the action in the panel and at the end of the row of November. The row of December has no action. A returned month shows its reason in the panel.
