---
id: "003349"
title: The first page of a protocol shows configured facts of the Sitzung
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
  - frontend/src/app/pages/admin/documents
---

# The first page of a protocol shows configured facts of the Sitzung

The assignment of the protocol (spec 003348) must hold a list of sections. Each section has an optional title and a list of rows. Each row has a label that the admin types and one fact of this list:

| Fact | Value |
| --- | --- |
| `gremium` | The name of the Gremium. |
| `date` | The day of the Sitzung. |
| `time` | The start and the end. |
| `duration` | The duration in minutes. |
| `kind` | The kind of the Sitzung. |
| `form` | The form of the Sitzung. |
| `place` | The place. |
| `keepers` | The minute takers, each with the time span. |
| `quorum` | The quorum and the number of the present members. |
| `present`, `excused`, `absent` | The names of the members with this state. |
| `guests` | The number of the guests. |

The platform must write each section as a section `fields` into `data.sections` of the dataset (spec 003351), in the configured sequence. A row whose fact has no value for the Sitzung must be absent. A section without a row must be absent. Without a configured list, `data` must have no key `sections`.

Reason: The format `minutes` gives the first page to the program (rule 000034 of STUPA-MAKERS/templates). Each student government has its own facts and words for them, so the labels and the sequence are configuration. A fixed list of facts needs no language for placeholders.

Test: A backend unit test builds the sections of a Sitzung without a place from a configuration with the facts `gremium`, `place` and `present`. It reads two rows with the typed labels and no row for the place. Without a configuration it finds no key `sections`.
