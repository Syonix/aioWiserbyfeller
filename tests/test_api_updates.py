"""aiowiserbyfeller Api firmware update tests."""

import pytest

from .conftest import BASE_URL, prepare_test_authenticated  # noqa: TID251


@pytest.mark.asyncio
async def test_async_trigger_updates_check(client_api_auth, mock_aioresponse):
    """Test async_trigger_updates_check."""
    response_json = {"status": "success", "data": {}}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/nubes/updates/check", "post", response_json
    )

    await client_api_auth.async_trigger_updates_check()


@pytest.mark.asyncio
async def test_async_get_updates_status(client_api_auth, mock_aioresponse):
    """Test async_get_updates_status."""
    response_json = {
        "status": "success",
        "data": {
            "update_in_progress": False,
            "installation_clearance": True,
            "last_result": {
                "start_time": "2020-08-19 14:05:33",
                "end_time": "2020-08-19 14:10:37",
                "status": "success",
                "message": None,
                "available_updates": [
                    {"firmwareId": "8692", "firmwareVersion": "4030303b"}
                ],
            },
        },
    }

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/nubes/updates/status", "get", response_json
    )

    actual = await client_api_auth.async_get_updates_status()

    assert actual == response_json["data"]


@pytest.mark.asyncio
async def test_async_get_updater_deployed(client_api_auth, mock_aioresponse):
    """Test async_get_updater_deployed."""
    data = [
        {
            "new": True,
            "error_status": "deployed",
            "version": "6.0.51-0",
            "FWVersion": "0x60051000",
            "FWID": "0x8694",
        }
    ]
    response_json = {"status": "success", "data": data}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/updater/deployed", "get", response_json
    )

    actual = await client_api_auth.async_get_updater_deployed()

    assert actual == data


@pytest.mark.asyncio
async def test_async_install_firmware(client_api_auth, mock_aioresponse):
    """Test async_install_firmware."""
    response_json = {"status": "success", "data": []}

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/updater/install",
        "post",
        response_json,
        {"FWIDs": ["0x8694", "0x0100"]},
    )

    actual = await client_api_auth.async_install_firmware(["0x8694", "0x0100"])

    assert actual == []


@pytest.mark.asyncio
async def test_async_get_updater_installing(client_api_auth, mock_aioresponse):
    """Test async_get_updater_installing."""
    response_json = {"status": "success", "data": [{"FWID": "0x0100"}]}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/updater/installing", "get", response_json
    )

    actual = await client_api_auth.async_get_updater_installing()

    assert actual == [{"FWID": "0x0100"}]


@pytest.mark.asyncio
async def test_async_get_updater_installed(client_api_auth, mock_aioresponse):
    """Test async_get_updater_installed."""
    data = [{"FWID": "0x8694", "FWVersion": "0x60049000", "version": "6.0.49-0"}]
    response_json = {"status": "success", "data": data}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/updater/installed", "get", response_json
    )

    actual = await client_api_auth.async_get_updater_installed()

    assert actual == data


@pytest.mark.asyncio
async def test_async_get_updates_channel(client_api_auth, mock_aioresponse):
    """Test async_get_updates_channel."""
    response_json = {"status": "success", "data": {"target_name": "PREVIEW"}}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/nubes/updates/channel", "get", response_json
    )

    assert await client_api_auth.async_get_updates_channel() == "PREVIEW"


@pytest.mark.asyncio
async def test_async_set_updates_channel(client_api_auth, mock_aioresponse):
    """Test async_set_updates_channel."""
    response_json = {"status": "success", "data": {"target_name": None}}

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/nubes/updates/channel",
        "post",
        response_json,
        {"target_name": None},
    )

    await client_api_auth.async_set_updates_channel(None)
