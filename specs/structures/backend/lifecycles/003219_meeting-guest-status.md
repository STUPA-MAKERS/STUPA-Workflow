---
id: "003219"
title: A guest of a public meeting waits, is admitted, rejected or removed, or leaves
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: state
implementation:
  - backend/app/modules/livevote/guests.py
scope:
  - backend/app/modules/livevote
---

# A guest of a public meeting waits, is admitted, rejected or removed, or leaves

The column `status` of the table `meeting_guest` must change only along an arrow of this diagram, and its check constraint must allow exactly these states.

## Diagram

```mermaid
stateDiagram-v2
  [*] --> pending : the guest asks to join
  pending --> admitted : the lead admits the guest
  pending --> rejected : the lead rejects the guest
  admitted --> removed : the lead removes the guest, or guests are switched off
  pending --> left : the guest withdraws or joins another meeting
  admitted --> left : the guest leaves or joins another meeting
  rejected --> pending : the guest asks again
  left --> pending : the guest asks again
  removed --> [*]
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `pending` | backend/app/modules/livevote/guests.py | The guest waits for the lead. |
| `admitted` | backend/app/modules/livevote/guests.py | The guest takes part in the meeting. |
| `rejected` | backend/app/modules/livevote/guests.py | The lead did not let the guest in. |
| `removed` | backend/app/modules/livevote/guests.py | The lead took the guest out of the meeting. |
| `left` | backend/app/modules/livevote/guests.py | The guest left the meeting or withdrew the request. |

Reason: The life cycle is the part of the model that a reader needs most and that the tables show least.

Test: `scripts/build_uml.py --check` in the CI job `specs` fails when the states are not the values of the check constraint. Review for the transitions.
