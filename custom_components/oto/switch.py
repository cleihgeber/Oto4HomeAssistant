"""Switch platform for OtO Sprinkler zones."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import OtoDevice, OtoZone
from .const import (
    ATTR_LAST_RUN,
    ATTR_NEXT_RUN,
    ATTR_WATER_USAGE,
    DEFAULT_WATERING_DURATION,
    DOMAIN,
)
from .coordinator import OtoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up OtO zone switches from a config entry."""
    coordinator: OtoDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[OtoZoneSwitch] = []
    for device in coordinator.get_all_devices():
        for zone in device.zones:
            entities.append(OtoZoneSwitch(coordinator, device.serial, zone.zone_id, entry))

    async_add_entities(entities)


class OtoZoneSwitch(CoordinatorEntity[OtoDataUpdateCoordinator], SwitchEntity):
    """Represents a single OtO irrigation zone as a switch.

    Turning the switch on starts watering; turning it off stops watering.
    """

    _attr_device_class = SwitchDeviceClass.SWITCH
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: OtoDataUpdateCoordinator,
        device_serial: str,
        zone_id: str,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the zone switch."""
        super().__init__(coordinator)
        self._device_serial = device_serial
        self._zone_id = zone_id
        self._entry = entry

        # Unique ID: <domain>_<device_serial>_zone_<zone_id>
        self._attr_unique_id = f"{DOMAIN}_{device_serial}_zone_{zone_id}"

    @property
    def _device(self) -> OtoDevice | None:
        return self.coordinator.get_device(self._device_serial)

    @property
    def _zone(self) -> OtoZone | None:
        device = self._device
        if device is None:
            return None
        for zone in device.zones:
            if zone.zone_id == self._zone_id:
                return zone
        return None

    @property
    def name(self) -> str:
        zone = self._zone
        return zone.name if zone else f"Zone {self._zone_id}"

    @property
    def is_on(self) -> bool | None:
        zone = self._zone
        if zone is None:
            return None
        return zone.is_watering

    @property
    def available(self) -> bool:
        device = self._device
        return device is not None and device.is_online

    @property
    def device_info(self) -> DeviceInfo:
        device = self._device
        return DeviceInfo(
            identifiers={(DOMAIN, self._device_serial)},
            name=device.name if device else f"OtO Sprinkler ({self._device_serial})",
            manufacturer="OtO Lawn",
            model=device.model if device else "OtO Smart Sprinkler",
            sw_version=device.firmware_version if device else None,
            configuration_url="https://app.otolawn.com",
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        zone = self._zone
        if zone is None:
            return {}
        attrs: dict[str, Any] = {
            "zone_id": zone.zone_id,
            "device_serial": self._device_serial,
            "default_duration_seconds": zone.duration_seconds,
        }
        if zone.last_watered:
            attrs[ATTR_LAST_RUN] = zone.last_watered
        if zone.water_usage_gallons:
            attrs[ATTR_WATER_USAGE] = zone.water_usage_gallons
        return attrs

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Start watering this zone."""
        duration = self._entry.options.get(
            "default_watering_duration", DEFAULT_WATERING_DURATION
        )
        await self.coordinator.client.start_zone(
            self._device_serial, self._zone_id, duration
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stop watering this zone."""
        await self.coordinator.client.stop_zone(self._device_serial, self._zone_id)
        await self.coordinator.async_request_refresh()
