---
id: "001363"
title: An empty state has no reset button
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
implementation: null
scope:
  - src/lib
---

# An empty state has no reset button

An empty state must not show a button that resets the filters or clears the search. The reset must be in the filter row of the list, where it shows while a filter is set, or the clear button of the search field.

An empty state may show one way to create something below its hint, such as "Als Freitext anlegen" or "Info bearbeiten" (spec 000205).

Reason: The empty state is a quiet hint under the face (spec 001360). The filter row already holds the filters, so the reset belongs beside them and is there whether the list is empty or not.

Test: The unit tests of the lists click the reset in the filter row or the clear button of the search field.
