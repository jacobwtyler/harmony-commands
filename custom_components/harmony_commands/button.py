"""Button platform for Harmony Commands -- one button per device command."""

from __future__ import annotations

import logging
import re

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


def _slugify(text: str) -> str:
    """Convert a string to a slug suitable for entity IDs."""
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Harmony Commands button entities."""
    data = hass.data[DOMAIN][entry.entry_id]
    hub_data = data.get("hub_data", {})

    entities: list[HarmonyCommandButton] = []

    for hub_info in hub_data.values():
        hub_name = hub_info["name"]
        hub_unique_id = hub_info["unique_id"]
        devices = hub_info["devices"]
        remote_entity_id = hub_info["remote_entity_id"]

        if not remote_entity_id:
            _LOGGER.warning(
                "No remote entity found for hub '%s', skipping", hub_name
            )
            continue

        for device_name, device_data in devices.items():
            device_id = device_data.get("id", "0")
            commands = device_data.get("commands", [])

            for command in commands:
                if not command:
                    continue

                entities.append(
                    HarmonyCommandButton(
                        hub_name=hub_name,
                        hub_unique_id=hub_unique_id,
                        device_name=device_name,
                        device_id=device_id,
                        command=command,
                        remote_entity_id=remote_entity_id,
                    )
                )

    _LOGGER.info("Creating %d Harmony command button entities", len(entities))
    async_add_entities(entities, update_before_add=False)


class HarmonyCommandButton(ButtonEntity):
    """A button that sends a single Harmony device command."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        hub_name: str,
        hub_unique_id: str,
        device_name: str,
        device_id: str,
        command: str,
        remote_entity_id: str,
    ) -> None:
        """Initialize the command button."""
        self._hub_name = hub_name
        self._hub_unique_id = hub_unique_id
        self._device_name = device_name
        self._device_id = device_id
        self._command = command
        self._remote_entity_id = remote_entity_id

        # Use raw command in unique_id to avoid collisions from slugification
        # (e.g. "Ctrl+⌘+S" vs "CTRL+S" both slugify to "ctrl_s")
        self._attr_unique_id = (
            f"harmony_cmd_{hub_unique_id}_{device_id}_{command}"
        )

        self._attr_name = command
        self._attr_icon = _icon_for_command(command)

        self._attr_extra_state_attributes = {
            "hub": hub_name,
            "device": device_name,
            "command": command,
            "remote_entity": remote_entity_id,
        }

    @property
    def device_info(self) -> DeviceInfo:
        """Return device info to group buttons under Harmony devices."""
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self._hub_unique_id}_{self._device_id}")},
            name=f"{self._device_name} ({self._hub_name})",
            manufacturer="Logitech",
            model="Harmony Device",
            via_device=(DOMAIN, f"hub_{self._hub_unique_id}"),
        )

    async def async_press(self) -> None:
        """Send the command when the button is pressed."""
        _LOGGER.debug(
            "Sending command '%s' to device '%s' via %s",
            self._command,
            self._device_name,
            self._remote_entity_id,
        )
        await self.hass.services.async_call(
            "remote",
            "send_command",
            {
                "entity_id": self._remote_entity_id,
                "device": self._device_name,
                "command": self._command,
            },
            blocking=True,
        )


def _icon_for_command(command: str) -> str:
    """Pick a sensible MDI icon based on the command name."""
    c = command.lower()

    # Power
    if "power" in c:
        if "off" in c:
            return "mdi:power-off"
        if "on" in c:
            return "mdi:power-on"
        return "mdi:power"

    # Volume
    if c == "volumeup":
        return "mdi:volume-plus"
    if c == "volumedown":
        return "mdi:volume-minus"
    if c == "mute":
        return "mdi:volume-mute"

    # Input / HDMI
    if c.startswith("input") or "hdmi" in c:
        return "mdi:video-input-hdmi"

    # Navigation
    if c == "directionup":
        return "mdi:chevron-up"
    if c == "directiondown":
        return "mdi:chevron-down"
    if c == "directionleft":
        return "mdi:chevron-left"
    if c == "directionright":
        return "mdi:chevron-right"
    if c in ("select", "ok", "enter"):
        return "mdi:checkbox-marked-circle"

    # Playback
    if c == "play":
        return "mdi:play"
    if c == "pause":
        return "mdi:pause"
    if c == "stop":
        return "mdi:stop"
    if c in ("fastforward", "ffw"):
        return "mdi:fast-forward"
    if c in ("rewind", "rew"):
        return "mdi:rewind"
    if c == "record":
        return "mdi:record"
    if "skipforward" in c:
        return "mdi:skip-forward"
    if "skipback" in c:
        return "mdi:skip-backward"

    # Channel
    if c == "channelup":
        return "mdi:chevron-up-circle"
    if c == "channeldown":
        return "mdi:chevron-down-circle"

    # Home / Menu / Back
    if c == "home":
        return "mdi:home"
    if c == "menu":
        return "mdi:menu"
    if c in ("back", "return", "esc", "escape"):
        return "mdi:arrow-left"

    # Guide
    if c == "guide":
        return "mdi:television-guide"

    # Numbers
    if c.isdigit():
        return "mdi:numeric"

    # Sleep
    if c == "sleep":
        return "mdi:power-sleep"

    # Display / Aspect
    if c in ("aspect", "ratio", "wide", "format", "display"):
        return "mdi:aspect-ratio"

    # Color buttons
    if c in ("red", "green", "blue", "yellow"):
        return "mdi:palette"

    # Info
    if c == "info":
        return "mdi:information"

    # Search
    if c == "search":
        return "mdi:magnify"

    # Delete
    if c == "delete":
        return "mdi:backspace"

    # Temperature
    if "temp" in c:
        return "mdi:thermometer"

    # Brightness
    if "bright" in c or "dim" in c:
        return "mdi:brightness-6"

    # Source
    if c == "source" or c == "autosource":
        return "mdi:video-input-component"

    # Default
    return "mdi:remote"
