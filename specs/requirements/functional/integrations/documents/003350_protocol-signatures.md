---
id: "003350"
title: The signature fields of a protocol are configured
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-09
implementation: null
scope:
  - backend/app/modules/protocol
  - frontend/src/app/pages/admin/documents
---

# The signature fields of a protocol are configured

The assignment of the protocol (spec 003348) must hold a list of at most 6 signature fields. Each field has a role text, an optional statement and a signer. The signer is `keepers`, `role` or `none`. A field with the signer `role` must also hold the key of a Gremium role. The platform must set `name` in the dataset as follows:

| Signer | `name` |
| --- | --- |
| `keepers` | The names of the minute takers of the Sitzung, with a comma between them. |
| `role` | The name of the member of the Gremium of the Sitzung who has the Gremium role with this key, when exactly one member has it. Else `null`. |
| `none` | `null`. |

When a protocol becomes final, the platform must store the name of each field with the signer `role`. A render of a final protocol must use the stored names. A protocol that becomes final again stores the names again. The platform must write the list into `data.signatures` (spec 003351). Without a configured list, `data` must have no key `signatures`. The code must hold no role text. In the editor, the signers must have the labels "Schriftführung", "Vorsitz" and "Leer".

Reason: Who signs the minutes depends on the rules of one student government. The platform has no built-in Vorsitz, so the Gremium role names it, and each Gremium can have its own role with the same key. A Gremium with two persons or with no person in the role gets a line to sign by hand. The Vorsitz of the Sitzung signs, so a later change of the role does not change a final protocol.

Test: A backend unit test builds the signature fields from a configuration with one row `keepers`, one row `role` and one row `none`. It reads the names of two minute takers in the first field, the name of the one holder of the role in the second and `null` in the third. With two holders of the role, the second field is `null`. An integration test finalizes a protocol, gives the role to a different member and renders the protocol again: the PDF data holds the first name. A list of 7 rows gets 422, and a row `role` without a key gets 422.
