---
id: "003243"
title: An admin sets the texts of the pretix and Mollie bookings
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-01
implementation:
  - backend/app/shared/booking_texts.py
  - frontend/src/app/pages/admin/booking-texts.ts
scope:
  - backend/app/
  - frontend/src/app/
---
# An admin sets the texts of the pretix and Mollie bookings

The admin page `Pretix` must have the fields `Text der Einnahme` and `Text der Erstattung` (spec 003086). The admin page `Mollie` must have the fields `Text der Gebühren` (spec 003097), `Text der Zahlung ohne Veranstaltung`, `Text der Erstattung` (spec 003103) and `Text der Rückbuchung` (spec 003103, 003242). The description of each booking must be the text of its field, with each placeholder replaced by its value. The placeholders must be `{event}` (the name of the pretix event), `{code}` (the code of the order), `{id}` (the id of the payment, refund or chargeback) and `{reference}` (the reference of the settlement). While a field is empty, the description must be the reference of the booking alone. A save with a different placeholder must answer 422 `template_placeholder_unknown`. The code must not hold a text of a booking.

Reason: The platform works for each student government, and each one writes its bookings in its own words and language.

Test: A backend unit test sets `Text der Einnahme` to `Ticket {code} – {event}`, books a paid order and reads the description, books with an empty field and reads the code of the order alone, and saves `{name}` and expects 422.
