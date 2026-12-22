---
id: "003610"
title: "The kinds of absence are a list with an effect"
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The kinds of absence are a list with an effect

The settings of the feature must have a list of absence kinds. Each kind must have a name, an effect and a switch that says that the kind needs a decision. The effects are:

| Effect | Meaning |
| --- | --- |
| `vacation` | Each day lowers the remaining vacation (spec 003616) and raises the IST of the day to its SOLL |
| `time_off` | The day has no IST, so its difference lowers the time credit (spec 003607) |
| `ist_equals_soll` | The IST of each day becomes its SOLL |
| `none` | The day only shows as absent |

A new installation must have three kinds as a preset: one with `vacation` and a decision, one with `time_off` and a decision and one with `ist_equals_soll` and no decision. Their names come from the UI texts in the default language of the installation (spec 003633). A holder of `org.admin.staff.manage` must be able to add, rename and switch off each kind, also a kind of the preset. A kind that an absence uses must not be deleted (409). No code must name a kind.

Reason: Besides vacation, time off and sickness there are more kinds, such as a training or a release from work. A list keeps the platform generic, and the effect is the only part that the code must know.

Test: A backend unit test adds a kind with the effect `none`, books it and finds no change of the balances. A delete of a kind in use gets 409.
