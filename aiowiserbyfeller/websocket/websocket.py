"""Support for Websocket connections to µGateway."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import json
import logging
import random
from typing import Any, NoReturn

import aiohttp

DEFAULT_WATCHDOG_TIMEOUT = 900
DEFAULT_HEARTBEAT = 60.0
DEFAULT_MAX_ERRORS = 10
DEFAULT_BACKOFF_INITIAL = 1.0
DEFAULT_BACKOFF_MAX = 60.0
LOGGER = logging.getLogger(__name__)


class _ConnectionClosed(Exception):
    """Signals that the WebSocket connection closed, triggering a reconnect attempt."""


class WebsocketWatchdog:
    """Watchdog to ensure websocket connection health."""

    def __init__(
        self,
        logger: logging.Logger,
        action: Callable[..., Awaitable[Any]],
        *,
        timeout_seconds: float = DEFAULT_WATCHDOG_TIMEOUT,
    ) -> None:
        """Initialize.

        Args:
            logger: The logger to use.
            action: The coroutine function to call when the watchdog expires.
            timeout_seconds: The number of seconds before the watchdog times out.

        """
        self._action = action
        self._logger = logger
        self._timeout = timeout_seconds
        self._timer_task: asyncio.TimerHandle | None = None
        self._expire_task: asyncio.Task[None] | None = None

    def cancel(self) -> None:
        """Cancel the watchdog."""
        if self._timer_task:
            self._timer_task.cancel()
            self._timer_task = None
        if self._expire_task and not self._expire_task.done():
            try:
                current = asyncio.current_task()
            except RuntimeError:
                current = None
            if self._expire_task is not current:
                self._expire_task.cancel()
            self._expire_task = None

    async def on_expire(self) -> None:
        """Log and act when the watchdog expires."""
        self._logger.debug(
            "Watchdog expired - calling %s",
            getattr(self._action, "__name__", repr(self._action)),
        )
        await self._action()

    def _on_expire_done(self, task: asyncio.Task[None]) -> None:
        """Log unexpected exceptions from the watchdog expiry task."""
        if self._expire_task is task:
            self._expire_task = None
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            self._logger.error(
                "Watchdog expiry action failed",
                exc_info=exc,
            )

    def _schedule_expire(self) -> None:
        """Schedule the async watchdog expiry callback."""
        if self._expire_task is not None and not self._expire_task.done():
            self._expire_task.cancel()
        task = asyncio.create_task(self.on_expire())
        task.add_done_callback(self._on_expire_done)
        self._expire_task = task

    async def trigger(self) -> None:
        """Reset the watchdog timeout."""
        self._logger.debug(
            "Watchdog triggered - sleeping for %s seconds", self._timeout
        )

        if self._timer_task:
            self._timer_task.cancel()

        self._timer_task = asyncio.get_running_loop().call_later(
            self._timeout, self._schedule_expire
        )


class Websocket:
    """Wrapper for websocket connection to µGateway."""

    # pylint: disable=too-many-instance-attributes

    def __init__(
        self,
        host: str,
        token: str,
        logger: logging.Logger = LOGGER,
        session: aiohttp.ClientSession | None = None,
        heartbeat: float | None = DEFAULT_HEARTBEAT,
        max_errors: int | None = DEFAULT_MAX_ERRORS,
    ) -> None:
        """Initialize.

        Args:
            host: Hostname or IP of µGateway
            token: Secret token for connection (see Auth.claim())
            logger: The logger to use.
            session: Optional aiohttp ClientSession to reuse for the WebSocket
                connection. When omitted, an internal session is created and
                closed automatically on disconnect or async_close().
            heartbeat: Heartbeat interval in seconds passed to aiohttp
                ``ws_connect()`` for real PING/PONG enforcement. Set to
                ``None`` to disable heartbeats.
            max_errors: Maximum consecutive connection failures before giving
                up. Set to ``None`` to retry indefinitely with bounded backoff.

        """
        self._host = host
        self._token = token
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._task: asyncio.Task[None] | None = None
        self._session = session
        self._owned_session: aiohttp.ClientSession | None = None
        self._heartbeat = heartbeat
        self._max_errors = max_errors
        self._subscribers: list[Callable[[dict[str, Any]], Any]] = []
        self._async_subscribers: list[Callable[[dict[str, Any]], Awaitable[Any]]] = []
        self._watchdog = WebsocketWatchdog(logger, self.on_watchdog_timeout)
        self._logger = logger
        self._errcount = 0
        self._idle = True
        self._closing = False

    def subscribe(self, callback: Callable[[dict[str, Any]], Any]) -> None:
        """Add callback to be called when new data arrives."""
        self._subscribers.append(callback)

    def async_subscribe(
        self, callback: Callable[[dict[str, Any]], Awaitable[Any]]
    ) -> None:
        """Add async callback to be called when new data arrives."""
        self._async_subscribers.append(callback)

    def _on_task_done(self, task: asyncio.Task[None]) -> None:
        """Log unexpected exceptions from the background websocket task."""
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            self._logger.error(
                "Websocket background task failed unexpectedly",
                exc_info=exc,
            )

    def init(self) -> asyncio.Task[None]:
        """Connect to µGateway in a background task."""
        if self._task is not None and not self._task.done():
            return self._task
        self._closing = False
        task = asyncio.create_task(self.connect())
        task.add_done_callback(self._on_task_done)
        self._task = task
        return task

    def _backoff_delay(self) -> float:
        """Calculate exponential reconnect backoff with jitter."""
        base = min(
            DEFAULT_BACKOFF_MAX,
            DEFAULT_BACKOFF_INITIAL * (2 ** max(0, self._errcount - 1)),
        )
        return base * random.uniform(0.5, 1.0)

    async def _get_session(self) -> aiohttp.ClientSession:
        """Return the caller-provided session or lazily create an owned one."""
        if self._session is not None:
            return self._session
        if self._owned_session is None or self._owned_session.closed:
            self._owned_session = aiohttp.ClientSession()
        return self._owned_session

    async def _close_owned_session(self) -> None:
        """Close the internally managed aiohttp session, if any."""
        if self._owned_session is not None:
            owned_session = self._owned_session
            self._owned_session = None
            if not getattr(owned_session, "closed", False):
                try:
                    await owned_session.close()
                except Exception:  # noqa: BLE001
                    self._logger.debug("Error closing owned aiohttp session, ignoring")

    async def _consume_connection(self, session: aiohttp.ClientSession) -> None:
        """Open one aiohttp WebSocket connection and process incoming messages."""
        async with session.ws_connect(
            f"ws://{self._host}/api",
            headers={"Authorization": f"Bearer {self._token}"},
            heartbeat=self._heartbeat,
        ) as ws:
            self._ws = ws
            await self._watchdog.trigger()
            try:
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        await self.on_message(msg.data)
                    elif msg.type == aiohttp.WSMsgType.ERROR:
                        exc = ws.exception()
                        raise _ConnectionClosed(
                            str(exc) if exc is not None else "WebSocket error"
                        )
                    elif msg.type in (
                        aiohttp.WSMsgType.CLOSE,
                        aiohttp.WSMsgType.CLOSING,
                        aiohttp.WSMsgType.CLOSED,
                    ):
                        raise _ConnectionClosed("WebSocket closed")
            finally:
                self._ws = None

        raise _ConnectionClosed("WebSocket stream ended")

    async def _run_connection_attempt(self, session: aiohttp.ClientSession) -> bool:
        """Run one connection attempt.

        Returns:
            True if the loop should continue reconnecting, False to stop.

        """
        try:
            await self._consume_connection(session)
        except (
            _ConnectionClosed,
            aiohttp.ClientError,
            OSError,
            asyncio.TimeoutError,
        ) as exc:
            if self._closing:
                return False
            self._watchdog.cancel()
            self._errcount += 1
            if self._max_errors is not None and self._errcount > self._max_errors:
                self._logger.error(
                    "µGateway websocket connection failed %s times (%s). "
                    "Exiting connection...",
                    self._max_errors,
                    exc,
                )
                return False

            delay = self._backoff_delay()
            self._logger.warning(
                "µGateway websocket disconnected (%s). Reconnecting in %.2fs...",
                exc,
                delay,
            )
            await asyncio.sleep(delay)
            return True
        except ValueError as exc:
            self.on_error(exc)
            return False
        else:
            return not self._closing

    async def connect(self) -> None:
        """Initiate connection and start message processing loop."""
        if self._closing:
            return
        self._idle = False

        try:
            session = await self._get_session()

            while not self._closing:
                if not await self._run_connection_attempt(session):
                    break
        finally:
            self._ws = None
            self._watchdog.cancel()
            await self._close_owned_session()
            self._idle = True

    def _call_subscriber(
        self, fn: Callable[[dict[str, Any]], Any], data: dict[str, Any]
    ) -> None:
        """Invoke a synchronous subscriber while isolating exceptions."""
        try:
            fn(data)
        except Exception:
            self._logger.exception("Error in websocket subscriber %r", fn)

    async def _call_async_subscriber(
        self, fn: Callable[[dict[str, Any]], Awaitable[Any]], data: dict[str, Any]
    ) -> None:
        """Invoke an asynchronous subscriber while isolating exceptions."""
        try:
            await fn(data)
        except Exception:
            self._logger.exception("Error in async websocket subscriber %r", fn)

    async def on_message(self, message: str) -> None:
        """Process new message."""
        try:
            data = json.loads(message)
        except json.JSONDecodeError as exc:
            self._logger.warning(
                "Ignoring malformed websocket JSON message (%s): %.200s",
                exc,
                message,
            )
            return

        if not isinstance(data, dict):
            self._logger.warning(
                "Ignoring non-object websocket JSON payload (%s): %.200s",
                type(data).__name__,
                message,
            )
            return

        self._errcount = 0
        await self._watchdog.trigger()

        for fn in list(self._subscribers):
            self._call_subscriber(fn, data)

        for fn in list(self._async_subscribers):
            await self._call_async_subscriber(fn, data)

    def on_error(self, exception: Exception) -> NoReturn:
        """Process error."""
        self._logger.error("Websocket error: %s", exception)
        self._watchdog.cancel()
        raise exception

    def is_idle(self) -> bool:
        """Return True if the websocket connection is idle/disconnected."""
        return self._idle

    def reset_error_count(self) -> None:
        """Reset the connection error count to zero."""
        self._errcount = 0

    async def async_close(self) -> None:
        """Close the websocket connection, cancel the runner task, and clean up."""
        self._closing = True
        self._watchdog.cancel()

        if self._ws is not None:
            ws = self._ws
            self._ws = None
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                self._logger.debug("Error closing WebSocket connection, ignoring")

        if self._task is not None:
            task = self._task
            self._task = None
            if not task.done():
                try:
                    current = asyncio.current_task()
                except RuntimeError:
                    current = None
                if task is not current:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass
                    except Exception:  # noqa: BLE001
                        self._logger.debug(
                            "Websocket task exited with error during close, ignoring"
                        )

        await self._close_owned_session()
        self._idle = True

    async def on_watchdog_timeout(self) -> None:
        """Close the websocket on watchdog timeout so it reconnects cleanly."""
        if self._ws is None or getattr(self._ws, "closed", True):
            self._logger.warning(
                "Watchdog timeout while websocket is disconnected. Idle: %s",
                self._idle,
            )
            return

        self._logger.warning(
            "Watchdog timeout - closing stale websocket connection to reconnect"
        )
        try:
            await self._ws.close()
        except Exception:  # noqa: BLE001
            self._logger.debug("Error closing stale WebSocket connection, ignoring")
