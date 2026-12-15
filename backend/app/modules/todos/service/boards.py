"""Boards: list, read and change. A board belongs to a team or is personal (spec 003585)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from sqlalchemy import func, select

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.site_config.square_logos import logo_url_of, square_logo_variants
from app.modules.teams import features
from app.modules.teams.members import gremien_of_teams, team_infos
from app.modules.teams.models import Team
from app.modules.todos.access import token_reads
from app.modules.todos.boards import ensure_personal_board
from app.modules.todos.models import (
    TodoBoard,
    TodoCard,
    TodoColumn,
)
from app.modules.todos.schemas import (
    BoardPatch,
    EntryOptionsOut,
    EntryPersonOption,
    EntryTeamOption,
    TodoBoardOut,
    TodoBoardSummary,
    TodoCardTile,
    TodoMember,
)
from app.modules.todos.service.base import TodoServiceBase
from app.modules.todos.service.common import (
    _PICKER_PEOPLE,
    _board_order,
)
from app.shared.errors import ForbiddenError
from app.shared.paging import Page
from app.shared.search import escape_like


class BoardOps(TodoServiceBase):
    """Board reads and writes."""

    async def list_boards(
        self, principal: Principal, *, gremium_id: uuid.UUID | None = None
    ) -> list[TodoBoardSummary]:
        """List the readable boards: personal, then the team boards by name.

        ``gremium_id`` keeps the board of the inherent team of that Gremium.

        The first call of an account creates its personal board.

        Raises:
            ForbiddenError: A token whose scope allows none of ``todo.write``,
                ``todo.write`` and ``todo.read`` (HTTP 403).
        """
        if not token_reads(principal):
            raise ForbiddenError("The token scope does not allow to-dos.")
        me = await self.access.me(principal)
        if me is not None:
            await ensure_personal_board(self.session, me)
        scope = await self.access.scope(principal)
        of_gremium = (
            (TodoBoard.team_id.in_(select(Team.id).where(Team.gremium_id == gremium_id)),)
            if gremium_id is not None
            else ()
        )
        stmt = select(TodoBoard).where(scope.condition(), *of_gremium)
        found = (await self.session.scalars(stmt)).all()
        if not found:
            return []
        counts = {
            board_id: int(n)
            for board_id, n in (
                await self.session.execute(
                    select(TodoCard.board_id, func.count())
                    .join(TodoColumn, TodoColumn.id == TodoCard.column_id)
                    .where(
                        TodoCard.board_id.in_([b.id for b in found]),
                        TodoCard.archived_at.is_(None),
                        TodoColumn.is_done.is_(False),
                    )
                    .group_by(TodoCard.board_id)
                )
            ).all()
        }
        boards = sorted(found, key=_board_order)
        teams = {b.team_id for b in found if b.team_id is not None}
        meeting_teams = set(
            (
                await self.session.scalars(
                    select(Team.id).where(
                        Team.id.in_(teams), features.has_feature(features.MEETINGS)
                    )
                )
            ).all()
        )
        gremium_of = await gremien_of_teams(self.session, teams)
        return [
            TodoBoardSummary(
                id=b.id,
                name=b.name,
                kind=b.kind,  # pyright: ignore[reportArgumentType]
                team_id=b.team_id,
                gremium_id=gremium_of.get(b.team_id) if b.team_id is not None else None,
                can_write=await self.access.can_write(b, principal),
                can_configure=await self.access.can_configure(b, principal),
                open_count=counts.get(b.id, 0),
                agenda_gremium_ids=_agenda_ids(b.team_id, meeting_teams, gremium_of),
            )
            for b in boards
        ]

    async def board(self, board_id: uuid.UUID, principal: Principal) -> TodoBoardOut:
        """Return a board with its columns, labels and the tiles of the live cards.

        Raises:
            NotFoundError: The board is unknown or not readable (HTTP 404).
        """
        board = await self._board(board_id, principal)
        return await self._board_out(board, principal)

    async def patch_board(
        self, board_id: uuid.UUID, payload: BoardPatch, principal: Principal
    ) -> TodoBoardOut:
        """Change ``archiveAfterDays`` (``null`` = never); the name is the team name."""
        board = await self._configurable(board_id, principal)
        fields = payload.model_fields_set
        if "archive_after_days" in fields:
            board.archive_after_days = payload.archive_after_days
        self._touch(board)
        await self.session.commit()
        return await self._board_out(board, principal)

    async def members(self, board_id: uuid.UUID, principal: Principal) -> list[TodoMember]:
        """Return the assignable people of a readable board."""
        board = await self._board(board_id, principal)
        return await self.access.members(board)

    async def entry_options(self, principal: Principal, q: str) -> EntryOptionsOut:
        """The hits of the shared picker of teams and persons (spec 003071).

        Every team whose name holds ``q`` (all for an empty ``q``) with its parent and
        the logo of its Gremium, and the active persons whose name holds ``q``, from two
        characters on and at most ten, by name only. A scoped OAuth token finds nothing:
        the picker is a page of the app, the MCP tools name the ids.
        """
        if principal.scope_permissions is not None:
            return EntryOptionsOut(teams=[], persons=[])
        term = q.strip()
        pattern = f"%{escape_like(term)}%"
        teams = await team_infos(self.session, pattern=pattern if term else None)
        logos = await square_logo_variants(self.session, (t.cd_variant_id for t in teams))
        persons = (
            (
                await self.session.execute(
                    select(PrincipalRow.id, PrincipalRow.display_name)
                    .where(
                        PrincipalRow.active.is_(True),
                        PrincipalRow.merged_into.is_(None),
                        PrincipalRow.display_name.ilike(pattern, escape="\\"),
                    )
                    .order_by(PrincipalRow.display_name, PrincipalRow.id)
                    .limit(_PICKER_PEOPLE)
                )
            )
            .tuples()
            .all()
            if len(term) >= 2
            else []
        )
        return EntryOptionsOut(
            teams=[
                EntryTeamOption(
                    id=t.id,
                    name=t.name,
                    gremium_id=t.gremium_id,
                    parent_name=t.parent_name,
                    logo_url=_logo(t.gremium_id, t.cd_variant_id, logos),
                )
                for t in teams
            ],
            persons=[EntryPersonOption(id=pid, name=name or "") for pid, name in persons],
        )

    async def archive(
        self,
        board_id: uuid.UUID,
        principal: Principal,
        *,
        q: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[TodoCardTile]:
        """Page through the archived cards of a board, newest archive first."""
        board = await self._board(board_id, principal)
        term = (q or "").strip()
        titled = (TodoCard.title.ilike(f"%{escape_like(term)}%", escape="\\"),) if term else ()
        conds = (
            TodoCard.board_id == board.id,
            TodoCard.archived_at.is_not(None),
            *titled,
        )
        total = await self.session.scalar(select(func.count()).select_from(TodoCard).where(*conds))
        cards = list(
            (
                await self.session.scalars(
                    select(TodoCard)
                    .where(*conds)
                    .order_by(TodoCard.archived_at.desc(), TodoCard.id)
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        return Page[TodoCardTile](
            items=await self.tiles(cards, principal),
            total=int(total or 0),
            limit=limit,
            offset=offset,
        )


def _logo(
    gremium_id: uuid.UUID | None, variant: uuid.UUID | None, logos: frozenset[uuid.UUID]
) -> str | None:
    """The square logo of the Gremium of an inherent team, else None."""
    return logo_url_of(gremium_id, variant, logos) if gremium_id is not None else None


def _agenda_ids(
    team_id: uuid.UUID | None,
    meeting_teams: AbstractSet[uuid.UUID],
    gremium_of: Mapping[uuid.UUID, uuid.UUID],
) -> tuple[uuid.UUID, ...]:
    """The Gremium of the team of a board when the team has ``meetings`` on (spec 003585)."""
    if team_id is None or team_id not in meeting_teams or team_id not in gremium_of:
        return ()
    return (gremium_of[team_id],)
