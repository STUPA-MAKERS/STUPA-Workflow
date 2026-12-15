"""Pure domain logic of the budget tree. The tests cover every branch (critical, 100 %).

The constraints: path composition, fiscal year disjointness, top-down allocation and
roll-up of the bound sum.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from app.modules.budget import tree_rules as r


def test_is_valid_key() -> None:
    """A key is alphanumeric without the separator and at most ``_KEY_MAX`` long.

    Rule: (spec 000246).
    """
    assert r.is_valid_key("VS")
    assert r.is_valid_key("800")
    assert not r.is_valid_key("VS-800")
    assert not r.is_valid_key("")
    assert not r.is_valid_key("AB\n")
    assert r.is_valid_key("A" * r._KEY_MAX)
    assert not r.is_valid_key("A" * (r._KEY_MAX + 1))


def test_compose_tree_path() -> None:
    assert r.compose_tree_path(None, "VS") == "VS"
    assert r.compose_tree_path("VS", "800") == "VS-800"
    assert r.compose_tree_path("VS-800", "04") == "VS-800-04"


def test_the_path_key_has_one_hyphen() -> None:
    assert r.path_key_of("VSM") == "VSM"
    assert r.path_key_of("VSM-801") == "VSM-801"
    assert r.path_key_of("VSM-801-33") == "VSM-80133"
    assert r.path_key_of("VSM-8-01-33") == "VSM-80133"


def test_descendant_paths() -> None:
    """A descendant path starts with the parent path plus the separator, not a bare prefix."""
    assert r.is_descendant_path("VS", "VS-800")
    assert r.is_descendant_path("VS-800", "VS-800-04")
    assert not r.is_descendant_path("VS", "VST")
    assert not r.is_descendant_path("VS", "VS")
    assert r.is_self_or_descendant_path("VS", "VS")
    assert r.is_self_or_descendant_path("VS", "VS-800")
    assert not r.is_self_or_descendant_path("VS", "WS")


def test_as_amount() -> None:
    assert r.as_amount(None) == Decimal("0")
    assert r.as_amount(Decimal("5")) == Decimal("5")


def test_children_allocation_exceeds_parent() -> None:
    """Siblings of 600 plus 500 exceed 1000, plus 400 stay at the cap.

    Without a parent budget every positive child allocation breaks the rule.
    """
    parent = Decimal("1000")
    assert r.children_allocation_exceeds_parent(parent, Decimal("600"), Decimal("500"))
    assert not r.children_allocation_exceeds_parent(parent, Decimal("600"), Decimal("400"))
    assert r.children_allocation_exceeds_parent(None, Decimal("0"), Decimal("1"))


def test_parent_allocation_below_children() -> None:
    assert r.parent_allocation_below_children(Decimal("500"), Decimal("700"))
    assert not r.parent_allocation_below_children(Decimal("800"), Decimal("700"))


def test_node_available() -> None:
    assert r.node_available(Decimal("1000"), Decimal("300")) == Decimal("700")
    assert r.node_available(None, Decimal("0")) == Decimal("0")


def test_pick_fiscal_year() -> None:
    """One candidate wins. Of several, the one that contains today wins."""
    today = date(2026, 11, 3)
    one, old, cur = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    y2025 = (date(2025, 1, 1), date(2025, 12, 31))
    y2026 = (date(2026, 1, 1), date(2026, 12, 31))
    assert r.pick_fiscal_year([(one, *y2025)], today) == one
    assert r.pick_fiscal_year([], today) is None
    assert r.pick_fiscal_year([(old, *y2025), (cur, *y2026)], today) == cur
    assert r.pick_fiscal_year([(old, *y2025), (cur, *y2026)], date(2027, 2, 1)) is None
    assert r.pick_fiscal_year([(old, *y2026), (cur, *y2026)], today) is None


def test_rollup_committed() -> None:
    """The committed use rolls up from leaf to root, with None counted as 0.

    A separate subtree keeps its own value.
    """
    nodes = [("top", "VS"), ("mid", "VS-800"), ("leaf", "VS-800-04"), ("other", "WS")]
    leaves = [("VS-800-04", Decimal("100")), ("VS-800-04", None), ("WS", Decimal("5"))]
    out = r.rollup_committed(nodes, leaves)
    assert out["leaf"] == Decimal("100")
    assert out["mid"] == Decimal("100")
    assert out["top"] == Decimal("100")
    assert out["other"] == Decimal("5")


def _node(
    nid,
    parent,
    gremium,
    key,
    path,
    name="N",
    currency="EUR",
    active=True,
    color=None,
    fiscal_start_month=1,
    fiscal_start_day=1,
    view_gremium_id=None,
    decision_gremium_id=None,
):
    return (
        nid,
        parent,
        gremium,
        key,
        path,
        name,
        currency,
        active,
        color,
        fiscal_start_month,
        fiscal_start_day,
        view_gremium_id,
        decision_gremium_id,
    )


def test_build_forest_tree_and_rollup() -> None:
    """The forest rolls the use up to the root and computes the available amount.

    A node without allocation and use has only views with committed 0, which the filter
    drops.
    """
    g = uuid.uuid4()
    fy = uuid.uuid4()
    nodes = [
        _node("top", None, g, "VS", "VS"),
        _node("mid", "top", None, "800", "VS-800"),
        _node("leaf", "mid", None, "04", "VS-800-04"),
        _node("empty", "top", None, "900", "VS-900"),
    ]
    allocations = [("top", fy, Decimal("1000")), ("mid", fy, Decimal("400"))]
    committed = [(fy, "VS-800-04", Decimal("250"))]
    forest = r.build_forest(nodes, allocations, committed)
    assert len(forest) == 1
    top = forest[0]
    assert top["id"] == "top"
    top_view = top["by_fiscal_year"][0]
    assert top_view["allocated"] == Decimal("1000")
    assert top_view["committed"] == Decimal("250")
    assert top_view["available"] == Decimal("750")
    children = {c["id"]: c for c in top["children"]}
    mid = children["mid"]
    assert mid["by_fiscal_year"][0]["committed"] == Decimal("250")
    assert mid["by_fiscal_year"][0]["available"] == Decimal("150")
    assert children["empty"]["by_fiscal_year"] == []
    leaf = mid["children"][0]
    assert leaf["by_fiscal_year"][0]["committed"] == Decimal("250")


def test_build_forest_gremium_filter() -> None:
    g1, g2 = uuid.uuid4(), uuid.uuid4()
    nodes = [
        _node("a", None, g1, "A", "A"),
        _node("b", None, g2, "B", "B"),
    ]
    assert {n["id"] for n in r.build_forest(nodes, [], [])} == {"a", "b"}
    only = r.build_forest(nodes, [], [], gremium_id=g1)
    assert {n["id"] for n in only} == {"a"}


def test_fiscal_year_bounds() -> None:
    assert r.fiscal_year_bounds(2026, 1, 1) == (date(2026, 1, 1), date(2026, 12, 31))
    assert r.fiscal_year_bounds(2026, 7, 1) == (date(2026, 7, 1), date(2027, 6, 30))


def test_is_valid_fiscal_start() -> None:
    """Day 1 to 28 is valid in every month, a later day can be missing in a month.

    A month outside 1 to 12 is invalid as well.
    """
    assert r.is_valid_fiscal_start(1, 1)
    assert r.is_valid_fiscal_start(12, 28)
    assert not r.is_valid_fiscal_start(2, 30)
    assert not r.is_valid_fiscal_start(4, 31)
    assert not r.is_valid_fiscal_start(0, 1)
    assert not r.is_valid_fiscal_start(13, 1)
    assert not r.is_valid_fiscal_start(1, 0)


def test_fiscal_year_bounds_rejects_impossible_stichtag() -> None:
    """An impossible cut-off such as 30.02. raises ValueError instead of a 500 at INSERT time."""
    import pytest

    with pytest.raises(ValueError, match="invalid fiscal start"):
        r.fiscal_year_bounds(2026, 2, 30)
    with pytest.raises(ValueError, match="invalid fiscal start"):
        r.fiscal_year_bounds(2026, 4, 31)


def test_fiscal_year_display() -> None:
    """A cut-off of 01.01. gives a plain year, any other date YYYY/YY with the short next year."""
    assert r.fiscal_year_display(2026, 1, 1) == "2026"
    assert r.fiscal_year_display(2026, 7, 1) == "2026/27"
    assert r.fiscal_year_display(2099, 4, 1) == "2099/00"
    assert r.fiscal_year_display(2026, 1, 2) == "2026/27"


def test_build_forest_carries_stichtag() -> None:
    nodes = [_node("t", None, uuid.uuid4(), "VS", "VS", fiscal_start_month=7, fiscal_start_day=1)]
    forest = r.build_forest(nodes, [], [])
    assert forest[0]["fiscal_start_month"] == 7 and forest[0]["fiscal_start_day"] == 1


def test_build_forest_committed_only_node() -> None:
    """A node with use but without an allocation gets a view with allocated 0."""
    fy = uuid.uuid4()
    nodes = [_node("leaf", None, uuid.uuid4(), "L", "L")]
    forest = r.build_forest(nodes, [], [(fy, "L", Decimal("30"))])
    view = forest[0]["by_fiscal_year"][0]
    assert view["allocated"] == Decimal("0")
    assert view["committed"] == Decimal("30")
    assert view["available"] == Decimal("-30")


def test_scope_forest_picks_assigned_subtrees_as_roots() -> None:
    g = uuid.uuid4()
    nodes = [
        _node("top", None, None, "VS", "VS"),
        _node("mid", "top", None, "800", "VS-800", view_gremium_id=g),
        _node("leaf", "mid", None, "04", "VS-800-04"),
        _node("other", "top", None, "900", "VS-900"),
    ]
    forest = r.build_forest(nodes, [], [])
    scoped = r.scope_forest(forest, {"mid"})
    assert [n["id"] for n in scoped] == ["mid"]
    assert [c["id"] for c in scoped[0]["children"]] == ["leaf"]


def test_scope_forest_outer_assignment_wins_and_empty_scope() -> None:
    """The outer assigned subtree wins without a duplicate, and an empty scope gives no root."""
    g = uuid.uuid4()
    nodes = [
        _node("top", None, None, "VS", "VS", view_gremium_id=g),
        _node("mid", "top", None, "800", "VS-800", view_gremium_id=g),
    ]
    forest = r.build_forest(nodes, [], [])
    scoped = r.scope_forest(forest, {"top", "mid"})
    assert [n["id"] for n in scoped] == ["top"]
    assert r.scope_forest(forest, set()) == []
    assert r.scope_forest(forest, {uuid.uuid4()}) == []


def test_fiscal_year_delete_blocker_reports_first_reason() -> None:
    """Bookings win over the other two, so the message names the strongest reason."""
    assert r.fiscal_year_delete_blocker(False, False, False) is None
    assert r.fiscal_year_delete_blocker(True, False, False) == "bookings"
    assert r.fiscal_year_delete_blocker(False, True, False) == "allocations"
    assert r.fiscal_year_delete_blocker(False, False, True) == "applications"
    assert r.fiscal_year_delete_blocker(True, True, True) == "bookings"
    assert r.fiscal_year_delete_blocker(False, True, True) == "allocations"


def test_transfer_pair_changed() -> None:
    """A different source or target is a different transfer.

    Omitting both ends or repeating the pair changes nothing.
    """
    a, b = uuid.uuid4(), uuid.uuid4()
    assert not r.transfer_pair_changed(a, b, None, None)
    assert not r.transfer_pair_changed(a, b, a, b)
    assert not r.transfer_pair_changed(a, b, a, None)
    assert not r.transfer_pair_changed(a, b, None, b)
    assert r.transfer_pair_changed(a, b, b, None)
    assert r.transfer_pair_changed(a, b, None, a)
    assert r.transfer_pair_changed(a, b, b, a)


def test_a_year_is_choosable_when_it_is_open_not_past_and_decided() -> None:
    """Rule: (spec 000879)."""
    today = date(2026, 11, 14)
    end = date(2026, 12, 31)
    assert r.is_choosable_year(end, today, closed=False, plan_in_force=None)
    assert r.is_choosable_year(today, today, closed=False, plan_in_force=True)
    assert not r.is_choosable_year(end, today, closed=True, plan_in_force=None)
    assert not r.is_choosable_year(date(2026, 11, 13), today, closed=False, plan_in_force=None)
    assert not r.is_choosable_year(end, today, closed=False, plan_in_force=False)


def test_a_past_year_takes_a_late_booking_with_a_date_in_the_year() -> None:
    """Rule: (spec 000990)."""
    today = date(2027, 1, 20)
    start, end = date(2026, 1, 1), date(2026, 12, 31)
    assert r.is_choosable_year(end, today, closed=False, plan_in_force=None, late=True)
    assert not r.is_choosable_year(end, today, closed=True, plan_in_force=None, late=True)
    assert not r.is_choosable_year(end, today, closed=False, plan_in_force=False, late=True)
    assert r.late_booking_date_fits(start, end, today, date(2026, 12, 30))
    assert r.late_booking_date_fits(start, end, today, start)
    assert not r.late_booking_date_fits(start, end, today, None)
    assert not r.late_booking_date_fits(start, end, today, date(2027, 1, 2))
    assert r.late_booking_date_fits(start, end, date(2026, 6, 1), None)


def test_build_forest_income_actual_and_planned() -> None:
    """The net Ist of the income side rolls up beside `available`, the Ansatz stays put.

    Rule: (spec 001260), (spec 001262).
    """
    fy = uuid.uuid4()
    nodes = [_node("top", None, None, "VS", "VS"), _node("inc", "top", None, "1", "VS-1")]
    forest = r.build_forest(
        nodes,
        [("top", fy, Decimal("50"))],
        [],
        income_actual_rows=[(fy, "VS-1", Decimal("30")), (fy, "VS-1", Decimal("-4"))],
        planned={("inc", fy): Decimal("40")},
    )
    top = forest[0]["by_fiscal_year"][0]
    assert (top["income_actual"], top["available"], top["planned"]) == (
        Decimal("26"),
        Decimal("50"),
        None,
    )
    inc = forest[0]["children"][0]["by_fiscal_year"][0]
    assert (inc["income_actual"], inc["planned"], inc["available"]) == (
        Decimal("26"),
        Decimal("40"),
        Decimal("0"),
    )
