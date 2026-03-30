"""Sensor platform for OtO Sprinkler device diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import OtoDevice
from .const import DOMAIN
from .coordinator import OtoDataUpdateCoordinator


@dataclass(frozen=True, kw_only=True)
class OtoSensorEntityDescription(SensorEntityDescription):
    """Extends SensorEntityDescription with OtO-specific fields."""

    value_fn: Any = None  # callable(OtoDevice) -> value


SENSOR_DESCRIPTIONS: tuple[OtoSensorEntityDescription, ...] = (
    OtoSensorEntityDescription(
        key="battery_level",
        name="Battery",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.battery_level,
    ),
    OtoSensorEntityDescription(
        key="signal_strength",
        name="Signal Strength",
        native_unit_of_measurement="dBm",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.signal_strength if device.signal_strength != 0 else None,
    ),
    OtoSensorEntityDescription(
        key="next_run",
        name="Next Scheduled Run",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda device: device.next_run,
    ),
    OtoSensorEntityDescription(
        key="last_run",
        name="Last Watered",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda device: device.last_run,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up OtO device sensors from a config entry."""
    coordinator: OtoDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    entities: list[OtoDeviceSensor] = []
    for device in coordinator.get_all_devices():
        for description in SENSOR_DESCRIPTIONS:
            entities.append(OtoDeviceSensor(coordinator, device.serial, description))

    async_add_entities(entities)


class OtoDeviceSensor(CoordinatorEntity[OtoDataUpdateCoordinator], SensorEntity):
    """A sensor reporting a diagnostic value from an OtO device."""

    _attr_has_entity_name = True
    entity_description: OtoSensorEntityDescription

    def __init__(
        self,
        coordinator: OtoDataUpdateCoordinator,
        device_serial: str,
        description: OtoSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._device_serial = device_serial
        self._attr_unique_id = f"{DOMAIN}_{device_serial}_{description.key}"

    @property
    def _device(self) -> OtoDevice | None:
        return self.coordinator.get_device(self._device_serial)

    @property
    def native_value(self) -> Any:
        device = self._device
        if device is None:
            return None
        return self.entity_description.value_fn(device)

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
