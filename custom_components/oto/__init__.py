"""The OtO Sprinkler integration."""

from __future__ import annotations

import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import voluptuous as vol

from .api import OtoApiClient, OtoApiError, OtoAuthError, OtoConnectionError
from .const import (
    ATTR_DEVICE_SERIAL,
    ATTR_DURATION,
    ATTR_ZONE_ID,
    DEFAULT_WATERING_DURATION,
    DOMAIN,
    PLATFORMS,
    SERVICE_START_ZONE,
    SERVICE_STOP_ALL,
    SERVICE_STOP_ZONE,
)
from .coordinator import OtoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

SERVICE_START_ZONE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_SERIAL): cv.string,
        vol.Required(ATTR_ZONE_ID): cv.string,
        vol.Optional(ATTR_DURATION, default=DEFAULT_WATERING_DURATION): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=7200)
        ),
    }
)

SERVICE_STOP_ZONE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_SERIAL): cv.string,
        vol.Required(ATTR_ZONE_ID): cv.string,
    }
)

SERVICE_STOP_ALL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_SERIAL): cv.string,
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up OtO Sprinkler from a config entry."""
    email = entry.data[CONF_EMAIL]
    password = entry.data[CONF_PASSWORD]

    session = async_get_clientsession(hass)
    client = OtoApiClient(email=email, password=password, session=session)

    try:
        await client.authenticate()
    except OtoAuthError as err:
        _LOGGER.error("Invalid OtO credentials: %s", err)
        raise ConfigEntryNotReady(f"Invalid OtO credentials: {err}") from err
    except OtoConnectionError as err:
        raise ConfigEntryNotReady(f"Cannot connect to OtO: {err}") from err
    except OtoApiError as err:
        raise ConfigEntryNotReady(f"OtO API error during setup: {err}") from err

    coordinator = OtoDataUpdateCoordinator(hass=hass, client=client)

    # Perform first refresh to validate connectivity and populate data
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _register_services(hass)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an OtO config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        if not hass.data[DOMAIN]:
            _unregister_services(hass)
            hass.data.pop(DOMAIN)

    return unload_ok


def _register_services(hass: HomeAssistant) -> None:
    """Register OtO-specific services (idempotent)."""
    if hass.services.has_service(DOMAIN, SERVICE_START_ZONE):
        return

    async def handle_start_zone(call: ServiceCall) -> None:
        device_serial: str = call.data[ATTR_DEVICE_SERIAL]
        zone_id: str = call.data[ATTR_ZONE_ID]
        duration: int = call.data[ATTR_DURATION]

        coordinator = _find_coordinator_for_device(hass, device_serial)
        if coordinator is None:
            _LOGGER.error("No OtO device found with serial: %s", device_serial)
            return

        await coordinator.client.start_zone(device_serial, zone_id, duration)
        await coordinator.async_request_refresh()

    async def handle_stop_zone(call: ServiceCall) -> None:
        device_serial: str = call.data[ATTR_DEVICE_SERIAL]
        zone_id: str = call.data[ATTR_ZONE_ID]

        coordinator = _find_coordinator_for_device(hass, device_serial)
        if coordinator is None:
            _LOGGER.error("No OtO device found with serial: %s", device_serial)
            return

        await coordinator.client.stop_zone(device_serial, zone_id)
        await coordinator.async_request_refresh()

    async def handle_stop_all(call: ServiceCall) -> None:
        device_serial: str = call.data[ATTR_DEVICE_SERIAL]

        coordinator = _find_coordinator_for_device(hass, device_serial)
        if coordinator is None:
            _LOGGER.error("No OtO device found with serial: %s", device_serial)
            return

        await coordinator.client.stop_all(device_serial)
        await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN, SERVICE_START_ZONE, handle_start_zone, schema=SERVICE_START_ZONE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_STOP_ZONE, handle_stop_zone, schema=SERVICE_STOP_ZONE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_STOP_ALL, handle_stop_all, schema=SERVICE_STOP_ALL_SCHEMA
    )


def _unregister_services(hass: HomeAssistant) -> None:
    """Remove OtO services when the last entry is removed."""
    for service in (SERVICE_START_ZONE, SERVICE_STOP_ZONE, SERVICE_STOP_ALL):
        hass.services.async_remove(DOMAIN, service)


def _find_coordinator_for_device(
    hass: HomeAssistant, device_serial: str
) -> OtoDataUpdateCoordinator | None:
    """Return the coordinator that owns the given device serial."""
    for coordinator in hass.data.get(DOMAIN, {}).values():
        if isinstance(coordinator, OtoDataUpdateCoordinator):
            if coordinator.get_device(device_serial) is not None:
                return coordinator
    return None
