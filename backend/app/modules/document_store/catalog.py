"""The catalog of the document types, read from the service and kept for one hour (spec 003305).

The platform keeps no copy of a schema in the code. It keeps the last answer of
``GET /documents`` for at most one hour. If the service does not answer, the last answer
stays; without one the read fails with ``documents_service_unavailable``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Final

from app.modules.document_store.client import Catalog, DocumentServiceClient, DocumentServiceError
from app.shared.errors import ServiceUnavailableError

#: The seconds that an answer of the catalog stays fresh (spec 003305).
CATALOG_TTL_SECONDS = 3600.0


def service_unavailable() -> ServiceUnavailableError:
    """The error of a read while the document service does not answer."""
    return ServiceUnavailableError(
        "The document service does not answer.", code="documents_service_unavailable"
    )


_LAST: Final = "last"


@dataclass(frozen=True, slots=True)
class _Answer:
    catalog: Catalog
    read_at: float


@dataclass(frozen=True, slots=True)
class CatalogCache:
    """The last answer of the catalog and its time."""

    held: dict[str, _Answer] = field(default_factory=dict[str, _Answer])

    def clear(self) -> None:
        """Forget the last answer."""
        self.held.clear()

    async def get(self, client: DocumentServiceClient, *, now: float | None = None) -> Catalog:
        """Return a fresh catalog, else the last one, else raise.

        Raises:
            ServiceUnavailableError: ``documents_service_unavailable`` without any answer.
        """
        moment = time.monotonic() if now is None else now
        last = self.held.get(_LAST)
        if last is not None and moment - last.read_at < CATALOG_TTL_SECONDS:
            return last.catalog
        try:
            fresh = await client.catalog()
        except DocumentServiceError as exc:
            if last is None:
                raise service_unavailable() from exc
            return last.catalog
        self.held[_LAST] = _Answer(fresh, moment)
        return fresh


#: The cache of this process.
CATALOG_CACHE = CatalogCache()
