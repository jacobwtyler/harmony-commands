"""Harmony Commands integration -- creates button entities for every device command."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN, HARMONY_DOMAIN

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["button"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Harmony Commands from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    hub_data = await _discover_harmony_hubs(hass)

    if not hub_data:
        _LOGGER.warning(
            "No Harmony hub configuration files found. "
            "Make sure the Harmony integration is set up and has connected at least once."
        )

    hass.data[DOMAIN][entry.entry_id] = {"hub_data": hub_data}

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

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload Harmony Commands config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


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
