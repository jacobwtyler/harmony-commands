"""Config flow for Harmony Commands integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN, HARMONY_DOMAIN


class HarmonyCommandsConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Harmony Commands."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        # Only allow one instance of this integration
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}

        if user_input is not None:
            # Check that at least one Harmony hub is configured
            harmony_entries = self.hass.config_entries.async_entries(HARMONY_DOMAIN)
            if not harmony_entries:
                errors["base"] = "no_harmony_hubs"
            else:
                return self.async_create_entry(
                    title="Harmony Commands",
                    data={},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=None,
            errors=errors,
            description_placeholders={
                "hub_count": str(
                    len(self.hass.config_entries.async_entries(HARMONY_DOMAIN))
                )
            },
        )
