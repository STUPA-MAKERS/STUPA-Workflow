---
id: "003019"
title: Finalize and send are two actions
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-12-17
tests:
  - "backend/tests/integration/modules/protocol/test_protocol_send.py:test_finalize_sends_no_mail"
  - "backend/tests/integration/modules/protocol/test_protocol_send.py:test_send_mails_the_final_pdf"
  - "backend/tests/integration/modules/protocol/test_protocol_send.py:test_send_of_a_draft_is_refused"
  - "backend/tests/integration/modules/protocol/test_protocol_send.py:test_send_without_the_public_pdf_is_refused"
  - "backend/tests/integration/modules/protocol/test_protocol_send.py:test_send_with_an_unreadable_pdf_is_refused"
  - "frontend/vendor/ui-kit/views/protocol/src/protocol-actions.util.spec.ts:sendFinal"
  - "frontend/src/app/features/meetings/protocol-bar/protocol-bar.component.spec.ts:sendFinal"
implementation:
  - backend/app/modules/protocol/service/finalize.py
  - backend/app/modules/protocol/router.py
  - backend/app/modules/protocol/service/common.py
  - mcp/antragsplattform_mcp/tools/meetings.py
  - frontend/src/app/features/meetings/meeting-session.service.ts
  - frontend/vendor/ui-kit/views/protocol/src/protocol-bar-view.component.ts
  - frontend/src/app/features/meetings/finalize-protocol-dialog/finalize-protocol-dialog.component.ts
scope:
  - backend/app/modules/protocol
  - frontend/src/app/features/meetings
  - mcp
---

# Finalize and send are two actions

The finalization of a protocol (spec 000116) must render and store the PDF and make the protocol final. It must not send a mail. The button and the dialog must say "Finalisieren", not "Finalisieren & senden".

A person with `team.protocol.finalize` in the team must be able to send a final protocol with the action "Protokoll senden" (`POST /api/protocols/{id}/send`). The send must mail the stored PDF to the recipients of (spec 000358), with the variant rules of (spec 000691). The send must ask first.
A protocol that is not final must answer 409 `protocol_not_final`. A protocol without a recipient must answer 409 `protocol_no_recipients`. The send must set `sent_at` and must write the audit entry `protocol_send` with the number of recipients. When the variant rules ask for the public PDF and none is stored, the send must answer 409 `protocol_pdf_missing`; it must never mail the internal PDF instead. When the stored PDF cannot be read, the send must answer 503. In both cases the send must not mail, must not set `sent_at` and must not write the audit entry.

A final protocol counts as sent only when `sent_at` is at or after `finalized_at`. Until then, the meeting head must show "Protokoll final, nicht versandt", and the head of a holder of `team.protocol.finalize` must show the PDF and "Senden". "Senden" must be disabled until the PDF is stored, also while the protocol is rendered. After the send, the head must show only the PDF.

The person must be able to send a final protocol again. The confirmation of a repeat must show the date of the last send. A protocol that goes back to draft (spec 000983) and is finalized again counts as not sent until the next send.

Reason: The keeper wants to check the final PDF before it goes to the team and to the mailing list, and to choose the moment of the mail. One button for both steps sent the mail at once.

Test: An integration test that finalizes a protocol and finds no mail job, then sends it and finds one mail job with the PDF and `sent_at`. One that sends a draft and gets 409 `protocol_not_final`. One that sends a protocol that needs the public PDF without a stored public PDF and gets 409 `protocol_pdf_missing` and no mail job. One whose stored PDF cannot be read and gets 503 and no mail job. A frontend unit test that finds the PDF and "Senden" in the head of a final protocol that was not sent, "Senden" disabled while the PDF is rendered, and only the PDF after the send.
