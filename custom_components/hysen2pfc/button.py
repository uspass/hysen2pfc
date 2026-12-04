"""
Button platform for the Hysen 2 Pipe Fan Coil integration.

Provides a button entity that synchronises the device's internal clock to
the current system time (including seconds and weekday). Also registers a
service so that a specific time can be set programmatically.
"""

import logging
import voluptuous as vol
from datetime import datetime, time
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.components.button import ButtonEntity
from .const import (
    DOMAIN,
    ATTR_DEVICE_TIME,
    ATTR_DEVICE_WEEKDAY,
    SERVICE_SET_TIME,
    DATA_KEY_CLOCK_HOUR,
    DATA_KEY_CLOCK_MINUTE,
    DATA_KEY_CLOCK_SECOND,
    DATA_KEY_CLOCK_WEEKDAY,
    WEEKDAY_MAP,
)
from .entity import HysenEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, config_entry, async_add_entities) -> None:
    """Set up the button entity and register the set_time service.

    Args:
        hass: The Home Assistant instance.
        config_entry: The config entry representing the device.
        async_add_entities: Callback used to register new entities with HA.
    """
    device_data = hass.data[DOMAIN][config_entry.entry_id]
    async_add_entities([
        HysenSetTimeNowButton(device_data),
    ])

    # Register an entity service so automations can set an explicit time
    # instead of always using "now".
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_SET_TIME,
        {
            vol.Required(ATTR_DEVICE_TIME): cv.time,
            vol.Required(ATTR_DEVICE_WEEKDAY): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=7)
            ),
        },
        "async_set_time",
    )


class HysenSetTimeNowButton(HysenEntity, ButtonEntity):
    """Button that synchronises the device clock to the current system time.

    Pressing the button reads the current local time and weekday and
    sends them to the device via the Hysen set_time command. This is
    useful after a power failure restores the device but leaves its
    internal clock incorrect.
    """

    # The clock attributes change on every poll; keep them out of the
    # recorder database (they remain visible as live attributes).
    _unrecorded_attributes = frozenset(
        {"device_time", "hour", "minute", "second", "weekday", "weekday_name"}
    )

    def __init__(self, device_data: dict) -> None:
        """Initialise the button entity.

        Args:
            device_data: Device-specific data dict from hass.data[DOMAIN].
        """
        super().__init__(device_data["coordinator"], device_data)
        self._attr_unique_id = f"{device_data['mac']}_set_time_now_button"
        self._attr_name = f"{device_data['name']} Device Time Now"
        self._attr_icon = "mdi:clock"

    @property
    def extra_state_attributes(self) -> dict:
        """Expose the device's internal clock as attributes.

        This replaces the former "Device Time" sensor: its state changed on
        every poll and flooded the Activity/logbook. Attribute changes are
        not logged, while the values stay visible in the entity's attributes
        and usable in templates, e.g.
        {{ state_attr('button.<name>_device_time_now', 'device_time') }}.

        The device clock is read once per poll, so it lags by up to the
        update interval.
        """
        data = self.coordinator.data
        hour = data.get(DATA_KEY_CLOCK_HOUR)
        minute = data.get(DATA_KEY_CLOCK_MINUTE)
        second = data.get(DATA_KEY_CLOCK_SECOND)
        weekday = data.get(DATA_KEY_CLOCK_WEEKDAY)
        if None in (hour, minute, second, weekday):
            return {}
        weekday_name = WEEKDAY_MAP.get(weekday, "Unknown")
        return {
            "device_time": f"{weekday_name} {hour:02d}:{minute:02d}:{second:02d}",
            "hour": hour,
            "minute": minute,
            "second": second,
            "weekday": weekday,
            "weekday_name": weekday_name,
        }

    async def async_press(self) -> None:
        """Handle a button press — set device time to the current moment.

        Reads the local wall-clock time and calls async_set_time. A failure
        raises HomeAssistantError (from _async_try_command), shown in the UI.
        """
        _LOGGER.debug("[%s] Setting device time to current time", self._host)
        now = datetime.now()
        weekday = now.isoweekday()  # 1=Monday … 7=Sunday
        await self.async_set_time(now.time().replace(microsecond=0), weekday)
        _LOGGER.info(
            "[%s] Successfully set device time to %s, weekday %s",
            self._host, now.strftime("%H:%M:%S"), weekday,
        )

    async def async_set_time(self, device_time: time, device_weekday: int) -> None:
        """Set the device clock to the given time and weekday.

        This is also the handler for the hysen2pfc.set_time entity service,
        which allows automations to set a specific time rather than "now".

        Args:
            device_time: datetime.time (the service schema converts
                "HH:MM" / "HH:MM:SS" strings via cv.time).
            device_weekday: ISO weekday number (1=Monday, 7=Sunday).

        Raises:
            HomeAssistantError: If the device rejects the command.
        """
        _LOGGER.debug(
            "[%s] Setting time to %s, weekday to %s",
            self._host, device_time, device_weekday,
        )
        await self._async_try_command(
            "Error in set_time",
            self.coordinator.device.set_time,
            device_time.hour, device_time.minute, device_time.second, device_weekday,
        )
