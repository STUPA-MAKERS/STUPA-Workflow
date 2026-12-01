---
id: "003218"
title: A meeting moves from planned to live to closed
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: state
implementation:
  - backend/app/modules/livevote/service/lifecycle.py
scope:
  - backend/app/modules/livevote
---

# A meeting moves from planned to live to closed

The column `status` of the table `meeting` must change only along an arrow of this diagram, and its check constraint must allow exactly these states.

## Diagram

```mermaid
stateDiagram-v2
  [*] --> planned : the meeting is created
  planned --> live : start the meeting
  live --> closed : close the meeting
  closed --> [*]
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `planned` | backend/app/modules/livevote/service/lifecycle.py | The meeting is planned and has not started. |
| `live` | backend/app/modules/livevote/service/lifecycle.py | The meeting runs, and votes can be held. |
| `closed` | backend/app/modules/livevote/service/lifecycle.py | The meeting is over. |

Reason: The life cycle is the part of the model that a reader needs most and that the tables show least.

Test: `scripts/build_uml.py --check` in the CI job `specs` fails when the states are not the values of the check constraint. Review for the transitions.
