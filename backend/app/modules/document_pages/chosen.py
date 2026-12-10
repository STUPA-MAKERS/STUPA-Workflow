"""The chosen elements of a document form (spec 003426, 003427, 003428).

A row of the kind ``element`` holds the kind and the id of an element. The backend reads
the number, the title and the address of the element itself, with the read rule of its
link kind, so a person cannot write a false title or a false link. After the document is
made, the platform links it with each chosen element as the person.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.modules.auth.principal import Principal
from app.modules.document_pages.reading import DocumentReader
from app.modules.document_store.forms import FormContent, chosen_elements, element_path
from app.modules.document_store.service import ChosenElements
from app.modules.todos.link_service import LinkService
from app.modules.todos.links import DOCUMENT, Resolved
from app.modules.todos.models import LinkEnd
from app.shared.errors import ConflictError, ForbiddenError, ValidationProblem

#: The answer for an element that does not exist or that the person does not read; the
#: same for both, so the answer does not tell that an element exists (spec 003427).
_NOT_FOUND = "The element was not found."


def _uuid(raw: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(raw)
    except ValueError:
        return None


def _text(found: Resolved) -> str:
    """The number and the title of an element, for example ``A-7K3QX9MD Tischkauf``."""
    number = found.detail.number if found.detail is not None else None
    return " ".join(part for part in (number, found.title) if part)


async def resolve_chosen(
    reader: DocumentReader,
    form: FormContent,
    typed: dict[str, Any],
    principal: Principal,
    base_url: str,
) -> ChosenElements:
    """Read each chosen element that the person may read (spec 003427).

    Raises:
        ValidationProblem: ``document_data_invalid`` with the path of each element that
            does not exist or that the person may not read (HTTP 422).
    """
    picked = {
        place: (kind, target)
        for place, (kind, raw) in chosen_elements(form, typed).items()
        if (target := _uuid(raw)) is not None
    }
    readable = {
        place: ref
        for place, ref in picked.items()
        if await reader.links.readable(ref[0], ref[1], principal)
    }
    found = await reader.links.resolve(readable.values(), principal, grants=False)
    shown = {
        place: (_text(found[ref]), f"{base_url.rstrip('/')}{found[ref].url or ''}")
        for place, ref in readable.items()
        if found[ref].accessible and found[ref].title
    }
    missing = [
        {"field": element_path(*place), "msg": _NOT_FOUND}
        for place in chosen_elements(form, typed)
        if place not in shown
    ]
    if missing:
        raise ValidationProblem(_NOT_FOUND, code="document_data_invalid", errors=missing)
    return ChosenElements(
        shown=shown,
        refs={
            element_path(*place): {"kind": ref[0], "id": str(ref[1])}
            for place, ref in readable.items()
        },
    )


async def _link(service: LinkService, one: LinkEnd, other: LinkEnd, principal: Principal) -> None:
    await service.add(one, other, principal)


async def link_chosen(
    reader: DocumentReader,
    document_id: uuid.UUID,
    chosen: ChosenElements,
    principal: Principal,
) -> None:
    """Link the document with each chosen element as the person (spec 003428).

    A link that exists, or that the rules of the links refuse, is left out.
    """
    service = LinkService.on(reader.session, reader.todos)
    for ref in {(r["kind"], r["id"]) for r in chosen.refs.values()}:
        try:
            await _link(service, (DOCUMENT, document_id), (ref[0], uuid.UUID(ref[1])), principal)
        except (ConflictError, ForbiddenError, ValidationProblem):
            continue
