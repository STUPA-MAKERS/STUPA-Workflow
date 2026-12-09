---
id: "003353"
title: The public document of a protocol holds no name and no marked text
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
---

# The public document of a protocol holds no name and no marked text

The dataset of the public document of a protocol (spec 003352) must differ from the internal one in these parts:

| Part | Public content |
| --- | --- |
| A row with the fact `present`, `excused` or `absent` (spec 003349) | The number of the names. |
| A row with the fact `keepers` | Absent. |
| `name` of each signature field (spec 003350) | `null`. |
| The block of a TOP that is not public | Only the note that the TOP is not public. |
| A text that the editor marks as internal (spec 000685) | A blackout mark in the body. |
| A candidate of an election who was not elected | `name` is a text of four full blocks (`████`). The entry has no `votes`, and the election has no `abstain`. |
| An Anlage of an Antrag | The redacted variant (spec 000886). The Anlage of a TOP that is not public is absent. |

The dataset must not hold a text that this table removes.

Reason: A public protocol shows counts and no names (spec 000172). The PDF holds its dataset as an attached file, so a removed text must not be in the dataset.

Test: A backend unit test builds the public `data` of a Sitzung with three present members, one TOP that is not public and one election with a candidate who lost. It finds the value `3`, no name of a member, no text of the TOP and no vote count of the election.
