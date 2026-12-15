"""Who reads, writes and configures a board, and who may be assigned on it.

A board is the board of a team (spec 003067, 003585) or the personal board of one
account. The rights on the board of a team come only from the permissions of the
person in the team (spec 003587): a role of the team, or a role of the root team, which
acts in each team (spec 003538):

* ``todo.read`` reads the board (else 404),
* ``todo.write`` makes, changes, moves, archives and transfers the cards (else 403
  ``todo_write_required``; an assignee edits the own card, spec 003294),
* ``todo.configure`` changes the columns, the labels and the settings (else 403
  ``todo_configure_required``).

A personal board is only for its owner; no permission reaches it. A board of a team
whose feature ``board`` is off answers 404 to each person (spec 003534). The board of
an archived team shows in no list, and a write to it answers 409 ``team_archived``
(spec 003568).

Every path obeys the OAuth scope cap through ``Principal.has_in``. The owner of a
personal board needs ``todo.write`` in the token scope. A token whose scope holds
neither ``todo.write`` nor ``todo.read`` reads no board.

Assignees and mentions must be members of the board: the holders of ``todo.read`` in
the team (spec 003292). Each holder of a right on the board comments (spec 003293).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.people import person_of
from app.modules.auth.principal import Principal
from app.modules.teams import features, holders
from app.modules.teams.members import gremien_of_teams
from app.modules.teams.models import Team
from app.modules.todos.models import TodoAssignee, TodoBoard
from app.modules.todos.schemas import TodoMember
from app.shared.errors import ConflictError

TODO_WRITE = "todo.write"
TODO_CONFIGURE = "todo.configure"
TODO_READ = "todo.read"
#: A token reads to-dos when its scope lets one of these through.
TODO_READ_KEYS: tuple[str, ...] = (TODO_WRITE, TODO_READ)

#: The rank of each right; 0 is no right.
READ = 1
EDIT = 2
MANAGE = 3

type MemberRow = tuple[uuid.UUID, str | None, str | None]


def token_reads(principal: Principal) -> bool:
    """Tell if the OAuth scope lets the principal read to-dos at all (the token gate)."""
    return any(principal.scope_allows(key) for key in TODO_READ_KEYS)


def reads_all(principal: Principal) -> bool:
    """Tell if a role of the root team reads the board of every team (spec 003538)."""
    return principal.has(TODO_READ)


async def member_gremium_ids(session: AsyncSession, principal: Principal) -> frozenset[uuid.UUID]:
    """The gremien where the principal is an active member, read now."""
    account = await holders.account_id_of_sub(session, principal.sub)
    if account is None:
        return frozenset()
    return await holders.team_ids_of_account(session, account)


def live_team_boards() -> ColumnElement[bool]:
    """The boards of the teams with ``board`` on that are not archived."""
    return TodoBoard.team_id.in_(
        select(Team.id).where(features.has_feature(features.BOARD), Team.archived_at.is_(None))
    )


@dataclass(frozen=True, slots=True)
class ReadScope:
    """The boards that one principal reads, as a SQL condition on ``todo_board``.

    ``all_teams`` is the board of every team (``todo.read`` of a role of the root
    team). ``team_ids`` are the teams where an own role holds ``todo.read``.
    ``owner_id`` is the owner of a personal board.
    """

    all_teams: bool = False
    team_ids: AbstractSet[uuid.UUID] = frozenset()
    owner_id: uuid.UUID | None = None

    def _team_part(self) -> tuple[ColumnElement[bool], ...]:
        if self.all_teams:
            return (and_(TodoBoard.kind == "team", live_team_boards()),)
        if not self.team_ids:
            return ()
        return (
            and_(
                TodoBoard.kind == "team",
                TodoBoard.team_id.in_(self.team_ids),
                live_team_boards(),
            ),
        )

    def condition(self) -> ColumnElement[bool]:
        """The ``WHERE`` part that keeps the readable boards of the lists.

        The board of an archived team or of a team with ``board`` off shows in no list,
        no search and no cross-board read (spec 003536, 003568).
        """
        owner = (
            (and_(TodoBoard.kind == "personal", TodoBoard.owner_id == self.owner_id),)
            if self.owner_id is not None
            else ()
        )
        parts = (*self._team_part(), *owner)
        return or_(*parts) if parts else false()


type _CacheKey = tuple[str, frozenset[str] | None]


def _cache_key(principal: Principal) -> _CacheKey:
    """Return the cache key of a principal: the subject and the scope cap."""
    return (principal.sub, principal.scope_permissions)


@dataclass(frozen=True, slots=True)
class _TeamState:
    board_on: bool
    archived: bool


class BoardAccess:
    """The board rules of one request. It caches the per-principal lookups."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the access check to a session; the rights are cached per instance."""
        self.session = session
        self._me: dict[str, uuid.UUID | None] = {}
        self._scopes: dict[_CacheKey, ReadScope] = {}
        self._teams: dict[uuid.UUID, _TeamState] = {}

    async def me(self, principal: Principal) -> uuid.UUID | None:
        """Return the account row id of the principal (None without a row)."""
        if principal.sub not in self._me:
            self._me[principal.sub] = await self.session.scalar(
                select(PrincipalRow.id).where(PrincipalRow.sub == principal.sub)
            )
        return self._me[principal.sub]

    async def _state(self, team_id: uuid.UUID) -> _TeamState:
        """The feature ``board`` and the archive of the team, read once per request."""
        if team_id not in self._teams:
            row = (
                await self.session.execute(
                    select(features.has_feature(features.BOARD), Team.archived_at).where(
                        Team.id == team_id
                    )
                )
            ).first()
            self._teams[team_id] = (
                _TeamState(board_on=bool(row[0]), archived=row[1] is not None)
                if row is not None
                else _TeamState(board_on=False, archived=False)
            )
        return self._teams[team_id]

    async def team_archived(self, board: TodoBoard) -> bool:
        """Tell if the team of the board is archived: the board is read-only."""
        return board.team_id is not None and (await self._state(board.team_id)).archived

    async def require_active(self, board: TodoBoard) -> None:
        """Raise 409 ``team_archived`` for a write to the board of an archived team."""
        if await self.team_archived(board):
            raise ConflictError("The team is archived.", code="team_archived")

    async def scope(self, principal: Principal) -> ReadScope:
        """Return the read scope of the principal (empty for a token without the scope)."""
        if _cache_key(principal) in self._scopes:
            return self._scopes[_cache_key(principal)]
        everything = reads_all(principal)
        teams = frozenset() if everything else principal.team_ids_with(TODO_READ)
        owner_id = await self.me(principal) if principal.scope_allows(TODO_WRITE) else None
        scope = ReadScope(all_teams=everything, team_ids=teams, owner_id=owner_id)
        self._scopes[_cache_key(principal)] = scope
        return scope

    async def role(self, board: TodoBoard, principal: Principal) -> int:
        """Return the right of the principal on the board (0: none).

        The owner of a personal board manages it. On the board of a team, the
        permissions of the person in the team decide (spec 003587). A team with
        ``board`` off gives no right (spec 003534).
        """
        if board.kind == "personal":
            if not principal.scope_allows(TODO_WRITE):
                return 0
            own = board.owner_id is not None and board.owner_id == await self.me(principal)
            return MANAGE if own else 0
        team = board.team_id
        if team is None or not (await self._state(team)).board_on:
            return 0
        if not principal.has_in(team, TODO_READ):
            return 0
        if principal.has_in(team, TODO_CONFIGURE):
            return MANAGE
        return EDIT if principal.has_in(team, TODO_WRITE) else READ

    async def can_write(self, board: TodoBoard, principal: Principal) -> bool:
        """Tell if the principal works on the cards of the board: ``todo.write``."""
        if board.kind == "personal":
            return await self.role(board, principal) >= EDIT
        return await self.role(board, principal) >= READ and (
            board.team_id is not None and principal.has_in(board.team_id, TODO_WRITE)
        )

    async def can_read(self, board: TodoBoard, principal: Principal) -> bool:
        """Tell if the principal reads the board: ``todo.read`` in its team, or the owner."""
        return await self.role(board, principal) >= READ

    async def editable_cards(
        self,
        board: TodoBoard,
        assignees: Mapping[uuid.UUID, AbstractSet[uuid.UUID]],
        principal: Principal,
    ) -> frozenset[uuid.UUID]:
        """The cards of ``assignees`` (card id → its assignees) that the principal edits.

        A write on the board edits each of them. A role ``read`` edits the cards that
        name the principal as assignee (spec 003294); ``todo.read`` edits none.
        """
        if await self.can_write(board, principal):
            return frozenset(assignees)
        if await self.role(board, principal) < READ:
            return frozenset()
        me = await self.me(principal)
        return frozenset(card for card, people in assignees.items() if me in people)

    async def can_edit_card(
        self, board: TodoBoard, card_id: uuid.UUID, principal: Principal
    ) -> bool:
        """Tell if the principal edits the card: a write, or an own assignment (spec 003294)."""
        if await self.can_write(board, principal):
            return True
        me = await self.me(principal)
        if me is None or await self.role(board, principal) < READ:
            return False
        row = await self.session.scalar(
            select(TodoAssignee.card_id).where(
                TodoAssignee.card_id == card_id, TodoAssignee.principal_id == me
            )
        )
        return row is not None

    async def can_comment(self, board: TodoBoard, principal: Principal) -> bool:
        """Tell if the principal comments on the cards: a write, or an own role (spec 003293).

        ``todo.read`` alone reads but never comments.
        """
        if await self.can_write(board, principal):
            return True
        return await self.role(board, principal) >= READ

    async def can_configure(self, board: TodoBoard, principal: Principal) -> bool:
        """Tell if the principal edits the name, the columns, the labels and the entries.

        ``todo.write`` and ``todo.read`` never configure: the right is the role
        ``manage``, with ``todo.configure`` in the token scope.
        """
        if not principal.scope_allows(TODO_CONFIGURE):
            return False
        return await self.role(board, principal) >= MANAGE

    async def gremium_of(self, board: TodoBoard) -> uuid.UUID | None:
        """The Gremium of the team of a board, when the team is a Gremium."""
        if board.team_id is None:
            return None
        return (await gremien_of_teams(self.session, (board.team_id,))).get(board.team_id)

    async def agenda_gremien(self, board: TodoBoard) -> set[uuid.UUID]:
        """The gremien whose meetings take a card of the board (spec 003585).

        The Gremium of the team of the board, when the team has ``meetings`` on. A
        personal board and a team without ``meetings`` bring none.
        """
        if board.team_id is None or not await features.is_on(
            self.session, board.team_id, features.MEETINGS
        ):
            return set()
        gremium = await self.gremium_of(board)
        return {gremium} if gremium is not None else set()

    async def members(self, board: TodoBoard) -> list[TodoMember]:
        """Return the people that the board accepts as assignees, by name."""
        rows = await self._member_rows(board)
        out = {
            pid: TodoMember(principal_id=pid, display_name=person_of(pid, name, email).display_name)
            for pid, name, email in rows
        }
        return sorted(
            out.values(), key=lambda m: ((m.display_name or "").casefold(), str(m.principal_id))
        )

    async def _member_rows(self, board: TodoBoard) -> Sequence[MemberRow]:
        """The id, name and e-mail of each member of the board (spec 003292).

        The owner of a personal board; the holders of ``todo.read`` through a role of
        the team of a team board.
        """
        if board.kind != "personal" and board.team_id is None:
            return ()
        who = (
            PrincipalRow.id == board.owner_id
            if board.kind == "personal"
            else PrincipalRow.id.in_(
                holders.permission_holder_ids_stmt(TODO_READ, board.team_id, through_root=False)
            )
        )
        return (
            await self.session.execute(
                select(PrincipalRow.id, PrincipalRow.display_name, PrincipalRow.email).where(
                    who, PrincipalRow.active.is_(True), PrincipalRow.merged_into.is_(None)
                )
            )
        ).all()

    async def member_ids(self, board: TodoBoard) -> set[uuid.UUID]:
        """Return the ids of ``members``."""
        return {m.principal_id for m in await self.members(board)}
