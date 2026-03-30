"""Data update coordinator for the OtO Sprinkler integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import OtoApiClient, OtoApiError, OtoAuthError, OtoConnectionError, OtoDevice
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class OtoDataUpdateCoordinator(DataUpdateCoordinator[dict[str, OtoDevice]]):
    """Manages polling OtO devices and distributing data to entities."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: OtoApiClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, OtoDevice]:
        """Fetch the latest data from all OtO devices.

        Returns a dict mapping device serial → OtoDevice.
        """
        try:
            devices = await self.client.get_devices()
            return {device.serial: device for device in devices}

        except OtoAuthError as err:
            # Trigger a re-auth flow in HA
            raise ConfigEntryAuthFailed(
                f"OtO credentials are no longer valid: {err}"
            ) from err

        except OtoConnectionError as err:
            raise UpdateFailed(
                f"Cannot reach OtO cloud service: {err}"
            ) from err

        except OtoApiError as err:
            raise UpdateFailed(f"OtO API error: {err}") from err

    def get_device(self, serial: str) -> OtoDevice | None:
        """Return a cached device by serial number."""
        if self.data is None:
            return None
        return self.data.get(serial)

    def get_all_devices(self) -> list[OtoDevice]:
        """Return all cached devices."""
        if self.data is None:
            return []
        return list(self.data.values())
