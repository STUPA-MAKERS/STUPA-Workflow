"""Unit tests of the row ids, the pasted addresses and the WebDAV answers.

(spec 003256) the row id names the cloud and the `fileId`. (spec 003259) a pasted
address of an allowed cloud names one file. (spec 003260) the address of a file opens it
in Nextcloud.
"""

from __future__ import annotations

import uuid

import pytest

from app.modules.nextcloud.client import (
    NextcloudError,
    authorize_url,
    by_id,
    by_name,
    parse_multistatus,
    search_body,
)
from app.modules.nextcloud.clouds import Cloud
from app.modules.nextcloud.files import file_ref, pasted, ref_parts
from tests._support.nextcloud_fakes import CLOUD

OTHER = Cloud(
    key="fsi", name="FSI", url="https://fsi.example.org", client_id="a", client_secret="b"
)


def test_the_row_id_gives_back_the_cloud_and_the_file() -> None:
    ref = file_ref("stupa", 4711)
    assert ref_parts(ref, (OTHER, CLOUD)) == (CLOUD, 4711)
    assert file_ref("stupa", 4711) == ref
    assert file_ref("fsi", 4711) != ref
    assert ref_parts(ref, (OTHER,)) is None
    assert ref_parts(uuid.uuid4(), (CLOUD,)) is None
    assert ref_parts(file_ref("stupa", 0), (CLOUD,)) is None


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("https://cloud.example.org/f/12", (CLOUD, 12)),
        ("  https://cloud.example.org/index.php/f/12?x=1 ", (CLOUD, 12)),
        ("https://fsi.example.org/f/7", (OTHER, 7)),
        ("https://cloud.example.org/apps/files/?fileid=12", None),
        ("https://evil.example.org/f/12", None),
        ("https://cloud.example.org.evil/f/12", None),
        ("Protokoll", None),
    ],
)
def test_a_pasted_address_names_one_file(text: str, found: tuple[Cloud, int] | None) -> None:
    assert pasted(text, (CLOUD, OTHER)) == found


def test_the_consent_address_names_the_client_and_the_state() -> None:
    url = authorize_url(CLOUD, "https://app.example.org/api/nextcloud/callback", "s1")
    assert url.startswith("https://cloud.example.org/index.php/apps/oauth2/authorize?")
    assert "client_id=cid" in url
    assert "state=s1" in url
    assert "csecret" not in url


def test_the_search_body_escapes_the_term_and_asks_no_content() -> None:
    body = search_body("ada", by_name('50% <b>"'), 20)
    assert "%50\\% &lt;b&gt;&quot;%" in body
    assert "<d:nresults>20</d:nresults>" in body
    assert "getcontentlength" not in body
    assert "<d:literal>12</d:literal>" in by_id(12)


def test_a_multistatus_answer_gives_the_hits() -> None:
    body = (
        b'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">'
        b"<d:response><d:propstat><d:prop><oc:fileid>12</oc:fileid>"
        b"<d:displayname>Plan.pdf</d:displayname><d:getcontenttype>application/pdf"
        b"</d:getcontenttype><d:resourcetype/></d:prop></d:propstat></d:response>"
        b"<d:response><d:propstat><d:prop><oc:fileid>13</oc:fileid>"
        b"<d:displayname>Ordner</d:displayname><d:resourcetype><d:collection/></d:resourcetype>"
        b"</d:prop></d:propstat></d:response>"
        b"<d:response><d:propstat><d:prop><d:displayname>ohne</d:displayname></d:prop>"
        b"</d:propstat></d:response></d:multistatus>"
    )
    plan, folder = parse_multistatus(body)
    assert (plan.file_id, plan.name, plan.content_type, plan.folder) == (
        12,
        "Plan.pdf",
        "application/pdf",
        False,
    )
    assert (folder.file_id, folder.folder, folder.content_type) == (13, True, None)


@pytest.mark.parametrize(
    "body",
    [
        b"not xml",
        b"<x/>",
        b'<!DOCTYPE x [<!ENTITY a "b">]><d:multistatus xmlns:d="DAV:"/>',
    ],
)
def test_a_wrong_answer_is_a_format_error(body: bytes) -> None:
    with pytest.raises(NextcloudError) as caught:
        parse_multistatus(body)
    assert caught.value.code == "format"
