---
id: "003211"
title: The database models of the module tickets
kind: structure
status: removed
owner: frederikbeimgraben
updated: 2026-12-02
diagram: class
scope:
  - backend/app/modules
---

# The database models of the module tickets

The SQLAlchemy models of the former module `tickets` agreed with this diagram: their columns, the values of their check constraints and their foreign keys. The migration that drops their tables restores them on its downgrade.

## Diagram

```mermaid
classDiagram
  class Ticket {
    +number: TEXT
    +area_id: CHAR
    +category_id: CHAR NULL
    +kind: TEXT NULL in bug, question, idea, barrier
    +title: TEXT
    +body: TEXT
    +status: TEXT in new, in_progress, waiting, done, rejected
    +reporter_principal_id: CHAR NULL
    +reporter_email: CITEXT NULL
    +reporter_name: TEXT NULL
    +assignee_id: CHAR NULL
    +duplicate_of_id: CHAR NULL
    +follow_up_of_id: CHAR NULL
    +source: TEXT in help, mail, team
    +context: JSONB
    +closed_at: DATETIME NULL
    +anonymized_at: DATETIME NULL
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class TicketArea {
    +name: TEXT
    +gremium_id: CHAR NULL
    +platform: BOOLEAN
    +notify_new: BOOLEAN
    +in_app: BOOLEAN
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class TicketCategory {
    +area_id: CHAR
    +name: TEXT
    +position: INTEGER
    +id: CHAR PK
  }
  class TicketEvent {
    +ticket_id: CHAR
    +actor_id: CHAR NULL
    +kind: TEXT in created, status, assignee, kind, todo_done, category, area, mail_auto
    +payload: JSONB
    +created_at: DATETIME
    +id: CHAR PK
  }
  class TicketMail {
    +mailbox_id: CHAR NULL
    +ticket_id: CHAR
    +note_id: CHAR NULL
    +direction: TEXT in in, out
    +message_id: TEXT
    +from_address: CITEXT NULL
    +from_name: TEXT NULL
    +cc: JSONB
    +subject: TEXT NULL
    +source_key: TEXT NULL
    +source_size: BIGINT
    +source_scan: TEXT NULL
    +skipped: JSONB
    +automatic: BOOLEAN
    +sender_checked: BOOLEAN
    +to_addresses: JSONB
    +state: TEXT NULL
    +attempts: INTEGER
    +send_error: TEXT NULL
    +next_try_at: DATETIME NULL
    +created_at: DATETIME
    +id: CHAR PK
  }
  class TicketMailbox {
    +area_id: CHAR
    +address: CITEXT
    +imap_host: TEXT
    +imap_port: INTEGER
    +imap_user: TEXT
    +imap_password: TEXT
    +smtp_host: TEXT
    +smtp_port: INTEGER
    +smtp_user: TEXT
    +smtp_password: TEXT
    +done_folder: TEXT
    +enabled: BOOLEAN
    +uid_validity: BIGINT NULL
    +last_uid: BIGINT
    +failures: INTEGER
    +last_error: TEXT NULL
    +fetched_at: DATETIME NULL
    +signature: TEXT
    +confirm: BOOLEAN
    +id: CHAR PK
    +updated_at: DATETIME
    +created_at: DATETIME
  }
  class TicketNote {
    +ticket_id: CHAR
    +author_id: CHAR NULL
    +body: TEXT
    +visibility: TEXT in internal, public
    +mentions: JSONB
    +created_at: DATETIME
    +edited_at: DATETIME NULL
    +deleted_at: DATETIME NULL
    +id: CHAR PK
  }
  class TicketSenderBlock {
    +principal_id: CHAR NULL
    +email: TEXT NULL
    +source_ticket_id: CHAR NULL
    +created_by: CHAR NULL
    +created_at: DATETIME
    +hit_count: INTEGER
    +last_hit_at: DATETIME NULL
    +id: CHAR PK
  }
  class Gremium
  class Principal
  Ticket "*" --> "1" Principal : assignee_id, NO ACTION
  Ticket "*" --> "1" Principal : reporter_principal_id, NO ACTION
  Ticket "*" --> "1" Ticket : duplicate_of_id, SET NULL
  Ticket "*" --> "1" Ticket : follow_up_of_id, SET NULL
  Ticket "*" --> "1" TicketArea : area_id, NO ACTION
  Ticket "*" --> "1" TicketCategory : category_id, SET NULL
  TicketArea "*" --> "1" Gremium : gremium_id, SET NULL
  TicketCategory "*" --> "1" TicketArea : area_id, CASCADE
  TicketEvent "*" --> "1" Principal : actor_id, NO ACTION
  TicketEvent "*" --> "1" Ticket : ticket_id, CASCADE
  TicketMail "*" --> "1" Ticket : ticket_id, CASCADE
  TicketMail "*" --> "1" TicketMailbox : mailbox_id, SET NULL
  TicketMail "*" --> "1" TicketNote : note_id, SET NULL
  TicketMailbox "1" --> "1" TicketArea : area_id, CASCADE
  TicketNote "*" --> "1" Principal : author_id, NO ACTION
  TicketNote "*" --> "1" Ticket : ticket_id, CASCADE
  TicketSenderBlock "*" --> "1" Principal : created_by, SET NULL
  TicketSenderBlock "*" --> "1" Principal : principal_id, CASCADE
  TicketSenderBlock "*" --> "1" Ticket : source_ticket_id, SET NULL
```

## Elements

| Element | Path | Meaning |
| --- | --- | --- |
| `Ticket` | backend/migrations/versions/fb614779595e_drop_tickets.py | One reported ticket. |
| `TicketArea` | backend/migrations/versions/fb614779595e_drop_tickets.py | A Bereich: the unit that separates the tickets, the rights and the settings of a team. |
| `TicketCategory` | backend/migrations/versions/fb614779595e_drop_tickets.py | A Kategorie of a Bereich. |
| `TicketEvent` | backend/migrations/versions/fb614779595e_drop_tickets.py | One timeline event of a ticket. |
| `TicketMail` | backend/migrations/versions/fb614779595e_drop_tickets.py | One mail of a ticket: an imported mail or a sent mail. |
| `TicketMailbox` | backend/migrations/versions/fb614779595e_drop_tickets.py | The Postfach of a Bereich: one address with an IMAP and an SMTP account. |
| `TicketNote` | backend/migrations/versions/fb614779595e_drop_tickets.py | A note on a ticket. |
| `TicketSenderBlock` | backend/migrations/versions/fb614779595e_drop_tickets.py | A blocked sender of reports: an account or an e-mail address. |
| `Gremium` | backend/migrations/versions/7b2b903d54bd_team_model.py | The model of the table gremium of the module gremien. |
| `Principal` | backend/app/modules/auth/models.py | The model of the table principal of the module auth. |

Reason: The diagram shows the tables of the module and how they hang together with the tables of other modules.

Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the table again and compares them.
