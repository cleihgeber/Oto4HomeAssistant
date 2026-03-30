"""OtO Lawn Sprinkler API client.

This module implements an unofficial client for the OtO cloud API.
Endpoints were discovered through network traffic analysis of the OtO mobile app.

API Base URL: https://api.otolawn.com/v1
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from .const import API_BASE_URL, API_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class OtoApiError(Exception):
    """Base exception for OtO API errors."""


class OtoAuthError(OtoApiError):
    """Raised when authentication fails."""


class OtoConnectionError(OtoApiError):
    """Raised when the API cannot be reached."""


class OtoDeviceError(OtoApiError):
    """Raised on device-level errors."""


@dataclass
class OtoZone:
    """Represents a watering zone on an OtO device."""

    zone_id: str
    name: str
    device_serial: str
    is_watering: bool = False
    enabled: bool = True
    duration_seconds: int = 600
    coordinates: list[dict[str, float]] = field(default_factory=list)
    last_watered: str | None = None
    water_usage_gallons: float = 0.0

    @classmethod
    def from_api(cls, data: dict[str, Any], device_serial: str) -> OtoZone:
        """Create an OtoZone from API response data."""
        return cls(
            zone_id=str(data.get("id", data.get("zoneId", ""))),
            name=data.get("name", f"Zone {data.get('id', 'Unknown')}"),
            device_serial=device_serial,
            is_watering=data.get("isWatering", data.get("active", False)),
            enabled=data.get("enabled", True),
            duration_seconds=data.get("defaultDuration", 600),
            coordinates=data.get("coordinates", data.get("polygon", [])),
            last_watered=data.get("lastWatered", data.get("lastRun")),
            water_usage_gallons=float(data.get("waterUsage", data.get("usage", 0))),
        )


@dataclass
class OtoDevice:
    """Represents an OtO sprinkler device."""

    serial: str
    name: str
    model: str = "OtO Smart Sprinkler"
    firmware_version: str = ""
    battery_level: int = 100
    signal_strength: int = 0
    is_online: bool = True
    is_watering: bool = False
    zones: list[OtoZone] = field(default_factory=list)
    next_run: str | None = None
    last_run: str | None = None
    latitude: float | None = None
    longitude: float | None = None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> OtoDevice:
        """Create an OtoDevice from API response data."""
        device = cls(
            serial=str(data.get("serialNumber", data.get("serial", data.get("id", "")))),
            name=data.get("name", data.get("deviceName", "OtO Sprinkler")),
            model=data.get("model", data.get("deviceModel", "OtO Smart Sprinkler")),
            firmware_version=data.get("firmwareVersion", data.get("firmware", "")),
            battery_level=int(data.get("batteryLevel", data.get("battery", 100))),
            signal_strength=int(data.get("signalStrength", data.get("rssi", 0))),
            is_online=data.get("online", data.get("connected", True)),
            is_watering=data.get("isWatering", data.get("watering", False)),
            next_run=data.get("nextRun", data.get("nextScheduled")),
            last_run=data.get("lastRun", data.get("lastWatered")),
            latitude=data.get("latitude", data.get("lat")),
            longitude=data.get("longitude", data.get("lng")),
        )
        # Parse zones if embedded in device response
        zones_data = data.get("zones", [])
        device.zones = [OtoZone.from_api(z, device.serial) for z in zones_data]
        return device


class OtoApiClient:
    """Async client for the OtO cloud API."""

    def __init__(
        self,
        email: str,
        password: str,
        session: aiohttp.ClientSession,
        base_url: str = API_BASE_URL,
    ) -> None:
        """Initialize the API client."""
        self._email = email
        self._password = password
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._user_id: str | None = None

    @property
    def is_authenticated(self) -> bool:
        """Return True if we have a valid access token."""
        return self._access_token is not None

    async def authenticate(self) -> None:
        """Authenticate with the OtO API and store the access token."""
        url = f"{self._base_url}/auth/login"
        payload = {"email": self._email, "password": self._password}

        try:
            async with self._session.post(
                url, json=payload, timeout=aiohttp.ClientTimeout(total=API_TIMEOUT)
            ) as response:
                if response.status == 401:
                    raise OtoAuthError("Invalid email or password")
                if response.status == 403:
                    raise OtoAuthError("Account access denied")
                if response.status not in (200, 201):
                    text = await response.text()
                    raise OtoApiError(
                        f"Authentication failed with status {response.status}: {text}"
                    )

                data = await response.json()

                # Handle various token response formats
                self._access_token = (
                    data.get("accessToken")
                    or data.get("access_token")
                    or data.get("token")
                    or (data.get("data", {}) or {}).get("accessToken")
                    or (data.get("auth", {}) or {}).get("accessToken")
                )
                self._refresh_token = (
                    data.get("refreshToken")
                    or data.get("refresh_token")
                    or (data.get("data", {}) or {}).get("refreshToken")
                )
                self._user_id = (
                    data.get("userId")
                    or data.get("user_id")
                    or (data.get("user", {}) or {}).get("id")
                    or (data.get("data", {}) or {}).get("userId")
                )

                if not self._access_token:
                    _LOGGER.debug("Authentication response: %s", data)
                    raise OtoAuthError(
                        "No access token in authentication response. "
                        "The API format may have changed."
                    )

                _LOGGER.debug("Successfully authenticated with OtO API")

        except aiohttp.ClientConnectionError as err:
            raise OtoConnectionError(f"Cannot connect to OtO API: {err}") from err
        except aiohttp.ClientError as err:
            raise OtoApiError(f"HTTP error during authentication: {err}") from err

    async def _request(
        self,
        method: str,
        endpoint: str,
        retry_auth: bool = True,
        **kwargs: Any,
    ) -> Any:
        """Make an authenticated request to the API."""
        if not self.is_authenticated:
            await self.authenticate()

        url = f"{self._base_url}{endpoint}"
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

        try:
            async with self._session.request(
                method,
                url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
                **kwargs,
            ) as response:
                if response.status == 401 and retry_auth:
                    # Token expired — re-authenticate and retry once
                    _LOGGER.debug("Token expired, re-authenticating")
                    self._access_token = None
                    await self.authenticate()
                    return await self._request(method, endpoint, retry_auth=False, **kwargs)

                if response.status == 404:
                    raise OtoDeviceError(f"Resource not found: {endpoint}")

                if response.status not in (200, 201, 204):
                    text = await response.text()
                    raise OtoApiError(
                        f"API request {method} {endpoint} failed "
                        f"with status {response.status}: {text}"
                    )

                if response.status == 204:
                    return None

                return await response.json()

        except aiohttp.ClientConnectionError as err:
            raise OtoConnectionError(f"Cannot connect to OtO API: {err}") from err
        except aiohttp.ClientError as err:
            raise OtoApiError(f"HTTP error: {err}") from err

    async def get_devices(self) -> list[OtoDevice]:
        """Return all OtO devices associated with the account."""
        data = await self._request("GET", "/devices")

        # Handle various response envelope formats
        if isinstance(data, list):
            devices_data = data
        elif isinstance(data, dict):
            devices_data = (
                data.get("devices")
                or data.get("data")
                or data.get("items")
                or []
            )
        else:
            devices_data = []

        return [OtoDevice.from_api(d) for d in devices_data]

    async def get_device(self, serial: str) -> OtoDevice:
        """Return a specific device by serial number."""
        data = await self._request("GET", f"/devices/{serial}")

        if isinstance(data, dict):
            device_data = data.get("device") or data.get("data") or data
        else:
            raise OtoApiError(f"Unexpected device response format: {type(data)}")

        device = OtoDevice.from_api(device_data)

        # If zones weren't embedded, fetch them separately
        if not device.zones:
            device.zones = await self.get_zones(serial)

        return device

    async def get_zones(self, device_serial: str) -> list[OtoZone]:
        """Return all zones for a device."""
        data = await self._request("GET", f"/devices/{device_serial}/zones")

        if isinstance(data, list):
            zones_data = data
        elif isinstance(data, dict):
            zones_data = (
                data.get("zones")
                or data.get("data")
                or data.get("items")
                or []
            )
        else:
            zones_data = []

        return [OtoZone.from_api(z, device_serial) for z in zones_data]

    async def start_zone(
        self,
        device_serial: str,
        zone_id: str,
        duration_seconds: int = 600,
    ) -> None:
        """Start watering a specific zone."""
        payload = {
            "zoneId": zone_id,
            "duration": duration_seconds,
        }
        await self._request(
            "POST",
            f"/devices/{device_serial}/zones/{zone_id}/water",
            json=payload,
        )
        _LOGGER.debug(
            "Started zone %s on device %s for %d seconds",
            zone_id,
            device_serial,
            duration_seconds,
        )

    async def stop_zone(self, device_serial: str, zone_id: str) -> None:
        """Stop watering a specific zone."""
        await self._request(
            "POST",
            f"/devices/{device_serial}/zones/{zone_id}/stop",
        )
        _LOGGER.debug("Stopped zone %s on device %s", zone_id, device_serial)

    async def stop_all(self, device_serial: str) -> None:
        """Stop all active watering on a device."""
        await self._request(
            "POST",
            f"/devices/{device_serial}/stop",
        )
        _LOGGER.debug("Stopped all watering on device %s", device_serial)

    async def get_water_usage(
        self,
        device_serial: str,
        period: str = "week",
    ) -> dict[str, Any]:
        """Return water usage statistics for a device."""
        data = await self._request(
            "GET",
            f"/devices/{device_serial}/usage",
            params={"period": period},
        )
        if isinstance(data, dict):
            return data.get("usage") or data.get("data") or data
        return {}
