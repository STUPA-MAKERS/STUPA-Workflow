---
id: "003142"
title: A final protocol blocks the delete of its votes and a draft loses the callout
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "backend/tests/integration/modules/livevote/test_meeting_vote_delete_rules.py:test_delete_of_a_closed_vote_waits_for_a_draft_protocol"
  - "backend/tests/integration/modules/livevote/test_meeting_vote_delete_rules.py:test_delete_of_a_closed_vote_removes_its_callout_from_a_draft"
implementation:
  - backend/app/modules/protocol/service/drafts.py
  - backend/app/modules/protocol/markdown.py
  - backend/app/modules/livevote/router.py
scope:
  - backend/app/modules/voting
  - backend/app/modules/protocol
---

# A final protocol blocks the delete of its votes and a draft loses the callout

The delete of a closed vote of a meeting whose protocol is final must answer 409 `protocol_finalized`. The person sets the protocol back to draft first (spec 000983); the next finalization renders the PDF again and sends it again.

When the protocol is a draft, the delete must remove the callout of the vote from the protocol text, also when the protokollant copied it into the text. Other text must stay.

Reason: A PDF that the members got by mail must not change in silence. The callout of a deleted vote in the text would keep the old decision in the protocol, which the delete must prevent.
