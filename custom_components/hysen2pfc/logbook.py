"""
Logbook (Activity) descriptions for the Hysen 2 Pipe Fan Coil integration.

Climate attributes such as target temperature, fan mode and preset are not
entity *states*, so Home Assistant never records them in the logbook. After
such a command succeeds, HysenEntity._async_try_command fires EVENT_COMMAND;
this module turns that event into a readable Activity entry, e.g.
"Office target temperature set to 22 °C".

The text is rendered when the logbook is displayed, in the system language
(see messages.py), so changing the system language also translates entries
recorded earlier.
"""

from homeassistant.components.logbook import (
    LOGBOOK_ENTRY_ENTITY_ID,
    LOGBOOK_ENTRY_MESSAGE,
    LOGBOOK_ENTRY_NAME,
)
from homeassistant.core import Event, HomeAssistant, callback

from .const import DOMAIN, EVENT_COMMAND
from .messages import async_render_logbook_message


@callback
def async_describe_events(hass: HomeAssistant, async_describe_event) -> None:
    """Register the description of hysen2pfc command events."""

    @callback
    def async_describe_command_event(event: Event) -> dict[str, str]:
        data = event.data
        entity_id = data["entity_id"]
        state = hass.states.get(entity_id)
        fallback = data.get("message", "")
        key = data.get("key")
        message = (
            async_render_logbook_message(hass, key, data.get("placeholders") or {}, fallback)
            if key
            else fallback
        )
        return {
            LOGBOOK_ENTRY_NAME: state.name if state else entity_id,
            LOGBOOK_ENTRY_MESSAGE: message,
            LOGBOOK_ENTRY_ENTITY_ID: entity_id,
        }

    async_describe_event(DOMAIN, EVENT_COMMAND, async_describe_command_event)
