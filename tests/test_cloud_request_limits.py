"""Bound cloud requests and repeat only reads that failed to connect."""

import asyncio
import logging
from unittest.mock import AsyncMock

import aiohttp
import pytest

from custom_components.delonghi_dehumidifier_api import client as client_module
from custom_components.delonghi_dehumidifier_api.client import (
    APIClient,
    TransientCloudError,
    TransientHTTPError,
)
from tests.test_client_http import FakeRequest, FakeResponse


class ScriptedSession:
    """Answer each request with the next scripted response or error."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def _next(self, method, url, kwargs):
        self.calls.append((method, url, kwargs))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeRequest(outcome)

    def get(self, url, **kwargs):
        return self._next("GET", url, kwargs)

    def post(self, url, **kwargs):
        return self._next("POST", url, kwargs)


class HangingRequest:
    """A request that never receives a response."""

    async def __aenter__(self):
        await asyncio.Event().wait()

    async def __aexit__(self, *args):
        return None


class HangingSession:
    """Hang every request."""

    def get(self, url, **kwargs):
        return HangingRequest()

    post = get


def make_client(session):
    """Create a client that already has a token and a device."""
    client = APIClient(session, "en", "user@example.com", "password-secret")
    client.get_access_token = AsyncMock(return_value="token-secret")
    client.device_dsn = "device"
    return client


@pytest.mark.parametrize(
    "error",
    [
        aiohttp.ConnectionTimeoutError("secret-detail"),
        aiohttp.ServerDisconnectedError("secret-detail"),
        aiohttp.ClientConnectionError("secret-detail"),
    ],
)
async def test_read_is_repeated_once_after_a_connection_error(error, caplog):
    """A lost connection does not turn one poll into an outage."""
    session = ScriptedSession(error, FakeResponse(200, ["ok"]))
    caplog.set_level(logging.DEBUG)

    assert await make_client(session).get_request("secret-path") == ["ok"]

    first, second = (kwargs["timeout"] for _, _, kwargs in session.calls)
    assert first.sock_connect == 10
    assert second.sock_connect == 30
    assert type(error).__name__ in caplog.text
    assert "secret" not in caplog.text


async def test_second_connection_error_is_raised():
    """A read never sends more than two requests."""
    session = ScriptedSession(
        aiohttp.ClientConnectionError(), aiohttp.ConnectionTimeoutError()
    )
    with pytest.raises(aiohttp.ConnectionTimeoutError):
        await make_client(session).get_request("path")
    assert len(session.calls) == 2


@pytest.mark.parametrize(
    ("outcome", "error"),
    [
        (TimeoutError(), TimeoutError),
        (FakeResponse(429, {}), TransientHTTPError),
        (FakeResponse(503, {}), TransientHTTPError),
    ],
)
async def test_other_read_failures_are_not_repeated(outcome, error):
    """A slow or failing cloud gets no extra requests."""
    session = ScriptedSession(outcome)
    with pytest.raises(error):
        await make_client(session).get_request("path")
    assert len(session.calls) == 1


async def test_command_is_never_repeated():
    """A command that lost its connection may already have been received."""
    session = ScriptedSession(aiohttp.ServerDisconnectedError())
    with pytest.raises(aiohttp.ServerDisconnectedError):
        await make_client(session).post_request("path", {})
    ((_, _, kwargs),) = session.calls
    assert kwargs["timeout"].total == 60


async def test_hanging_read_ends_at_the_deadline(monkeypatch):
    """The whole read is bounded, so it ends before the next poll is due."""
    assert client_module.READ_DEADLINE < 60
    monkeypatch.setattr(client_module, "READ_DEADLINE", 0.01)
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(make_client(HangingSession()).get_request("p"), 2)


async def test_read_deadline_includes_signing_in(monkeypatch):
    """A hanging sign-in is cancelled together with the read that needs it."""
    monkeypatch.setattr(client_module, "READ_DEADLINE", 0.01)
    client = APIClient(HangingSession(), "en", "user@example.com", "password")
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(client.get_request("path"), 2)
    await asyncio.sleep(0)
    assert client._token_request is None


async def test_hanging_sign_in_is_a_temporary_failure(monkeypatch):
    """Setup can retry instead of waiting on every sign-in step."""
    monkeypatch.setattr(client_module, "SIGN_IN_DEADLINE", 0.01)
    client = APIClient(HangingSession(), "en", "user@example.com", "password")
    with pytest.raises(TransientCloudError):
        await asyncio.wait_for(client.authenticate(), 2)


async def test_invalidation_during_a_retry_rejects_the_old_snapshot():
    """Readers after a command wait for the retried read, then fetch again."""
    release, retrying = asyncio.Event(), asyncio.Event()

    class SlowRetry(ScriptedSession):
        def get(self, url, **kwargs):
            request = super().get(url, **kwargs)
            if len(self.calls) != 2:
                return request

            class Delayed(FakeRequest):
                async def __aenter__(self):
                    retrying.set()
                    await release.wait()
                    return self.response

            return Delayed(request.response)

    def snapshot(value):
        return FakeResponse(200, [{"property": {"name": "swing", "value": value}}])

    session = SlowRetry(aiohttp.ClientConnectionError(), snapshot(0), snapshot(1))
    client = make_client(session)
    old = asyncio.create_task(client.get_properties())
    await asyncio.wait_for(retrying.wait(), 2)
    client.invalidate_properties()
    new = asyncio.create_task(client.get_properties())
    await asyncio.sleep(0)
    release.set()
    await asyncio.wait_for(asyncio.gather(old, new), 2)
    assert client.device_properties == [{"name": "swing", "value": 1}]
    assert len(session.calls) == 3
