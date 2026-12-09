---
id: "003351"
title: The platform writes a protocol as a dataset of the format minutes
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
---

# The platform writes a protocol as a dataset of the format minutes

The dataset of a protocol must have the `format` `minutes` (rule 000034 of STUPA-MAKERS/templates). Its `data` must hold these keys:

| Key | Content |
| --- | --- |
| `title` | The title of the assignment (spec 003348). |
| `date` | The day of the Sitzung. |
| `logo` | The first title logo of the design variant of the protocol. Absent without a logo. |
| `sections` | The first page (spec 003349). |
| `decisions` | Each closed vote on a motion of the Sitzung with a result. `result` is `accepted` for a passed vote and `rejected` for each other result. |
| `elections` | Each closed election of the Sitzung with a result. |
| `body` | The blocks of the TOPs in the sequence of the agenda. A block has the time note, the heading, the text of the editor and one marker for each vote of the TOP. Without an agenda, `body` is the free text of the protocol. |
| `images` | Each image of the body that the platform can load. |
| `attachments` | Each PDF of the body and each Anlage (spec 000884), in the sequence of the first link, at most 20. |
| `attachment_caption` | The text `documents.protocol.attachmentCaption` of the text catalog (spec 003363) with the name of the Gremium and the day, cut at 120 characters. |
| `signatures` | The signature fields (spec 003350). |

The body must show a vote only with the marker `{{decision <id>}}` or `{{election <id>}}`. A poll is no decision and must stay text of the body.

Reason: The service makes the look of the minutes from data. The decisions and the elections are fields, so a program reads them from the PDF. The facts of the first page and the signers belong to the configuration and not to this builder.

Test: A backend unit test builds `data` of a Sitzung with two TOPs, one passed motion, one election, one poll and one image. It finds one entry in `decisions`, one in `elections`, the two markers and the text of the poll in `body`, and one image. The result matches the schema of the format.
