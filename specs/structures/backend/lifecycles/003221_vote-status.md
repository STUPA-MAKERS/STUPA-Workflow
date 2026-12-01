---
id: "003221"
title: A vote moves from draft to open to closed, or is cancelled
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: state
implementation:
  - backend/app/modules/voting/service/close.py
  - backend/app/modules/voting/service/create.py
  - backend/app/modules/voting/service/service.py
scope:
  - backend/app/modules/voting
---

# A vote moves from draft to open to closed, or is cancelled

The column `status` of the table `vote` must change only along an arrow of this diagram, and its check constraint must allow exactly these states.

## Diagram

```mermaid
stateDiagram-v2
  [*] --> draft : the vote is created
  draft --> open : open the vote
  open --> closed : close the vote, or the deadline passes
  draft --> cancelled : the Antrag leaves the vote state, or the meeting closes
  open --> cancelled : cancel the vote
  closed --> [*]
  cancelled --> [*]
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `draft` | backend/app/modules/voting/service/service.py | The vote is prepared and takes no ballots. |
| `open` | backend/app/modules/voting/service/create.py | The vote takes ballots. |
| `closed` | backend/app/modules/voting/service/close.py | The vote is over and has its result. |
| `cancelled` | backend/app/modules/voting/service/close.py | The vote ended without a result. |

Reason: The life cycle is the part of the model that a reader needs most and that the tables show least.

Test: `scripts/build_uml.py --check` in the CI job `specs` fails when the states are not the values of the check constraint. Review for the transitions.
