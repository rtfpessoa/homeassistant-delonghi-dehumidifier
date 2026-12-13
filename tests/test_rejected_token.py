"""Renew an access token that the cloud rejects before its expiry."""

import asyncio
import time

import aiohttp
import pytest

from custom_components.delonghi_dehumidifier_api.client import (
    TOKEN_RENEWAL_PAUSE,
    APIClient,
    CloudHTTPError,
)
from tests.test_client_http import FakeRequest, FakeResponse

REFRESH = "/users/refresh_token.json"


class GatedRequest(FakeRequest):
    """Answer when the test allows it."""

    def __init__(self, response, gate):
        super().__init__(response)
        self.gate = gate

    async def __aenter__(self):
        await self.gate.wait()
        return self.response


class TokenCloud:
    """Accept only current tokens and issue numbered replacements."""

    def __init__(self, *accepted, failures=()):
        self.accepted = set(accepted)
        self.failures = list(failures)
        self.reads = []
        self.commands = []
        self.refreshes = 0
        self.refresh_gate = asyncio.Event()
        self.refresh_gate.set()
        self.read_gate = asyncio.Event()
        self.read_gate.set()

    def _answer(self, log, headers):
        token = headers["Authorization"].removeprefix("auth_token ")
        log.append(token)
        failure = self.failures.pop(0) if self.failures else None
        if failure is not None:
            raise failure
        status = 200 if token in self.accepted else 401
        return GatedRequest(FakeResponse(status, ["ok"]), self.read_gate)

    def get(self, url, *, headers, **kwargs):
        return self._answer(self.reads, headers)

    def post(self, url, *, headers, **kwargs):
        if not url.endswith(REFRESH):
            return self._answer(self.commands, headers)
        self.refreshes += 1
        body = {
            "access_token": f"token-{self.refreshes}",
            "refresh_token": "refresh",
            "expires_in": 3600,
        }
        return GatedRequest(FakeResponse(200, body), self.refresh_gate)


def make_client(cloud):
    """Create a client holding a token that has not reached its expiry."""
    client = APIClient(cloud, "en", "user@example.com", "password")
    client.device_dsn = "device"
    client.access_token = "old"
    client.refresh_token = "refresh"
    client.token_expiry = time.time() + 3600
    return client


async def wait_until(condition):
    """Let other tasks run until the condition holds, without hanging."""
    async with asyncio.timeout(2):
        while not condition():
            await asyncio.sleep(0)


async def test_read_continues_with_a_new_token():
    """A revoked token costs one refresh instead of an outage."""
    cloud = TokenCloud("token-1")
    client = make_client(cloud)
    assert await client.get_request("path") == ["ok"]
    assert cloud.reads == ["old", "token-1"]
    assert cloud.refreshes == 1
    assert await client.get_request("path") == ["ok"]
    assert cloud.refreshes == 1


async def test_concurrent_rejections_share_one_refresh():
    """Readers that were all rejected do not each request a token."""
    cloud = TokenCloud("token-1")
    client = make_client(cloud)
    cloud.read_gate.clear()
    reads = [asyncio.create_task(client.get_request("path")) for _ in range(3)]
    await wait_until(lambda: len(cloud.reads) == 3)
    cloud.read_gate.set()
    assert await asyncio.wait_for(asyncio.gather(*reads), 2) == [["ok"]] * 3
    assert cloud.reads == ["old"] * 3 + ["token-1"] * 3
    assert cloud.refreshes == 1


async def test_late_rejection_keeps_a_newer_token():
    """A rejection of the old token says nothing about its replacement."""
    client = make_client(TokenCloud("new"))
    client.access_token = "new"
    client._discard_rejected_token("old")
    assert client.access_token == "new"


async def test_rejected_replacement_pauses_renewal():
    """A cloud that rejects every token is not asked for one on each poll."""
    cloud = TokenCloud()
    client = make_client(cloud)
    with pytest.raises(CloudHTTPError, match="HTTP 401"):
        await client.get_request("path")
    assert (len(cloud.reads), cloud.refreshes) == (2, 1)
    with pytest.raises(CloudHTTPError, match="HTTP 401"):
        await client.get_request("path")
    assert (len(cloud.reads), cloud.refreshes) == (3, 1)

    pause = client._token_renewal_paused_until - time.monotonic()
    assert 0 < pause <= TOKEN_RENEWAL_PAUSE
    client._token_renewal_paused_until = 0
    cloud.accepted.add("token-2")
    assert await client.get_request("path") == ["ok"]
    assert cloud.refreshes == 2


@pytest.mark.parametrize(
    "failures",
    [
        [None, aiohttp.ClientConnectionError()],
        [aiohttp.ClientConnectionError(), None],
    ],
    ids=["rejected-then-lost", "lost-then-rejected"],
)
async def test_mixed_failures_send_at_most_two_reads(failures):
    """The connection retry and token retry share one allowance."""
    cloud = TokenCloud("token-1", failures=failures)
    client = make_client(cloud)
    with pytest.raises((aiohttp.ClientConnectionError, CloudHTTPError)):
        await client.get_request("path")
    assert len(cloud.reads) == 2
    # The next read recovers without waiting for the token's expiry.
    assert await client.get_request("path") == ["ok"]
    assert cloud.refreshes == 1


async def test_rejected_command_is_sent_once_and_the_next_one_recovers():
    """The user decides whether to repeat a command."""
    cloud = TokenCloud("token-1")
    client = make_client(cloud)
    with pytest.raises(CloudHTTPError, match="HTTP 401"):
        await client.post_request("path", {})
    assert cloud.commands == ["old"]
    assert await client.post_request("path", {}) == ["ok"]
    assert cloud.commands == ["old", "token-1"]


async def test_shutdown_during_renewal_stops_the_read():
    """Unloading does not leave a renewal or read running."""
    cloud = TokenCloud("token-1")
    client = make_client(cloud)
    cloud.refresh_gate.clear()
    read = asyncio.create_task(client.get_properties())
    await wait_until(lambda: cloud.refreshes)
    await asyncio.wait_for(client.async_shutdown(), 2)
    with pytest.raises(asyncio.CancelledError):
        await read
    assert cloud.reads == ["old"]
    assert client._token_request is None
