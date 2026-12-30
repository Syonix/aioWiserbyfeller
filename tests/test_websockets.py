"""aiowiserbyfeller websocket tests."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, Mock, patch

import aiohttp
import pytest

from aiowiserbyfeller import Websocket, WebsocketWatchdog
from aiowiserbyfeller.websocket.websocket import (
    DEFAULT_BACKOFF_MAX,
    DEFAULT_HEARTBEAT,
    DEFAULT_MAX_ERRORS,
)


def _make_text_msg(text: str) -> Mock:
    """Create a mock aiohttp TEXT WSMessage."""
    msg = Mock()
    msg.type = aiohttp.WSMsgType.TEXT
    msg.data = text
    return msg


def _make_ws_msg(msg_type: aiohttp.WSMsgType) -> Mock:
    """Create a mock aiohttp WSMessage of the given type."""
    msg = Mock()
    msg.type = msg_type
    msg.data = None
    return msg


def _make_ws_context(messages, *, closed: bool = False, exception=None):
    """Build an async context manager yielding a mock aiohttp websocket."""
    mock_ws = MagicMock()
    mock_ws.closed = closed
    mock_ws.close = AsyncMock()
    mock_ws.ping = AsyncMock()
    mock_ws.exception = Mock(return_value=exception)

    async def _aiter():
        for msg in messages:
            if isinstance(msg, BaseException):
                raise msg
            yield msg

    mock_ws.__aiter__ = lambda _self=None: _aiter()

    ctx = MagicMock()
    ctx.__aenter__ = AsyncMock(return_value=mock_ws)
    ctx.__aexit__ = AsyncMock(return_value=False)
    return ctx, mock_ws


def _make_session(contexts):
    """Build a mock aiohttp ClientSession whose ws_connect returns contexts in order."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.closed = False
    session.close = AsyncMock()
    if isinstance(contexts, list):
        session.ws_connect = Mock(side_effect=contexts)
    else:
        session.ws_connect = Mock(return_value=contexts)
    return session


@pytest.mark.asyncio
async def test_watchdog_triggers_action(test_logger):
    """Test that the watchdog triggers after a timeout."""
    action = AsyncMock()
    watchdog = WebsocketWatchdog(logger=test_logger, action=action, timeout_seconds=0.1)

    await watchdog.trigger()
    await asyncio.sleep(0.2)

    action.assert_called_once()


@pytest.mark.asyncio
async def test_watchdog_cancel_prevents_expiration(test_logger):
    """Test that cancelling the watchdog works."""
    called = []

    async def dummy_action():
        called.append("expired")

    watchdog = WebsocketWatchdog(
        logger=test_logger, action=dummy_action, timeout_seconds=0.1
    )
    await watchdog.trigger()
    watchdog.cancel()

    await asyncio.sleep(0.2)
    assert not called


@pytest.mark.asyncio
async def test_watchdog_trigger_cancels_previous(test_logger):
    """Test that watchdog cancels previous timeouts when triggered."""
    action = AsyncMock()
    watchdog = WebsocketWatchdog(logger=test_logger, action=action, timeout_seconds=0.5)

    await watchdog.trigger()
    first_timer = watchdog._timer_task  # noqa: SLF001

    await asyncio.sleep(0.1)
    await watchdog.trigger()
    second_timer = watchdog._timer_task  # noqa: SLF001

    assert first_timer.cancelled(), "First timer should be cancelled"
    assert second_timer is not None
    assert first_timer is not second_timer


@pytest.mark.asyncio
async def test_on_message_triggers_subscribers_and_resets_errcount():
    """Test that a valid message triggers subscribers and resets _errcount."""
    ws = Websocket("host", "token")
    ws._errcount = 5  # noqa: SLF001
    ws._watchdog = AsyncMock()  # noqa: SLF001

    sync_cb = Mock()
    async_cb = AsyncMock()

    ws.subscribe(sync_cb)
    ws.async_subscribe(async_cb)

    await ws.on_message('{"status": "ok"}')

    sync_cb.assert_called_once_with({"status": "ok"})
    async_cb.assert_awaited_once_with({"status": "ok"})
    assert ws._errcount == 0  # noqa: SLF001


@pytest.mark.asyncio
async def test_on_message_malformed_json_is_ignored(test_logger):
    """Test that malformed JSON logs a warning and does not crash or notify."""
    ws = Websocket("host", "token", logger=test_logger)
    ws._errcount = 3  # noqa: SLF001
    ws._watchdog = AsyncMock()  # noqa: SLF001

    sync_cb = Mock()
    ws.subscribe(sync_cb)

    with patch.object(ws._logger, "warning") as mock_warn:  # noqa: SLF001
        await ws.on_message("{not valid json")

    mock_warn.assert_called_once()
    sync_cb.assert_not_called()
    assert ws._errcount == 3  # noqa: SLF001


@pytest.mark.asyncio
async def test_on_message_isolates_subscriber_exceptions(test_logger):
    """Test that an exception in one subscriber does not block the others."""
    ws = Websocket("host", "token", logger=test_logger)
    ws._watchdog = AsyncMock()  # noqa: SLF001

    bad_sync = Mock(side_effect=RuntimeError("sync boom"))
    good_sync = Mock()
    bad_async = AsyncMock(side_effect=RuntimeError("async boom"))
    good_async = AsyncMock()

    ws.subscribe(bad_sync)
    ws.subscribe(good_sync)
    ws.async_subscribe(bad_async)
    ws.async_subscribe(good_async)

    with patch.object(ws._logger, "exception") as mock_exc:  # noqa: SLF001
        await ws.on_message('{"event": "test"}')

    bad_sync.assert_called_once_with({"event": "test"})
    good_sync.assert_called_once_with({"event": "test"})
    bad_async.assert_awaited_once_with({"event": "test"})
    good_async.assert_awaited_once_with({"event": "test"})
    assert mock_exc.call_count == 2


def test_on_error_cancels_watchdog():
    """Test that an error cancels the watchdog."""
    ws = Websocket("host", "token")
    ws._watchdog = Mock()  # noqa: SLF001

    with pytest.raises(Exception):  # noqa: B017
        ws.on_error(Exception("fail"))

    ws._watchdog.cancel.assert_called_once()  # noqa: SLF001


@pytest.mark.asyncio
async def test_connect_uses_injected_session_and_does_not_close_it(test_logger):
    """Test session= injection connects with Bearer header and leaves session open."""
    ctx, _mock_ws = _make_ws_context([_make_text_msg('{"status": "ok"}')])
    session = _make_session(ctx)

    ws = Websocket("example.local", "secret-token", logger=test_logger, session=session)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    received = []

    async def on_data(data):
        received.append(data)
        ws._closing = True  # noqa: SLF001

    ws.async_subscribe(on_data)

    await ws.connect()

    session.ws_connect.assert_called_once_with(
        "ws://example.local/api",
        headers={"Authorization": "Bearer secret-token"},
        heartbeat=DEFAULT_HEARTBEAT,
    )
    assert received == [{"status": "ok"}]
    assert ws.is_idle() is True

    await ws.async_close()
    session.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_connect_creates_and_closes_owned_session(test_logger):
    """Test that omitting session creates an owned ClientSession and closes it."""
    ctx, _mock_ws = _make_ws_context([_make_text_msg('{"status": "ok"}')])
    owned_session = _make_session(ctx)

    ws = Websocket("example.local", "secret-token", logger=test_logger)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    async def stop_after_first(_data):
        ws._closing = True  # noqa: SLF001

    ws.async_subscribe(stop_after_first)

    with patch(
        "aiowiserbyfeller.websocket.websocket.aiohttp.ClientSession",
        return_value=owned_session,
    ) as mock_session_cls:
        await ws.connect()

    mock_session_cls.assert_called_once_with()
    owned_session.close.assert_awaited_once()
    assert ws._owned_session is None  # noqa: SLF001
    assert ws.is_idle() is True


@pytest.mark.asyncio
async def test_connect_handles_close_frame_and_reconnects_with_backoff(test_logger):
    """Test exponential backoff and _errcount reset across reconnects."""
    first_ctx, _ = _make_ws_context([_make_ws_msg(aiohttp.WSMsgType.CLOSE)])
    second_ctx, _ = _make_ws_context([_make_ws_msg(aiohttp.WSMsgType.CLOSED)])
    third_ctx, _ = _make_ws_context([_make_text_msg('{"status": "recovered"}')])
    session = _make_session([first_ctx, second_ctx, third_ctx])

    ws = Websocket("host", "token", logger=test_logger, session=session)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    observed_errcounts = []

    async def on_data(data):
        observed_errcounts.append((data, ws._errcount))  # noqa: SLF001
        ws._closing = True  # noqa: SLF001

    ws.async_subscribe(on_data)

    sleep_delays = []

    async def fake_sleep(delay):
        sleep_delays.append(delay)

    with (
        patch(
            "aiowiserbyfeller.websocket.websocket.asyncio.sleep",
            side_effect=fake_sleep,
        ),
        patch(
            "aiowiserbyfeller.websocket.websocket.random.uniform",
            return_value=1.0,
        ),
    ):
        await ws.connect()

    assert session.ws_connect.call_count == 3
    assert sleep_delays == [1.0, 2.0]
    assert observed_errcounts == [({"status": "recovered"}, 0)]
    assert ws.is_idle() is True


@pytest.mark.asyncio
async def test_connect_handles_client_error_and_stops_after_max_failures(test_logger):
    """Test that connect retries on ClientError and stops after DEFAULT_MAX_ERRORS."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.closed = False
    session.close = AsyncMock()
    session.ws_connect = Mock(side_effect=aiohttp.ClientConnectionError("refused"))

    ws = Websocket("host", "token", logger=test_logger, session=session)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    sleep_mock = AsyncMock()
    with (
        patch("aiowiserbyfeller.websocket.websocket.asyncio.sleep", sleep_mock),
        patch.object(ws._logger, "error") as mock_log_error,  # noqa: SLF001
    ):
        await ws.connect()

    mock_log_error.assert_called_once()
    assert ws._errcount == DEFAULT_MAX_ERRORS + 1  # noqa: SLF001
    assert sleep_mock.await_count == DEFAULT_MAX_ERRORS
    assert ws.is_idle() is True


@pytest.mark.asyncio
async def test_connect_sets_idle_true_on_value_error(test_logger):
    """Test that _idle returns to True when connect exits on ValueError."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.closed = False
    session.ws_connect = Mock(side_effect=ValueError("bad url"))

    ws = Websocket("host", "token", logger=test_logger, session=session)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    with patch.object(ws, "on_error") as mock_on_error:
        await ws.connect()

    mock_on_error.assert_called_once()
    assert ws.is_idle() is True


@pytest.mark.asyncio
async def test_connect_handles_error_frame(test_logger):
    """Test that ERROR WS frames trigger reconnect logic."""
    err_ctx, _ = _make_ws_context(
        [_make_ws_msg(aiohttp.WSMsgType.ERROR)],
        exception=RuntimeError("socket reset"),
    )
    ok_ctx, _ = _make_ws_context([_make_text_msg('{"ok": true}')])
    session = _make_session([err_ctx, ok_ctx])

    ws = Websocket("host", "token", logger=test_logger, session=session)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    async def stop(_data):
        ws._closing = True  # noqa: SLF001

    ws.async_subscribe(stop)

    with patch("aiowiserbyfeller.websocket.websocket.asyncio.sleep", AsyncMock()):
        await ws.connect()

    assert session.ws_connect.call_count == 2
    assert ws._errcount == 0  # noqa: SLF001


@pytest.mark.asyncio
async def test_on_watchdog_timeout_logs_when_disconnected(test_logger):
    """Test that watchdog timeouts are logged when disconnected."""
    ws = Websocket("host", "token", logger=test_logger)
    ws._idle = True  # noqa: SLF001

    with patch.object(ws._logger, "warning") as mock_warn:  # noqa: SLF001
        await ws.on_watchdog_timeout()
        mock_warn.assert_called_once()
        assert "Watchdog timeout" in mock_warn.call_args[0][0]


@pytest.mark.asyncio
async def test_on_watchdog_timeout_closes_active_connection(test_logger):
    """Test that watchdog timeout closes an open websocket to trigger reconnect."""
    ws = Websocket("host", "token", logger=test_logger)
    mock_ws = MagicMock()
    mock_ws.closed = False
    mock_ws.close = AsyncMock()
    ws._ws = mock_ws  # noqa: SLF001
    ws._watchdog = AsyncMock()  # noqa: SLF001

    await ws.on_watchdog_timeout()

    mock_ws.close.assert_awaited_once()
    ws._watchdog.trigger.assert_not_awaited()  # noqa: SLF001


@pytest.mark.asyncio
async def test_on_watchdog_timeout_ignores_close_error(test_logger):
    """Test that watchdog timeout swallows errors raised by ws.close()."""
    ws = Websocket("host", "token", logger=test_logger)
    mock_ws = MagicMock()
    mock_ws.closed = False
    mock_ws.close = AsyncMock(side_effect=RuntimeError("close boom"))
    ws._ws = mock_ws  # noqa: SLF001

    await ws.on_watchdog_timeout()

    mock_ws.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_connect_passes_custom_heartbeat(test_logger):
    """Test that custom heartbeat parameter is passed through to ws_connect."""
    ctx, _mock_ws = _make_ws_context([_make_text_msg('{"status": "ok"}')])
    session = _make_session(ctx)

    ws = Websocket(
        "example.local",
        "secret-token",
        logger=test_logger,
        session=session,
        heartbeat=30.0,
    )
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    async def stop(_data):
        ws._closing = True  # noqa: SLF001

    ws.async_subscribe(stop)
    await ws.connect()

    session.ws_connect.assert_called_once_with(
        "ws://example.local/api",
        headers={"Authorization": "Bearer secret-token"},
        heartbeat=30.0,
    )


@pytest.mark.asyncio
async def test_watchdog_schedule_expire_cancels_prior_and_logs_error(test_logger):
    """Test _schedule_expire cancels unfinished prior task and logs errors."""
    started = asyncio.Event()
    gate = asyncio.Event()

    async def slow_action():
        started.set()
        await gate.wait()

    watchdog = WebsocketWatchdog(
        logger=test_logger, action=slow_action, timeout_seconds=1.0
    )
    watchdog._schedule_expire()  # noqa: SLF001
    first_task = watchdog._expire_task  # noqa: SLF001
    await started.wait()

    watchdog._schedule_expire()  # noqa: SLF001
    second_task = watchdog._expire_task  # noqa: SLF001
    assert first_task is not None
    assert second_task is not None
    assert second_task is not first_task

    gate.set()
    await second_task
    assert first_task.cancelled()

    async def failing_action():
        raise RuntimeError("watchdog boom")

    watchdog._action = failing_action  # noqa: SLF001
    with patch.object(test_logger, "error") as mock_error:
        watchdog._schedule_expire()  # noqa: SLF001
        assert watchdog._expire_task is not None  # noqa: SLF001
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    mock_error.assert_called_once()
    assert watchdog._expire_task is None  # noqa: SLF001


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", ["null", "[]", "[1, 2]", "123", '"hello"', "true"])
async def test_on_message_non_dict_json_is_ignored(test_logger, payload):
    """Test non-object JSON payloads are ignored without resetting _errcount."""
    ws = Websocket("host", "token", logger=test_logger)
    ws._errcount = 4  # noqa: SLF001
    ws._watchdog = AsyncMock()  # noqa: SLF001

    sync_cb = Mock()
    async_cb = AsyncMock()
    ws.subscribe(sync_cb)
    ws.async_subscribe(async_cb)

    with patch.object(ws._logger, "warning") as mock_warn:  # noqa: SLF001
        await ws.on_message(payload)

    mock_warn.assert_called_once()
    sync_cb.assert_not_called()
    async_cb.assert_not_awaited()
    ws._watchdog.trigger.assert_not_awaited()  # noqa: SLF001
    assert ws._errcount == 4  # noqa: SLF001


@pytest.mark.asyncio
async def test_connect_max_errors_none_uses_bounded_backoff_with_jitter(test_logger):
    """Test max_errors=None retries past DEFAULT_MAX_ERRORS with bounded jitter."""
    attempts_before_stop = DEFAULT_MAX_ERRORS + 5
    session = MagicMock(spec=aiohttp.ClientSession)
    session.closed = False
    session.close = AsyncMock()
    session.ws_connect = Mock(side_effect=aiohttp.ClientConnectionError("offline"))

    ws = Websocket(
        "host",
        "token",
        logger=test_logger,
        session=session,
        max_errors=None,
    )
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    delays: list[float] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(delay)
        if len(delays) >= attempts_before_stop:
            ws._closing = True  # noqa: SLF001

    with (
        patch(
            "aiowiserbyfeller.websocket.websocket.asyncio.sleep",
            side_effect=fake_sleep,
        ),
        patch(
            "aiowiserbyfeller.websocket.websocket.random.uniform",
            return_value=0.75,
        ),
    ):
        await ws.connect()

    assert len(delays) == attempts_before_stop
    assert session.ws_connect.call_count == attempts_before_stop
    assert all(0 < delay <= DEFAULT_BACKOFF_MAX * 0.75 for delay in delays)
    assert delays[-1] == DEFAULT_BACKOFF_MAX * 0.75
    assert ws.is_idle() is True


@pytest.mark.asyncio
async def test_init_and_async_close_race_and_restart(test_logger):
    """Test init() resets _closing, handles immediate close, and logs task errors."""
    session = MagicMock(spec=aiohttp.ClientSession)
    session.closed = False
    session.close = AsyncMock()
    session.ws_connect = Mock()

    ws = Websocket("host", "token", logger=test_logger, session=session)
    ws._watchdog = AsyncMock()  # noqa: SLF001
    ws._watchdog.cancel = Mock()  # noqa: SLF001

    # Immediate async_close() after init() prevents connect() from dialing.
    task = ws.init()
    await ws.async_close()
    assert task.done()
    session.ws_connect.assert_not_called()
    assert ws._closing is True  # noqa: SLF001

    # Calling connect() while _closing is True returns immediately.
    await ws.connect()
    session.ws_connect.assert_not_called()

    # Calling init() again resets _closing and starts a new task.
    ctx, _mock_ws = _make_ws_context([_make_text_msg('{"ok": true}')])
    session.ws_connect = Mock(return_value=ctx)
    received = asyncio.Event()

    async def stop(_data):
        received.set()
        ws._closing = True  # noqa: SLF001

    ws.async_subscribe(stop)
    restarted = ws.init()
    assert ws._closing is False  # noqa: SLF001
    await asyncio.wait_for(received.wait(), timeout=2.0)
    await restarted
    assert ws.is_idle() is True

    # Done callback logs unexpected task exceptions.
    async def boom():
        raise RuntimeError("task boom")

    with (
        patch.object(ws, "connect", side_effect=boom),
        patch.object(test_logger, "error") as mock_error,
    ):
        failing_task = ws.init()
        with pytest.raises(RuntimeError, match="task boom"):
            await failing_task
        await asyncio.sleep(0)

    mock_error.assert_called_once()


def test_is_idle_returns_idle_state():
    """Test that is_idle() reflects the internal idle state."""
    ws = Websocket("host", "token")
    assert ws.is_idle() is True
    ws._idle = False  # noqa: SLF001
    assert ws.is_idle() is False


def test_reset_error_count_resets_to_zero():
    """Test that reset_error_count() resets _errcount to zero."""
    ws = Websocket("host", "token")
    ws._errcount = 7  # noqa: SLF001
    ws.reset_error_count()
    assert ws._errcount == 0  # noqa: SLF001


@pytest.mark.asyncio
async def test_async_close_closes_ws_cancels_task_and_closes_owned_session():
    """Test that async_close() cancels _task, closes _ws, and closes owned session."""
    started = asyncio.Event()
    ws = Websocket("host", "token")
    ws._watchdog = Mock()  # noqa: SLF001

    mock_ws_conn = AsyncMock()
    owned_session = MagicMock(spec=aiohttp.ClientSession)
    owned_session.closed = False
    owned_session.close = AsyncMock()

    async def sleeper():
        started.set()
        await asyncio.sleep(60)

    ws._ws = mock_ws_conn  # noqa: SLF001
    ws._owned_session = owned_session  # noqa: SLF001
    ws._idle = False  # noqa: SLF001
    task = asyncio.create_task(sleeper())
    ws._task = task  # noqa: SLF001
    await started.wait()

    await ws.async_close()

    mock_ws_conn.close.assert_awaited_once()
    owned_session.close.assert_awaited_once()
    assert task.cancelled()
    assert ws._ws is None  # noqa: SLF001
    assert ws._task is None  # noqa: SLF001
    assert ws._owned_session is None  # noqa: SLF001
    assert ws.is_idle() is True
    ws._watchdog.cancel.assert_called_once()  # noqa: SLF001


@pytest.mark.asyncio
async def test_async_close_does_not_close_injected_session():
    """Test that async_close() never closes a caller-injected session."""
    injected_session = MagicMock(spec=aiohttp.ClientSession)
    injected_session.closed = False
    injected_session.close = AsyncMock()

    ws = Websocket("host", "token", session=injected_session)
    ws._watchdog = Mock()  # noqa: SLF001

    await ws.async_close()

    injected_session.close.assert_not_awaited()
    ws._watchdog.cancel.assert_called_once()  # noqa: SLF001


@pytest.mark.asyncio
async def test_async_close_when_already_closed():
    """Test that async_close() is safe to call when no connection exists."""
    ws = Websocket("host", "token")
    ws._watchdog = Mock()  # noqa: SLF001

    await ws.async_close()

    ws._watchdog.cancel.assert_called_once()  # noqa: SLF001


@pytest.mark.asyncio
async def test_async_close_swallows_close_exception():
    """Test that async_close() ignores exceptions raised by ws.close()."""
    ws = Websocket("host", "token")
    mock_ws_conn = AsyncMock()
    mock_ws_conn.close.side_effect = Exception("boom")
    ws._ws = mock_ws_conn  # noqa: SLF001
    ws._watchdog = Mock()  # noqa: SLF001

    await ws.async_close()

    assert ws._ws is None  # noqa: SLF001
    ws._watchdog.cancel.assert_called_once()  # noqa: SLF001


@patch("aiowiserbyfeller.websocket.websocket.asyncio.create_task")
def test_websocket_init_starts_connection(mock_create_task, test_logger):
    """Test that init() starts a connection task and stores it on _task."""
    fake_task = Mock()
    fake_task.done.return_value = False
    mock_create_task.return_value = fake_task

    ws = Websocket("host", "token", logger=test_logger)
    result = ws.init()
    mock_create_task.assert_called_once()
    assert ws._task is fake_task  # noqa: SLF001
    assert result is fake_task
    mock_create_task.call_args[0][0].close()

    # Calling init() again while running does not spawn a duplicate task.
    second_result = ws.init()
    mock_create_task.assert_called_once()
    assert second_result is fake_task
