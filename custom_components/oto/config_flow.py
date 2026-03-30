"""Config flow for the OtO Sprinkler integration."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OtoApiClient, OtoApiError, OtoAuthError, OtoConnectionError
from .const import DEFAULT_SCAN_INTERVAL, DEFAULT_WATERING_DURATION, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


class OtoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup of an OtO account."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the first step: collect email and password."""
        errors: dict[str, str] = {}

        if user_input is not None:
            email = user_input[CONF_EMAIL].strip().lower()
            password = user_input[CONF_PASSWORD]

            # Prevent duplicate entries for the same account
            await self.async_set_unique_id(email)
            self._abort_if_unique_id_configured()

            session = async_get_clientsession(self.hass)
            client = OtoApiClient(email=email, password=password, session=session)

            try:
                await client.authenticate()
            except OtoAuthError:
                errors["base"] = "invalid_auth"
            except OtoConnectionError:
                errors["base"] = "cannot_connect"
            except OtoApiError:
                errors["base"] = "unknown"
            except Exception:
                _LOGGER.exception("Unexpected error during OtO authentication")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=email,
                    data={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle re-authentication when credentials are no longer valid."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Prompt the user to re-enter credentials."""
        errors: dict[str, str] = {}
        reauth_entry: ConfigEntry = self._get_reauth_entry()

        if user_input is not None:
            email = user_input[CONF_EMAIL].strip().lower()
            password = user_input[CONF_PASSWORD]

            session = async_get_clientsession(self.hass)
            client = OtoApiClient(email=email, password=password, session=session)

            try:
                await client.authenticate()
            except OtoAuthError:
                errors["base"] = "invalid_auth"
            except OtoConnectionError:
                errors["base"] = "cannot_connect"
            except OtoApiError:
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    reauth_entry,
                    data_updates={
                        CONF_EMAIL: email,
                        CONF_PASSWORD: password,
                    },
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_EMAIL,
                        default=reauth_entry.data.get(CONF_EMAIL, ""),
                    ): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
            description_placeholders={"email": reauth_entry.data.get(CONF_EMAIL, "")},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OtoOptionsFlow:
        """Return the options flow handler."""
        return OtoOptionsFlow()


class OtoOptionsFlow(OptionsFlow):
    """Handle OtO integration options (scan interval, default duration)."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options form."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        options_schema = vol.Schema(
            {
                vol.Optional(
                    "scan_interval",
                    default=self.config_entry.options.get(
                        "scan_interval", DEFAULT_SCAN_INTERVAL
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=10, max=3600)),
                vol.Optional(
                    "default_watering_duration",
                    default=self.config_entry.options.get(
                        "default_watering_duration", DEFAULT_WATERING_DURATION
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=30, max=7200)),
            }
        )

        return self.async_show_form(step_id="init", data_schema=options_schema)
