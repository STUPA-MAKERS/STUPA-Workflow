---
id: "003214"
title: The database models of the module voting
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/budget/plan_models.py
  - backend/app/modules/flow/models.py
  - backend/app/modules/meetings/models.py
  - backend/app/modules/voting/models.py
scope:
  - backend/app/modules/voting
---

# The database models of the module voting

The SQLAlchemy models of the module `voting` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class SecretBallot {
    +vote_id: CHAR
    +choice: TEXT
    +id: CHAR PK
  }
  class Vote {
    +application_id: CHAR NULL
    +meeting_id: CHAR NULL
    +agenda_item_id: CHAR NULL
    +eligible_group: TEXT
    +question: TEXT NULL
    +config: JSONB
    +proposal: JSONB NULL
    +eligible_count: INTEGER NULL
    +opens_state_id: CHAR NULL
    +opens_at: DATETIME NULL
    +closes_at: DATETIME NULL
    +closed_at: DATETIME NULL
    +status: TEXT in draft, open, closed, cancelled
    +result: TEXT NULL
    +result_branch_transition_id: CHAR NULL
    +present_members: INTEGER NULL
    +present_guests: INTEGER NULL
    +present_seats: INTEGER NULL
    +kind: TEXT in motion, election, poll, circular
    +parent_vote_id: CHAR NULL
    +round: INTEGER
    +election_result: JSONB NULL
    +poll_result: JSONB NULL
    +reminded_at: DATETIME NULL
    +repeat_of_id: CHAR NULL
    +attempt: INTEGER
    +plan_version_id: CHAR NULL
    +cancel_reason: TEXT NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class VotedMarker {
    +vote_id: CHAR
    +voter_sub: TEXT
    +same_caster: BOOLEAN
    +id: CHAR PK
  }
  class Application
  class BudgetPlanVersion
  class Meeting
  class MeetingAgendaItem
  class State
  class Transition
  SecretBallot "*" --> "1" Vote : vote_id, CASCADE
  Vote "*" --> "1" Application : application_id, CASCADE
  Vote "*" --> "1" BudgetPlanVersion : plan_version_id, SET NULL
  Vote "*" --> "1" Meeting : meeting_id, SET NULL
  Vote "*" --> "1" MeetingAgendaItem : agenda_item_id, SET NULL
  Vote "*" --> "1" State : opens_state_id, SET NULL
  Vote "*" --> "1" Transition : result_branch_transition_id, SET NULL
  Vote "*" --> "1" Vote : parent_vote_id, SET NULL
  Vote "*" --> "1" Vote : repeat_of_id, SET NULL
  VotedMarker "*" --> "1" Vote : vote_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `SecretBallot` | backend/app/modules/voting/models.py | The choice of a ballot, with no identity, so nobody can trace it to the voter. |
| `Vote` | backend/app/modules/voting/models.py | A vote on an application (optionally bound to a meeting). |
| `VotedMarker` | backend/app/modules/voting/models.py | The 'has voted' marker of a ballot, without ``choice`` (identity kept apart). |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `BudgetPlanVersion` | backend/app/modules/budget/plan_models.py | The model of the table budget_plan_version of the module budget. |
| `Meeting` | backend/app/modules/meetings/models.py | The model of the table meeting of the module meetings. |
| `MeetingAgendaItem` | backend/app/modules/meetings/models.py | The model of the table meeting_agenda_item of the module meetings. |
| `State` | backend/app/modules/flow/models.py | The model of the table state of the module flow. |
| `Transition` | backend/app/modules/flow/models.py | The model of the table transition of the module flow. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
