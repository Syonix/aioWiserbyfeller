"""aiowiserbyfeller Api class sensors tests."""

from datetime import datetime
import json
from pathlib import Path

import pytest

from aiowiserbyfeller import (
    Brightness,
    Co2,
    Hail,
    Humidity,
    Rain,
    Sensor,
    Temperature,
    Wind,
    Window,
)
from aiowiserbyfeller.const import SENSOR_TYPE_TEMPERATURE, UNIT_TEMPERATURE_CELSIUS
from aiowiserbyfeller.enum import BlinkPattern

from .conftest import BASE_URL, prepare_test_authenticated  # noqa: TID251


def validate_data(base: str, sensors: list[str]) -> list[dict]:
    """Provide data for test_validate_data_valid, ."""
    result = []

    for sensor in sensors:
        with Path(f"{base}/{sensor}.json").open("r", encoding="utf-8") as f:
            result.append(json.load(f))

    return result


def validate_data_valid() -> list[dict]:
    """Provide data for test_async_get_sensors and test_async_get_sensor."""
    return validate_data(
        "tests/data/sensors/valid",
        [
            "brightness_sensor",
            "brightness_sensor_with_history",
            "co2_sensor",
            "co2_sensor_with_history",
            "hail_sensor",
            "hail_sensor_with_history",
            "humidity_sensor",
            "humidity_sensor_with_history",
            "rain_sensor",
            "rain_sensor_with_history",
            "temperature_sensor",
            "temperature_sensor_with_history",
            "temperature_sensor_ntc",
            "wind_sensor",
            "wind_sensor_with_history",
            "window_sensor",
            "window_sensor_with_history",
        ],
    )


def validate_data_invalid() -> list[dict]:
    """Provide data for test_validate_data_invalid."""
    return validate_data("tests/data/sensors/wrong-unit", ["temperature_sensor"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("data", "expected_length"),
    [
        (validate_data_valid(), 17),
    ],
)
async def test_async_get_sensors(
    client_api_auth, mock_aioresponse, data, expected_length
):
    """Test async_get_sensors."""

    response_json = {"status": "success", "data": data}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/sensors", "get", response_json
    )

    actual = await client_api_auth.async_get_sensors()

    assert len(actual) == expected_length

    # Brightness
    assert isinstance(actual[0], Brightness)
    assert actual[0].value_brightness == 10

    # Brightness with history
    assert len(actual[1].history) == 3
    assert actual[1].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[1].history[1].value == 5

    # CO2
    assert isinstance(actual[2], Co2)
    assert actual[2].value_co2 == 800

    # CO2 with history
    assert len(actual[3].history) == 3
    assert actual[3].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[3].history[1].value == 800

    # Hail
    assert isinstance(actual[4], Hail)
    assert actual[4].value_hail is False

    # Hail with history
    assert len(actual[5].history) == 3
    assert actual[5].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[5].history[1].value is True

    # Humidity
    assert isinstance(actual[6], Humidity)
    assert actual[6].value_humidity == 55.0

    # Humidity with history
    assert len(actual[7].history) == 3
    assert actual[7].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[7].history[1].value == 55.0

    # Rain
    assert isinstance(actual[8], Rain)
    assert actual[8].value_rain is False

    # Rain with history
    assert len(actual[9].history) == 3
    assert actual[9].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[9].history[1].value is True

    # Temperature
    assert isinstance(actual[10], Temperature)
    assert isinstance(actual[10].id, int)
    assert actual[10].channel == 0
    assert isinstance(actual[10].value_temperature, float)
    assert actual[10].type == SENSOR_TYPE_TEMPERATURE

    # Temperature with history
    assert len(actual[11].history) == 3
    assert actual[11].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[11].unit == UNIT_TEMPERATURE_CELSIUS
    assert actual[11].sub_type == ""

    # Temperature with NTC sub type (thermostat input)
    assert isinstance(actual[12], Temperature)
    assert actual[12].sub_type == "ntc"
    assert actual[12].channel == 16

    # Wind
    assert isinstance(actual[13], Wind)
    assert actual[13].value_wind_speed == 10

    # Wind with history
    assert len(actual[14].history) == 3
    assert actual[14].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[14].history[1].value == 5

    # Window
    assert isinstance(actual[15], Window)
    assert actual[15].value_window is False

    # Window with history
    assert len(actual[16].history) == 3
    assert actual[16].history[1].time == datetime.fromisoformat(
        "2025-05-18T12:52:02+00:00"
    )
    assert actual[16].history[1].value is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("data", "expected_unit"),
    [
        (validate_data_valid()[10], UNIT_TEMPERATURE_CELSIUS),
        (validate_data_invalid()[0], "m/s"),
    ],
)
async def test_async_get_sensor(client_api_auth, mock_aioresponse, data, expected_unit):
    """Test async_get_sensor."""

    response_json = {"status": "success", "data": data}

    await prepare_test_authenticated(
        mock_aioresponse, f"{BASE_URL}/sensors/{data['id']}", "get", response_json
    )

    actual = await client_api_auth.async_get_sensor(data["id"])

    assert isinstance(actual, Sensor)
    assert isinstance(actual.id, int)
    assert actual.name == "Room Sensor (0002bc61_0)"
    assert actual.device == "0002bc61"
    assert actual.unit == expected_unit


@pytest.mark.asyncio
async def test_async_patch_sensor(client_api_auth, mock_aioresponse):
    """Test async_patch_sensor."""
    sensor_data = validate_data_valid()[10]  # temperature sensor
    request_json = {"name": "North facade"}
    patched_data = {**sensor_data, "name": "North facade"}
    response_json = {"status": "success", "data": patched_data}

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/sensors/{sensor_data['id']}",
        "patch",
        response_json,
        request_json,
    )

    actual = await client_api_auth.async_patch_sensor(sensor_data["id"], request_json)

    assert isinstance(actual, Temperature)
    assert actual.id == sensor_data["id"]
    assert actual.name == "North facade"


@pytest.mark.asyncio
async def test_async_find_sensors(client_api_auth, mock_aioresponse):
    """Test async_find_sensors."""
    request_json = {"on": True, "time": 2, "blink_pattern": "ramp", "color": "#505050"}
    response_json = {"status": "success", "data": request_json}

    await prepare_test_authenticated(
        mock_aioresponse,
        f"{BASE_URL}/sensors/findme",
        "put",
        response_json,
        request_json,
    )

    actual = await client_api_auth.async_find_sensors(
        True, 2, BlinkPattern.RAMP, "#505050"
    )

    assert actual == request_json


def test_sensor_metadata_properties(client_api_auth):
    """Test room, displayed_name, cardinal_direction, and weather_station_sensor."""
    sensor = Sensor(
        {
            "id": 7,
            "room": 3,
            "displayed_name": "South Facade Wind",
            "cardinal_direction": 180,
            "weather_station_sensor": True,
        },
        client_api_auth.auth,
    )
    assert sensor.room == 3
    assert sensor.displayed_name == "South Facade Wind"
    assert sensor.cardinal_direction == 180
    assert sensor.weather_station_sensor is True

    sensor_str_room = Sensor({"id": 8, "room": "Living Room"}, client_api_auth.auth)
    assert sensor_str_room.room == "Living Room"

    sensor_empty = Sensor({"id": 9}, client_api_auth.auth)
    assert sensor_empty.room is None
    assert sensor_empty.displayed_name is None
    assert sensor_empty.cardinal_direction is None
    assert sensor_empty.weather_station_sensor is None
