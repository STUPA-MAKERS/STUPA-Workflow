"""Pure rules of the stored cost centres (spec 003287): the walk over the Vorgänger."""

from __future__ import annotations

from uuid import uuid4

from app.modules.budget.plan_rules import resolve_stored, stored_aliases

S, S1, S2, OTHER = uuid4(), uuid4(), uuid4(), uuid4()


def test_a_year_without_a_plan_in_force_takes_the_stored_cost_centre() -> None:
    assert resolve_stored(S, [None]) == S
    assert resolve_stored(S, []) == S


def test_a_line_for_the_stored_cost_centre_takes_it_as_it_is() -> None:
    assert resolve_stored(S, [{S: None}, {S1: S, S: None}]) == S


def test_one_and_two_steps_of_vorgaenger() -> None:
    years = [{S: None}, {S1: S}, {S2: S1}]
    assert resolve_stored(S, years[:2]) == S1
    assert resolve_stored(S, years) == S2


def test_a_year_between_without_a_plan_or_a_line_keeps_the_cost_centre() -> None:
    assert resolve_stored(S, [{S: None}, None, {OTHER: None}, {S1: S}]) == S1


def test_without_a_successor_the_use_fails() -> None:
    assert resolve_stored(S, [{S: None}, {OTHER: None}]) is None


def test_the_aliases_are_the_cost_centres_that_lead_to_it() -> None:
    years = [{S: None}, {S1: S}, {S2: S1, OTHER: None}]
    assert stored_aliases(S2, years) == {S, S1, S2}
    assert stored_aliases(OTHER, years) == {OTHER}
    assert stored_aliases(S, [{S: None}, None]) == {S}


def test_a_vorgaenger_with_its_own_line_in_the_year_is_no_alias() -> None:
    years = [{S: None}, {S1: S, S: None}]
    assert stored_aliases(S1, years) == {S1}


def test_two_successors_in_one_year_fail_the_use() -> None:
    """(spec 003287): a split of the cost centre leaves the choice to a person."""
    assert resolve_stored(S, [{S: None}, {S1: S, S2: S}]) is None
    assert resolve_stored(S, [{S: None}, {S1: S, S2: S}, {OTHER: S1}]) is None
    assert stored_aliases(S1, [{S: None}, {S1: S, S2: S}]) == {S1}
