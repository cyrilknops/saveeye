"""SaveEye sensors: one MQTT subscription per device, sensors appear when the meter sends them."""

from __future__ import annotations

from datetime import timedelta
import json
import logging
import time
from typing import Any

from homeassistant.components import mqtt
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_TOPIC, DEFAULT_TOPIC, DOMAIN, STALE_AFTER
from .parser import FIELDS_BY_KEY, NET_POWER, Field, parse, serial_of

_LOGGER = logging.getLogger(__name__)

NET_FIELD = Field(NET_POWER, (), "W", "power", "measurement", precision=0)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = SaveEyeHub(hass, entry, async_add_entities)
    await hub.async_start()
    entry.async_on_unload(hub.async_stop)


class SaveEyeHub:
    """Takes the MQTT messages of one SaveEye and keeps the latest values."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
        self.hass = hass
        self.entry = entry
        self._add = add
        self.topic = entry.data.get(CONF_TOPIC, DEFAULT_TOPIC)
        # Discovered entries have the serial as unique id; a manual entry learns it from the first message
        uid = entry.unique_id or ""
        self.serial: str | None = None if uid.startswith("topic:") else uid
        self.values: dict[str, Any] = {}
        self.last_seen = 0.0
        self.meter_type: str | None = None
        self._made: set[str] = set()
        self._unsubs: list = []
        self.signal = f"{DOMAIN}_{entry.entry_id}"

    @property
    def device_id(self) -> str:
        return self.serial or self.entry.entry_id

    @property
    def available(self) -> bool:
        return self.last_seen > 0 and time.monotonic() - self.last_seen < STALE_AFTER

    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.device_id)},
            name="SaveEye",
            manufacturer="SaveEye",
            model=f"Energy meter module{f' ({self.meter_type})' if self.meter_type else ''}",
            serial_number=self.serial,
        )

    async def async_start(self) -> None:
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            _LOGGER.error("MQTT is not ready; SaveEye cannot subscribe to %s", self.topic)
            return
        self._unsubs.append(await mqtt.async_subscribe(self.hass, self.topic, self._message, qos=0))
        # Unavailable when the SaveEye stops sending
        self._unsubs.append(async_track_time_interval(self.hass, self._check_stale, timedelta(seconds=60)))

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    @callback
    def _check_stale(self, _now) -> None:
        async_dispatcher_send(self.hass, self.signal)

    @callback
    def _message(self, msg) -> None:
        try:
            payload = json.loads(msg.payload)
        except (TypeError, ValueError):
            _LOGGER.debug("SaveEye: no JSON on %s", msg.topic)
            return
        if not isinstance(payload, dict):
            return
        serial = serial_of(payload)
        if self.serial and serial and serial != self.serial:
            return  # another SaveEye on the same topic
        if not self.serial and serial:
            self.serial = serial
        values = parse(payload)
        if not values:
            return
        self.meter_type = values.get("meter_type", self.meter_type)
        self.values.update(values)
        self.last_seen = time.monotonic()
        new = [k for k in values if k not in self._made and (k in FIELDS_BY_KEY or k == NET_POWER)]
        if new:
            self._made.update(new)
            self._add(SaveEyeSensor(self, FIELDS_BY_KEY.get(k, NET_FIELD)) for k in new)
        async_dispatcher_send(self.hass, self.signal)


class SaveEyeSensor(SensorEntity):
    """One value of the SaveEye."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: SaveEyeHub, field: Field) -> None:
        self._hub = hub
        self._field = field
        self._attr_translation_key = field.key
        self._attr_unique_id = f"{hub.device_id}_{field.key}"
        self._attr_device_info = hub.device_info()
        self._attr_entity_registry_enabled_default = field.enabled
        if field.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if field.unit:
            self._attr_native_unit_of_measurement = field.unit
        if field.device_class:
            self._attr_device_class = SensorDeviceClass(field.device_class)
        if field.state_class:
            self._attr_state_class = SensorStateClass(field.state_class)
        if field.display_unit:
            self._attr_suggested_unit_of_measurement = field.display_unit
        if field.precision is not None:
            self._attr_suggested_display_precision = field.precision

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(self.hass, self._hub.signal, self.async_write_ha_state))

    @property
    def available(self) -> bool:
        return self._hub.available and self._field.key in self._hub.values

    @property
    def native_value(self) -> Any:
        return self._hub.values.get(self._field.key)
