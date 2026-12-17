---
id: "001356"
title: The buttons of the public header are one button group
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-16
implementation: null
scope:
  - src/lib
---

# The buttons of the public header are one button group

The menu buttons "Barrierefreiheit" and "Hilfe" and the button "Anmelden" (or "Abmelden") of the public header must stand in one button group with the look of (spec 001350) and (spec 001351). Each menu button is a segment of that group. An open menu is a selected segment: the accent fill, and all four corners round. On a phone each menu button shows only its icon and is as wide as an icon button of a group. The language switch stays a control of its own in front of the group. "Anmelden" shows the icon "user" in front of its text; an action of the public header shows its icon, if it has one, in front of its label. On a phone such an action shows only its icon, like a menu button, and keeps its label as its name for a screen reader.

Reason: Buttons that stand next to each other are one group (spec 001354). The menu buttons of the public header are buttons of the header, so they take the same shape as "Anmelden".

Test: `public-header.component.spec.ts` checks that both menus and the sign-in link render in one `app-button-group` and that each menu host is a segment of it. `framework-public-header.component.spec.ts` checks that an action with an icon shows it.
