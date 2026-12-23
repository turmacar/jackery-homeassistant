"""Energy totals for portable devices, added up from their live power readings."""

from __future__ import annotations

import time

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)

from .const import DOMAIN
from .protocol import (
    CloudOnlineAvailabilityMixin,
    is_cloud_online,
    is_transfer_switch_device,
    supported_keys,
)

# Power property -> name of the energy total
ENERGY_SENSORS: dict[str, str] = {
    "ip": "Input Energy",
    "op": "Output Energy",
}

# Don't guess what happened during longer gaps in the data.
MAX_GAP_SECONDS = 300


def supported_energy_keys(properties: dict | None, device_info: dict) -> tuple[str, ...]:
    """Return the power readings to total. The Transfer Switch has its own totals."""
    if is_transfer_switch_device(device_info, properties):
        return ()
    return supported_keys(properties, tuple(ENERGY_SENSORS))


class JackeryEnergySensor(
    CloudOnlineAvailabilityMixin, CoordinatorEntity, RestoreSensor
):
    """Running energy total for one power reading."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.WATT_HOUR
    _attr_suggested_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 2

    def __init__(
        self, coordinator: DataUpdateCoordinator, power_key: str, device_info: dict
    ) -> None:
        super().__init__(coordinator)
        device_id = device_info["devId"]
        self._power_key = power_key
        self._total = 0.0
        self._last: tuple[float, float] | None = None
        self._attr_name = ENERGY_SENSORS[power_key]
        self._attr_unique_id = f"{device_id}_{power_key}_energy"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device_id)},
            "name": device_info.get("devName", f"Jackery Device {device_id}"),
            "manufacturer": "Jackery",
            "model": device_info.get("productType"),
        }

    async def async_added_to_hass(self) -> None:
        """Carry on from the total before the restart."""
        await super().async_added_to_hass()
        last = await self.async_get_last_sensor_data()
        if last is not None and isinstance(last.native_value, (int, float)):
            self._total = float(last.native_value)
        self._add_energy()

    @property
    def native_value(self) -> int:
        """Return the total in whole watt-hours, which limits recorder writes."""
        return int(self._total)

    def _handle_coordinator_update(self) -> None:
        self._add_energy()
        super()._handle_coordinator_update()

    def _add_energy(self) -> None:
        """Add the energy used since the last reading."""
        now = time.monotonic()
        if self._last is not None:
            since, power = self._last
            if now - since <= MAX_GAP_SECONDS:
                self._total += power * (now - since) / 3600

        data = self.coordinator.data or {}
        power = data.get(self._power_key)
        usable = (
            self.coordinator.last_update_success
            and is_cloud_online(data)
            and isinstance(power, (int, float))
        )
        self._last = (now, max(power, 0)) if usable else None
