"""aiowiserbyfeller Auth class tests."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from aiohttp import ClientConnectorError, ClientResponseError, ClientTimeout
import pytest

from aiowiserbyfeller.auth import DEFAULT_TIMEOUT, Auth
from aiowiserbyfeller.errors import (
    AuthorizationFailed,
    InvalidJson,
    TokenMissing,
    UnauthorizedUser,
    UnsuccessfulRequest,
)

from .conftest import BASE_URL, prepare_test  # noqa: TID251


@pytest.mark.asyncio
async def test_claim(client_auth, mock_aioresponse):
    """Test initial claiming request."""
    response_json = {
        "status": "success",
        "data": {
            "secret": "61b096f3-9f20-46db-932c-c8bbf7f6011d",
            "user": "enduser",
            "source": "installer",
        },
    }

    request_json = {"user": "enduser", "source": "installer"}

    await prepare_test(
        mock_aioresponse,
        f"{BASE_URL}/account/claim",
        "POST",
        response_json,
        request_json,
    )
    actual = await client_auth.claim("enduser")

    assert actual == response_json["data"]["secret"]


@pytest.mark.asyncio
async def test_claim_error(client_auth, mock_aioresponse):
    """Test if error handling works correctly."""
    response_json = {"status": "error", "message": "Precise error message here"}
    mock_aioresponse.post(f"{BASE_URL}/account/claim", payload=response_json)

    with pytest.raises(AuthorizationFailed, match="Precise error message here"):
        await client_auth.claim("installer")


@pytest.mark.asyncio
async def test_claim_invalid_json(client_auth, mock_aioresponse):
    """Test if handling of invalid JSON works correctly for claiming."""
    response_html = (
        '<!doctype html><html lang="en"><body><h1>Hello, world!</h1></body></html>'
    )
    mock_aioresponse.post(
        f"{BASE_URL}/account/claim", body=response_html, content_type="text/html"
    )

    with pytest.raises(InvalidJson):
        await client_auth.claim("installer")

    mock_aioresponse.post(f"{BASE_URL}/account/claim", body=response_html)

    with pytest.raises(InvalidJson):
        await client_auth.claim("installer")


@pytest.mark.asyncio
async def test_request_invalid_json(client_auth, mock_aioresponse):
    """Test if handling of invalid JSON works correctly for requests."""
    response_html = (
        '<!doctype html><html lang="en"><body><h1>Hello, world!</h1></body></html>'
    )
    mock_aioresponse.get(
        f"{BASE_URL}/info", body=response_html, content_type="text/html"
    )

    with pytest.raises(InvalidJson):
        await client_auth.request("get", "info", require_token=False)
    mock_aioresponse.get(f"{BASE_URL}/info", body=response_html)

    with pytest.raises(InvalidJson):
        await client_auth.request("get", "info", require_token=False)


@pytest.mark.asyncio
async def test_request_token_missing(client_auth, mock_aioresponse):
    """Test if error handling works correctly."""
    response_json = {
        "message": "api is locked, log in to receive an authentication cookie OR unlock the device.",
        "status": "error",
    }
    mock_aioresponse.get(f"{BASE_URL}/time/now", payload=response_json)

    with pytest.raises(TokenMissing):
        await client_auth.request("get", "time/now", require_token=False)

    with pytest.raises(TokenMissing):
        await client_auth.request("get", "some/path", require_token=True)


@pytest.mark.asyncio
async def test_request_unauthorized_user(client_auth, mock_aioresponse):
    """Test if error handling works correctly."""
    response_json = {
        "message": "unauthorized user",
        "status": "error",
    }
    mock_aioresponse.get(f"{BASE_URL}/time/now", payload=response_json)

    with pytest.raises(UnauthorizedUser):
        await client_auth.request("get", "time/now", require_token=False)


@pytest.mark.asyncio
async def test_request_unsuccessful(client_auth, mock_aioresponse):
    """Test if error handling works correctly."""
    response_json = {"message": "Specific error message", "status": "error"}
    mock_aioresponse.get(f"{BASE_URL}/time/now", payload=response_json)

    with pytest.raises(UnsuccessfulRequest, match="Specific error message"):
        await client_auth.request("get", "time/now", require_token=False)


@pytest.mark.asyncio
async def test_is_valid_login_success(client_auth, mock_aioresponse):
    """Test is_valid_login returns True if token is valid."""
    response_json = {"status": "success", "data": {"user": "installer"}}
    mock_aioresponse.get(f"{BASE_URL}/account", payload=response_json)

    client_auth.access_token = "token"
    result = await client_auth.is_valid_login()

    assert result is True


@pytest.mark.asyncio
async def test_is_valid_login_failure(client_auth, mock_aioresponse):
    """Test is_valid_login returns False if token is not valid."""
    response_json = {"status": "error", "message": "some error"}
    mock_aioresponse.get(f"{BASE_URL}/account", payload=response_json)

    client_auth.access_token = "token"
    result = await client_auth.is_valid_login()

    assert result is False


@pytest.mark.asyncio
async def test_request_merges_headers(client_auth, mock_aioresponse):
    """Test that custom headers are merged and token is added."""
    client_auth.access_token = "abc123"

    response_json = {"status": "success", "data": {"value": 42}}
    mock_aioresponse.get(f"{BASE_URL}/some/path", payload=response_json)

    result = await client_auth.request("get", "some/path", headers={"X-Test": "value"})

    assert result == {"value": 42}


@pytest.mark.asyncio
async def test_claim_without_source(client_auth, mock_aioresponse):
    """Test that claim omits the source key when source=None is passed explicitly."""
    response_json = {
        "status": "success",
        "data": {
            "secret": "61b096f3-9f20-46db-932c-c8bbf7f6011d",
            "user": "enduser",
        },
    }

    captured = {}

    def mock_callback(callback_url, **kwargs):
        captured["json"] = kwargs.get("json")

    mock_aioresponse.post(
        f"{BASE_URL}/account/claim",
        payload=response_json,
        callback=mock_callback,
    )

    token = await client_auth.claim("enduser", source=None)

    assert token == response_json["data"]["secret"]
    assert "source" not in captured["json"], (
        "source should not be sent when source=None"
    )
    assert captured["json"] == {"user": "enduser"}


@pytest.mark.asyncio
async def test_claim_raises_for_http_error(client_auth, mock_aioresponse):
    """Test claim() calls raise_for_status() on HTTP error responses."""
    mock_aioresponse.post(f"{BASE_URL}/account/claim", status=500)

    with pytest.raises(ClientResponseError):
        await client_auth.claim("installer")


def test_auth_default_timeout_and_invalid_max_concurrency():
    """Test default timeout is 30s and max_concurrency < 1 raises ValueError."""
    session = MagicMock()
    auth = Auth(session, "127.0.0.1")
    assert auth.timeout == DEFAULT_TIMEOUT
    assert auth.timeout.total == 30

    custom = ClientTimeout(total=12)
    auth_custom = Auth(session, "127.0.0.1", timeout=custom)
    assert auth_custom.timeout == custom

    with pytest.raises(ValueError, match="max_concurrency"):
        Auth(session, "127.0.0.1", max_concurrency=0)


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["get", "put", "delete"])
async def test_request_retries_idempotent_on_502_503(
    client_auth, mock_aioresponse, method
):
    """Test idempotent methods retry up to 2 times on HTTP 502/503."""
    client_auth.access_token = "tok"
    register = getattr(mock_aioresponse, method)
    register(f"{BASE_URL}/loads", status=502)
    register(f"{BASE_URL}/loads", status=503)
    register(f"{BASE_URL}/loads", payload={"status": "success", "data": [{"id": 1}]})

    with patch("aiowiserbyfeller.auth.asyncio.sleep", AsyncMock()) as mock_sleep:
        result = await client_auth.request(method, "loads")

    assert result == [{"id": 1}]
    assert mock_sleep.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["post", "patch"])
async def test_request_does_not_retry_non_idempotent(
    client_auth, mock_aioresponse, method
):
    """Test POST and PATCH are never retried on HTTP 502/503."""
    client_auth.access_token = "tok"
    register = getattr(mock_aioresponse, method)
    register(f"{BASE_URL}/loads", status=502)
    register(f"{BASE_URL}/loads", payload={"status": "success", "data": {"id": 1}})

    with (
        patch("aiowiserbyfeller.auth.asyncio.sleep", AsyncMock()) as mock_sleep,
        pytest.raises(ClientResponseError),
    ):
        await client_auth.request(method, "loads")

    mock_sleep.assert_not_awaited()


@pytest.mark.asyncio
async def test_request_retries_idempotent_on_timeout_and_connector_error(
    client_auth, mock_aioresponse
):
    """Test GET retries on TimeoutError and ClientConnectorError up to 2 times."""
    client_auth.access_token = "tok"
    mock_aioresponse.get(f"{BASE_URL}/loads", exception=asyncio.TimeoutError())
    mock_aioresponse.get(
        f"{BASE_URL}/loads",
        exception=ClientConnectorError(MagicMock(), OSError("refused")),
    )
    mock_aioresponse.get(
        f"{BASE_URL}/loads", payload={"status": "success", "data": {"ok": True}}
    )

    with patch("aiowiserbyfeller.auth.asyncio.sleep", AsyncMock()) as mock_sleep:
        result = await client_auth.request("get", "loads")

    assert result == {"ok": True}
    assert mock_sleep.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        [],
        "oops",
        None,
        {},
        {"status": "success"},
    ],
)
async def test_request_validates_json_envelope(client_auth, mock_aioresponse, payload):
    """Test malformed JSON envelopes raise UnsuccessfulRequest, not KeyError/TypeError."""
    client_auth.access_token = "tok"
    mock_aioresponse.get(f"{BASE_URL}/info", payload=payload)

    with pytest.raises(UnsuccessfulRequest):
        await client_auth.request("get", "info")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"status": "success"},
        {"status": "success", "data": {}},
        {"status": "success", "data": []},
    ],
)
async def test_claim_validates_json_envelope(client_auth, mock_aioresponse, payload):
    """Test malformed claim envelopes raise UnsuccessfulRequest."""
    mock_aioresponse.post(f"{BASE_URL}/account/claim", payload=payload)

    with pytest.raises(UnsuccessfulRequest):
        await client_auth.claim("installer")


@pytest.mark.asyncio
async def test_request_respects_max_concurrency_and_closes_response():
    """Test max_concurrency semaphore caps in-flight requests and closes responses."""
    in_flight = 0
    max_seen = 0
    entered = 0
    exited = 0

    class FakeResponse:
        status = 200

        async def __aenter__(self):
            nonlocal in_flight, max_seen, entered
            entered += 1
            in_flight += 1
            max_seen = max(max_seen, in_flight)
            await asyncio.sleep(0.02)
            return self

        async def __aexit__(self, *args):
            nonlocal in_flight, exited
            in_flight -= 1
            exited += 1

        def raise_for_status(self):
            return None

        async def json(self):
            return {"status": "success", "data": {"ok": True}}

    fake_session = MagicMock()
    fake_session.request = MagicMock(side_effect=lambda *a, **kw: FakeResponse())

    auth = Auth(fake_session, "127.0.0.1", token="tok", max_concurrency=2)
    results = await asyncio.gather(*(auth.request("get", "info") for _ in range(6)))

    assert len(results) == 6
    assert max_seen <= 2
    assert entered == 6
    assert exited == 6
