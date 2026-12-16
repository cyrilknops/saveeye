"""Config flow for SaveEye: found by MQTT discovery, or set up by hand with a topic."""

from __future__ import annotations

import json
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.service_info.mqtt import MqttServiceInfo

from .const import CONF_TOPIC, DEFAULT_TOPIC, DOMAIN
from .parser import serial_of


class SaveEyeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a SaveEye."""

    VERSION = 1

    def __init__(self) -> None:
        self._topic = DEFAULT_TOPIC
        self._serial: str | None = None

    async def async_step_mqtt(self, discovery_info: MqttServiceInfo) -> ConfigFlowResult:
        """A message came in on a SaveEye topic."""
        try:
            payload = json.loads(discovery_info.payload)
        except (TypeError, ValueError):
            return self.async_abort(reason="invalid_discovery_info")
        if not isinstance(payload, dict) or not (serial := serial_of(payload)):
            return self.async_abort(reason="invalid_discovery_info")
        self._serial = serial
        self._topic = discovery_info.topic
        await self.async_set_unique_id(serial)
        self._abort_if_unique_id_configured(updates={CONF_TOPIC: self._topic})
        self.context["title_placeholders"] = {"serial": serial}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=f"SaveEye {self._serial}", data={CONF_TOPIC: self._topic})
        return self.async_show_form(
            step_id="confirm", description_placeholders={"serial": self._serial or "", "topic": self._topic}
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """By hand: the topic the SaveEye sends to. The serial comes with the first message."""
        if user_input is not None:
            topic = user_input[CONF_TOPIC].strip()
            await self.async_set_unique_id(f"topic:{topic}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="SaveEye", data={CONF_TOPIC: topic})
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required(CONF_TOPIC, default=DEFAULT_TOPIC): str})
        )
