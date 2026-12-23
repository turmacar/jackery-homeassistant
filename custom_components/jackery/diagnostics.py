"""Diagnostics download for Jackery, with private details removed."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN

REDACTED = "**REDACTED**"

# Credentials, identifiers, network details, and names people choose themselves.
_PRIVATE_KEYS = frozenset(
    {
        "bindkey",
        "bluetoothkey",
        "devicecode",
        "deviceid",
        "devicesecret",
        "devid",
        "devname",
        "devnickname",
        "id",
        "mac",
        "nm",
        "password",
        "randomsalt",
        "token",
        "userid",
        "username",
        "wip",
        "wname",
    }
)


def _is_private(key: object) -> bool:
    """Return whether a key holds something that shouldn't be shared."""
    name = str(key).lower()
    # Serial numbers show up as sn, devSn, ac1_sn, ac1_pack_1_sn and so on.
    return name in _PRIVATE_KEYS or name.endswith("sn")


def redact(value: Any) -> Any:
    """Return a copy with private values masked at any depth."""
    if isinstance(value, dict):
        return {
            key: REDACTED if _is_private(key) and item else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    return value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return what each device reports."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    devices = []
    for device in entry_data["devices"]:
        coordinator = entry_data["coordinators"].get(device["devId"])
        data = (coordinator.data if coordinator else None) or {}
        devices.append(
            {
                "device": redact(device),
                "last_update_success": bool(
                    coordinator and coordinator.last_update_success
                ),
                "properties": redact(dict(sorted(data.items()))),
            }
        )
    return {"devices": devices}
