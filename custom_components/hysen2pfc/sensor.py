"""
Sensor platform for the Hysen 2 Pipe Fan Coil integration.

Provides the following sensors:
- HysenTimeValveOnSensor  — cumulative seconds the valve has been open.
- HysenIPSensor           — device IP address (diagnostic).
- HysenMACSensor          — device MAC address (diagnostic).

The device clock used to be a "Device Time" sensor; its state changed on
every poll and flooded the Activity/logbook. It is now exposed as attributes
of the "Device Time Now" button (see button.py).
"""

import logging
from homeassistant.core import HomeAssistant
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.const import EntityCategory, Platform
from homeassistant.helpers import entity_registry as er
from .const import (
    DOMAIN,
    UnitOfTime,
    DATA_KEY_TIME_VALVE_ON,
)
from .entity import HysenEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, config_entry, async_add_entities) -> None:
    """Set up sensor entities for a config entry.

    Args:
        hass: The Home Assistant instance.
        config_entry: The config entry representing the device.
        async_add_entities: Callback used to register new entities with HA.
    """
    device_data = hass.data[DOMAIN][config_entry.entry_id]

    # Remove the registry entry of the retired "Device Time" sensor so it
    # does not linger as an orphaned/unavailable entity after upgrading.
    ent_reg = er.async_get(hass)
    if old_entity_id := ent_reg.async_get_entity_id(
        Platform.SENSOR, DOMAIN, f"{device_data['mac']}_device_time"
    ):
        _LOGGER.debug("Removing retired entity %s", old_entity_id)
        ent_reg.async_remove(old_entity_id)

    async_add_entities([
        HysenTimeValveOnSensor(device_data),
        HysenIPSensor(device_data),
        HysenMACSensor(device_data),
    ])


class HysenTimeValveOnSensor(HysenEntity, SensorEntity):
    """Sensor reporting how long the valve has been open (in seconds).

    The device firmware increments an internal counter while the valve is
    open. This sensor exposes that counter; it is useful for monitoring
    energy usage patterns and detecting stuck-open valves.
    """

    def __init__(self, device_data: dict) -> None:
        """Initialise the time-valve-on sensor.

        Args:
            device_data: Device-specific data dict from hass.data[DOMAIN].
        """
        super().__init__(device_data["coordinator"], device_data)
        self._attr_unique_id = f"{device_data['mac']}_time_valve_on"
        self._attr_name = f"{device_data['name']} Time Valve On"
        self._attr_native_unit_of_measurement = UnitOfTime.SECONDS
        self._attr_icon = "mdi:timer"
        self._attr_device_class = SensorDeviceClass.DURATION

    @property
    def native_value(self):
        """Return the cumulative valve-open time in seconds.

        Returns:
            Integer seconds, or None if the value is not yet available.
        """
        return self.coordinator.data.get(DATA_KEY_TIME_VALVE_ON)


class HysenIPSensor(HysenEntity, SensorEntity):
    """Diagnostic sensor exposing the configured device IP address.

    The value is static (taken from the config entry) and never changes
    unless the integration is reconfigured. Marked as DIAGNOSTIC so it
    is hidden by default but visible when the user enables hidden entities.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:ip-network"
    _attr_should_poll = False  # Value never changes between coordinator polls

    def __init__(self, device_data: dict) -> None:
        """Initialise the IP address sensor.

        Args:
            device_data: Device-specific data dict from hass.data[DOMAIN].
        """
        super().__init__(device_data["coordinator"], device_data)
        self._attr_unique_id = f"{device_data['mac']}_ip_address"
        self._attr_name = f"{device_data['name']} IP Address"

    @property
    def native_value(self) -> str:
        """Return the device IP address as configured.

        Returns:
            IP address string (e.g. '192.168.1.100').
        """
        return self._host


class HysenMACSensor(HysenEntity, SensorEntity):
    """Diagnostic sensor exposing the device MAC address.

    The value is static (taken from the config entry). Marked as
    DIAGNOSTIC so it is hidden by default.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:network"
    _attr_should_poll = False  # Value never changes

    def __init__(self, device_data: dict) -> None:
        """Initialise the MAC address sensor.

        Args:
            device_data: Device-specific data dict from hass.data[DOMAIN].
        """
        super().__init__(device_data["coordinator"], device_data)
        self._attr_unique_id = f"{device_data['mac']}_mac_address"
        self._attr_name = f"{device_data['name']} MAC Address"

    @property
    def native_value(self) -> str:
        """Return the device MAC address.

        Returns:
            MAC address string in 'aa:bb:cc:dd:ee:ff' format.
        """
        return self._mac
