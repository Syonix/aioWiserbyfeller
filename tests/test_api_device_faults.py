"""aiowiserbyfeller Api device fault tests."""

import pytest

from .conftest import BASE_URL, prepare_test_authenticated  # noqa: TID251

FAULTS = [
    {
        "time": "2026-11-10 20:41:12",
        "topic": "devices",
        "id": "00030999",
        "faults": [{"output": 0, "code": "sensor_error"}],
    }
]


@pytest.mark.asyncio
async def test_async_get_devices_faults(client_api_auth, mock_aioresponse):
    """Test async_get_devices_faults."""
    response_json = {"status": "success", "data": FAULTS}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/devices/faults", "get", response_json
    )

    assert await client_api_auth.async_get_devices_faults() == FAULTS


@pytest.mark.asyncio
async def test_async_get_device_faults(client_api_auth, mock_aioresponse):
    """Test async_get_device_faults."""
    response_json = {"status": "success", "data": FAULTS}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/devices/00030999/faults", "get", response_json
    )

    assert await client_api_auth.async_get_device_faults("00030999") == FAULTS


@pytest.mark.asyncio
async def test_async_delete_devices_faults(client_api_auth, mock_aioresponse):
    """Test async_delete_devices_faults."""
    response_json = {"status": "success", "data": {"deleted": 3}}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/devices/faults", "delete", response_json
    )

    assert await client_api_auth.async_delete_devices_faults() == 3


@pytest.mark.asyncio
async def test_async_delete_device_faults(client_api_auth, mock_aioresponse):
    """Test async_delete_device_faults."""
    response_json = {"status": "success", "data": {"deleted": 1}}

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/devices/00030999/faults",
        "delete",
        response_json,
    )

    assert await client_api_auth.async_delete_device_faults("00030999") == 1
