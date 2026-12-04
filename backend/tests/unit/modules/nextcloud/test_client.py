"""Unit tests of the Nextcloud client against the fake cloud.

(spec 003252) the client follows no redirect. (spec 003254) the code gives a token pair
and the user. (spec 003255) a refused refresh token is a cause code. (spec 003257) a file
that the user does not see is no hit.
"""

from __future__ import annotations

import httpx
import pytest

from app.modules.nextcloud.client import NextcloudClient, NextcloudError, by_name
from tests._support.nextcloud_fakes import CLOUD, FakeFile, FakeNextcloud


async def test_a_code_gives_tokens_and_the_user_sees_only_own_files() -> None:
    fake = FakeNextcloud(
        files={
            12: FakeFile("Haushaltsplan.pdf", users=frozenset({"ada"})),
            13: FakeFile("Geheim.pdf", users=frozenset({"bea"})),
        }
    )
    client = fake.client(CLOUD)
    tokens = await client.exchange("code-ada", "https://app/cb")
    user = await client.user(tokens.access_token)
    assert (user.user_id, user.display_name) == ("ada", "Ada")
    seen = await client.file(tokens.access_token, "ada", 12)
    assert seen is not None
    assert seen.name == "Haushaltsplan.pdf"
    assert await client.file(tokens.access_token, "ada", 13) is None
    found = await client.search(tokens.access_token, "ada", by_name("plan"), 20)
    assert [hit.file_id for hit in found] == [12]
    again = await client.refresh(tokens.refresh_token)
    assert again.access_token != tokens.access_token


async def test_a_refused_code_and_refresh_are_refused() -> None:
    fake = FakeNextcloud()
    client = fake.client(CLOUD)
    with pytest.raises(NextcloudError) as code:
        await client.exchange("wrong", "https://app/cb")
    assert code.value.code == "refused"
    with pytest.raises(NextcloudError) as refresh:
        await client.refresh("unknown")
    assert refresh.value.code == "refused"
    with pytest.raises(NextcloudError) as user:
        await client.user("unknown")
    assert user.value.code == "unauthorized"


@pytest.mark.parametrize(
    ("answer", "code"),
    [
        (httpx.Response(302, headers={"Location": "http://10.0.0.1/"}), "redirect"),
        (httpx.Response(500), "status"),
        (httpx.Response(200, content=b"no json"), "format"),
        (httpx.Response(200, json={"ocs": {"data": {}}}), "format"),
    ],
)
async def test_a_wrong_answer_is_a_cause_code(answer: httpx.Response, code: str) -> None:
    calls: list[str] = []

    def _answer(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return answer

    client = NextcloudClient(
        CLOUD,
        client_factory=lambda _t: httpx.AsyncClient(transport=httpx.MockTransport(_answer)),
    )
    with pytest.raises(NextcloudError) as caught:
        await client.user("token")
    assert caught.value.code == code
    assert len(calls) == 1
    assert "token" not in str(caught.value)


@pytest.mark.parametrize(
    ("error", "code"),
    [(httpx.ConnectTimeout("t"), "timeout"), (httpx.ConnectError("c"), "unreachable")],
)
async def test_a_failed_call_is_a_cause_code(error: Exception, code: str) -> None:
    def _raise(request: httpx.Request) -> httpx.Response:
        raise error

    client = NextcloudClient(
        CLOUD,
        client_factory=lambda _t: httpx.AsyncClient(transport=httpx.MockTransport(_raise)),
    )
    with pytest.raises(NextcloudError) as caught:
        await client.user("token")
    assert caught.value.code == code
