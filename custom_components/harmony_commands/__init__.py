"""Harmony Commands integration -- creates button entities for every device command."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import ATTR_COMMAND, ATTR_DEVICE, DOMAIN, HARMONY_DOMAIN, SERVICE_SUFFIX

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["button"]

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE): str,
        vol.Required(ATTR_COMMAND): str,
    }
)


def _slugify(text: str) -> str:
    """Convert a string to a slug suitable for service names."""
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Harmony Commands from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    hub_data = await _discover_harmony_hubs(hass)

    if not hub_data:
        _LOGGER.warning(
            "No Harmony hub configuration files found. "
            "Make sure the Harmony integration is set up and has connected at least once."
        )

    hass.data[DOMAIN][entry.entry_id] = {"hub_data": hub_data, "services": []}

    # Register a device for each hub so buttons can use via_device
    device_reg = dr.async_get(hass)
    for hub_info in hub_data.values():
        device_reg.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, f"hub_{hub_info['unique_id']}")},
            name=f"{hub_info['name']} Hub",
            manufacturer="Logitech",
            model="Harmony Hub",
        )

    # Register a send_command service for each hub
    _register_hub_services(hass, entry, hub_data)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Harmony Commands config entry."""
    # Remove per-hub services
    entry_data = hass.data[DOMAIN].get(entry.entry_id, {})
    for service_name in entry_data.get("services", []):
        hass.services.async_remove(DOMAIN, service_name)
        _LOGGER.debug("Removed service %s.%s", DOMAIN, service_name)

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


def _register_hub_services(
    hass: HomeAssistant,
    entry: ConfigEntry,
    hub_data: dict[str, dict[str, Any]],
) -> None:
    """Register a send_command service for each Harmony hub."""
    for hub_info in hub_data.values():
        hub_name = hub_info["name"]
        devices = hub_info["devices"]
        remote_entity_id = hub_info["remote_entity_id"]

        if not remote_entity_id:
            continue

        service_name = f"{_slugify(hub_name)}_{SERVICE_SUFFIX}"

        async def async_handle_send_command(
            call: ServiceCall,
            _devices: dict = devices,
            _remote: str = remote_entity_id,
            _hub: str = hub_name,
        ) -> None:
            """Handle a per-hub send_command service call."""
            device_name = call.data[ATTR_DEVICE]
            command = call.data[ATTR_COMMAND]

            if device_name not in _devices:
                valid = ", ".join(sorted(_devices.keys()))
                raise ServiceValidationError(
                    f"Unknown device '{device_name}' on hub '{_hub}'. "
                    f"Valid devices: {valid}"
                )

            device_commands = _devices[device_name].get("commands", [])
            if command not in device_commands:
                valid = ", ".join(sorted(device_commands))
                raise ServiceValidationError(
                    f"Unknown command '{command}' for device '{device_name}' "
                    f"on hub '{_hub}'. Valid commands: {valid}"
                )

            _LOGGER.debug(
                "Service %s.%s: sending '%s' to '%s' via %s",
                DOMAIN,
                service_name,
                command,
                device_name,
                _remote,
            )
            await hass.services.async_call(
                "remote",
                "send_command",
                {
                    "entity_id": _remote,
                    "device": device_name,
                    "command": command,
                },
                blocking=True,
            )

        hass.services.async_register(
            DOMAIN, service_name, async_handle_send_command, schema=SERVICE_SCHEMA
        )
        hass.data[DOMAIN][entry.entry_id]["services"].append(service_name)
        _LOGGER.info(
            "Registered service %s.%s for hub '%s' (%d devices)",
            DOMAIN,
            service_name,
            hub_name,
            len(devices),
        )


async def _discover_harmony_hubs(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
    """Discover all Harmony hubs and read their config files."""
    hub_data: dict[str, dict[str, Any]] = {}
    harmony_entries = hass.config_entries.async_entries(HARMONY_DOMAIN)

    if not harmony_entries:
        _LOGGER.info("No Harmony integration entries found")
        return hub_data

    ent_reg = er.async_get(hass)

    for harmony_entry in harmony_entries:
        conf_path = hass.config.path(f"harmony_{harmony_entry.unique_id}.conf")

        if not await hass.async_add_executor_job(os.path.isfile, conf_path):
            _LOGGER.warning(
                "No config file found for hub '%s' at %s",
                harmony_entry.title,
                conf_path,
            )
            continue

        try:
            config = await hass.async_add_executor_job(_read_conf_file, conf_path)
        except Exception:
            _LOGGER.exception(
                "Error reading Harmony config file for '%s'", harmony_entry.title
            )
            continue

        remote_entity_id = _find_remote_entity(ent_reg, harmony_entry)

        # Conf structure: {"Devices": {"Name": {"commands": [...], "id": "..."}}}
        devices = config.get("Devices", {})
        total_commands = sum(len(d.get("commands", [])) for d in devices.values())

        _LOGGER.info(
            "Loaded Harmony config for '%s': %d devices, %d commands",
            harmony_entry.title,
            len(devices),
            total_commands,
        )

        hub_data[harmony_entry.entry_id] = {
            "name": harmony_entry.title,
            "unique_id": harmony_entry.unique_id,
            "devices": devices,
            "remote_entity_id": remote_entity_id,
        }

    return hub_data


def _read_conf_file(path: str) -> dict:
    """Read and parse a Harmony JSON config file."""
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _find_remote_entity(
    registry: er.EntityRegistry, harmony_entry: ConfigEntry
) -> str | None:
    """Find the remote.* entity ID associated with a Harmony config entry."""
    for entity in er.async_entries_for_config_entry(registry, harmony_entry.entry_id):
        if entity.domain == "remote":
            return entity.entity_id
    return None
