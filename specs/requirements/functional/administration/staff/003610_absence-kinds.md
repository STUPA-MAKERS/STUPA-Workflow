---
id: "003610"
title: "The kinds of absence are a list with an effect"
kind: functional
status: draft
owner: frederikbeimgraben
updated: 2026-12-17
implementation: null
scope:
  - backend/app/
  - frontend/src/app/
---

# The kinds of absence are a list with an effect

The settings of the feature must have a list of absence kinds. Each kind must have a name, an effect and the switch "braucht Genehmigung". The effects are:

| Effect | Meaning |
| --- | --- |
| `vacation` | Each day lowers the remaining vacation (spec 003616) |
| `time_off` | Each day lowers the time credit by its SOLL |
| `ist_equals_soll` | The IST of each day becomes its SOLL |
| `none` | The day only shows as absent |

A new installation must have the kinds "Urlaub" (`vacation`, needs approval), "Zeitausgleich" (`time_off`, needs approval) and "Krankheit" (`ist_equals_soll`, no approval). A holder of `staff.manage` must be able to add, rename and switch off a kind. A kind in use must not be deleted.

Reason: Besides vacation, Zeitausgleich and sickness there are more kinds, such as a training or a release from work. A list keeps the platform generic.

Test: A backend unit test adds a kind with the effect `none`, books it and finds no change of the balances.
