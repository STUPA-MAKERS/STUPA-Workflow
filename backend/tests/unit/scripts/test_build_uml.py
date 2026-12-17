"""Unit tests for `scripts/build_uml.py`: the UML structure specs in `specs/structures/`."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from sqlalchemy import CheckConstraint, Column, MetaData, Table, Text

import app.models  # noqa: F401  — populates Base.metadata
from app.db import Base

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "build_uml.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_uml", _SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses read the module of their class
    spec.loader.exec_module(module)
    return module


uml = _load()


def test_structures_are_written_with_the_same_bytes() -> None:
    """(spec 000680): two runs give the same text for each spec."""
    first = [uml.render(s, None, "000000") for s in uml.structures()]
    second = [uml.render(s, None, "000000") for s in uml.structures()]
    assert first == second


def test_committed_structures_are_current() -> None:
    """(spec 000680): the generated parts in specs/structures are what the script writes now."""
    assert uml.run(write=False) == []


def test_render_keeps_the_hand_written_text() -> None:
    """(spec 000680): a new run changes only the diagram, the table and `implementation`."""
    structure = uml.stack_structure()
    old = uml.render(structure, None, "000001").replace("must agree", "must AGREE")
    new = uml.render(structure, old, "000001")
    assert "must AGREE" in new
    assert new == old


def test_layer_specs_have_each_module_and_at_most_25_elements() -> None:
    """(spec 000681): the overview has each layer, and each module is in the spec of its layer."""
    found = {s.slug: s for s in uml.component_structures()}
    layer_of = uml.layers()
    lowest = max(layer_of.values())
    assert {r.name for r in found["layers"].rows} == {f"layer{n}" for n in range(1, lowest + 1)}
    for module, layer in layer_of.items():
        assert module in {r.name for r in found[f"layer-{layer}"].rows}
    assert "shared" in {r.name for r in found[f"layer-{lowest}"].rows}
    assert all(len(s.rows) <= 25 for s in found.values())


def test_model_specs_have_each_table_and_foreign_key() -> None:
    """(spec 000682): each model has a class, each foreign key a relation."""
    found = uml.model_structures()
    names = {r.name for s in found for r in s.rows}
    tables = {m.class_.__name__ for m in Base.registry.mappers if isinstance(m.local_table, Table)}
    assert tables <= names
    relations = sum(1 for s in found for line in s.mermaid if '" --> "1"' in line)
    assert relations == sum(len(t.foreign_keys) for t in Base.metadata.tables.values())
    meetings = next(s for s in found if s.slug == "models-meetings")
    assert "    +status: TEXT in planned, live, closed" in meetings.mermaid
    assert all(len(s.rows) <= 25 for s in found)


def test_stack_spec_has_each_service_and_no_digest() -> None:
    """(spec 000683): one element per compose service, no environment and no image digest."""
    structure = uml.stack_structure()
    assert {"api", "worker", "postgres", "web"} <= {r.name for r in structure.rows}
    assert "  api -->|waits for| postgres" in structure.mermaid
    assert all("@sha256" not in r.meaning for r in structure.rows)


def test_check_values_reads_an_in_list() -> None:
    """(spec 000682): the values of `<column> IN (...)` are read in order."""
    table = Table(
        "t",
        MetaData(),
        Column("status", Text),
        CheckConstraint("status IN ('a', 'b')", name="status"),
    )
    assert uml.check_values(table) == {"status": ["a", "b"]}


def test_state_spec_must_have_the_values_of_its_check_constraint() -> None:
    """(spec 000684): missing states and a second initial state fail."""
    text = (
        "## Diagram\n\n```mermaid\nstateDiagram-v2\n  [*] --> a\n  [*] --> b\n```\n\n"
        "## Elements\n\n| Element | Path | Meaning |\n| --- | --- | --- |\n"
        "| `a` | scripts | A. |\n| `b` | scripts | B. |\n"
    )
    allowed = {"t_x": {"status": ["a", "c"]}}
    errors = uml.check_state("specs/structures/x/000001_t-x-status.md", text, allowed)
    assert any("[*]" in e for e in errors)
    assert any("check constraint" in e for e in errors)
