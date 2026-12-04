---
id: "003217"
title: A backup moves from pending to done or failed
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: state
implementation:
  - backend/app/modules/backup/router.py
  - backend/app/modules/backup/service.py
  - backend/worker/backup.py
scope:
  - backend/app/modules/backup
---

# A backup moves from pending to done or failed

The column `status` of the table `backup` must change only along an arrow of this diagram, and its check constraint must allow exactly these states.

## Diagram

```mermaid
stateDiagram-v2
  [*] --> pending : a backup is asked for
  pending --> running : the worker starts the archive
  running --> done : the archive is stored
  running --> failed : the archive fails
  pending --> done : an uploaded archive is imported
  done --> [*]
  failed --> [*]
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `pending` | backend/app/modules/backup/service.py | The backup waits for the worker. |
| `running` | backend/app/modules/backup/service.py | The worker writes the archive. |
| `done` | backend/app/modules/backup/service.py | The archive is stored and can be restored. |
| `failed` | backend/app/modules/backup/service.py | The archive could not be written. |

Reason: The life cycle is the part of the model that a reader needs most and that the tables show least.

Test: `scripts/build_uml.py --check` in the CI job `specs` fails when the states are not the values of the check constraint. Review for the transitions.
