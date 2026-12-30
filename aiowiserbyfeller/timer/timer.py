"""Support for timer configuration."""

from __future__ import annotations

from typing import Any

from aiowiserbyfeller.auth import Auth


class Timer:
    """Representation of a timer configuration in the Feller Wiser µGateway API."""

    def __init__(self, raw_data: dict, auth: Auth):
        """Initialize timer class instance."""
        self.raw_data = raw_data
        self.auth = auth

    @property
    def id(self) -> int | None:
        """[read-only] unique ID."""
        return self.raw_data.get("id")

    @property
    def enabled(self) -> bool:
        """Set false if the timer is disabled, else true."""
        return self.raw_data["enabled"]

    @property
    def job(self) -> int:
        """ID of a job to be executed."""
        return self.raw_data["job"]

    @property
    def when(self) -> dict[str, Any]:
        """Time when to run the trigger, with properties every and at."""
        return self.raw_data["when"]

    async def async_refresh(self) -> None:
        """Fetch data from µGateway."""
        data = await self.auth.request("get", f"timers/{self.id}")
        self.raw_data = data
