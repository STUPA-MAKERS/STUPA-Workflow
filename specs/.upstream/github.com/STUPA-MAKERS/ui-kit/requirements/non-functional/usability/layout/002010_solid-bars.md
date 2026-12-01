---
id: "002010"
title: Bars and heads are solid, and only floating boxes are glass
kind: non-functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-20
replaces:
  - "000527"
  - "001931"
tests:
  - "src/styles/styles.spec.ts:SolidBars"
implementation:
  - src/styles/_frosted.scss
  - src/styles/tokens.scss
  - src/styles/list-detail.scss
  - shell/src/bottom-bar/bottom-bar.component.scss
  - src/lib/sticky-bar/sticky-bar.component.scss
  - src/lib/list-group/list-group.component.scss
  - src/lib/list-detail/list-detail-bar.component.scss
  - src/lib/tab-pager/tab-pager.component.scss
scope:
  - src/styles
  - shell
---

# Bars and heads are solid, and only floating boxes are glass

A bar or a head that content scrolls under must be solid, without blur and without see-through tint. This applies on a phone and on a wide screen to the phone navigation bar, the bar of a detail, the search bar of a list, the head of a list column, a pinned group head, a tab line that sticks and the bar of a public page.

Such a head must have the colour of the surface it sits on, at rest and while content is under it (the page or the rows have scrolled). It must not change its colour on scroll. A head and a tab line or a group head that stick right under it have the same colour, so they read as one head. On a wide screen the rows cut at the lower edge of the head of a list column with round inner corners (spec 000193).

The navigation bar and the heads must not cast a shadow. While content is under a head, the head ends in a hairline at its foot, the same line as at the foot of a tab line. A head with a tab line right below it has no line of its own, and a detail head with a tab line right below it has no line between the two: only the line of the tab line is left. The navigation bar has the bar colour (surface 3). In the very high contrast mode (spec 000605) every surface is black, so a scrolled head must end in the white edge of a surface, and the navigation bar keeps its white line at the top.

Only a box that floats over the page keeps the frosted glass: a dialog, a side sheet, a bottom sheet, a menu, a popover, a toast and a floating dock (the dock of a Sitzung, the ballot bar).
The setting for less transparency (spec 000596) still makes these boxes solid.

Reason: The glass of the bars cost time on every frame of a scroll on a phone, showed seams where two layers of glass met, and turned see-through during a view transition. A solid bar looks cleaner. A change of the head colour on scroll lagged behind the scroll on a phone, left an edge under the system bar, whose colour is the page colour, and lowered the contrast of the text in the head.

Test: A unit test of the kit styles finds no backdrop filter, no glass mixin and no shadow in the bars, and no change of colour but the hairline in their scrolled state. Screenshots of a list, a detail and a Sitzung, at rest and scrolled, on a phone and on a wide screen, in the light and the dark theme and in the very high contrast mode.
