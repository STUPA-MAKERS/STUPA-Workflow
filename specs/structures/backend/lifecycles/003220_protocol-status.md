---
id: "003220"
title: A protocol moves from draft through rendering to final
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-03
diagram: state
implementation:
  - backend/app/modules/protocol/service/drafts.py
  - backend/app/modules/protocol/service/finalize.py
scope:
  - backend/app/modules/protocol
---

# A protocol moves from draft through rendering to final

The column `status` of the table `protocol` must change only along an arrow of this diagram, and its check constraint must allow exactly these states.

## Diagram

```mermaid
stateDiagram-v2
  [*] --> draft : the meeting starts
  draft --> rendering : finalize the protocol after the meeting closed
  rendering --> final : the worker renders the PDF
  rendering --> draft : the render fails
  final --> draft : a person reopens the protocol before its approval (spec 000983)
  final --> [*]
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `draft` | backend/app/modules/protocol/service/drafts.py | The minute taker writes the protocol. |
| `rendering` | backend/app/modules/protocol/service/finalize.py | The worker renders the PDF of the protocol. |
| `final` | backend/app/modules/protocol/service/finalize.py | The protocol is final and has its PDF. |

Reason: The life cycle is the part of the model that a reader needs most and that the tables show least.

Test: `scripts/build_uml.py --check` in the CI job `specs` fails when the states are not the values of the check constraint. Review for the transitions.
