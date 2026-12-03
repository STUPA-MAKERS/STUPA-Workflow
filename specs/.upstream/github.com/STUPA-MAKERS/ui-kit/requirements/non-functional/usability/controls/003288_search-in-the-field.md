---
id: "003288"
title: A searchable picker searches in its own field
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
implementation:
  - src/lib/select/select.component.ts
scope:
  - src/lib/select
---

# A searchable picker searches in its own field

A picker with a search in its list (`app-select` with `search`, and each picker of an app with a search list, for example the cost centre picker of STUPA-Workflow) must search in its own field on a desktop:

- When the list opens, the field itself becomes the search field: it keeps its place, its size and its label, shows the placeholder "Suchen" and takes the focus.
- The list opens under the field, or above it when the room below is too small (spec 003238), and has no search row of its own.
- Typed text filters the list. Arrow Down/Up, Home, End and Enter work from the field; Escape closes the list, and the field names the chosen option again.

A picker with a larger card as its field (for example a leg of a transfer) turns only its name line into the search field; its other lines stay. A picker with a filter chip as its field keeps the search as the first row of its list, because a chip is too narrow to type in.

On a phone the list stays the bottom sheet with its search as the first row, as today.

Reason: A search row in the list sits apart from the field, far from it when the list opens above. In the field the person types where they clicked.

Test: Unit tests of `app-select` with `search`: the field takes the focus and the typed text, the list has no search row, the keys, Escape names the choice again. The jest-axe test with the list open.
