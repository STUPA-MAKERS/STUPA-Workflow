---
id: "003201"
title: The database models of the module meetings
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/auth/models.py
  - backend/app/modules/budget/plan_models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/media/models.py
  - backend/app/modules/meetings/models.py
  - backend/app/modules/meetings/protocol_models.py
  - backend/app/modules/todos/models.py
  - backend/app/modules/voting/models.py
scope:
  - backend/app/modules/meetings
---

# The database models of the module meetings

The SQLAlchemy models of the module `meetings` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Meeting {
    +gremium_id: CHAR
    +title: TEXT
    +date: DATE NULL
    +start_time: TIME NULL
    +end_time: TIME NULL
    +status: TEXT in planned, live, closed
    +kind: TEXT in ordinary, extraordinary, repeat, constituent
    +location: TEXT NULL
    +form: TEXT in presence, hybrid, video
    +started_at: DATETIME NULL
    +closed_at: DATETIME NULL
    +active_application_id: CHAR NULL
    +current_agenda_item_id: CHAR NULL
    +created_by: TEXT NULL
    +protokollant_id: CHAR NULL
    +public_join: BOOLEAN
    +guests_mode: TEXT in vote, watch
    +join_code: TEXT NULL
    +repeat_of_id: CHAR NULL
    +late_excuse_days: INTEGER NULL
    +present_count: INTEGER NULL
    +eligible_count: INTEGER NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class MeetingAgendaItem {
    +meeting_id: CHAR
    +application_id: CHAR NULL
    +title: TEXT NULL
    +todo_id: CHAR NULL
    +plan_version_id: CHAR NULL
    +plan_document_id: CHAR NULL
    +body: TEXT NULL
    +position: INTEGER
    +non_public: BOOLEAN
    +done_at: DATETIME NULL
    +started_at: DATETIME NULL
    +estimated_minutes: INTEGER NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class MeetingAttendance {
    +meeting_id: CHAR
    +principal_id: CHAR
    +status: TEXT in present, excused, absent
    +source: TEXT in self, lead
    +note: TEXT NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class MeetingGuest {
    +meeting_id: CHAR
    +seq: INTEGER
    +display_name: TEXT NULL
    +status: TEXT in pending, admitted, rejected, removed, left
    +token_hash: BLOB NULL
    +requested_at: DATETIME
    +decided_at: DATETIME NULL
    +decided_by: CHAR NULL
    +admitted_at: DATETIME NULL
    +last_seen_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class MeetingSettings {
    +id: INTEGER PK
    +open_lead_minutes: INTEGER
    +default_quorum_percent: INTEGER NULL
    +default_repeat_quorum_percent: INTEGER NULL
    +default_guests_may_vote: BOOLEAN
    +default_allow_vote_delegation: BOOLEAN
    +circular_min_days: INTEGER
    +invite_days_ordinary: INTEGER
    +invite_days_extraordinary: INTEGER
    +late_excuse_days: INTEGER
    +absence_limit: INTEGER
    +term_start_month: INTEGER
    +plan_vote_rule: TEXT
    +circular_vote_rule: TEXT
    +guests_watch_with_quorum: BOOLEAN
    +attendance_kinds: JSONB
    +default_delegation_lead_minutes: INTEGER
    +default_delegation_max_per_delegate: INTEGER
    +updated_at: DATETIME
    +updated_by: TEXT NULL
  }
  class Protocol {
    +meeting_id: CHAR
    +gremium_id: CHAR
    +markdown: TEXT
    +pdf_storage_key: TEXT NULL
    +public_pdf_storage_key: TEXT NULL
    +author: TEXT NULL
    +status: TEXT in draft, rendering, final
    +finalized_at: DATETIME NULL
    +sent_at: DATETIME NULL
    +cd_variant: TEXT NULL
    +public_withheld: BOOLEAN
    +public_content: JSONB NULL
    +public_search_text: TEXT NULL
    +public_pdf_size: INTEGER NULL
    +public_render_failures: INTEGER
    +approved_at: DATETIME NULL
    +approved_meeting_id: CHAR NULL
    +approved_by: TEXT NULL
    +draft_sent_at: DATETIME NULL
    +signer_names: JSONB NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class ProtocolKeeperPeriod {
    +meeting_id: CHAR
    +principal_id: CHAR
    +from_at: DATETIME NULL
    +to_at: DATETIME NULL
    +from_agenda_item_id: CHAR NULL
    +to_agenda_item_id: CHAR NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class ProtocolVoteRef {
    +protocol_id: CHAR
    +vote_id: CHAR
    +id: CHAR PK
  }
  class Application
  class BudgetPlanVersion
  class Gremium
  class MarkdownDocument
  class Principal
  class TodoCard
  class Vote
  Meeting "*" --> "1" Application : active_application_id, SET NULL
  Meeting "*" --> "1" Gremium : gremium_id, CASCADE
  Meeting "*" --> "1" Meeting : repeat_of_id, SET NULL
  Meeting "*" --> "1" MeetingAgendaItem : current_agenda_item_id, SET NULL
  Meeting "*" --> "1" Principal : protokollant_id, SET NULL
  MeetingAgendaItem "*" --> "1" Application : application_id, CASCADE
  MeetingAgendaItem "*" --> "1" BudgetPlanVersion : plan_version_id, SET NULL
  MeetingAgendaItem "*" --> "1" MarkdownDocument : plan_document_id, SET NULL
  MeetingAgendaItem "*" --> "1" Meeting : meeting_id, CASCADE
  MeetingAgendaItem "*" --> "1" TodoCard : todo_id, SET NULL
  MeetingAttendance "*" --> "1" Meeting : meeting_id, CASCADE
  MeetingAttendance "*" --> "1" Principal : principal_id, CASCADE
  MeetingGuest "*" --> "1" Meeting : meeting_id, CASCADE
  MeetingGuest "*" --> "1" Principal : decided_by, SET NULL
  Protocol "*" --> "1" Gremium : gremium_id, CASCADE
  Protocol "*" --> "1" Meeting : approved_meeting_id, SET NULL
  Protocol "1" --> "1" Meeting : meeting_id, CASCADE
  ProtocolKeeperPeriod "*" --> "1" Meeting : meeting_id, CASCADE
  ProtocolKeeperPeriod "*" --> "1" MeetingAgendaItem : from_agenda_item_id, SET NULL
  ProtocolKeeperPeriod "*" --> "1" MeetingAgendaItem : to_agenda_item_id, SET NULL
  ProtocolKeeperPeriod "*" --> "1" Principal : principal_id, NO ACTION
  ProtocolVoteRef "*" --> "1" Protocol : protocol_id, CASCADE
  ProtocolVoteRef "*" --> "1" Vote : vote_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Meeting` | backend/app/modules/meetings/models.py | A meeting of a Gremium and anchor of the live-vote channel `meeting:{id}`. |
| `MeetingAgendaItem` | backend/app/modules/meetings/models.py | One agenda item of a meeting, in most cases an application. |
| `MeetingAttendance` | backend/app/modules/meetings/models.py | Attendance of one member at one meeting. |
| `MeetingGuest` | backend/app/modules/meetings/models.py | A person without an account who takes part in a public meeting. |
| `MeetingSettings` | backend/app/modules/meetings/models.py | Platform settings of meetings (single row id=1). |
| `Protocol` | backend/app/modules/meetings/protocol_models.py | Meeting minutes with the Markdown body and the finalization state. |
| `ProtocolKeeperPeriod` | backend/app/modules/meetings/models.py | One period in which one principal keeps the minutes of a meeting. |
| `ProtocolVoteRef` | backend/app/modules/meetings/protocol_models.py | Embedded vote of a protocol, the anchor of a snippet. |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `BudgetPlanVersion` | backend/app/modules/budget/plan_models.py | The model of the table budget_plan_version of the module budget. |
| `Gremium` | backend/app/modules/gremien/models.py | The model of the table gremium of the module gremien. |
| `MarkdownDocument` | backend/app/modules/media/models.py | The model of the table markdown_document of the module media. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `TodoCard` | backend/app/modules/todos/models.py | The model of the table todo_card of the module todos. |
| `Vote` | backend/app/modules/voting/models.py | The model of the table vote of the module voting. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
