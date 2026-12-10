---
id: "003212"
title: The database models of the module todos
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/auth/models.py
  - backend/app/modules/teams/models.py
  - backend/app/modules/todos/models.py
scope:
  - backend/app/modules/todos
---

# The database models of the module todos

The SQLAlchemy models of the module `todos` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Link {
    +a_kind: TEXT in application, meeting, agenda_item, protocol, vote, appointment, gremium, invoice, expense, order, event, budget, plan_version, todo, document, paperless, nextcloud, url
    +a_id: CHAR
    +b_kind: TEXT in application, meeting, agenda_item, protocol, vote, appointment, gremium, invoice, expense, order, event, budget, plan_version, todo, document, paperless, nextcloud, url
    +b_id: CHAR
    +created_by: CHAR
    +created_at: DATETIME
    +id: CHAR PK
  }
  class TodoAssignee {
    +card_id: CHAR PK
    +principal_id: CHAR PK
  }
  class TodoBoard {
    +name: TEXT
    +kind: TEXT in team, personal, free
    +team_id: CHAR NULL
    +owner_id: CHAR NULL
    +archive_after_days: INTEGER NULL
    +archived_at: DATETIME NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class TodoBoardEntry {
    +board_id: CHAR
    +team_id: CHAR NULL
    +principal_id: CHAR NULL
    +role: TEXT in read, edit, manage
    +created_at: DATETIME
    +id: CHAR PK
  }
  class TodoCard {
    +board_id: CHAR
    +column_id: CHAR
    +rank: TEXT COLLATE "C"
    +title: TEXT
    +description_md: TEXT NULL
    +due_date: DATE NULL
    +due_reminded_on: DATE NULL
    +created_by: CHAR
    +completed_at: DATETIME NULL
    +archived_at: DATETIME NULL
    +version: INTEGER
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class TodoCardLabel {
    +card_id: CHAR PK
    +label_id: CHAR PK
  }
  class TodoCheckItem {
    +card_id: CHAR
    +text: TEXT
    +done: BOOLEAN
    +position: INTEGER
    +id: CHAR PK
  }
  class TodoColumn {
    +board_id: CHAR
    +name: TEXT
    +position: INTEGER
    +is_done: BOOLEAN
    +id: CHAR PK
  }
  class TodoComment {
    +card_id: CHAR
    +author_id: CHAR
    +body: TEXT
    +mentions: JSONB
    +created_at: DATETIME
    +edited_at: DATETIME NULL
    +deleted_at: DATETIME NULL
    +id: CHAR PK
  }
  class TodoEvent {
    +card_id: CHAR
    +actor_id: CHAR NULL
    +kind: TEXT in created, moved, assigned, due, linked, unlinked, checklist, renamed, archived, restored
    +payload: JSONB
    +created_at: DATETIME
    +id: CHAR PK
  }
  class TodoEventSeries {
    +name: TEXT
    +created_by: CHAR NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class TodoLabel {
    +board_id: CHAR
    +name: TEXT
    +color: TEXT in green, blue, violet, amber, red, gray
    +id: CHAR PK
  }
  class Principal
  class Team
  Link "*" --> "1" Principal : created_by, NO ACTION
  TodoAssignee "*" --> "1" Principal : principal_id, NO ACTION
  TodoAssignee "*" --> "1" TodoCard : card_id, CASCADE
  TodoBoard "*" --> "1" Principal : owner_id, NO ACTION
  TodoBoard "*" --> "1" Team : team_id, CASCADE
  TodoBoardEntry "*" --> "1" Principal : principal_id, CASCADE
  TodoBoardEntry "*" --> "1" Team : team_id, CASCADE
  TodoBoardEntry "*" --> "1" TodoBoard : board_id, CASCADE
  TodoCard "*" --> "1" Principal : created_by, NO ACTION
  TodoCard "*" --> "1" TodoBoard : board_id, CASCADE
  TodoCard "*" --> "1" TodoColumn : column_id, NO ACTION
  TodoCardLabel "*" --> "1" TodoCard : card_id, CASCADE
  TodoCardLabel "*" --> "1" TodoLabel : label_id, CASCADE
  TodoCheckItem "*" --> "1" TodoCard : card_id, CASCADE
  TodoColumn "*" --> "1" TodoBoard : board_id, CASCADE
  TodoComment "*" --> "1" Principal : author_id, NO ACTION
  TodoComment "*" --> "1" TodoCard : card_id, CASCADE
  TodoEvent "*" --> "1" Principal : actor_id, NO ACTION
  TodoEvent "*" --> "1" TodoCard : card_id, CASCADE
  TodoEventSeries "*" --> "1" Principal : created_by, SET NULL
  TodoLabel "*" --> "1" TodoBoard : board_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Link` | backend/app/modules/todos/models.py | A link between two elements, without direction (spec 001401). |
| `TodoAssignee` | backend/app/modules/todos/models.py | A person responsible for a card. |
| `TodoBoard` | backend/app/modules/todos/models.py | A board of a team, of one account or a free board. |
| `TodoBoardEntry` | backend/app/modules/todos/models.py | A member entry of a board: one team or one person, with a role. |
| `TodoCard` | backend/app/modules/todos/models.py | A card. |
| `TodoCardLabel` | backend/app/modules/todos/models.py | A label on a card. |
| `TodoCheckItem` | backend/app/modules/todos/models.py | One item of the checklist of a card. |
| `TodoColumn` | backend/app/modules/todos/models.py | A column of a board. |
| `TodoComment` | backend/app/modules/todos/models.py | A comment on a card (Markdown). |
| `TodoEvent` | backend/app/modules/todos/models.py | One timeline event of a card. |
| `TodoEventSeries` | backend/app/modules/todos/models.py | A series of Events (``Reihe``); the name is unique in the platform. |
| `TodoLabel` | backend/app/modules/todos/models.py | A label of a board. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `Team` | backend/app/modules/teams/models.py | The model of the table team of the module teams. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
