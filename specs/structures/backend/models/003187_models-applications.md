---
id: "003187"
title: The database models of the module applications
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/application_types/models.py
  - backend/app/modules/applications/models.py
  - backend/app/modules/budget/tree_models.py
  - backend/app/modules/flow/models.py
  - backend/app/modules/forms/models.py
  - backend/app/modules/gremien/models.py
  - backend/app/modules/voting/models.py
scope:
  - backend/app/modules/applications
---

# The database models of the module applications

The SQLAlchemy models of the module `applications` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class Applicant {
    +application_id: CHAR
    +email: CITEXT NULL
    +name: TEXT NULL
    +anonymized_at: DATETIME NULL
    +id: CHAR PK
  }
  class Application {
    +type_id: CHAR
    +form_version_id: CHAR
    +flow_version_id: CHAR
    +current_state_id: CHAR NULL
    +gremium_id: CHAR NULL
    +budget_id: CHAR NULL
    +fiscal_year_id: CHAR NULL
    +vote_gremium_id: CHAR NULL
    +amount: NUMERIC NULL
    +currency: CHAR NULL
    +approved_amount: NUMERIC NULL
    +data: JSONB
    +lang: TEXT NULL
    +created_by: TEXT NULL
    +email_confirmed_at: DATETIME NULL
    +archived_at: DATETIME NULL
    +captured_by: TEXT NULL
    +capture_intake: TEXT NULL
    +received_on: DATE NULL
    +replaces_id: CHAR NULL
    +draft_reminder_at: DATETIME NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class ApplicationBudgetSkip {
    +application_id: CHAR
    +action: TEXT
    +reason: TEXT
    +year: TEXT NULL
    +created_at: DATETIME
    +id: CHAR PK
  }
  class ApplicationDecision {
    +application_id: CHAR
    +approved_amount: NUMERIC NULL
    +conditions: JSONB
    +vote_id: CHAR NULL
    +status_event_id: CHAR NULL
    +decided_at: DATETIME
    +decided_by: TEXT NULL
    +superseded_at: DATETIME NULL
    +amend_reason: TEXT NULL
    +previous_amount: NUMERIC NULL
    +previous_conditions: JSONB NULL
    +basis_date: DATE NULL
    +basis_gremium_id: CHAR NULL
    +id: CHAR PK
  }
  class ApplicationLink {
    +application_id: CHAR PK
    +predecessor_id: CHAR
    +linked_by: TEXT NULL
    +linked_at: DATETIME
  }
  class ApplicationLinkEvent {
    +application_id: CHAR
    +predecessor_id: CHAR NULL
    +action: TEXT in set, removed
    +actor: TEXT NULL
    +at: DATETIME
    +id: CHAR PK
  }
  class ApplicationObserver {
    +application_id: CHAR
    +email: CITEXT
    +added_by: TEXT NULL
    +added_at: DATETIME
    +id: CHAR PK
  }
  class ApplicationOrderEvent {
    +application_id: CHAR
    +order_id: CHAR
    +actor: TEXT NULL
    +kind: TEXT in created, status, deleted
    +payload: JSONB
    +created_at: DATETIME
    +id: CHAR PK
  }
  class Comment {
    +application_id: CHAR
    +author: TEXT NULL
    +author_kind: TEXT in principal, applicant
    +body: TEXT
    +visibility: TEXT in internal, public
    +mentions: JSONB
    +at: DATETIME
    +id: CHAR PK
  }
  class GuestApplicationSettings {
    +id: INTEGER PK
    +confirm_ttl_hours: INTEGER
    +link_ttl_days: INTEGER NULL
    +updated_at: DATETIME
    +updated_by: TEXT NULL
  }
  class MagicLink {
    +application_id: CHAR
    +token_hash: BLOB
    +expires_at: DATETIME NULL
    +used_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class StatusEvent {
    +application_id: CHAR
    +from_state_id: CHAR NULL
    +to_state_id: CHAR
    +transition_id: CHAR NULL
    +actor: TEXT NULL
    +at: DATETIME
    +note: TEXT NULL
    +vote_id: CHAR NULL
    +forced: BOOLEAN
    +force_reason: TEXT NULL
    +outside_decision: JSONB NULL
    +cleared_decision_id: CHAR NULL
    +id: CHAR PK
  }
  class SubmissionVersion {
    +application_id: CHAR
    +version: INTEGER
    +data: JSONB
    +changed_by: TEXT NULL
    +at: DATETIME
    +diff: JSONB NULL
    +from_type_id: CHAR NULL
    +to_type_id: CHAR NULL
    +from_form_version_id: CHAR NULL
    +id: CHAR PK
  }
  class ApplicationType
  class Budget
  class FiscalYear
  class FlowVersion
  class FormVersion
  class Gremium
  class State
  class Transition
  class Vote
  Applicant "1" --> "1" Application : application_id, CASCADE
  Application "*" --> "1" Application : replaces_id, SET NULL
  Application "*" --> "1" ApplicationType : type_id, NO ACTION
  Application "*" --> "1" Budget : budget_id, NO ACTION
  Application "*" --> "1" FiscalYear : fiscal_year_id, NO ACTION
  Application "*" --> "1" FlowVersion : flow_version_id, NO ACTION
  Application "*" --> "1" FormVersion : form_version_id, NO ACTION
  Application "*" --> "1" Gremium : gremium_id, NO ACTION
  Application "*" --> "1" Gremium : vote_gremium_id, SET NULL
  Application "*" --> "1" State : current_state_id, NO ACTION
  ApplicationBudgetSkip "*" --> "1" Application : application_id, CASCADE
  ApplicationDecision "*" --> "1" Application : application_id, CASCADE
  ApplicationDecision "*" --> "1" StatusEvent : status_event_id, SET NULL
  ApplicationDecision "*" --> "1" Vote : vote_id, SET NULL
  ApplicationLink "*" --> "1" Application : predecessor_id, CASCADE
  ApplicationLink "1" --> "1" Application : application_id, CASCADE
  ApplicationLinkEvent "*" --> "1" Application : application_id, CASCADE
  ApplicationLinkEvent "*" --> "1" Application : predecessor_id, SET NULL
  ApplicationObserver "*" --> "1" Application : application_id, CASCADE
  ApplicationOrderEvent "*" --> "1" Application : application_id, CASCADE
  Comment "*" --> "1" Application : application_id, CASCADE
  MagicLink "*" --> "1" Application : application_id, CASCADE
  StatusEvent "*" --> "1" Application : application_id, CASCADE
  StatusEvent "*" --> "1" ApplicationDecision : cleared_decision_id, SET NULL
  StatusEvent "*" --> "1" State : from_state_id, NO ACTION
  StatusEvent "*" --> "1" State : to_state_id, NO ACTION
  StatusEvent "*" --> "1" Transition : transition_id, NO ACTION
  StatusEvent "*" --> "1" Vote : vote_id, SET NULL
  SubmissionVersion "*" --> "1" Application : application_id, CASCADE
  SubmissionVersion "*" --> "1" ApplicationType : from_type_id, SET NULL
  SubmissionVersion "*" --> "1" ApplicationType : to_type_id, SET NULL
  SubmissionVersion "*" --> "1" FormVersion : from_form_version_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Applicant` | backend/app/modules/applications/models.py | PII of the applicant, split out 1:1 from the application. |
| `Application` | backend/app/modules/applications/models.py | One application. |
| `ApplicationBudgetSkip` | backend/app/modules/applications/models.py | A cost-centre action of the Ablauf that assigned nothing (spec 003287). |
| `ApplicationDecision` | backend/app/modules/applications/models.py | One decision on an application: approval with deviations. |
| `ApplicationLink` | backend/app/modules/applications/models.py | The Vorgänger of an application (Folgeantrag link). |
| `ApplicationLinkEvent` | backend/app/modules/applications/models.py | One change of the Vorgänger link, for the history of the application. |
| `ApplicationObserver` | backend/app/modules/applications/models.py | One observer of an application: an e-mail address that reads it. |
| `ApplicationOrderEvent` | backend/app/modules/applications/models.py | One timeline event of a Bestellung of an Antrag (F/finance/orders/002866). |
| `Comment` | backend/app/modules/applications/models.py | Comment on an application. |
| `GuestApplicationSettings` | backend/app/modules/applications/models.py | Settings for applications without an account (single row id=1). |
| `MagicLink` | backend/app/modules/applications/models.py | Magic link for an applicant. |
| `StatusEvent` | backend/app/modules/applications/models.py | Status-timeline entry (one transition). |
| `SubmissionVersion` | backend/app/modules/applications/models.py | Versioned snapshot of the answer data plus diff. |
| `ApplicationType` | backend/app/modules/application_types/models.py | The model of the table application_type of the module application_types. |
| `Budget` | backend/app/modules/budget/tree_models.py | The model of the table budget of the module budget. |
| `FiscalYear` | backend/app/modules/budget/tree_models.py | The model of the table fiscal_year of the module budget. |
| `FlowVersion` | backend/app/modules/flow/models.py | The model of the table flow_version of the module flow. |
| `FormVersion` | backend/app/modules/forms/models.py | The model of the table form_version of the module forms. |
| `Gremium` | backend/app/modules/gremien/models.py | The model of the table gremium of the module gremien. |
| `State` | backend/app/modules/flow/models.py | The model of the table state of the module flow. |
| `Transition` | backend/app/modules/flow/models.py | The model of the table transition of the module flow. |
| `Vote` | backend/app/modules/voting/models.py | The model of the table vote of the module voting. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
