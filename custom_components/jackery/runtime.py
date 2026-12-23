"""Estimated runtime from average power use, available on wall power too."""

from __future__ import annotations

import time
from typing import NamedTuple

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from .const import DOMAIN
from .protocol import CloudOnlineAvailabilityMixin, is_cloud_online


class BatterySpec(NamedTuple):
    """Measured battery figures for a model."""

    usable_wh: float
    standby_w: float  # what the unit itself uses while running on battery


# Devices don't report their capacity, so only add models that have been measured.
BATTERY_SPECS: dict[int, BatterySpec] = {
    26: BatterySpec(usable_wh=970, standby_w=13),  # FridgeGuard
}

# Long enough to smooth out loads that cycle on and off, like a fridge.
AVERAGE_SECONDS = 12 * 3600
# Wait for a couple of cycles before showing an estimate.
MIN_SECONDS = 3 * 3600
MAX_GAP_SECONDS = 300


class JackeryEstimatedRuntimeSensor(
    CloudOnlineAvailabilityMixin, CoordinatorEntity, SensorEntity, RestoreEntity
):
    """How long the battery would last at the recent average power use."""

    _attr_name = "Estimated Runtime"
    _attr_icon = "mdi:battery-clock"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.HOURS
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator: DataUpdateCoordinator, device_info: dict) -> None:
        super().__init__(coordinator)
        device_id = device_info["devId"]
        self._spec = BATTERY_SPECS[device_info["modelCode"]]
        self._average = 0.0
        self._seconds = 0.0
        self._last: tuple[float, float] | None = None
        self._attr_unique_id = f"{device_id}_estimated_runtime"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device_id)},
            "name": device_info.get("devName", f"Jackery Device {device_id}"),
            "manufacturer": "Jackery",
            "model": device_info.get("productType"),
        }

    async def async_added_to_hass(self) -> None:
        """Carry on from the average before the restart."""
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None:
            try:
                self._average = float(last.attributes["average_power"])
                self._seconds = float(last.attributes["hours_averaged"]) * 3600
            except (KeyError, TypeError, ValueError):
                pass
        self._update_average()

    @property
    def native_value(self) -> float | None:
        """Return the estimated hours left from the current charge."""
        battery = (self.coordinator.data or {}).get("rb")
        if self._seconds < MIN_SECONDS or not isinstance(battery, (int, float)):
            return None
        energy = self._spec.usable_wh * battery / 100
        return round(energy / (self._average + self._spec.standby_w), 1)

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "description": "Estimated runtime on battery at the average power use "
            "over about the last 12 hours.",
            "average_power": round(self._average, 1),
            "hours_averaged": round(self._seconds / 3600, 2),
        }

    def _handle_coordinator_update(self) -> None:
        self._update_average()
        super()._handle_coordinator_update()

    def _update_average(self) -> None:
        """Blend the power used since the last reading into the average."""
        now = time.monotonic()
        if self._last is not None:
            since, power = self._last
            elapsed = now - since
            if 0 < elapsed <= MAX_GAP_SECONDS:
                self._seconds = min(self._seconds + elapsed, AVERAGE_SECONDS)
                self._average += (power - self._average) * min(
                    elapsed / self._seconds, 1
                )

        data = self.coordinator.data or {}
        power = data.get("op")
        usable = (
            self.coordinator.last_update_success
            and is_cloud_online(data)
            and isinstance(power, (int, float))
        )
        self._last = (now, max(power, 0)) if usable else None
