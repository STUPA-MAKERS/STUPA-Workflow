"""The dataset of a protocol of the format minutes (spec 003349, 003350, 003351, 003352, 003353).

The text of each TOP is the text of the editor. A vote that the protokollant put into the
text becomes a marker of its entry in ``decisions`` or ``elections``, and every other
closed vote of the TOP gets its marker below the text. A poll is no decision and stays a
quote. The first page and the signature fields come from the assignment of the protocol
(spec 003348). The public variant blacks out the marked text and each name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any
from uuid import UUID

from sqlalchemy import select

from app.modules.applications.models import Application
from app.modules.applications.service import ApplicationsService
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.document_store.service import Revision
from app.modules.documents.service import ANLAGE_MARK, ApplicationPdfService, anlage_reference
from app.modules.files.cd_resolver import resolve_cd_variant_by_key
from app.modules.gremien.models import Gremium, GremiumMembership
from app.modules.livevote.guests import GuestService
from app.modules.media.models import MarkdownDocument
from app.modules.media.service import MediaService
from app.modules.meetings.agenda_service import agenda_order, title_of
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol import dataset as ds
from app.modules.protocol.markdown import (
    demote_headings,
    replace_vote_blocks,
    sanitize_user_markdown,
    top_time_note,
    votes_in_body,
)
from app.modules.protocol.plan_anlage import plan_reference, with_plan_reference
from app.modules.protocol.public import passed_conditions
from app.modules.protocol.service.common import HeaderMeta, _redacted_item
from app.modules.protocol.service.document import DocumentOps
from app.modules.protocol.service.snippets import _guest_note, _repeat_marks, _snippet
from app.modules.translations.service import TranslationService
from app.modules.voting.models import Vote
from app.modules.voting.schemas import VoteOut
from app.modules.voting.service import VotingService
from app.settings import Settings, get_settings
from app.shared.blackout import black_out

_KINDS = frozenset({"ordinary", "extraordinary", "repeat", "constituent"})
_FORMS = frozenset({"presence", "hybrid", "video"})


@dataclass(frozen=True, slots=True)
class _Entry:
    """The entry of a vote in the dataset and the text that stands for it in the body."""

    key: str
    value: dict[str, Any]
    marker: str


@dataclass(frozen=True, slots=True)
class _Item:
    """The block of one TOP and the entries of its votes."""

    block: str
    entries: Sequence[_Entry] = ()


def _entry_of(view: VoteOut, heading: str, mark: str | None, *, public: bool) -> _Entry | None:
    """The entry of a closed motion or election, with its marker; None for any other."""
    entry_id = f"v-{view.id}"
    election = view.kind == "election"
    value = (
        ds.election_entry(view, entry_id, public=public)
        if election
        else ds.decision_entry(view, entry_id, heading)
        if view.kind != "poll"
        else None
    )
    if value is None:
        return None
    key = "elections" if election else "decisions"
    note = _guest_note(view)
    lines = [
        f"{{{{{'election' if election else 'decision'} {entry_id}}}}}",
        *(f"Auflage {n}: {text}" for n, text in enumerate(passed_conditions(view), start=1)),
        *([note] if note else []),
        *([mark] if mark else []),
    ]
    return _Entry(key=key, value=value, marker="\n\n".join(lines))


def _hhmm(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value is not None else None


def _minutes(start: str | None, end: str | None) -> int | None:
    if start is None or end is None:
        return None
    minutes = (int(end[:2]) * 60 + int(end[3:])) - (int(start[:2]) * 60 + int(start[3:]))
    return minutes if minutes >= 0 else None


class DatasetOps(DocumentOps):
    """Builds the ``data`` of the dataset of a protocol."""

    async def _protocol_data(
        self,
        protocol: Protocol,
        *,
        public: bool,
        watermark: str | None = None,
        revision: Revision | None = None,
    ) -> dict[str, Any]:
        """Build ``data`` of the format minutes for one variant of a protocol (spec 003351).

        ``revision`` is the revision of the type of the protocol: its title, its sections
        of the first page and its signature fields (spec 003348, 003349, 003350).
        """
        meeting = await self.session.get(Meeting, protocol.meeting_id)
        gremium = await self.session.get(Gremium, protocol.gremium_id)
        texts = await TranslationService(self.session).default_texts(ds.TEXTS)
        header = await self._header_meta(meeting)
        items = await self._dataset_items(protocol, public=public)
        free = (
            (black_out(protocol.markdown) if public else protocol.markdown)
            if protocol.markdown
            else ""
        )
        text = sanitize_user_markdown(
            "\n\n".join(item.block for item in items) + "\n" if items else free
        )
        media = MediaService(self.session, storage=self.storage)
        pdfs = {
            **await media.render_documents(text),
            **(await self._anlage_assets(protocol, public=public) if ANLAGE_MARK in text else {}),
        }
        with_images, images = ds.with_images(text, await media.render_assets(text))
        body, attachments = ds.with_attachments(with_images, pdfs)
        entries = [entry for item in items for entry in item.entries]
        cd = await resolve_cd_variant_by_key(self.session, self.storage, protocol.cd_variant)
        head_logo = ds.logo(cd.assets, cd.title_logos) if cd else None
        content = revision.content if revision is not None else {}
        facts = await self._facts(protocol, meeting, gremium, header, texts)
        day = facts["iso_date"] or ""
        caption = (
            texts.get(ds.TEXTS + "attachmentCaption", "")
            .replace("{gremium}", (gremium.name if gremium else "") or "")
            .replace("{date}", facts["date"] or "")
            .strip()[:120]
        )
        sections = ds.first_page(content.get("sections") or [], facts, public=public)
        rows = content.get("signatures") or []
        chair = (
            await self._chair(protocol)
            if any(isinstance(r, Mapping) and r.get("signer") == "chair" for r in rows)
            else None
        )
        signatures = ds.signature_fields(
            rows, [k.name for k in header.keepers], chair, public=public
        )
        title = (revision.title if revision is not None else None) or texts.get(
            ds.TEXTS + "title", "-"
        )
        return {
            "title": title[:40],
            **({"date": day} if day else {}),
            **({"logo": head_logo} if head_logo else {}),
            **({"sections": sections} if content.get("sections") else {}),
            "decisions": [e.value for e in entries if e.key == "decisions"],
            "elections": [e.value for e in entries if e.key == "elections"],
            "body": body,
            "images": images,
            "attachments": attachments,
            **({"attachment_caption": caption} if caption else {}),
            **({"watermark": watermark[:40]} if watermark else {}),
            **({"signatures": signatures} if content.get("signatures") else {}),
        }

    async def _chair(self, protocol: Protocol) -> str | None:
        """The name of the one holder of the Vorsitz role of the Gremium (spec 003350, 003381).

        A final protocol uses the name that its finalization stored. A render of a draft,
        also the render of the finalization, reads the members of the Gremium and stores
        the name on the protocol, so the finalization keeps it.
        """
        if protocol.status == "final" and protocol.signer_names is not None:
            stored = protocol.signer_names.get("chair")
            return stored if isinstance(stored, str) else None
        role_id = await self.session.scalar(
            select(Gremium.chair_role_id).where(Gremium.id == protocol.gremium_id)
        )
        rows = (
            (
                await self.session.execute(
                    select(PrincipalRow.display_name, PrincipalRow.email)
                    .join(GremiumMembership, GremiumMembership.principal_id == PrincipalRow.id)
                    .where(
                        GremiumMembership.gremium_id == protocol.gremium_id,
                        GremiumMembership.gremium_role_id == role_id,
                    )
                )
            ).all()
            if role_id is not None
            else []
        )
        chair = ds.one_holder([name or email for name, email in rows])
        if protocol.status != "final":
            protocol.signer_names = {"chair": chair}
        return chair

    async def _facts(
        self,
        protocol: Protocol,
        meeting: Meeting | None,
        gremium: Gremium | None,
        header: HeaderMeta,
        texts: Mapping[str, str],
    ) -> dict[str, str | None]:
        """The text of each fact of the first page (spec 003349)."""
        day, start_time = self._start_of(meeting)
        created: datetime = protocol.created_at
        the_day = day or created.astimezone(self._tz()).date()
        start = _hhmm(start_time)
        end = _hhmm(self._local_end_time(meeting.closed_at if meeting else None))
        duration = _minutes(start, end)
        kind = getattr(meeting, "kind", None)
        form = getattr(meeting, "form", None)
        place = (getattr(meeting, "location", None) or "").strip()
        quorate = await self._quorate(gremium, meeting, header.present_count)
        guests = await GuestService(self.session).attended_count(meeting.id) if meeting else 0
        keepers = (
            ", ".join(
                k.name + (f" ({k.from_time}–{k.to_time or ''})" if k.from_time else "")
                for k in header.keepers
            )
            or header.protokollant
        )

        def text(key: str) -> str:
            return texts.get(ds.TEXTS + key, key)

        return {
            "iso_date": the_day.isoformat(),
            "gremium": gremium.name if gremium else None,
            "date": the_day.strftime("%d.%m.%Y"),
            "time": f"{start} – {end}" if start and end else start,
            "duration": text("duration").replace("{minutes}", str(duration))
            if duration is not None
            else None,
            "kind": text(f"kind.{kind}") if kind in _KINDS else None,
            "form": text(f"form.{form}") if form in _FORMS else None,
            "place": place[:300] or None,
            "keepers": keepers or None,
            "quorum": text("quorum")
            .replace("{state}", text("quorate" if quorate else "notQuorate"))
            .replace("{present}", str(header.present_count))
            if quorate is not None
            else None,
            "present": ", ".join(header.present) or None,
            "excused": ", ".join(header.excused) or None,
            "absent": ", ".join(header.absent) or None,
            "present_count": str(len(header.present)),
            "excused_count": str(len(header.excused)),
            "absent_count": str(len(header.absent)),
            "guests": str(guests),
        }

    async def _anlage_assets(self, protocol: Protocol, *, public: bool) -> dict[str, bytes]:
        """Render the Antrag Anlagen of the TOPs of the meeting (spec 000884).

        Each TOP of an Antrag appends the Antrag PDF in the version that the Sitzung
        treated. The public variant blacks out the personal data and leaves out the
        Anlage of a non-public TOP.
        """
        items = list(
            (
                await self.session.scalars(
                    select(MeetingAgendaItem).where(
                        MeetingAgendaItem.meeting_id == protocol.meeting_id,
                        MeetingAgendaItem.application_id.is_not(None),
                    )
                )
            ).all()
        )
        if not items:
            return {}
        pdfs = ApplicationPdfService(
            self.session,
            storage=self.storage,
            printer=self.printer,
            settings=self._settings(),
        )
        return await pdfs.anlage_assets(ApplicationsService(self.session), items, public=public)

    def _settings(self) -> Settings:
        return self.settings or get_settings()

    async def _dataset_items(self, protocol: Protocol, *, public: bool) -> list[_Item]:
        """The blocks of the TOPs in the agenda order, or none without an agenda."""
        items = (
            await self.session.scalars(
                select(MeetingAgendaItem)
                .where(MeetingAgendaItem.meeting_id == protocol.meeting_id)
                .order_by(*agenda_order())
            )
        ).all()
        app_ids = [i.application_id for i in items if i.application_id is not None]
        rows = (
            (
                await self.session.execute(
                    select(Application.id, Application.data).where(Application.id.in_(app_ids))
                )
            ).all()
            if app_ids
            else []
        )
        titles = {app_id: title_of(data) for app_id, data in rows}
        voting = VotingService(self.session)
        return [
            await self._dataset_item(number, item, titles, voting, public=public)
            for number, item in enumerate(items, start=1)
        ]

    async def _dataset_item(
        self,
        number: int,
        item: MeetingAgendaItem,
        titles: Mapping[UUID, str | None],
        voting: VotingService,
        *,
        public: bool,
    ) -> _Item:
        """The block of one TOP: time note, heading, Anlage, text and the vote markers."""
        own = item.title or (titles.get(item.application_id) if item.application_id else None)
        heading = (own or str(number)).strip()
        note = top_time_note(item.started_at, self._tz())
        if public and item.non_public:
            redacted, _top = _redacted_item(number)
            return _Item(f"{note}\n\n{redacted}" if note else redacted)
        stripped = item.body.strip() if item.body and item.body.strip() else ""
        raw = black_out(stripped) if public else stripped
        votes = (
            await self.session.scalars(
                select(Vote)
                .where(Vote.agenda_item_id == item.id, Vote.status != "cancelled")
                .order_by(Vote.created_at)
            )
        ).all()
        views = [await voting.get(vote.id) for vote in votes]
        marks = _repeat_marks(votes, views)
        tz = self._tz()
        snippets = [_snippet(view, "Beschlussfrage", tz=tz) for view in views]
        found = votes_in_body(raw, snippets)
        entries = [
            _entry_of(view, heading, marks.get(vote.id), public=public)
            for vote, view in zip(votes, views, strict=True)
        ]
        body = replace_vote_blocks(
            raw,
            [
                (snippet, f"\n{entry.marker}\n")
                for snippet, entry, in_text in zip(snippets, entries, found, strict=True)
                if in_text and entry is not None
            ],
        )
        document = (
            await self.session.get(MarkdownDocument, item.plan_document_id)
            if item.plan_document_id is not None
            else None
        )
        text = with_plan_reference(
            body, plan_reference(document.name, document.id) if document is not None else None
        )
        tail = [
            entry.marker
            if entry is not None
            else _snippet(view, "Beschlussfrage", public=public, tz=tz)
            for view, entry, in_text in zip(views, entries, found, strict=True)
            if not in_text
        ]
        anlage = (
            [anlage_reference(item.id, heading, public=public)]
            if item.application_id is not None
            else []
        )
        block = "\n\n".join(
            [
                *([note] if note else []),
                f"# {heading}",
                *anlage,
                *([demote_headings(text)] if text else []),
                *tail,
            ]
        )
        return _Item(block, tuple(entry for entry in entries if entry is not None))
