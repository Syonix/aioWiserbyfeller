"""Wrapper for authenticated API calls."""

from __future__ import annotations

import asyncio
from contextlib import nullcontext
import json
import random
from typing import Any

from aiohttp import (
    ClientConnectorError,
    ClientResponse,
    ClientSession,
    ClientTimeout,
    ContentTypeError,
)

from .errors import (
    AuthorizationFailed,
    InvalidJson,
    TokenMissing,
    UnauthorizedUser,
    UnsuccessfulRequest,
)

DEFAULT_TIMEOUT = ClientTimeout(total=30)
DEFAULT_MAX_RETRIES = 2
DEFAULT_RETRY_BACKOFF_INITIAL = 0.25
RETRYABLE_STATUS_CODES = frozenset({502, 503})
IDEMPOTENT_METHODS = frozenset({"GET", "PUT", "DELETE"})


class Auth:
    """Class to make authenticated requests."""

    def __init__(
        self,
        http: ClientSession,
        host: str,
        *,
        token: str | None = None,
        timeout: ClientTimeout | None = DEFAULT_TIMEOUT,
        max_concurrency: int | None = None,
    ) -> None:
        """Initialize an auth object.

        Args:
            http: ClientSession instance to be used
            host: Hostname or IP of µGateway
            token: Existing bearer token if applicable
            timeout: Default aiohttp ClientTimeout for requests
            max_concurrency: Optional maximum number of concurrent requests

        """
        if max_concurrency is not None and max_concurrency < 1:
            raise ValueError("max_concurrency must be >= 1")

        self.http = http
        self.base_url = f"http://{host}/api"
        self.host = host
        self.access_token = token
        self.timeout = timeout
        self._semaphore: asyncio.Semaphore | None = (
            asyncio.Semaphore(max_concurrency) if max_concurrency is not None else None
        )

    @staticmethod
    async def _parse_json(resp: ClientResponse) -> Any:
        """Parse a JSON response body or raise InvalidJson."""
        try:
            return await resp.json()
        except (json.JSONDecodeError, ContentTypeError) as e:
            raise InvalidJson from e

    @staticmethod
    async def _sleep_retry(attempt: int) -> None:
        """Sleep with bounded exponential backoff and jitter before retrying."""
        delay = DEFAULT_RETRY_BACKOFF_INITIAL * (2**attempt) * random.uniform(0.5, 1.0)
        await asyncio.sleep(delay)

    async def _request_json(
        self,
        method: str,
        url: str,
        **kwargs: Any,
    ) -> Any:
        """Execute an HTTP request with timeout, optional concurrency cap, and safe retries."""
        if "timeout" not in kwargs and self.timeout is not None:
            kwargs["timeout"] = self.timeout

        can_retry = method.upper() in IDEMPOTENT_METHODS
        max_attempts = DEFAULT_MAX_RETRIES + 1 if can_retry else 1

        for attempt in range(max_attempts):
            try:
                async with (
                    self._semaphore if self._semaphore is not None else nullcontext(),
                    self.http.request(method, url, **kwargs) as resp,
                ):
                    if (
                        can_retry
                        and attempt < max_attempts - 1
                        and resp.status in RETRYABLE_STATUS_CODES
                    ):
                        await resp.read()
                    else:
                        resp.raise_for_status()
                        return await self._parse_json(resp)
            except (ClientConnectorError, asyncio.TimeoutError):
                if can_retry and attempt < max_attempts - 1:
                    await self._sleep_retry(attempt)
                    continue
                raise

            await self._sleep_retry(attempt)

        raise RuntimeError("Unreachable retry loop exit")

    async def claim(self, user: str, source: str | None = "installer", **kwargs) -> str:
        """Get authentication token.

        As soon you start the request the physical buttons of the Wiser
        µGateway will start flashing purple and pink for 30 seconds. For
        a valid request, one of the physical buttons has to be pressed
        within 30 seconds!

        Warning: Claiming the same user again invalidates a previous token.

        See https://github.com/Feller-AG/wiser-tutorial/blob/main/doc/authentication.md

        Args:
            user: User type like "installer", "admin" or "enduser"
            source: Source user type where this account will be copied from
            kwargs: Are forwarded to http.request call.

        """

        data: dict[str, str] = {"user": user}

        if source is not None:
            data["source"] = source

        parsed = await self._request_json(
            "post", f"{self.base_url}/account/claim", **kwargs, json=data
        )

        if not isinstance(parsed, dict) or "status" not in parsed:
            raise UnsuccessfulRequest("Invalid API response envelope")

        if parsed["status"] != "success":
            message = parsed.get("message", "Authorization failed")
            raise AuthorizationFailed(
                message if isinstance(message, str) else str(message)
            )

        payload = parsed.get("data")
        if not isinstance(payload, dict) or "secret" not in payload:
            raise UnsuccessfulRequest("Invalid API response envelope: missing secret")

        self.access_token = payload["secret"]

        return self.access_token

    async def request(self, method: str, path: str, **kwargs):
        """Send a request to the API."""
        headers = dict(kwargs.pop("headers", {}))
        require_token = kwargs.pop("require_token", True)

        if require_token and self.access_token is None:
            raise TokenMissing

        if self.access_token is not None:
            headers["authorization"] = "Bearer: " + self.access_token

        parsed = await self._request_json(
            method,
            f"{self.base_url}/{path}",
            **kwargs,
            headers=headers,
        )

        if not isinstance(parsed, dict) or "status" not in parsed:
            raise UnsuccessfulRequest("Invalid API response envelope")

        status = parsed["status"]
        message = parsed.get("message", "")
        if not isinstance(message, str):
            message = str(message)

        if status == "error" and "api is locked" in message:
            raise TokenMissing

        if status == "error" and message == "unauthorized user":
            raise UnauthorizedUser

        if status != "success":
            raise UnsuccessfulRequest(message)

        if "data" not in parsed:
            raise UnsuccessfulRequest("Invalid API response envelope: missing data")

        return parsed["data"]

    async def is_valid_login(self) -> bool:
        """Check if current token is valid."""
        try:
            data = await self.request("get", "account")
            return isinstance(data, dict) and "user" in data
        except UnsuccessfulRequest:
            return False
