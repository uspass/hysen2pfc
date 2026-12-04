"""
Localised Activity (logbook) messages for the Hysen 2 Pipe Fan Coil integration.

Home Assistant translates its own logbook entries in the browser, per user.
Entries described by an integration are plain text built on the server, so
they are rendered here in the *system* language (Settings → System →
General → Language), from translations/<lang>.json:

    "exceptions": {
      "logbook_target_temperature": {"message": "target temperature set to {temperature} °C"},
      ...
    }

(The "exceptions" category is used because it is a category Home Assistant
loads for custom integrations; the keys are prefixed with "logbook_".)

Attribute values in the placeholders (fan_mode, preset_mode) are translated
with the integration's own climate strings:

    "entity": {"climate": {"hysen2pfc": {"state_attributes": {
        "fan_mode": {"state": {"low": "...", ...}},
        "preset_mode": {"state": {"today": "...", ...}}}}}}

falling back to Home Assistant's climate translations, then the raw value.
"""

import logging

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import translation

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_MSG_CATEGORY = "exceptions"
_ENTITY_CATEGORY = "entity"
_CLIMATE_CATEGORY = "entity_component"

# Placeholder name -> climate state attribute whose value it holds.
_VALUE_PLACEHOLDERS = {"fan_mode": "fan_mode", "preset_mode": "preset_mode"}


async def async_preload_logbook_translations(hass: HomeAssistant) -> None:
    """Load (into HA's cache) the translations logbook rendering needs."""
    language = hass.config.language
    try:
        await translation.async_get_translations(hass, language, _MSG_CATEGORY, {DOMAIN})
        await translation.async_get_translations(hass, language, _ENTITY_CATEGORY, {DOMAIN})
        await translation.async_get_translations(
            hass, language, _CLIMATE_CATEGORY, {"climate"}
        )
    except Exception as exc:  # never block a command because of translations
        _LOGGER.debug("Could not preload logbook translations: %s", exc)


@callback
def _translate_value(hass: HomeAssistant, language: str, attribute: str, value: str) -> str:
    """Translate a climate attribute value (own strings, then HA's, then raw)."""
    own = translation.async_get_cached_translations(
        hass, language, _ENTITY_CATEGORY, DOMAIN
    )
    key = (
        f"component.{DOMAIN}.entity.climate.{DOMAIN}"
        f".state_attributes.{attribute}.state.{value}"
    )
    if key in own:
        return own[key]
    core = translation.async_get_cached_translations(
        hass, language, _CLIMATE_CATEGORY, "climate"
    )
    return core.get(
        f"component.climate.entity_component._.state_attributes.{attribute}.state.{value}",
        value,
    )


@callback
def async_render_logbook_message(
    hass: HomeAssistant, key: str, placeholders: dict, fallback: str
) -> str:
    """Return the message for key in the system language, or fallback."""
    language = hass.config.language
    try:
        placeholders = dict(placeholders)
        for name, attribute in _VALUE_PLACEHOLDERS.items():
            if value := placeholders.get(name):
                placeholders[name] = _translate_value(hass, language, attribute, value)
        own = translation.async_get_cached_translations(
            hass, language, _MSG_CATEGORY, DOMAIN
        )
        template = own.get(f"component.{DOMAIN}.{_MSG_CATEGORY}.{key}.message")
        if template:
            return template.format(**placeholders)
    except Exception as exc:  # malformed translation -> fall back to English
        _LOGGER.debug("Could not render logbook message %s: %s", key, exc)
    return fallback
