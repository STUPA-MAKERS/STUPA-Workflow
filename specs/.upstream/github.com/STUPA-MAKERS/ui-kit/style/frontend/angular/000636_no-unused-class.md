---
id: "000636"
title: A component stylesheet has no class without a use
kind: style
status: approved
owner: frederikbeimgraben
updated: 2026-12-02
implementation: null
scope:
  - src/lib
---

# A component stylesheet has no class without a use

Every class with a block prefix (`block__element`) in the stylesheet of a component must have a use in a template or in a TypeScript file of the same folder. A modifier (`block__element--state`) also has a use when the folder builds its name from `block__element--`. A class of another component, which the stylesheet styles from outside, must have a use in that component.

Reason: A class without a use is the rest of a layout that a shared component replaced. It reads as if the page still had a look of its own, and it hides which rules the page needs.

Test: A source test of each repository reads each `*.component.scss` and fails on a class that neither the folder nor, for a class of another component, the repository or the ui-kit holds.
