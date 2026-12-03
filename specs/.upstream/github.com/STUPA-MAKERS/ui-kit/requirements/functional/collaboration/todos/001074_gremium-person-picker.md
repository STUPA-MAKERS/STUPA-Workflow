---
id: "001074"
title: One search field picks groups and persons
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
replaces:
  - "000742"
implementation: null
scope:
  - views/board
---

# One search field picks groups and persons

The choice of groups and persons must be one search field. The app names the kind of group, for example a Gremium or a team. A search must find groups by name and persons by name. Each hit must be a row with an image and the name: a person shows the avatar, a group shows its logo (`app-gremium-logo`, the initials without a logo), and a hit can show a subtitle. The hits must open in a popover over the content, so the dialog does not grow. The chosen groups and persons must show as chips above the field and must be removable. There must be no separate button to add a group. Every choice of groups and persons must use this field.

Reason: One field for both is faster, and a list that grows inside a dialog pushes its buttons out of view.

Test: A unit test of the view types a name, finds a group and a person in the popover, picks both and finds two chips, and the dialog height does not change.
