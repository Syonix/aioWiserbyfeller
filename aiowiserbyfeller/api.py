"""Wrapper for Wiser by Feller API."""

from __future__ import annotations

from .auth import Auth
from .button import Button
from .const import (
    HTTP_METHOD_DELETE,
    HTTP_METHOD_GET,
    HTTP_METHOD_PATCH,
    HTTP_METHOD_POST,
    HTTP_METHOD_PUT,
    LOAD_SUBTYPE_DALI_RGB,
    LOAD_SUBTYPE_DALI_TW,
    LOAD_SUBTYPE_NONE,
    LOAD_TYPE_DALI,
    LOAD_TYPE_DIM,
    LOAD_TYPE_HVAC,
    LOAD_TYPE_MOTOR,
    LOAD_TYPE_ONOFF,
    SENSOR_TYPE_BRIGHTNESS,
    SENSOR_TYPE_CO2,
    SENSOR_TYPE_HAIL,
    SENSOR_TYPE_HUMIDITY,
    SENSOR_TYPE_RAIN,
    SENSOR_TYPE_TEMPERATURE,
    SENSOR_TYPE_WIND,
    SENSOR_TYPE_WINDOW,
)
from .device import Device
from .enum import BlinkPattern
from .errors import NoButtonPressed, UnsuccessfulRequest
from .group_ctrl import GroupCtrl
from .hvac import HvacGroup
from .job import Job
from .load import Dali, DaliRgbw, DaliTw, Dim, Hvac, Load, Motor, OnOff
from .scene import Scene
from .scheduler import Scheduler
from .sensor import (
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
from .smart_button import SmartButton
from .system import SystemCondition, SystemFlag
from .time import NtpConfig
from .timer import Timer
from .util import validate_str
from .westgroup import WestGroup


class WiserByFellerAPI:
    """Class to communicate with the Feller Wiser µGateway API.

    More details regarding specific payloads are documented on https://feller-ag.github.io/wiser-api/
    """

    # pylint: disable=too-many-public-methods

    def __init__(self, auth: Auth):
        """Initialize an api object."""
        self.auth = auth

    # -- Device Info ---------------------------------------------------

    async def async_get_info(self) -> dict:
        """Get important information about components of the µGateway device.

        Version strings have the full format MAJOR.MINOR.PATCH or shorter.
        MAJOR, MINOR and PATCH are integers without leading zeros and each strictly increasing with time.
        """
        return await self.auth.request(HTTP_METHOD_GET, "info", require_token=False)

    async def async_get_info_debug(self) -> dict:
        """Get detailed information for testing and debugging a µGateway device.

        Version strings have the full format MAJOR.MINOR.PATCH or shorter.
        MAJOR, MINOR and PATCH are integers without leading zeros and each strictly increasing with time.
        Git hashes are shortened to first few digits, and end with -dirty if the build includes uncommitted changes.
        Time strings are in ISO 8601 format YYYY-MM-DDThh:mm:ss.
        """
        return await self.auth.request(
            HTTP_METHOD_GET, "info/debug", require_token=False
        )

    # -- Time ----------------------------------------------------------

    async def async_get_time_now(self) -> dict:
        """Get the current system time of the device and the uptime since last startup.

        System time strings are in ISO 8601 format YYYY-MM-DDThh:mm:ss.
        """
        return await self.auth.request(HTTP_METHOD_GET, "time/now")

    async def async_set_time_now(self, utc: str) -> dict:
        """Set the current system time of the device.

        System time strings are in ISO 8601 format YYYY-MM-DDThh:mm:ss.
        The value of uptime is read-only!
        """
        data = {"utc": utc}
        return await self.auth.request(HTTP_METHOD_PUT, "time/now", json=data)

    async def async_get_time_ntp_config(self) -> NtpConfig:
        """Read the current NTP configuration."""
        data = await self.auth.request(HTTP_METHOD_GET, "time/ntpconfig")
        return NtpConfig(data, self.auth)

    async def async_set_time_ntp_config(self, interval: int, urls: list) -> NtpConfig:
        """Set a new NTP configuration.

        The existing urls-array is replaced by the new one!
        If a URL in the new array occurs more than once then all copies after the first will be removed.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, "time/ntpconfig", json={"interval": interval, "urls": urls}
        )
        return NtpConfig(data, self.auth)

    async def async_patch_time_ntp_config(self, data: dict) -> NtpConfig:
        """Set a new interval and/or prepend new entries to the URLs array.

        If a URL in the new array occurs more than once then all copies after the first will be removed.
        """

        data = await self.auth.request(HTTP_METHOD_PATCH, "time/ntpconfig", json=data)
        return NtpConfig(data, self.auth)

    async def async_get_time_gps_config(self) -> dict:
        """Read the current GPS configuration and the last received GPS data.

        Requires µGateway 6.0.49+.
        """
        return await self.auth.request(HTTP_METHOD_GET, "time/gpsconfig")

    async def async_set_time_gps_config(self, config: dict) -> dict:
        """Enable or disable GPS time as the system time source.

        Expects ``{"enabled": bool}``. Requires µGateway 6.0.49+.
        """
        return await self.auth.request(HTTP_METHOD_PUT, "time/gpsconfig", json=config)

    async def async_patch_time_gps_config(self, patch: dict) -> dict:
        """Patch the GPS time configuration (same behavior as PUT).

        Expects ``{"enabled": bool}``. Requires µGateway 6.0.49+.
        """
        return await self.auth.request(HTTP_METHOD_PATCH, "time/gpsconfig", json=patch)

    async def async_get_time_sun_info(self) -> dict:
        """Get current sun information.

        The current implementation assumes that you are at the center of Switzerland!
        """
        return await self.auth.request(HTTP_METHOD_GET, "time/suninfo")

    async def async_get_time_sun_info_date(self, date: str) -> dict:
        """Calculate the sunrise and sunset times of today.

        Calculate the sunrise and sunset times on a specific date.
        The current implementation assumes that you are at the center of Switzerland!
        The date string is formatted in ISO 8601 format YYYY-mm-dd.
        """
        return await self.auth.request(HTTP_METHOD_GET, f"time/suninfo/{date}")

    # -- Network -------------------------------------------------------

    async def async_get_net_scan(self) -> list:
        """Return connectable WLAN routers in range.

        Scan the wireless environment for connectible WLAN access-points in range.
        Each scan will take approximately 5 seconds!
        The response is an array of objects, each with ssid, bssid, sec, channel and rssi.
        """
        return await self.auth.request(HTTP_METHOD_GET, "net/scan")

    async def async_get_net_mdns(self) -> list:
        """Get all hosts of all service types that were discovered since last reboot.

        In access-point mode the hostname, IP address and port of the µGateway itself
        can be found under http, lisa and zapp.
        """
        return await self.auth.request(HTTP_METHOD_GET, "net/mdns")

    async def async_broadcast_net_mdns(self, service: str) -> list:
        """Broadcast a MDNS Service Discovery to the connected WLAN to discover new service hosts.

        Then get all hosts of all service types that were discovered since last reboot.
        In access-point mode the hostname, IP address and port of the µGateway itself
        can be found under http, lisa and zapp.
        """

        validate_str(
            service,
            ["http", "lisa", "zapp"],
            error_message="Invalid mdns service value",
        )

        return await self.auth.request(
            HTTP_METHOD_POST, "net/mdns", json={"service": service}
        )

    async def async_get_net_wlans(self) -> list[dict]:
        """Get an array of all stored WLAN configurations."""
        return await self.auth.request(HTTP_METHOD_GET, "net/wlans")

    async def async_get_create_wlan_config(
        self, ssid: str, sec: str, password: str
    ) -> dict:
        """Create a new WLAN configuration.

        A configuration must have at least a non-empty ssid or bssid.
        The password must be missing or empty if sec is missing or OPEN.
        For all other values of sec a valid password must be set.
        """
        config = {"ssid": ssid, "sec": sec, "password": password}
        return await self.auth.request(HTTP_METHOD_POST, "net/wlans", json=config)

    async def async_delete_wlan_configs(self):
        """Delete all WLAN configurations.

        During next reboot the order list of Current State will be cleared
        and the µGateway starts in access-point mode!
        """
        return await self.auth.request(HTTP_METHOD_DELETE, "net/wlans")

    async def async_get_net_wlan(self, wlan_id: int) -> dict:
        """Get one WLAN configuration with all its properties."""
        return await self.auth.request(HTTP_METHOD_GET, f"net/wlans/{wlan_id}")

    async def async_replace_net_wlan_config(self, config_id: int, config: dict) -> dict:
        """Replace an existing WLAN configuration with a completely new one.

        The new values may be empty strings.
        Missing properties are set to default values.
        The new WLAN configuration has the same limitations as explained in section POST /wlans.
        """
        return await self.auth.request(
            HTTP_METHOD_PUT, f"net/wlans/{config_id}", json=config
        )

    async def async_update_net_wlan(self, config_id: int, config: dict) -> dict:
        """Patch some new values into an existing WLAN configuration.

        The new values may be empty strings.
        The resulting WLAN configuration has the same limitations as explained in section POST /wlans.
        """
        return await self.auth.request(
            HTTP_METHOD_PATCH, f"net/wlans/{config_id}", json=config
        )

    async def async_delete_net_wlan(self, config_id: int) -> dict:
        """Delete a WLAN configuration.

        The response contains the deleted WLAN configuration.
        """
        return await self.auth.request(HTTP_METHOD_DELETE, f"net/wlans/{config_id}")

    async def async_get_net_state(self) -> dict:
        """Read the current network state."""
        return await self.auth.request(HTTP_METHOD_GET, "net/state")

    async def async_set_net_state(self, state: dict) -> dict:
        """Set a new network state.

        If an optional key is missing then its value is reset to default.
        The existing order array is replaced by the new one.
        If an id in the new order array occurs more than once then all copies after the first will be removed.
        Attention: The property https is for future use, do not change it!
        """
        return await self.auth.request(HTTP_METHOD_PUT, "net/state", json=state)

    async def async_update_net_state(self, state: dict) -> dict:
        """Change values in the network state.

        If an optional key is missing then its value stays unchanged.
        The existing order array is appended at the end of the new one to build a combined array.
        If an id in the combined order array occurs more than once then all copies after the first will be removed.
        Attention: The property https is for future use, do not change it!
        """
        return await self.auth.request(HTTP_METHOD_PATCH, "net/state", json=state)

    async def async_get_net_rssi(self) -> int:
        """Return the current RSSI in dBm.

        This read-only service returns the Received Signal Strength Indication of the µGateway device.
        An RSSI from -1 to -49 means good and from -50 to -69 the link quality is ok.
        An RSSI beyond -70 may lead to delayed responses or even WLAN disassociation!
        Warning: It is only possible to get the RSSI in router mode, alias station mode!
        Getting the RSSI in access-point mode will raise an error.
        """
        data = await self.auth.request(HTTP_METHOD_GET, "net/rssi")
        return data["rssi"]

    async def async_get_hostname(self) -> str:
        """Return hostname of µGateway."""
        data = await self.async_get_net_state()
        return data["hostname"]

    # -- Rooms ---------------------------------------------------------

    async def async_get_rooms(self) -> dict:
        """Get all object with the corresponding description of each room."""
        return await self.auth.request(HTTP_METHOD_GET, "rooms")

    async def async_create_room(self, room: dict) -> dict:
        """Create a new room."""
        return await self.auth.request(HTTP_METHOD_POST, "rooms", json=room)

    async def async_get_room(self, room_id: int) -> dict:
        """Get one room with all its properties."""
        return await self.auth.request(HTTP_METHOD_GET, f"rooms/{room_id}")

    async def async_update_room(self, room_id: int, room: dict) -> dict:
        """Patch new values into some properties of an existing room."""
        return await self.auth.request(HTTP_METHOD_PATCH, f"rooms/{room_id}", json=room)

    async def async_delete_room(self, room_id: int) -> dict:
        """Delete an existing room."""
        return await self.auth.request(HTTP_METHOD_DELETE, f"rooms/{room_id}")

    # -- Site Info -----------------------------------------------------

    async def async_get_site_info(self) -> dict:
        """Get all site information."""
        return await self.auth.request(HTTP_METHOD_GET, "site", require_token=False)

    async def async_set_site_info(self, info: dict) -> dict:
        """Create a new site information object.

        If an object already exists it will be overwritten by this request.
        """
        return await self.auth.request(HTTP_METHOD_POST, "site", json=info)

    async def async_update_site_info(self, info: dict) -> dict:
        """Patch new values into site."""
        return await self.auth.request(HTTP_METHOD_PATCH, "site", json=info)

    # -- Loads ---------------------------------------------------------

    async def async_get_loads(self) -> list[Load]:
        """Get all loads with all their properties."""
        data = await self.auth.request(HTTP_METHOD_GET, "loads")
        return [self.resolve_class(light_data) for light_data in data]

    async def async_get_used_loads(self) -> list[Load]:
        """Get all used loads with all their properties.

        Note that the heating controller can have loads that are not connected and thus are marked as unused.
        """
        return [load for load in await self.async_get_loads() if not load.unused]

    async def async_get_unused_loads(self) -> list[Load]:
        """Get all unused loads with all their properties."""
        return [load for load in await self.async_get_loads() if load.unused]

    async def async_get_load(self, load_id: int) -> Load:
        """Get one load with all its properties."""
        raw_data = await self.auth.request(HTTP_METHOD_GET, f"loads/{load_id}")
        return self.resolve_class(raw_data)

    async def async_update_load(self, load: Load) -> Load:
        """Update an existing load on the API."""
        raw_data = await self.async_patch_load(load.id, load.raw_data)
        return self.resolve_class(raw_data)

    async def async_patch_load(self, load_id: int, load: dict) -> dict:
        """Patch new values into an existing load."""
        return await self.auth.request(HTTP_METHOD_PATCH, f"loads/{load_id}", json=load)

    async def async_load_set_target_state(self, load_id: int, state: dict) -> Load:
        """Save new target state to µGateway.

        Note: A successful response assumes target_state as real state.
        """
        load = Load({"id": load_id}, self.auth)
        await load.async_set_target_state(state)

        return load

    async def async_load_ctrl(self, load_id: int, button: str, event: str) -> Load:
        """Invoke a button-event (ctrl) for one load."""
        load = Load({"id": load_id}, self.auth)
        await load.async_ctrl(button, event)

        return load

    async def async_load_ping(
        self, load_id: int, time_ms: int, blink_pattern: BlinkPattern, color: str
    ) -> dict:
        """Get the corresponding buttons to control a load lights up."""
        load = Load({"id": load_id}, self.auth)
        return await load.async_ping(time_ms, blink_pattern, color)

    async def async_get_loads_state(self) -> list[dict]:
        """Get an array with only the ids and state properties of all loads."""
        return await self.auth.request(HTTP_METHOD_GET, "loads/state")

    async def async_get_load_state(self, load_id: int) -> dict:
        """Get only the id and state property of one load."""
        return await self.auth.request(HTTP_METHOD_GET, f"loads/{load_id}/state")

    async def async_set_load_protection(
        self, load_id: int, action: str | int, duration: int
    ) -> dict:
        """Command a protection action for one motor load.

        Requires µGateway 6.0.49+.

        Args:
            load_id: Unique id of the motor load.
            action: Protection action string (``off``, ``up``, ``down``,
                ``stay and lock``, ``up and lock``, ``down and lock``,
                ``down and tilt and lock``) or integer 0..6.
            duration: Lock duration in minutes (0..255).

        """
        data = {"action": action, "duration": duration}
        return await self.auth.request(
            HTTP_METHOD_PUT, f"loads/{load_id}/protection", json=data
        )

    async def async_find_loads(
        self, on: bool, time: int, blink_pattern: BlinkPattern, color: str
    ) -> dict:
        """Put all loads into the find me mode.

        If the find me mode is on, all corresponding buttons to control a load lights up.
        As soon as a button is pressed, the pressed button stops lighting up and the µGateway
        sends the following event over the Websocket connection: {"findme": {"load": 345}}.
        """

        json = {
            "on": on,
            "time": time,
            "blink_pattern": blink_pattern.value,
            "color": color,
        }

        return await self.auth.request(HTTP_METHOD_PUT, "loads/findme", json=json)

    # -- Account -------------------------------------------------------

    # Note: User claiming is already implemented in Auth

    async def async_clone_account(self, user: str, **kwargs) -> dict:
        """Run a user-account cloning from an existing user.

        Clone an existing user-account without pressing any button.
        If the cloning is successful, the response will contain the secret of the new user.
        The secret token of the existing user must be sent in the Authorization header!
        """

        login = kwargs.get("login")
        company = kwargs.get("company")
        name = kwargs.get("name")

        json = {"user": user}

        if login is not None:
            json["login"] = login

        if company is not None:
            json["company"] = company

        if name is not None:
            json["name"] = name

        return await self.auth.request(HTTP_METHOD_POST, "account/clone", json=json)

    async def async_get_clones(self) -> dict:
        """Get all account clone secrets from an existing user.

        The secret token of the existing user must be sent in the Authorization header!
        """
        return await self.auth.request(HTTP_METHOD_GET, "account/clones")

    async def async_get_account(self) -> dict:
        """Get all account information from the user (identified by header token)."""
        return await self.auth.request(HTTP_METHOD_GET, "account")

    async def async_update_account(self, data: dict):
        """Patch new values or arbitrary keys into an account (identified by header token)."""
        return await self.auth.request(HTTP_METHOD_PATCH, "account", json=data)

    async def async_reset_account(self):
        """Reset an existing account.

        This method will delete all user-specific data like rooms and scenes, but not the account itself.
        The secret token must be sent in the Authorization header!
        """
        return await self.auth.request(HTTP_METHOD_POST, "account/reset")

    async def async_config_reset_account(self, magnet_binding: bool = False) -> dict:
        """Delete user-specific data, remove partial system configuration (except network settings), and reboot.

        Retains the account itself and network settings.
        When magnet_binding=False (default), only µGateway bindings are reset.
        When magnet_binding=True, all kPlus bindings including installation bindings are reset.
        """
        return await self.auth.request(
            HTTP_METHOD_POST,
            "account/config-reset",
            json={"magnet_binding": magnet_binding},
        )

    async def async_sync_account(self, sync: dict):
        """Sync user-specific data from an existing user (source-account) to other cloned accounts by passing secrets.

        Only cloned accounts secrets from existing user are allowed!
        Passing unique ids that does not exist from the existing user (source-account)
        but exists by the cloned accounts, those data will be removed!
        Allowed user-specific data (unique ids) to synchronize: rooms, schedulers, scenes, groupctrls, loads
        The secret token of the existing user must be sent in the Authorization header!
        """
        return await self.auth.request(HTTP_METHOD_POST, "account/sync", json=sync)

    async def async_sync_account_clones(self, sync: dict):
        """Sync user-specific data from an existing user (source-account) to all his cloned accounts.

        Passing unique ids that does not exist from the existing user (source-account)
        but exists by the cloned accounts, those data will be removed!
        Allowed user-specific data (unique ids) to synchronize: rooms, schedulers, scenes, groupctrls, loads
        The secret token of the existing user must be sent in the Authorization header!
        """
        return await self.auth.request(
            HTTP_METHOD_POST, "account/clones/sync", json=sync
        )

    async def async_delete_account(self) -> dict:
        """Delete an existing account (identified by header token)."""
        return await self.auth.request(HTTP_METHOD_DELETE, "account")

    # -- Devices -------------------------------------------------------

    async def async_get_devices(self) -> list[Device]:
        """Get a list of all devices."""
        devices = await self.auth.request(HTTP_METHOD_GET, "devices")
        return [
            Device(device_data, self.auth)
            for device_data in devices
            if device_data["id"] != "00000000"
        ]

    async def async_get_devices_detail(self) -> list[Device]:
        """Get all devices with all properties.

        Attention: This service takes very long time at the first call!
        Approx. 1 second per device. So with 60 devices it takes 1 minute.
        """
        devices = await self.auth.request(HTTP_METHOD_GET, "devices/*")
        return [
            Device(device_data, self.auth)
            for device_data in devices
            if device_data["id"] != "00000000"
        ]

    async def async_get_devices_info(self) -> dict:
        """General information about the connected devices."""
        return await self.auth.request(HTTP_METHOD_GET, "devices/info")

    async def async_get_device(self, device_id: str) -> Device:
        """Get one device with all its properties."""
        raw_data = await self.auth.request(HTTP_METHOD_GET, f"devices/{device_id}")
        return Device(raw_data, self.auth)

    async def async_delete_device(self, device_id: str) -> Device:
        """Delete an existing device."""
        raw_data = await self.auth.request(HTTP_METHOD_DELETE, f"devices/{device_id}")
        return Device(raw_data, self.auth)

    async def async_ping_device(self, device_id: str) -> bool:
        """Ping a device.

        Device will light up the yellow LEDs of all buttons for a short time.
        """

        device = Device({"id": device_id}, self.auth)
        return await device.async_ping()

    async def async_refresh_device_properties(self, device_id: str) -> bool:
        """Refresh device properties.

        This is a recovery step for an edge case, see https://github.com/Feller-AG/wiser-api/issues/43 for details.
        """

        device = Device({"id": device_id}, self.auth)
        return await device.async_refresh_properties()

    async def async_get_device_config(self, device_id: str) -> dict:
        """Get a new configuration object and set the device into configuration mode."""
        return await self.auth.request(HTTP_METHOD_GET, f"devices/{device_id}/config")

    async def async_get_device_inputs_config(self, device_id: str) -> dict:
        """Get a configuration object with only inputs and set the device into configuration mode.

        This service responds much faster than reading the complete configuration
        and can be used if only the LEDs need to be configured.
        """
        return await self.auth.request(
            HTTP_METHOD_GET, f"devices/{device_id}/config/inputs"
        )

    async def async_get_device_input_config(
        self, config_id: str, input_channel: int
    ) -> dict:
        """Get the configuration of a device input.

        Response content can vary depending on input type.

        Args:
            config_id: id received by async_get_device_config()
            input_channel: 0..1 (for device with two loads)

        """
        return await self.auth.request(
            HTTP_METHOD_GET, f"devices/config/{config_id}/inputs/{input_channel}"
        )

    async def async_set_device_input_config(
        self, config_id: str, input_channel: int, data: dict
    ) -> dict:
        """Change the configuration of a device input."""
        return await self.auth.request(
            HTTP_METHOD_PATCH,
            f"devices/config/{config_id}/inputs/{input_channel}",
            json=data,
        )

    async def async_get_device_output_config(
        self, config_id: str, output_channel: int
    ) -> dict:
        """Get the configuration of a device output.

        Response content can vary depending on output type.
        """
        return await self.auth.request(
            HTTP_METHOD_GET, f"devices/config/{config_id}/outputs/{output_channel}"
        )

    async def async_set_device_output_config(
        self, config_id: str, output_channel: int, data: dict
    ) -> dict:
        """Change the configuration of a device output."""
        return await self.auth.request(
            HTTP_METHOD_PATCH,
            f"devices/config/{config_id}/outputs/{output_channel}",
            json=data,
        )

    async def async_get_device_config_by_config_id(self, config_id: str) -> dict:
        """Get the current configuration."""
        return await self.auth.request(HTTP_METHOD_GET, f"devices/config/{config_id}")

    async def async_get_device_touch_display_config(self, config_id: str) -> dict:
        """Get the touch display configuration of a device.

        Only available for devices with touch display. Contains
        backlight_brightness, backlight_timeout and touch_lock, plus
        yellow_co2_warn_level, red_co2_warn_level and co2_wakeup on devices
        with a CO2 sensor.

        Args:
            config_id: id received by async_get_device_config()

        """
        return await self.auth.request(
            HTTP_METHOD_GET, f"devices/config/{config_id}/touch_display"
        )

    async def async_set_device_touch_display_config(
        self, config_id: str, data: dict
    ) -> dict:
        """Change the touch display configuration of a device.

        Only the given properties are changed. Optional properties can only be
        changed if they are present in the configuration. Call
        async_apply_device_config() afterwards to write it to the device.
        """
        return await self.auth.request(
            HTTP_METHOD_PATCH,
            f"devices/config/{config_id}/touch_display",
            json=data,
        )

    async def async_apply_device_config(self, config_id: str) -> dict:
        """Apply the current configuration."""
        return await self.auth.request(HTTP_METHOD_PUT, f"devices/config/{config_id}")

    async def async_discard_device_config(self, config_id: str) -> dict:
        """Discard the current configuration."""
        return await self.auth.request(
            HTTP_METHOD_DELETE, f"devices/config/{config_id}"
        )

    async def async_find_device(self) -> dict:
        """Put all devices into the find-me mode.

        If the find me mode is on, all devices lights up.
        As soon as a button is pressed, all devices stops lighting up.
        """
        return await self.auth.request(HTTP_METHOD_PUT, "devices/findme")

    # Note: Use Device instance to ping a device

    async def async_get_devices_faults(self) -> list[dict]:
        """Get the pending faults of all devices.

        Each entry contains exactly one fault (time, id, faults[output, code]).
        The fault memory is not persistent and holds max. 24 faults. New and
        gone faults are also pushed via websocket. Requires µGateway 6.0.50.
        """
        return await self.auth.request(HTTP_METHOD_GET, "devices/faults")

    async def async_get_device_faults(self, device_id: str) -> list[dict]:
        """Get the pending faults of one device."""
        return await self.auth.request(HTTP_METHOD_GET, f"devices/{device_id}/faults")

    async def async_delete_devices_faults(self) -> int:
        """Delete the pending faults of all devices and return the count."""
        data = await self.auth.request(HTTP_METHOD_DELETE, "devices/faults")
        return data["deleted"]

    async def async_delete_device_faults(self, device_id: str) -> int:
        """Delete the pending faults of one device and return the count."""
        data = await self.auth.request(
            HTTP_METHOD_DELETE, f"devices/{device_id}/faults"
        )
        return data["deleted"]

    async def async_calibrate_motor_devices(self) -> dict:
        """Calibration of all motor-actuators.

        In new installations all motor-actuators must be calibrated before they can be used e.g. in a scene.
        This means that each motor-actuator must be moved once to the lower- and upper-end of the blind.
        After that, the motor-actuator knows the position of the blind and the learning flag in the
        blind-load status message is no longer set. There is no response data on successful calibration.
        The service returns an error, if a calibration is already running or if the calibration is not possible.
        Hint: This service can take a long time (up to 6 minutes) depending on the size of the blinds
        (windows) or bad installations!
        """
        return await self.auth.request(HTTP_METHOD_GET, "devices/motor/calibration")

    # -- Timers --------------------------------------------------------

    async def async_get_timers(self) -> list[Timer]:
        """Get a list of all timers."""
        data = await self.auth.request(HTTP_METHOD_GET, "timers")
        return [Timer(timer_data, self.auth) for timer_data in data]

    async def async_create_timer(self, timer: Timer) -> Timer:
        """Create a new timer with given properties and a unique id.

        Unknown properties will be stored but ignored.
        """
        data = await self.auth.request(HTTP_METHOD_POST, "timers", json=timer.raw_data)
        return Timer(data, self.auth)

    async def async_get_timer(self, timer_id: int) -> Timer:
        """Get one timer by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"timers/{timer_id}")
        return Timer(data, self.auth)

    async def async_update_timer(self, timer: Timer) -> Timer:
        """Put new values into an existing timer.

        Values of missing keys are reset to defaults.
        Unknown properties will be stored but ignored.
        A successful response contains the changed timer.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"timers/{timer.id}", json=timer.raw_data
        )
        return Timer(data, self.auth)

    async def async_patch_timer(self, timer_id: int, timer: dict) -> dict:
        """Patch new values into some properties of an existing timer.

        Values of missing keys are preserved.
        Unknown properties will be stored but ignored.
        A successful response contains the changed timer.
        """
        return await self.auth.request(
            HTTP_METHOD_PATCH, f"timers/{timer_id}", json=timer
        )

    async def async_delete_timer(self, timer_id: int) -> Timer:
        """Delete an existing timer.

        A successful response contains the deleted timer.
        """
        data = await self.auth.request(HTTP_METHOD_DELETE, f"timers/{timer_id}")
        return Timer(data, self.auth)

    # -- Schedulers ----------------------------------------------------

    async def async_get_schedulers(self) -> list[Scheduler]:
        """Get a list of all schedulers."""
        data = await self.auth.request(HTTP_METHOD_GET, "schedulers")
        return [Scheduler(item, self.auth) for item in data]

    async def async_create_scheduler(self, scheduler: Scheduler) -> Scheduler:
        """Create a new scheduler with given properties and a unique id."""
        data = await self.auth.request(
            HTTP_METHOD_POST, "schedulers", json=scheduler.raw_data
        )
        return Scheduler(data, self.auth)

    async def async_get_scheduler(self, scheduler_id: int) -> Scheduler:
        """Get one scheduler by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"schedulers/{scheduler_id}")
        return Scheduler(data, self.auth)

    async def async_update_scheduler(self, scheduler: Scheduler) -> Scheduler:
        """Put new properties into an existing scheduler.

        Missing properties are removed. A successful response contains the changed scheduler.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"schedulers/{scheduler.id}", json=scheduler.raw_data
        )
        return Scheduler(data, self.auth)

    async def async_patch_scheduler(
        self, scheduler_id: int, scheduler: dict
    ) -> Scheduler:
        """Patch new values into some properties of an existing scheduler.

        Values of missing keys are preserved. A successful response contains the changed scheduler.
        """
        data = await self.auth.request(
            HTTP_METHOD_PATCH, f"schedulers/{scheduler_id}", json=scheduler
        )
        return Scheduler(data, self.auth)

    async def async_delete_scheduler(self, scheduler_id: int) -> Scheduler:
        """Delete an existing scheduler.

        A successful response contains the deleted scheduler.
        """
        data = await self.auth.request(HTTP_METHOD_DELETE, f"schedulers/{scheduler_id}")
        return Scheduler(data, self.auth)

    # -- Smart Buttons -------------------------------------------------

    async def async_get_smart_buttons(self) -> list[SmartButton]:
        """Get a list of all SmartButtons."""
        data = await self.auth.request(HTTP_METHOD_GET, "smartbuttons")
        return [SmartButton(button_data, self.auth) for button_data in data]

    async def async_get_smart_button(self, button_id: int) -> SmartButton:
        """Get one SmartButton by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"smartbuttons/{button_id}")
        return SmartButton(data, self.auth)

    async def async_update_smart_button(self, button: SmartButton) -> SmartButton:
        """Store a job on that specified SmartButton.

        A successful response contains the changed SmartButton.
        Warning: Changing a job involves a lot of communication between µGateway and
        devices! This service may take a few seconds before the response is sent back!
        """
        data = await self.auth.request(
            HTTP_METHOD_PATCH, f"smartbuttons/{button.id}", json=button.raw_data
        )
        return SmartButton(data, self.auth)

    async def async_create_smart_button(
        self, device: str, channel: int, job: int | None = None
    ) -> list[SmartButton]:
        """Create a SmartButton directly.

        If you know all the details of the button, such as the device id and button
        channel, you can use this service to create a SmartButton directly.
        With this service, any button can become a SmartButton.
        """
        data: dict = {"device": device, "channel": channel}
        if job is not None:
            data["job"] = job
        result = await self.auth.request(HTTP_METHOD_POST, "smartbuttons", json=data)
        return [SmartButton(button_data, self.auth) for button_data in result]

    async def async_delete_smart_button(self, button_id: int) -> SmartButton:
        """Delete an existing SmartButton.

        A successful response contains the deleted SmartButton.
        """
        data = await self.auth.request(HTTP_METHOD_DELETE, f"smartbuttons/{button_id}")
        return SmartButton(data, self.auth)

    async def async_program_smart_buttons(
        self, on: bool, timeout: int, **kwargs
    ) -> dict:
        """Prepare or abort programming mode.

        The SmartButtons do not start blinking yet!
        But the µGateway is ready to receive the notify request.
        """

        json = {
            "on": on,
            "timeout": timeout,
        }

        button_type = kwargs.get("button_type")
        if button_type is not None:
            validate_str(button_type, ["scene", "groupctrl"])
            json["button_type"] = button_type

        owner = kwargs.get("owner")
        if owner is not None:
            validate_str(owner, ["all", "user"])
            json["owner"] = owner

        return await self.auth.request(
            HTTP_METHOD_POST, "smartbuttons/program", json=json
        )

    async def async_notify_smart_buttons(self) -> dict:
        """Identify a SmartButton by pressing a blinking button.

        Start blinking all SmartButtons and wait until one is pressed.
        As soon as one blinking SmartButton is pressed, all SmartButtons
        stop blinking and the method returns a result.

        If no SmartButton is pressed, a NoButtonPressed is raised.
        """

        try:
            result = await self.auth.request(HTTP_METHOD_GET, "smartbuttons/notify")
        except UnsuccessfulRequest as e:
            if f"{e}" == "no button pressed":
                raise NoButtonPressed from e
            raise e from None

        return result

    # -- Jobs ----------------------------------------------------------

    async def async_get_jobs(self) -> list[Job]:
        """Get a list of all jobs."""
        data = await self.auth.request(HTTP_METHOD_GET, "jobs")
        return [Job(job_data, self.auth) for job_data in data]

    async def async_create_job(self, job: Job) -> Job:
        """Create a new job with a unique id and given target states, a button control and/or scripts.

        The target states without state properties will be completed with
        the current state of their loads.
        """
        data = await self.auth.request(HTTP_METHOD_POST, "jobs", json=job.raw_data)
        return Job(data, self.auth)

    async def async_get_job(self, job_id: int) -> Job:
        """Get one job by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"jobs/{job_id}")
        return Job(data, self.auth)

    async def async_update_job(self, job: Job) -> Job:
        """Replace the flag values, target states, button control or scripts in an existing job.

        A successful response contains the changed job.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"jobs/{job.id}", json=job.raw_data
        )
        return Job(data, self.auth)

    async def async_patch_job(self, job_id: int, job: dict) -> Job:
        """Patch an existing job.

        Append more loads with their current or given states to the existing target states.
        Append more flag values to the existing ones.
        Change the event and/or button in the existing button control, or append more loads to it.
        Append more filenames to the existing list of scripts.
        A successful response contains the changed job.
        """
        data = await self.auth.request(HTTP_METHOD_PATCH, f"jobs/{job_id}", json=job)
        return Job(data, self.auth)

    async def async_delete_job(self, job_id: int) -> Job:
        """Delete an existing job.

        A successful response contains the deleted job.
        """
        data = await self.auth.request(HTTP_METHOD_DELETE, f"jobs/{job_id}")
        return Job(data, self.auth)

    async def async_delete_jobs_loads(self, load_ids: list[int]):
        """Delete specified loads from all jobs.

        Delete the specified loads from all jobs and remove their associated bindings.
        A successful response contains the list of ids of the deleted loads.
        """
        return await self.auth.request(
            HTTP_METHOD_DELETE, "jobs/loads", json={"loads": load_ids}
        )

    async def async_job_trigger_states(self, job_id: int):
        """Send all target states to their corresponding Loads.

        The flag values, button control and scripts are ignored by this method!
        A successful response contains the Job.
        """
        job = Job({"id": job_id}, self.auth)
        return job.async_trigger_states()

    async def async_trigger_flags(self, job_id: int):
        """Assign all flag values to their corresponding system flags.

        The target states, button control and scripts are ignored by this method!
        """
        job = Job({"id": job_id}, self.auth)
        return job.async_trigger_flags()

    async def async_trigger_ctrl(self, job_id: int):
        """Send the stored button control to all its loads.

        The flag values, target states and scripts are ignored by this method!
        A successful response contains the job.
        """
        job = Job({"id": job_id}, self.auth)
        return job.async_trigger_ctrl()

    # Note: Running specific ctrl endpoint omitted.

    async def async_trigger_scripts(self, job_id: int):
        """Execute all scripts of a job.

        Scripts must be uploaded before execution by the scripts service.
        The flag values, target states and the button control are ignored by this method!
        A successful response contains the job.
        In case of an exception the error response contains the last line of the traceback.
        """
        job = Job({"id": job_id}, self.auth)
        return job.async_trigger_scripts()

    async def async_trigger_all(self, job_id: int):
        """Trigger the whole job.

        Execute all target states, button controls, scripts and system flags.
        A successful response contains the job.
        In case of an exception the error response contains the last line of the traceback.
        """
        job = Job({"id": job_id}, self.auth)
        return job.async_trigger_all()

    async def async_trigger_button(
        self, job_id: int, event_type: str, button_type: str
    ):
        """Send the button control from the URL path to all stored loads.

        Send the button control from the URL path to all stored Loads.
        The flag values, target states and scripts are ignored by this method!
        A successful response contains the Job.
        """
        job = Job({"id": job_id}, self.auth)
        return job.async_trigger_button(event_type, button_type)

    # -- Group Ctrl ----------------------------------------------------

    async def async_get_group_ctrls(self) -> list[GroupCtrl]:
        """Get a list of all group-ctrls."""
        data = await self.auth.request(HTTP_METHOD_GET, "groupctrls")
        return [GroupCtrl(item, self.auth) for item in data]

    async def async_create_group_ctrl(self, group_ctrl: GroupCtrl) -> GroupCtrl:
        """Create a new group-ctrl with given properties and a unique id."""
        data = await self.auth.request(
            HTTP_METHOD_POST, "groupctrls", json=group_ctrl.raw_data
        )
        return GroupCtrl(data, self.auth)

    async def async_get_group_ctrl(self, group_ctrl_id: int) -> GroupCtrl:
        """Get one group-ctrl by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"groupctrls/{group_ctrl_id}")
        return GroupCtrl(data, self.auth)

    async def async_update_group_ctrl(self, group_ctrl: GroupCtrl) -> GroupCtrl:
        """Put new values into an existing group-ctrl.

        Missing properties are removed. A successful response contains the changed group-ctrl.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"groupctrls/{group_ctrl.id}", json=group_ctrl.raw_data
        )
        return GroupCtrl(data, self.auth)

    async def async_patch_group_ctrl(
        self, group_ctrl_id: int, group_ctrl: dict
    ) -> GroupCtrl:
        """Patch new values into some properties of an existing group-ctrl.

        Values of missing keys are preserved. A successful response contains the changed group.
        """
        data = await self.auth.request(
            HTTP_METHOD_PATCH, f"groupctrls/{group_ctrl_id}", json=group_ctrl
        )
        return GroupCtrl(data, self.auth)

    async def async_delete_group_ctrl(self, group_ctrl_id: int) -> GroupCtrl:
        """Delete an existing group-ctrl.

        A successful response contains the deleted group-ctrl.
        """
        data = await self.auth.request(
            HTTP_METHOD_DELETE, f"groupctrls/{group_ctrl_id}"
        )
        return GroupCtrl(data, self.auth)

    # -- Scenes --------------------------------------------------------

    async def async_get_scenes(self) -> list[Scene]:
        """Get a list of all scenes."""
        data = await self.auth.request(HTTP_METHOD_GET, "scenes")
        return [Scene(scene_data, self.auth) for scene_data in data]

    async def async_create_scene(self, scene: Scene) -> Scene:
        """Create a new scene with given properties and a unique id."""
        data = await self.auth.request(HTTP_METHOD_POST, "scenes", json=scene.raw_data)
        return Scene(data, self.auth)

    async def async_get_scene(self, scene_id: int) -> Scene:
        """Get one scene by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"scenes/{scene_id}")
        return Scene(data, self.auth)

    async def async_update_scene(self, scene: Scene) -> Scene:
        """Put new properties into an existing scene.

        Missing properties are removed.
        A successful response contains the changed scene.
        """
        scene.raw_data = await self.auth.request(
            HTTP_METHOD_PUT, f"scenes/{scene.id}", json=scene.raw_data
        )

        return scene

    async def async_patch_scene(self, scene_id: int, scene: dict) -> dict:
        """Patch new values into some properties of an existing scene.

        Values of missing keys are preserved.
        A successful response contains the changed scene.
        """
        return await self.auth.request(
            HTTP_METHOD_PATCH, f"scenes/{scene_id}", json=scene
        )

    async def async_delete_scene(self, scene_id: int) -> Scene:
        """Delete an existing scene.

        A successful response contains the deleted scene.
        """
        data = await self.auth.request(HTTP_METHOD_DELETE, f"scenes/{scene_id}")
        return Scene(data, self.auth)

    # -- Sensors -------------------------------------------------------

    async def async_get_sensors(self) -> list[Sensor]:
        """Get a list of all sensors."""
        data = await self.auth.request(HTTP_METHOD_GET, "sensors")
        return [self.resolve_class(sensor_data) for sensor_data in data]

    async def async_get_sensor(self, sensor_id: int) -> Sensor:
        """Get one sensor by id with all its properties."""
        raw_data = await self.auth.request(HTTP_METHOD_GET, f"sensors/{sensor_id}")
        return self.resolve_class(raw_data)

    async def async_patch_sensor(self, sensor_id: int, data: dict) -> Sensor:
        """Patch new values into some properties of an existing sensor."""
        raw_data = await self.auth.request(
            HTTP_METHOD_PATCH, f"sensors/{sensor_id}", json=data
        )
        return self.resolve_class(raw_data)

    async def async_find_sensors(
        self, on: bool, time: int, blink_pattern: BlinkPattern, color: str
    ) -> dict:
        """Put all sensors into the find me mode.

        If the find me mode is on, all devices with sensors lights up.
        As soon as a button is pressed on a blinking device, the device stops lighting up
        and the µGateway sends the following event over the Websocket connection:
        {"findme": {"sensor": 345}}.
        """
        json = {
            "on": on,
            "time": time,
            "blink_pattern": blink_pattern.value,
            "color": color,
        }
        return await self.auth.request(HTTP_METHOD_PUT, "sensors/findme", json=json)

    # -- System --------------------------------------------------------

    async def async_get_system_health(self) -> dict:
        """Get system health parameters.

        The parameter wlan_resets counts system resets caused by WLAN adapter
        problems (excluding disassociation events).
        It counts up to 10 resets during the last hour or after last power-up.
        """
        return await self.auth.request(HTTP_METHOD_GET, "system/health")

    async def async_get_system_reboot(self) -> None:
        """Reboot the µGateway by invoking a hardware reset.

        The reboot is delayed until the response of this service has been sent.
        """
        await self.auth.request(HTTP_METHOD_GET, "system/reboot")

    async def async_post_system_reboot(self, delay: int) -> None:
        """Delayed reboot of the µGateway.

        Args:
            delay: Delay interval in seconds 0 ... 60 before reboot

        """
        await self.auth.request(
            HTTP_METHOD_POST, "system/reboot", json={"delay": delay}
        )

    async def async_post_system_network_reset(self) -> None:
        """Set the network state to access-point mode.

        The new network state will take effect after next reboot!
        """
        await self.auth.request(HTTP_METHOD_POST, "system/network-reset")

    # -- Firmware Updates ----------------------------------------------

    async def async_get_updates_status(self) -> dict:
        """Get the status of the last or currently running cloud update check.

        Contains update_in_progress, installation_clearance and last_result
        (null if no check has run since the last reboot). The µGateway runs
        this check on its own and deploys downloaded firmware automatically.
        """
        return await self.auth.request(HTTP_METHOD_GET, "nubes/updates/status")

    async def async_trigger_updates_check(self) -> None:
        """Trigger a firmware update check via the IoT Hub in the background.

        Checking, downloading and deploying updates can take quite some time.
        Use async_get_updates_status() to track the progress.
        """
        await self.auth.request(HTTP_METHOD_POST, "nubes/updates/check")

    async def async_get_updates_channel(self) -> str | None:
        """Get the firmware release channel, e.g. "PREVIEW".

        None means the official release channel.
        """
        data = await self.auth.request(HTTP_METHOD_GET, "nubes/updates/channel")
        return data["target_name"]

    async def async_set_updates_channel(self, target_name: str | None) -> None:
        """Set the firmware release channel, None for the official channel."""
        await self.auth.request(
            HTTP_METHOD_POST,
            "nubes/updates/channel",
            json={"target_name": target_name},
        )

    async def async_get_updater_deployed(self) -> list[dict]:
        """Get every deployed firmware version for each FWID.

        Entries with "new": true are deployed but not yet installed.
        """
        return await self.auth.request(HTTP_METHOD_GET, "updater/deployed")

    async def async_get_updater_installed(self) -> list[dict]:
        """Get the list of currently installed firmware images per FWID."""
        return await self.auth.request(HTTP_METHOD_GET, "updater/installed")

    async def async_install_firmware(self, fw_ids: list[str]) -> list[dict]:
        """Install previously deployed firmware images for the given FWIDs.

        This only triggers the installation and returns immediately. All
        installations are finished once async_get_updater_installing() returns
        an empty list. The µGateway reboots after installing its own firmware
        and affected devices are inactive during the upgrade.
        """
        return await self.auth.request(
            HTTP_METHOD_POST, "updater/install", json={"FWIDs": fw_ids}
        )

    async def async_get_updater_installing(self) -> list[dict]:
        """Get the FWIDs of all devices that currently are installing new firmware.

        An empty list means all installations are finished.
        """
        return await self.auth.request(HTTP_METHOD_GET, "updater/installing")

    # -- System Flags --------------------------------------------------

    async def async_get_system_flags(self) -> list[SystemFlag]:
        """Get a list of all system flags."""
        data = await self.auth.request(HTTP_METHOD_GET, "system/flags")
        return [SystemFlag(flag_data, self.auth) for flag_data in data]

    async def async_create_system_flag(self, data: SystemFlag) -> SystemFlag:
        """Create a new system flag with given properties and a unique id."""

        response = await self.auth.request(
            HTTP_METHOD_POST, "system/flags", json=data.raw_data
        )
        return SystemFlag(response, self.auth)

    async def async_get_system_flag(self, flag_id: int) -> SystemFlag:
        """Get one system flag by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"system/flags/{flag_id}")
        return SystemFlag(data, self.auth)

    async def async_update_system_flag(self, flag: SystemFlag) -> SystemFlag:
        """Update an existing system flag on the API."""
        data = await self.async_patch_system_flag(flag.id, flag.raw_data)
        return SystemFlag(data, self.auth)

    async def async_patch_system_flag(self, flag_id: int, data: dict) -> dict:
        """Patch new values into some properties of an existing system flag.

        Values of missing keys are preserved.
        A successful response contains the changed flag.
        """

        return await self.auth.request(
            HTTP_METHOD_PATCH, f"system/flags/{flag_id}", json=data
        )

    async def async_delete_system_flag(self, flag_id: int) -> SystemFlag:
        """Delete an existing System Flag. A successful response contains the deleted flag."""
        data = await self.auth.request(HTTP_METHOD_DELETE, f"system/flags/{flag_id}")
        return SystemFlag(data, self.auth)

    # -- System Conditions ---------------------------------------------

    async def async_get_system_conditions(self) -> list[SystemCondition]:
        """Get a list of all system conditions."""
        data = await self.auth.request(HTTP_METHOD_GET, "system/conditions")
        return [SystemCondition(cond_data, self.auth) for cond_data in data]

    async def async_create_system_condition(
        self, condition: SystemCondition
    ) -> SystemCondition:
        """Create a new system condition with given properties and a unique id."""

        data = await self.auth.request(
            HTTP_METHOD_POST, "system/conditions", json=condition.raw_data
        )
        return SystemCondition(data, self.auth)

    async def async_get_system_condition(self, condition_id: int) -> SystemCondition:
        """Get one System Condition by id with all its properties."""

        data = await self.auth.request(
            HTTP_METHOD_GET, f"system/conditions/{condition_id}"
        )
        return SystemCondition(data, self.auth)

    async def async_update_system_condition(
        self, condition: SystemCondition
    ) -> SystemCondition:
        """Update an existing system condition on the API."""
        data = await self.async_patch_system_condition(condition.id, condition.raw_data)
        return SystemCondition(data, self.auth)

    async def async_patch_system_condition(
        self, condition_id: int, condition: dict
    ) -> dict:
        """Patch new values into some properties of an existing system condition.

        Values of missing keys are preserved. A successful
        response contains the changed condition.
        """

        return await self.auth.request(
            HTTP_METHOD_PATCH, f"system/conditions/{condition_id}", json=condition
        )

    async def async_delete_system_condition(self, condition_id: int) -> SystemCondition:
        """Delete an existing system condition.

        A successful response contains the deleted condition.
        """

        data = await self.auth.request(
            HTTP_METHOD_DELETE, f"system/conditions/{condition_id}"
        )
        return SystemCondition(data, self.auth)

    # -- HVAC Groups ---------------------------------------------------

    async def async_get_hvac_groups(self) -> list[HvacGroup]:
        """Get a list of all HVAC groups."""
        data = await self.auth.request(HTTP_METHOD_GET, "hvacgroups")
        return [HvacGroup(group, self.auth) for group in data]

    async def async_create_hvac_group(self, group: HvacGroup) -> HvacGroup:
        """Create a new HVAC group."""
        data = await self.auth.request(
            HTTP_METHOD_POST, "hvacgroups", json=group.raw_data
        )
        return HvacGroup({**group.raw_data, "id": data["id"]}, self.auth)

    async def async_get_hvac_group(self, group_id: int) -> HvacGroup:
        """Get a list of all HVAC groups."""
        data = await self.auth.request(HTTP_METHOD_GET, f"hvacgroups/{group_id}")
        return HvacGroup(data, self.auth)

    async def async_delete_hvac_group(self, group_id: int) -> HvacGroup:
        """Delete an existing HVAC groups."""
        data = await self.auth.request(HTTP_METHOD_DELETE, f"hvacgroups/{group_id}")
        return HvacGroup(data, self.auth)

    async def async_update_hvac_group(self, group: HvacGroup) -> HvacGroup:
        """Replace the loads in an existing HVAC-Group.

        A successful response contains the changed HVAC-Group.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"hvacgroups/{group.id}", json={"loads": group.loads}
        )
        return HvacGroup(data, self.auth)

    async def async_patch_hvac_group(self, group_id: int, data: dict) -> HvacGroup:
        """Append more loads to the existing loads list."""
        result = await self.auth.request(
            HTTP_METHOD_PATCH, f"hvacgroups/{group_id}", json=data
        )
        return HvacGroup(result, self.auth)

    async def async_get_hvac_group_states(self) -> dict:
        """Get all HVAC group states.

        Returns:
            A dict with an ID and the state dict for each entry.

        """
        return await self.auth.request(HTTP_METHOD_GET, "hvacgroups/state")

    async def async_get_hvac_group_binding_state(self, group_id: int) -> bool:
        """Ask for HVAC-Group binding-state."""
        data = await self.auth.request(HTTP_METHOD_GET, f"hvacgroups/{group_id}/bind")
        return data.get("running", False) is True

    async def async_stop_hvac_group_binding(self, group_id: int) -> bool:
        """Stop HVAC-Group binding."""
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"hvacgroups/{group_id}/bind", json={"running": False}
        )
        return data.get("running") is False

    async def async_bind_hvac_group(self, group_id: int) -> HvacGroup:
        """Bind an existing HVAC-Group to a thermostat.

        All thermostats start flashing. After pressing the button of the thermostat,
        the binding between an HVAC-Group and a thermostat is created.
        """
        data = await self.auth.request(HTTP_METHOD_PATCH, f"hvacgroups/{group_id}/bind")
        return HvacGroup(data, self.auth)

    async def async_delete_hvac_group_binding(self, group_id: int) -> HvacGroup:
        """Delete an existing HVAC-Group binding from a thermostat."""
        data = await self.auth.request(
            HTTP_METHOD_DELETE, f"hvacgroups/{group_id}/bind"
        )
        return HvacGroup(data, self.auth)

    async def async_set_hvac_group_target_state(
        self, group_id: int, target_state: dict
    ) -> dict:
        """Set target state on HVAC-Group."""
        return await self.auth.request(
            HTTP_METHOD_PUT, f"hvacgroups/{group_id}/target_state", json=target_state
        )

    async def async_create_hvac_group_config(self, group_id: int) -> dict:
        """Create a new HVAC group configuration object and set the HVAC group into configuration mode."""
        return await self.auth.request(HTTP_METHOD_GET, f"hvacgroups/{group_id}/config")

    async def async_get_hvac_group_config(self, config_id: int) -> dict:
        """Get an existing HVAC group configuration object."""
        return await self.auth.request(
            HTTP_METHOD_GET, f"hvacgroups/configs/{config_id}"
        )

    async def async_update_hvac_group_config(
        self, config_id: int, config_data: dict
    ) -> dict:
        """Change the HVAC group configuration object."""
        return await self.auth.request(
            HTTP_METHOD_PATCH, f"hvacgroups/configs/{config_id}", json=config_data
        )

    async def async_apply_hvac_group_config(self, config_id: int) -> dict:
        """Apply and close the HVAC group configuration object."""
        return await self.auth.request(
            HTTP_METHOD_PUT, f"hvacgroups/configs/{config_id}"
        )

    async def async_discard_hvac_group_config(self, config_id: int) -> dict:
        """Discard and close the HVAC group configuration object."""
        return await self.auth.request(
            HTTP_METHOD_DELETE, f"hvacgroups/configs/{config_id}"
        )

    # -- WEST Groups ---------------------------------------------------

    async def async_get_westgroups(self) -> list[WestGroup]:
        """Get a list of all WEST-Groups."""
        data = await self.auth.request(HTTP_METHOD_GET, "westgroups")
        return [WestGroup(item, self.auth) for item in data]

    async def async_create_westgroup(self, westgroup: WestGroup) -> WestGroup:
        """Create a new WEST-Group with given loads list and a unique id."""
        data = await self.auth.request(
            HTTP_METHOD_POST, "westgroups", json=westgroup.raw_data
        )
        return WestGroup(data, self.auth)

    async def async_get_westgroup(self, westgroup_id: int) -> WestGroup:
        """Get one WEST-Group by id with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"westgroups/{westgroup_id}")
        return WestGroup(data, self.auth)

    async def async_update_westgroup(self, westgroup: WestGroup) -> WestGroup:
        """Replace the loads or WEST-protection in an existing WEST-Group.

        A successful response contains the changed WEST-Group.
        """
        data = await self.auth.request(
            HTTP_METHOD_PUT, f"westgroups/{westgroup.id}", json=westgroup.raw_data
        )
        return WestGroup(data, self.auth)

    async def async_patch_westgroup(
        self, westgroup_id: int, westgroup: dict
    ) -> WestGroup:
        """Append more loads to the existing loads list."""
        data = await self.auth.request(
            HTTP_METHOD_PATCH, f"westgroups/{westgroup_id}", json=westgroup
        )
        return WestGroup(data, self.auth)

    async def async_delete_westgroup(self, westgroup_id: int) -> WestGroup:
        """Delete an existing WEST-Group.

        A successful response contains the deleted WEST-Group.
        """
        data = await self.auth.request(HTTP_METHOD_DELETE, f"westgroups/{westgroup_id}")
        return WestGroup(data, self.auth)

    async def async_bind_westgroup(self, westgroup_id: int) -> WestGroup:
        """Bind an existing WEST-Group to a weather-station.

        All weather-stations start flashing. After pressing the button of the
        weather-station, the binding between a WEST-Group and a weather-station
        is created.
        """
        data = await self.auth.request(
            HTTP_METHOD_PATCH, f"westgroups/{westgroup_id}/bind"
        )
        return WestGroup(data, self.auth)

    async def async_delete_westgroup_bind(self, westgroup_id: int) -> WestGroup:
        """Delete an existing WEST-Group binding from a weather-station."""
        data = await self.auth.request(
            HTTP_METHOD_DELETE, f"westgroups/{westgroup_id}/bind"
        )
        return WestGroup(data, self.auth)

    async def async_get_westgroup_test(self) -> dict:
        """Show current WEST-Group weather simulation test."""
        return await self.auth.request(HTTP_METHOD_GET, "westgroups/test")

    async def async_start_westgroup_test(self, test: dict) -> dict:
        """Start a WEST-Group weather simulation test."""
        return await self.auth.request(HTTP_METHOD_PUT, "westgroups/test", json=test)

    async def async_extend_westgroup_test(self) -> dict:
        """Increase the time of the currently running WEST-Group test."""
        return await self.auth.request(HTTP_METHOD_PATCH, "westgroups/test")

    async def async_stop_westgroup_test(self) -> dict:
        """Stop the currently running WEST-Group test."""
        return await self.auth.request(HTTP_METHOD_DELETE, "westgroups/test")

    # -- Scripts -------------------------------------------------------

    async def async_get_scripts(self) -> list[dict]:
        """Show all uploaded scripts."""
        return await self.auth.request(HTTP_METHOD_GET, "scripts")

    async def async_upload_script(self, script_name: str, content: bytes) -> dict:
        """Upload a script-file and store it with the specified name.

        If a script-file with this name already exists it will be overwritten.
        """
        return await self.auth.request(
            HTTP_METHOD_POST, f"scripts/{script_name}", data=content
        )

    async def async_delete_script(self, script_name: str) -> dict:
        """Delete the script-file with the specified name."""
        return await self.auth.request(HTTP_METHOD_DELETE, f"scripts/{script_name}")

    async def async_start_script(self, script_name: str) -> None:
        """Start a script by calling its onStart() function."""
        await self.auth.request(HTTP_METHOD_GET, f"scripts/{script_name}/start")

    async def async_stop_script(self, script_name: str) -> None:
        """Stop a script by calling its onStop() function."""
        await self.auth.request(HTTP_METHOD_GET, f"scripts/{script_name}/stop")

    async def async_get_scripts_cron(self) -> list[str]:
        """Show all scripts that are triggered by a cron-job."""
        return await self.auth.request(HTTP_METHOD_GET, "scripts/cron")

    async def async_set_script_cron(self, script_name: str, entry: str) -> dict:
        """Link a script with a cron-job.

        After that, the function onCronEvent() will be called accordingly.
        """
        return await self.auth.request(
            HTTP_METHOD_PATCH, f"scripts/{script_name}/cron", json={"entry": entry}
        )

    async def async_delete_script_cron(self, script_name: str) -> dict:
        """Delete a cron-job from a script."""
        return await self.auth.request(
            HTTP_METHOD_DELETE, f"scripts/{script_name}/cron"
        )

    async def async_get_script_content(self, script_name: str) -> bytes:
        """Read the raw binary content of a script-file.

        If ``script_name`` has no file extension, ``.py`` is appended by the
        µGateway. Returns raw ``application/octet-stream`` bytes per OpenAPI 6.0.51.
        """
        return await self.auth.request_bytes(
            HTTP_METHOD_GET, f"scripts/{script_name}/read"
        )

    # -- Database ------------------------------------------------------

    async def async_get_database_hash(self) -> dict:
        """Get the hash of the µGateway database without downloading it."""
        return await self.auth.request(HTTP_METHOD_GET, "database/hash")

    # -- Buttons -------------------------------------------------------

    async def async_get_buttons(self) -> list[Button]:
        """Get all buttons with all their properties."""
        data = await self.auth.request(HTTP_METHOD_GET, "buttons")
        return [Button(item, self.auth) for item in data]

    async def async_create_button(
        self, device: str, channel: int, **kwargs
    ) -> list[Button]:
        """Register a new button.

        Optional keyword arguments:
          job (int): id of the Job to associate with the button.
        """
        json: dict = {"device": device, "channel": channel}
        if "job" in kwargs:
            json["job"] = kwargs["job"]
        data = await self.auth.request(HTTP_METHOD_POST, "buttons", json=json)
        return [Button(item, self.auth) for item in data]

    async def async_get_button(self, button_id: int) -> Button:
        """Get one button with all its properties."""
        data = await self.auth.request(HTTP_METHOD_GET, f"buttons/{button_id}")
        return Button(data, self.auth)

    async def async_patch_button(self, button_id: int, data: dict) -> Button:
        """Update properties of a button."""
        result = await self.auth.request(
            HTTP_METHOD_PATCH, f"buttons/{button_id}", json=data
        )
        return Button(result, self.auth)

    async def async_delete_button(self, button_id: int) -> Button:
        """Delete a button from the system."""
        data = await self.auth.request(HTTP_METHOD_DELETE, f"buttons/{button_id}")
        return Button(data, self.auth)

    async def async_get_managed_buttons(self) -> list[Button]:
        """Get only managed buttons with their properties."""
        data = await self.auth.request(HTTP_METHOD_GET, "buttons/managed")
        return [Button(item, self.auth) for item in data]

    async def async_find_buttons(
        self, on: bool, time: int, blink_pattern: BlinkPattern, color: str
    ) -> dict:
        """Put all buttons into the find me mode.

        If the find me mode is on, all devices with buttons will light up.
        As soon as a button is pressed, the device stops blinking and the µGateway
        sends the following event over the WebSocket connection:
        {"findme": {"button": 345}} or {"findme": {"button": {"device": "...", "channel": 0}}}
        """
        json = {
            "on": on,
            "time": time,
            "blink_pattern": blink_pattern.value,
            "color": color,
        }
        return await self.auth.request(HTTP_METHOD_PUT, "buttons/findme", json=json)

    async def async_ping_button(
        self, button_id: int, time_ms: int, blink_pattern: BlinkPattern, color: str
    ) -> dict:
        """Light up the button LED with custom values."""
        json = {
            "time_ms": time_ms,
            "blink_pattern": blink_pattern.value,
            "color": color,
        }
        return await self.auth.request(
            HTTP_METHOD_PUT, f"buttons/{button_id}/ping", json=json
        )

    async def async_set_button_led(
        self,
        button_id: int,
        led_index: int,
        on: bool,
        pattern: BlinkPattern = BlinkPattern.PERMANENT,
        color: str = "#000000",
    ) -> dict:
        """Set LED override for a Wiser button LED."""
        button = Button({"id": button_id}, self.auth)
        return await button.async_set_led(led_index, on, pattern, color)

    # -- Helpers -------------------------------------------------------

    def resolve_class(self, data: dict) -> Load | Sensor:
        """Resolve this library's implementation class for given load or sensor."""
        item_type = data.get("type")
        sub_type = data.get("sub_type")
        if item_type == LOAD_TYPE_ONOFF:
            return OnOff(data, self.auth)
        if item_type == LOAD_TYPE_DIM:
            return Dim(data, self.auth)
        if item_type == LOAD_TYPE_DALI and sub_type == LOAD_SUBTYPE_NONE:
            return Dali(data, self.auth)
        if item_type == LOAD_TYPE_DALI and sub_type == LOAD_SUBTYPE_DALI_TW:
            return DaliTw(data, self.auth)
        if item_type == LOAD_TYPE_DALI and sub_type == LOAD_SUBTYPE_DALI_RGB:
            return DaliRgbw(data, self.auth)
        if item_type == LOAD_TYPE_MOTOR:
            return Motor(data, self.auth)
        if item_type == LOAD_TYPE_HVAC:
            return Hvac(data, self.auth)
        if item_type == SENSOR_TYPE_BRIGHTNESS:
            return Brightness(data, self.auth)
        if item_type == SENSOR_TYPE_HAIL:
            return Hail(data, self.auth)
        if item_type == SENSOR_TYPE_RAIN:
            return Rain(data, self.auth)
        if item_type == SENSOR_TYPE_TEMPERATURE:
            return Temperature(data, self.auth)
        if item_type == SENSOR_TYPE_WIND:
            return Wind(data, self.auth)
        if item_type == SENSOR_TYPE_HUMIDITY:
            return Humidity(data, self.auth)
        if item_type == SENSOR_TYPE_CO2:
            return Co2(data, self.auth)
        if item_type == SENSOR_TYPE_WINDOW:
            return Window(data, self.auth)

        return Load(data, self.auth)
