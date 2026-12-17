---
id: "003350"
title: The signature fields of a protocol are configured
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-15
implementation: null
scope:
  - backend/app/modules/protocol
  - frontend/src/app/pages/admin/documents
---

# The signature fields of a protocol are configured

The assignment of the protocol (spec 003348) must hold a list of at most 6 signature fields. Each field has a role text, an optional statement and a signer. The signer is `keepers`, `chair`, `role` or `none`. A field with the signer `role` names a role of any team (spec 003517). The platform must set `name` in the dataset as follows:

| Signer | `name` |
| --- | --- |
| `keepers` | The names of the minute takers of the Sitzung, with a comma between them. |
| `chair` | The name of the person who holds the Vorsitz role of the team of the Sitzung (spec 003381) on the day of the Sitzung (spec 003706, 003557), when exactly one person holds it. Else `null`. |
| `role` | The name of the person who holds the named role on the day of the Sitzung (spec 003706, 003557), when exactly one person holds it. Else `null`. |
| `none` | `null`. |

When a protocol becomes final, the platform must store the name of each field with the signer `chair` or `role`. A render of a final protocol must use the stored names. A protocol that becomes final again stores the names again. The platform must write the list into `data.signatures` (spec 003351). Without a configured list, `data` must have no key `signatures`. The code must hold no role text. In the editor, the signers must have the labels "Schriftführung", "Vorsitz", "Amt" and "Leer". For the signer `role`, the editor must show a picker of the roles of all teams, grouped by team. A role that a field names cannot be deleted (spec 003544).

Reason: Who signs the minutes depends on the rules of one student government. The assignment is one for all teams, so it names the kind of signer, and each team names its own Vorsitz role. A team without a Vorsitz role, or with two persons or no person in the role, gets a line to sign by hand. The Vorsitz of the Sitzung signs, so a later change of the role does not change a final protocol. A role has a history (spec 003518), so the name of its holder on the day of the Sitzung stays true later.

Test: A backend unit test builds the signature fields from a configuration with one row `keepers`, one row `chair` and one row `none`. It reads the names of two minute takers in the first field, the name of the one holder of the Vorsitz role in the second and `null` in the third. With two holders or without a Vorsitz role, the second field is `null`. An integration test finalizes a protocol, gives the Vorsitz role to a different member and renders the protocol again: the PDF data holds the first name. A unit test reads the name of the one holder of a role on the day of the Sitzung in a field `role`, and `null` with two holders or none. A list of 7 rows gets 422.
