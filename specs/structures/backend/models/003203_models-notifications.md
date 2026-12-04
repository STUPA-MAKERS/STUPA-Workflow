---
id: "003203"
title: The database models of the module notifications
kind: structure
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
diagram: class
implementation:
  - backend/app/modules/applications/models.py
  - backend/app/modules/auth/models.py
  - backend/app/modules/notifications/models.py
  - backend/app/modules/notifications/push_models.py
scope:
  - backend/app/modules/notifications
---

# The database models of the module notifications

The SQLAlchemy models of the module `notifications` must agree with this diagram: their columns, the values of their check constraints and their foreign keys. A model of a different module that a foreign key points to has no attributes here.

## Diagram

```mermaid
classDiagram
  class MailTemplate {
    +key: TEXT
    +subject_i18n: JSONB
    +body_i18n: JSONB
    +body_html_i18n: JSONB
    +placeholders: JSONB
    +id: CHAR PK
    +created_at: DATETIME
  }
  class NotificationPreference {
    +principal_id: CHAR PK
    +kind: TEXT PK
    +enabled: BOOLEAN
  }
  class NotificationSettings {
    +id: INTEGER PK
    +task_reminder_enabled: BOOLEAN
    +task_reminder_after_days: INTEGER
    +task_reminder_repeat_days: INTEGER
  }
  class PushPreference {
    +principal_id: CHAR PK
    +kind: TEXT PK
    +enabled: BOOLEAN
  }
  class PushSubscription {
    +principal_id: CHAR
    +endpoint: TEXT
    +p256dh: TEXT
    +auth: TEXT
    +label: TEXT
    +last_success_at: DATETIME NULL
    +id: CHAR PK
    +created_at: DATETIME
  }
  class PushVapidKey {
    +id: INTEGER PK
    +private_pem: TEXT
    +public_key: TEXT
    +created_at: DATETIME
  }
  class TaskReminderLog {
    +application_id: CHAR PK
    +status_event_id: CHAR NULL
    +reminded_at: DATETIME
  }
  class Application
  class Principal
  class StatusEvent
  NotificationPreference "*" --> "1" Principal : principal_id, CASCADE
  PushPreference "*" --> "1" Principal : principal_id, CASCADE
  PushSubscription "*" --> "1" Principal : principal_id, CASCADE
  TaskReminderLog "*" --> "1" StatusEvent : status_event_id, SET NULL
  TaskReminderLog "1" --> "1" Application : application_id, CASCADE
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `MailTemplate` | backend/app/modules/notifications/models.py | Mail template: i18n subject and body (Jinja2), declared placeholders. |
| `NotificationPreference` | backend/app/modules/notifications/models.py | Per-user switch for one notification kind. |
| `NotificationSettings` | backend/app/modules/notifications/models.py | Platform-wide notification config (single row, admin-maintained). |
| `PushPreference` | backend/app/modules/notifications/push_models.py | The push switch of one notification kind where it differs from the default. |
| `PushSubscription` | backend/app/modules/notifications/push_models.py | One device of a person that receives web push. |
| `PushVapidKey` | backend/app/modules/notifications/push_models.py | The VAPID key pair of the platform (single row). |
| `TaskReminderLog` | backend/app/modules/notifications/models.py | Last task-reminder send per application. |
| `Application` | backend/app/modules/applications/models.py | The model of the table application of the module applications. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |
| `StatusEvent` | backend/app/modules/applications/models.py | The model of the table status_event of the module applications. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
