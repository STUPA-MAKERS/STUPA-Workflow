"""The linked Nextcloud accounts that the data export names (spec 003262).

The sheet `Nextcloud-Konten` lists each linked account of the persons with the address:
the cloud name, the user id in Nextcloud and the date of the link. A token never goes
into the export.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal
from app.modules.nextcloud.clouds import clouds
from app.modules.nextcloud.models import NextcloudAccount


async def account_rows(session: AsyncSession, email: str) -> list[dict[str, Any]]:
    """The rows of the sheet `Nextcloud-Konten` of the data export of one address."""
    names = {cloud.key: cloud.name for cloud in clouds()}
    rows = (
        await session.execute(
            select(NextcloudAccount.cloud_key, NextcloudAccount.user_id, NextcloudAccount.linked_at)
            .join(Principal, Principal.id == NextcloudAccount.principal_id)
            .where(func.lower(Principal.email) == email.lower())
            .order_by(NextcloudAccount.linked_at)
        )
    ).all()
    return [
        {"cloud": names.get(key, key), "userId": user_id, "linkedAt": linked_at}
        for key, user_id, linked_at in rows
    ]
