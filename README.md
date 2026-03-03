# Harmony Commands

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/)

A Home Assistant custom integration that creates **button entities** for every command on every device across all your Logitech Harmony hubs.

Instead of calling `remote.send_command` with device/command parameters, you get individual pressable button entities like:

- `button.feintech_av_switch_airstream_input1`
- `button.epson_projector_airstream_inputhdmi1`
- `button.apple_tv_4k_gb_projector_play`

## How it works

1. The built-in Harmony integration writes JSON config files (`harmony_<id>.conf`) to your HA config directory.
2. This integration reads those files, discovers all devices and commands, and creates a `ButtonEntity` for each one.
3. Pressing a button calls `remote.send_command` on the correct Harmony hub with the right device and command.

## Features

- **Zero configuration** -- just install and add the integration
- **Automatic discovery** of all Harmony hubs and their devices
- **Device grouping** -- buttons are grouped by physical device (e.g., "Epson Projector", "Apple TV 4K")
- **Hub hierarchy** -- each device shows as "via" its Harmony hub
- **Context-aware icons** -- HDMI inputs, power, playback, navigation, etc. get appropriate MDI icons
- **State attributes** -- each button exposes hub name, device name, command name, and remote entity

## Installation

### HACS (recommended)

1. Open HACS in Home Assistant
2. Click the three dots menu > **Custom repositories**
3. Add this repository URL with category **Integration**
4. Search for "Harmony Commands" and install
5. Restart Home Assistant
6. Go to **Settings > Devices & Services > Add Integration > Harmony Commands**

### Manual

1. Copy `custom_components/harmony_commands/` to your HA `custom_components/` directory
2. Restart Home Assistant
3. Add the integration via the UI

## Requirements

- The built-in **Harmony** integration must be set up and have connected at least once (so the `.conf` files exist)
- Each Harmony hub needs a `remote.*` entity registered

## License

MIT
