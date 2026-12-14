"""The Paperless connection: the read, the save, the test and the client.

One row holds the address, the address for links, the token and the switch of the insert. A save
checks the host of the address against the deploy setting `PAPERLESS_HOST_ALLOWLIST`
(spec 002514) and writes an audit entry without the token
(spec 002531). No read returns the token
(spec 002515).

No function here commits. The router owns the transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base
from app.deps import DbSession, SettingsDep
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.paperless.client import (
    PaperlessClient,
    PaperlessError,
    address_allowed,
    link_address_valid,
    normalize_url,
)
from app.modules.paperless.models import PaperlessSettings
from app.modules.paperless.schemas import ConnectionIn, ConnectionOut, ConnectionTestOut
from app.settings import Settings
from app.shared.errors import ValidationProblem

#: The time limit of the connection test, so the admin page gets its answer soon.
TEST_TIMEOUT_SECONDS = 5.0
#: The problem code of an address change that keeps the stored token.
TOKEN_REQUIRED = "token_required"
#: The problem code of an address for links that is not `http` or `https` (spec 002844).
LINK_ADDRESS_INVALID = "paperless_link_address_invalid"
#: The problem code of two fields of the scan import with the same tag (spec 003461).
TAGS_NOT_DISTINCT = "paperless_tags_not_distinct"

ClientFactory = Callable[[str, str, tuple[str, ...]], PaperlessClient]


def default_client(base_url: str, token: str, allowlist: tuple[str, ...]) -> PaperlessClient:
    """Build the client of a connection."""
    return PaperlessClient(base_url=base_url, token=token, allowlist=allowlist)


@dataclass(frozen=True, slots=True)
class ConnectionService:
    """The Paperless connection, bound to one session."""

    session: AsyncSession
    settings: Settings
    client_factory: ClientFactory = default_client

    async def row(self) -> PaperlessSettings:
        """Return the single row, and create it when it does not exist."""
        await self.session.execute(
            pg_insert(PaperlessSettings).values(id=1).on_conflict_do_nothing()
        )
        found = await self.session.scalar(
            select(PaperlessSettings)
            .where(PaperlessSettings.id == 1)
            .execution_options(populate_existing=True)
        )
        if found is None:  # pragma: no cover - the insert above made the row
            raise RuntimeError("paperless_settings has no row")
        return found

    def _out(self, row: PaperlessSettings) -> ConnectionOut:
        return ConnectionOut(
            base_url=row.base_url,
            public_url=row.public_url,
            token_set=bool(row.token),
            insert_enabled=bool(row.insert_enabled),
            allowed_hosts=tuple(self.settings.paperless_host_allowlist),
            import_enabled=bool(row.import_enabled),
            import_tag_inbox=row.import_tag_inbox,
            import_tag_done=row.import_tag_done,
            import_tag_refused=row.import_tag_refused,
            import_interval=row.import_interval,
            import_batch=row.import_batch,
        )

    async def read(self) -> ConnectionOut:
        """Return the connection without its token."""
        return self._out(await self.row())

    async def save(self, data: ConnectionIn, *, actor: str) -> ConnectionOut:
        """Save the connection and the switch of the insert, and write the audit entry.

        Raises:
            ValidationProblem: The host of the address is not in the allowlist (422
                `paperless_host_not_allowed`), or the address changes without a new token
                while a token is stored (422 `token_required`,
                (spec 002813)), or the address for links is not
                an absolute `http` or `https` address (422
                `paperless_link_address_invalid`, 002844).
        """
        base_url = (normalize_url(data.base_url) if data.base_url else "") or None
        if base_url is not None and not address_allowed(
            base_url, self.settings.paperless_host_allowlist
        ):
            raise ValidationProblem(
                "The host of this address is not in PAPERLESS_HOST_ALLOWLIST.",
                code="paperless_host_not_allowed",
                errors=[{"field": "baseUrl", "msg": "host not allowed"}],
            )
        public_url = (normalize_url(data.public_url) if data.public_url else "") or None
        if public_url is not None and not link_address_valid(public_url):
            raise ValidationProblem(
                "The address for links must be an absolute http or https address.",
                code=LINK_ADDRESS_INVALID,
                errors=[{"field": "publicUrl", "msg": "http or https address required"}],
            )
        tags = [
            tag
            for tag in (data.import_tag_inbox, data.import_tag_done, data.import_tag_refused)
            if tag is not None
        ]
        if len(set(tags)) != len(tags):
            raise ValidationProblem(
                "The tags of the scan import must differ.",
                code=TAGS_NOT_DISTINCT,
                errors=[{"field": "importTagDone", "msg": "tags not distinct"}],
            )
        before = await self.row()
        old_token = before.token
        if (
            base_url is not None
            and base_url != before.base_url
            and old_token
            and data.token is None
            and not data.clear_token
        ):
            raise ValidationProblem(
                "A change of the address needs the token again.",
                code=TOKEN_REQUIRED,
                errors=[{"field": "token", "msg": "token required"}],
            )
        token = None if data.clear_token else (data.token or old_token)
        await self.session.execute(
            update(PaperlessSettings)
            .where(PaperlessSettings.id == 1)
            .values(
                base_url=base_url,
                public_url=public_url,
                token=token,
                insert_enabled=data.insert_enabled,
                import_enabled=data.import_enabled,
                import_tag_inbox=data.import_tag_inbox,
                import_tag_done=data.import_tag_done,
                import_tag_refused=data.import_tag_refused,
                import_interval=data.import_interval,
                import_batch=data.import_batch,
                **(
                    {"import_actor": await _principal_id(self.session, actor)}
                    if data.import_enabled
                    else {}
                ),
            )
        )
        token_changed = token != old_token
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.PAPERLESS_CONNECTION,
            target_type="paperless_settings",
            target_id="1",
            data={
                "baseUrl": base_url,
                "publicUrl": public_url,
                "tokenChanged": token_changed,
                "insertEnabled": data.insert_enabled,
                "importEnabled": data.import_enabled,
                "importTags": [
                    data.import_tag_inbox,
                    data.import_tag_done,
                    data.import_tag_refused,
                ],
                "importInterval": data.import_interval,
                "importBatch": data.import_batch,
            },
        )
        return self._out(await self.row())

    async def client(self) -> PaperlessClient | None:
        """Return the client of the stored connection, or None without address or token."""
        row = await self.row()
        if not row.base_url or not row.token:
            return None
        return self.client_factory(
            row.base_url, row.token, tuple(self.settings.paperless_host_allowlist)
        )

    async def test(self) -> ConnectionTestOut:
        """Call Paperless with the stored connection and tell the result."""
        client = await self.client()
        if client is None:
            return ConnectionTestOut(ok=False, error="not_configured")
        try:
            await client.check(TEST_TIMEOUT_SECONDS)
        except PaperlessError as exc:
            return ConnectionTestOut(ok=False, error=exc.code)
        return ConnectionTestOut(ok=True)


async def _principal_id(session: AsyncSession, sub: str) -> uuid.UUID | None:
    """The id of the principal row of an OIDC ``sub``, or None."""
    table = Base.metadata.tables["principal"]
    found = await session.scalar(select(table.c.id).where(table.c.sub == sub))
    return found if isinstance(found, uuid.UUID) else None


def import_on(row: PaperlessSettings) -> bool:
    """Tell whether the scan import may call Paperless (spec 003460).

    The import is off while its switch is off, the connection has no address or no
    token, or one of its three tags is not set (spec 003461).
    """
    return bool(
        row.base_url
        and row.token
        and row.import_enabled
        and row.import_tag_inbox
        and row.import_tag_done
        and row.import_tag_refused
    )


def insert_on(row: PaperlessSettings) -> bool:
    """Tell whether the part `Aus Paperless einfügen` is on.

    The part is off while its switch is off or the connection has no address
    (spec 002512).
    """
    return bool(row.base_url and row.token and row.insert_enabled)


def links_on(row: PaperlessSettings) -> bool:
    """Tell whether the links with a Paperless end are on.

    The links have no switch of their own: they are on while the connection has an
    address and a token (spec 002762). The router checks the feature switch.
    """
    return bool(row.base_url and row.token)


def get_connection_service(db: DbSession, settings: SettingsDep) -> ConnectionService:
    """Build the connection service of the request."""
    return ConnectionService(db, settings)


Connection = Annotated[ConnectionService, Depends(get_connection_service)]
