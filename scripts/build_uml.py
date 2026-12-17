"""Write and check the UML structure specs (spec 000679, 000680, 000681, 000682, 000683, 000684).

The script writes the diagram, the element table and `implementation` of the generated structure
specs from the code. A person writes the rest of each spec. It checks the hand-written state specs.

- `specs/structures/backend/layers/`: the layers of the modules, one spec for each layer
  (spec 000681)
- `specs/structures/backend/models/`: the database models of one module per spec (spec 000682)
- `specs/structures/deploy/stack/`: the services of the compose stack (spec 000683)
- `specs/structures/backend/lifecycles/<table>-<column>`: written by hand, checked against the
  database (spec 000684)

It imports the backend, so it runs with the backend dependencies installed:

    python3 scripts/build_uml.py --write  write the generated parts, then check every spec
    python3 scripts/build_uml.py --check  fail when a generated part is not current
"""

from __future__ import annotations

import argparse
import ast
import datetime
import re
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy import Column, Table
    from sqlalchemy.orm import Mapper

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
SPECS = ROOT / "specs"
STRUCTURES = SPECS / "structures"
LAYERS = STRUCTURES / "backend" / "layers"
MODELS = STRUCTURES / "backend" / "models"
STACK = STRUCTURES / "deploy" / "stack"
LIFECYCLES = STRUCTURES / "backend" / "lifecycles"
COMPOSE = ROOT / "deploy" / "docker-compose.yml"
CONTRACT = "backend/pyproject.toml"
OWNER = "frederikbeimgraben"
TEST = (
    "Test: `scripts/build_uml.py --check` in the CI job `specs` writes the diagram and the "
    "table again and compares them."
)

SHARED = ("app.shared", "app.db", "app.settings", "app.logging_config")
IN_LIST = re.compile(r"^\s*\(?\s*(\w+)\s+IN\s*\((.*)\)\s*\)?\s*$", re.IGNORECASE | re.DOTALL)
NUMBER = re.compile(r"^(\d{6})_")


@dataclass(frozen=True)
class Row:
    """One row of `## Elements`: the name in the diagram, the path and one sentence."""

    name: str
    path: str
    meaning: str


@dataclass(frozen=True)
class Structure:
    """The generated parts of one structure spec, and the text of a new spec."""

    folder: Path
    slug: str
    title: str
    diagram: str
    mermaid: list[str]
    rows: list[Row]
    rule: str
    reason: str
    scope: list[str] = field(default_factory=list)

    def implementation(self) -> list[str]:
        """Return the element paths, without `-` and without doubles, sorted."""
        return sorted({r.path for r in self.rows if r.path != "-"})


def _backend_on_path() -> None:
    """Make `app` importable from the backend folder."""
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))


def _rel(path: Path) -> str:
    """Return a path relative to the repository root, with `/`."""
    return path.resolve().relative_to(ROOT).as_posix()


def _sentence(text: str | None, fallback: str) -> str:
    """Return the first sentence of a docstring on one line, or the fallback."""
    if not text:
        return fallback
    flat = " ".join(text.split())
    end = re.search(r"(?<=[.!?])\s", flat)
    first = flat[: end.start()] if end else flat
    first = first.replace("|", "\\|")
    return first if first.endswith((".", "!", "?")) else first + "."


def layers() -> dict[str, int]:
    """Return the layer of each module from the import contract (spec 000643)."""
    data = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    contracts = data["tool"]["importlinter"]["contracts"]
    contract = next(c for c in contracts if c["id"] == "module-layers")
    return {
        name.strip(): number
        for number, row in enumerate(contract["layers"], start=1)
        for name in row.split(":")
    }


def _owner(module: str) -> str | None:
    """Return the component of a Python module: the module package, `shared` or nothing."""
    parts = module.split(".")
    if parts[:2] == ["app", "modules"] and len(parts) > 2:
        return parts[2]
    if any(module == s or module.startswith(s + ".") for s in SHARED):
        return "shared"
    return None


def _module_doc(path: Path) -> str | None:
    """Return the docstring of a package, read from its `__init__.py` without an import."""
    init = path / "__init__.py"
    if not init.exists():
        return None
    return ast.get_docstring(ast.parse(init.read_text(encoding="utf-8")))


def imports() -> tuple[dict[str, int], dict[str, str], Counter[tuple[str, str]]]:
    """Return the layer and path of each component and the import lines between them."""
    import grimp

    _backend_on_path()
    graph = grimp.build_graph("app", cache_dir=None)
    layer_of = layers()
    modules = sorted(
        p.name
        for p in (BACKEND / "app" / "modules").iterdir()
        if p.is_dir() and (p / "__init__.py").exists()
    )
    shared_layer = max(layer_of.values())
    layer = {m: layer_of.get(m, 0) for m in modules} | {"shared": shared_layer}
    path = {m: f"backend/app/modules/{m}" for m in modules} | {"shared": "backend/app/shared"}
    counts: Counter[tuple[str, str]] = Counter()
    for importer in graph.modules:
        source = _owner(importer)
        if source is None:
            continue
        for imported in graph.find_modules_directly_imported_by(importer):
            target = _owner(imported)
            if target is None or target == source:
                continue
            details = graph.get_import_details(importer=importer, imported=imported)
            counts[(source, target)] += max(len(details), 1)
    return layer, path, counts


def _layer_row(number: int, members: list[str]) -> Row:
    """Return the row of one layer node."""
    meaning = f"Layer {number} of the import contract: {', '.join(members)}."
    return Row(f"layer{number}", CONTRACT, meaning)


def component_structures() -> list[Structure]:
    """Build the overview of the layers and one spec for each layer (spec 000681)."""
    layer, path, counts = imports()
    numbers = sorted(set(layer.values()))
    members = {n: sorted(m for m, k in layer.items() if k == n) for n in numbers}
    between: Counter[tuple[int, int]] = Counter()
    for (a, b), n in counts.items():
        if layer[a] != layer[b]:
            between[(layer[a], layer[b])] += n
    overview = ["flowchart TD"]
    overview += [f'  layer{n}["layer {n}"]' for n in numbers]
    overview += [f"  layer{a} -->|{n} imports| layer{b}" for (a, b), n in sorted(between.items())]
    result = [
        Structure(
            folder=LAYERS,
            slug="layers",
            title="The backend modules are in eight layers",
            diagram="component",
            mermaid=overview,
            rows=[_layer_row(n, members[n]) for n in numbers],
            rule=(
                "The imports between the layers of the backend modules must agree with this "
                "diagram. A module must import only modules of its own layer or of a lower layer "
                "(spec 000643)."
            ),
            reason="Reason: The overview shows how strongly each layer uses the layers below it.",
            scope=[CONTRACT, "backend/app/modules"],
        )
    ]
    for number in numbers:
        own = members[number]
        lines = ["flowchart TD"]
        lines += [f'  {m}["{m}"]' for m in own]
        outside: Counter[tuple[str, str]] = Counter()
        for (a, b), n in counts.items():
            if layer[a] != number:
                continue
            target = b if layer[b] == number else f"layer{layer[b]}"
            outside[(a, target)] += n
        others = sorted(
            {t for (_, t) in outside if t.startswith("layer")}, key=lambda t: int(t[5:])
        )
        lines += [f'  {t}["layer {t[5:]}"]' for t in others]
        lines += [f"  {a} -->|{n} imports| {b}" for (a, b), n in sorted(outside.items())]
        rows = [
            Row(m, path[m], _sentence(_module_doc(ROOT / path[m]), f"The module {m}.")) for m in own
        ]
        rows += [_layer_row(int(t[5:]), members[int(t[5:])]) for t in others]
        result.append(
            Structure(
                folder=LAYERS,
                slug=f"layer-{number}",
                title=f"The modules of layer {number} and their imports",
                diagram="component",
                mermaid=lines,
                rows=rows,
                rule=(
                    f"The imports of the modules of layer {number} must agree with this diagram. "
                    "A lower layer is one node, and an edge to it counts the import lines into "
                    "all its modules."
                ),
                reason=(
                    "Reason: The diagram shows which modules of the layer use which other "
                    "modules, and how strongly."
                ),
                scope=[path[m] for m in own],
            )
        )
    return result


def check_values(table: Table) -> dict[str, list[str]]:
    """Return the values that a check constraint `<column> IN (...)` allows, per column."""
    from sqlalchemy import CheckConstraint

    values: dict[str, list[str]] = {}
    for constraint in table.constraints:
        if not isinstance(constraint, CheckConstraint):
            continue
        match = IN_LIST.match(str(constraint.sqltext))
        if match:
            values[match.group(1)] = [v.strip().strip("'") for v in match.group(2).split(",")]
    return values


def _type(column: Column[Any]) -> str:
    """Return the SQL type of a column without its length, for example `VARCHAR`."""
    try:
        text = str(column.type)
    except Exception:  # a type without a generic compile keeps its class name
        text = type(column.type).__name__
    return re.sub(r"\(.*\)", "", text).strip()


def _unique(column: Column[Any]) -> bool:
    """Say whether a column alone is unique: the only primary key column or a unique column."""
    from sqlalchemy import UniqueConstraint

    table = column.table
    if column.unique or (column.primary_key and len(table.primary_key.columns) == 1):
        return True
    return any(
        isinstance(c, UniqueConstraint) and list(c.columns.keys()) == [column.name]
        for c in table.constraints
    )


def _member(column: Column[Any], values: list[str] | None) -> str:
    """Return one attribute line of a class: name, type, key, null and allowed values."""
    text = f"+{column.name}: {_type(column)}"
    if column.primary_key:
        text += " PK"
    if column.nullable:
        text += " NULL"
    if values:
        text += " in " + ", ".join(values)
    return text


def model_structures() -> list[Structure]:
    """Build one class spec for the database models of each module (spec 000682)."""
    _backend_on_path()
    import app.models  # noqa: F401  — fills Base.metadata
    from sqlalchemy import Table as SaTable

    from app.db import Base

    # A class on a join (the read class Gremium, spec 003513) has no table of its own.
    mappers = sorted(
        (m for m in Base.registry.mappers if isinstance(m.local_table, SaTable)),
        key=lambda m: m.class_.__name__,
    )
    by_table = {m.local_table.name: m for m in mappers}

    def module(mapper: Mapper[Any]) -> str:
        return str(mapper.class_.__module__.split(".")[2])

    def file(mapper: Mapper[Any]) -> str:
        return _rel(Path(sys.modules[mapper.class_.__module__].__file__ or ""))

    result: list[Structure] = []
    for name in sorted({module(m) for m in mappers}):
        own = [m for m in mappers if module(m) == name]
        lines = ["classDiagram"]
        relations: list[str] = []
        outside: dict[str, Any] = {}
        for mapper in own:
            cls, table = mapper.class_.__name__, mapper.local_table
            allowed = check_values(table)
            lines.append(f"  class {cls} {{")
            lines += [f"    {_member(c, allowed.get(c.name))}" for c in table.columns]
            lines.append("  }")
            for column in table.columns:
                for fk in column.foreign_keys:
                    target = by_table.get(fk.column.table.name)
                    if target is None:
                        continue
                    many = "1" if _unique(column) else "*"
                    on_delete = (fk.ondelete or "NO ACTION").upper()
                    other = target.class_.__name__
                    relations.append(
                        f'  {cls} "{many}" --> "1" {other} : {column.name}, {on_delete}'
                    )
                    if module(target) != name:
                        outside[target.class_.__name__] = target
        lines += [f"  class {c}" for c in sorted(outside)]
        lines += sorted(relations)
        rows = [
            Row(
                m.class_.__name__,
                file(m),
                _sentence(m.class_.__doc__, f"One row of the table {m.local_table.name}."),
            )
            for m in own
        ]
        rows += [
            Row(
                c,
                file(m),
                f"The model of the table {m.local_table.name} of the module {module(m)}.",
            )
            for c, m in sorted(outside.items())
        ]
        result.append(
            Structure(
                folder=MODELS,
                slug=f"models-{name.replace('_', '-')}",
                title=f"The database models of the module {name}",
                diagram="class",
                mermaid=lines,
                rows=rows,
                rule=(
                    f"The SQLAlchemy models of the module `{name}` must agree with this diagram: "
                    "their columns, the values of their check constraints and their foreign keys. "
                    "A model of a different module that a foreign key points to has no attributes "
                    "here."
                ),
                reason=(
                    "Reason: The diagram shows the tables of the module and how they hang "
                    "together with the tables of other modules."
                ),
                scope=[f"backend/app/modules/{name}"],
            )
        )
    return result


def _names(value: object) -> list[str]:
    """Return the names of a compose list or mapping (`networks`, `depends_on`)."""
    if isinstance(value, dict | list):
        return sorted(str(name) for name in value)
    return []


def stack_structure() -> Structure:
    """Build the spec of the services of the compose stack (spec 000683)."""
    import yaml

    data = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    lines = ["flowchart TD"]
    edges: list[str] = []
    rows: list[Row] = []
    for name, service in sorted(data["services"].items()):
        node = name.replace("-", "_")
        lines.append(f'  {node}["{name}"]')
        names = _names(service.get("networks")) or ["default"]
        networks = ("the network " if len(names) == 1 else "the networks ") + ", ".join(names)
        build = service.get("build")
        if build is not None:
            context = build if isinstance(build, str) else build.get("context", ".")
            path = _rel(COMPOSE.parent / context)
            meaning = f"The service built from `{path}`, on {networks}."
        else:
            path = _rel(COMPOSE)
            image = str(service.get("image", "-")).split("@")[0]
            meaning = f"The service of the image `{image}`, on {networks}."
        rows.append(Row(name, path, meaning))
        edges += [
            f"  {node} -->|waits for| {other.replace('-', '_')}"
            for other in _names(service.get("depends_on"))
        ]
    return Structure(
        folder=STACK,
        slug="compose-stack",
        title="The services of the compose stack and their start order",
        diagram="component",
        mermaid=lines + edges,
        rows=rows,
        rule=(
            "The services of `deploy/docker-compose.yml`, their images or build folders, their "
            "networks and their `depends_on` must agree with this diagram. The diagram must not "
            "show an environment value, a secret or a port of the host."
        ),
        reason=(
            "Reason: The diagram shows what starts before what and which service can reach "
            "which other service."
        ),
        scope=["deploy/docker-compose.yml"],
    )


def structures() -> list[Structure]:
    """Return every generated structure."""
    return [*component_structures(), *model_structures(), stack_structure()]


def _body(structure: Structure) -> str:
    """Return the generated sections `## Diagram` and `## Elements`."""
    table = ["| Element | Path | Meaning |", "| --- | --- | --- |"]
    table += [f"| `{r.name}` | {r.path} | {r.meaning} |" for r in structure.rows]
    return (
        "## Diagram\n\n```mermaid\n"
        + "\n".join(structure.mermaid)
        + "\n```\n\n## Elements\n\n"
        + "\n".join(table)
        + "\n\n"
    )


def _implementation(structure: Structure) -> str:
    """Return the `implementation` key of the front matter."""
    return "implementation:\n" + "".join(f"  - {p}\n" for p in structure.implementation())


GENERATED = re.compile(r"## Diagram\n.*?(?=^Reason:)", re.DOTALL | re.MULTILINE)
IMPLEMENTATION = re.compile(r"^implementation:\n(?:  - .*\n)*", re.MULTILINE)


def render(structure: Structure, old: str | None, number: str) -> str:
    """Return the spec text: the old text with new generated parts, or a new spec."""
    if old is not None:
        text = IMPLEMENTATION.sub(lambda _: _implementation(structure), old, count=1)
        return GENERATED.sub(lambda _: _body(structure), text, count=1)
    scope = "".join(f"  - {p}\n" for p in structure.scope)
    return (
        f'---\nid: "{number}"\ntitle: {structure.title}\nkind: structure\nstatus: draft\n'
        f"owner: {OWNER}\nupdated: {datetime.date.today().isoformat()}\n"
        f"diagram: {structure.diagram}\n{_implementation(structure)}scope:\n{scope}---\n\n"
        f"# {structure.title}\n\n{structure.rule}\n\n{_body(structure)}"
        f"{structure.reason}\n\n{TEST}\n"
    )


def _existing(folder: Path) -> dict[str, Path]:
    """Return the spec files of a folder by their name without the number."""
    if not folder.exists():
        return {}
    return {p.stem[7:]: p for p in folder.glob("*.md") if NUMBER.match(p.name)}


def _next_number() -> int:
    """Return the next free number of the project and the ui-kit (they share the numbers)."""
    numbers = [int(m.group(1)) for p in SPECS.rglob("*") if (m := NUMBER.match(p.name))]
    return max(numbers) + 1


def check_state(rel: str, text: str, allowed: dict[str, dict[str, list[str]]]) -> list[str]:
    """Return the errors of one state spec `<table>-<column>`, `_` written as `-` (spec 000684)."""
    stem = Path(rel).stem[7:]
    head, _, column = stem.rpartition("-")
    table = head.replace("-", "_")
    errors: list[str] = []
    diagram = re.search(r"```mermaid\n(.*?)```", text, re.DOTALL)
    if not diagram or not diagram.group(1).startswith("stateDiagram-v2"):
        return [f"{rel}: a state spec needs one stateDiagram-v2 block (spec 000684)"]
    if len(re.findall(r"^\s*\[\*\] -->", diagram.group(1), re.MULTILINE)) != 1:
        errors.append(f"{rel}: exactly one state must follow [*] (spec 000684)")
    section = text.split("## Elements", 1)[-1]
    states = re.findall(r"^\| `([^`]+)` \|", section, re.MULTILINE)
    values = allowed.get(table, {}).get(column)
    if values is None:
        errors.append(f"{rel}: {table}.{column} has no check constraint with values (spec 000684)")
    elif sorted(values) != sorted(states):
        errors.append(
            f"{rel}: the states {sorted(states)} are not the values {sorted(values)} of the "
            f"check constraint {table}.{column} (spec 000684)"
        )
    return errors


def _allowed_values() -> dict[str, dict[str, list[str]]]:
    """Return the check constraint values of every table."""
    _backend_on_path()
    import app.models  # noqa: F401  — fills Base.metadata
    from app.db import Base

    return {name: check_values(table) for name, table in Base.metadata.tables.items()}


def run(write: bool) -> list[str]:
    """Write (optionally) the generated parts and check every structure spec; return the errors."""
    errors: list[str] = []
    wanted = structures()
    folders = {s.folder for s in wanted}
    existing = {f: _existing(f) for f in folders}
    number = _next_number()
    for structure in wanted:
        path = existing[structure.folder].get(structure.slug)
        if len(structure.rows) > 25:
            count = len(structure.rows)
            errors.append(f"{structure.slug}: {count} elements, over 25 (spec 000679)")
        if path is None:
            if write:
                structure.folder.mkdir(parents=True, exist_ok=True)
                path = structure.folder / f"{number:06d}_{structure.slug}.md"
                path.write_text(render(structure, None, f"{number:06d}"), encoding="utf-8")
                number += 1
            else:
                folder = _rel(structure.folder)
                errors.append(f"{folder}: no spec {structure.slug}; run with --write (spec 000680)")
            continue
        old = path.read_text(encoding="utf-8")
        new = render(structure, old, path.name[:6])
        if new == old:
            continue
        if write:
            path.write_text(new, encoding="utf-8")
        else:
            errors.append(f"{_rel(path)}: not current; run with --write (spec 000680)")
    for folder, files in existing.items():
        slugs = {s.slug for s in wanted if s.folder == folder}
        for slug, path in sorted(files.items()):
            if slug not in slugs and "status: removed" not in path.read_text(encoding="utf-8"):
                errors.append(f"{_rel(path)}: no {slug} in the code; set it removed (spec 000680)")
    allowed = _allowed_values()
    for path in sorted(_existing(LIFECYCLES).values()):
        errors.extend(check_state(_rel(path), path.read_text(encoding="utf-8"), allowed))
    return errors


def main() -> int:
    """Run the script from the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="write the generated parts")
    mode.add_argument("--check", action="store_true", help="check every structure spec")
    args = parser.parse_args()
    errors = run(write=args.write)
    for error in errors:
        print(error)
    print(f"specs/structures: {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
