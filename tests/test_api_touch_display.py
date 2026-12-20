"""aiowiserbyfeller Api touch display config tests."""

import pytest

from .conftest import BASE_URL, prepare_test_authenticated  # noqa: TID251

TOUCH_DISPLAY = {
    "backlight_brightness": 80,
    "backlight_timeout": 300,
    "yellow_co2_warn_level": 1000,
    "red_co2_warn_level": 2000,
    "touch_lock": False,
    "co2_wakeup": False,
}


@pytest.mark.asyncio
async def test_async_get_device_touch_display_config(client_api_auth, mock_aioresponse):
    """Test async_get_device_touch_display_config."""
    response_json = {"status": "success", "data": TOUCH_DISPLAY}

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/devices/config/4294976294/touch_display",
        "get",
        response_json,
    )

    actual = await client_api_auth.async_get_device_touch_display_config("4294976294")

    assert actual == TOUCH_DISPLAY


@pytest.mark.asyncio
async def test_async_set_device_touch_display_config(client_api_auth, mock_aioresponse):
    """Test async_set_device_touch_display_config."""
    response_json = {
        "status": "success",
        "data": {**TOUCH_DISPLAY, "touch_lock": True},
    }

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/devices/config/4294976294/touch_display",
        "patch",
        response_json,
        {"touch_lock": True},
    )

    actual = await client_api_auth.async_set_device_touch_display_config(
        "4294976294", {"touch_lock": True}
    )

    assert actual["touch_lock"] is True
