---
id: "001640"
title: The form warns about a placeholder offer
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-19
implementation:
  - frontend/src/app/shared/forms/form-rules.ts
  - frontend/src/app/shared/formly/types/formly-positions.type.ts
scope:
  - backend/app/modules/forms
  - frontend/src/app/features/apply
  - frontend/src/app/pages/admin/forms
---

# The form warns about a placeholder offer

The form must show a warning at an offer of a position when one of these conditions is true:

- the value of the offer is 0 € or 1 €,
- the label of the offer has fewer than 3 characters after trimming,
- two or more offers of the same position have the same label, compared without case and without leading or trailing spaces.

The warning must show at the field it concerns: a ring in the warning colour around the field, and a short line under it. A short label or a repeated label marks the supplier field; a value of 0 € or 1 € marks the amount field.

When the field allows the opt-out (`allowNoOffers`, (spec 000134)), a line below the offers of the position must name the switch
`Für diese Position sind keine Vergleichsangebote möglich`
(`No comparison offers are possible for this position`).

The text of each line is a hint of (spec 003010). Without its text the form shows neither the ring nor the line.

Reason: Prod data holds 8 Anträge with offers such as `x`, `000` or `wird nachgereicht`. The applicants did not use the opt-out.

Test: A frontend unit test checks each condition and the text with and without `allowNoOffers`.
