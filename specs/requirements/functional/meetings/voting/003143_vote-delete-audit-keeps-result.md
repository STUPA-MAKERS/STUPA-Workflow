---
id: "003143"
title: The audit entry of a deleted closed vote keeps the question, the result and the counts
kind: functional
status: approved
owner: frederikbeimgraben
updated: 2026-11-28
tests:
  - "backend/tests/unit/modules/voting/test_delete_held_vote_unit.py:test_the_audit_entry_of_an_election_and_of_a_poll_keeps_the_counts"
implementation:
  - backend/app/modules/voting/service/delete.py
scope:
  - backend/app/modules/voting
  - backend/app/modules/audit
---

# The audit entry of a deleted closed vote keeps the question, the result and the counts

The `vote_delete` audit entry of a closed vote must hold the question, the result and the
counts of each option, besides the references and the status. It must never hold a voter, a
voted marker or a single ballot.

Reason: The delete of a decision must stay traceable in the audit chain. Counts and the result
reveal nothing about a secret ballot.
