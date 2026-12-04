---
id: "003140"
title: A closed vote can be deleted
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
replaces:
  - "000029"
tests:
  - "backend/tests/integration/modules/livevote/test_meeting_vote_delete_rules.py:test_delete_meeting_vote_is_audited"
  - "backend/tests/unit/modules/voting/test_delete_held_vote_unit.py:test_a_closed_standalone_vote_is_deleted_with_its_result"
  - "frontend/src/app/features/voting/vote-cast.component.spec.ts:VoteCastComponent"
implementation:
  - backend/app/modules/voting/service/delete.py
  - backend/app/modules/livevote/router.py
  - frontend/vendor/ui-kit/views/voting/src/vote-card-view.component.ts
  - frontend/src/app/features/voting/vote-cast.component.ts
scope:
  - backend/app/modules/voting
  - backend/app/modules/livevote
  - frontend/src/app/features/voting
  - frontend/src/app/features/meetings
---

# A closed vote can be deleted

A person who manages the votes of the vote (the same right as for the delete of a draft:
`canManageVotes` of the meeting, or gremium `vote.manage`/`session.manage` for a vote without a meeting) must be able to delete a vote in the state `draft`, `cancelled` or `closed`. The delete must remove the vote with its secret ballots, voted markers and protocol references from the database. An open vote must answer 409 `vote_not_deletable`: the person cancels it first.

The delete must work for a vote of a planned, live or closed meeting and for a vote without a meeting (application vote, Gremium poll, Umlaufverfahren). The limits of (spec 003142), (spec 003144) and (spec 003145) apply. The UI must show "Abstimmung löschen" for each vote that the server deletes.

Reason: A Gremium often has to vote again. The old decision then stays in the record and in the protocol and confuses the reader. Only a real delete removes it.
