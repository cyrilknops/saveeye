"""SaveEye in a real (test) Home Assistant with a mocked MQTT broker."""

import json

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_mqtt_message  # noqa: E402

from custom_components.saveeye.const import DOMAIN  # noqa: E402

MSG = {
    "saveeyeDeviceSerialNumber": "J1ZDOZQ2",
    "meterType": "Fluvius",
    "wifiRssi": -61,
    "activeActualConsumption": {"total": 1240, "L1": 800, "L2": 240, "L3": 200},
    "activeActualProduction": {"total": 0},
    "activeTotalConsumption": {"total": 12345678},
    "activeTotalProduction": {"total": 2345678},
    "rmsVoltage": {"L1": 231.4},
    "rmsCurrent": {"L1": 3480},
}


async def test_sensors_from_message(hass, mqtt_mock):
    entry = MockConfigEntry(domain=DOMAIN, unique_id="J1ZDOZQ2", data={"topic": "saveeye/telemetry"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    async_fire_mqtt_message(hass, "saveeye/telemetry", json.dumps(MSG))
    await hass.async_block_till_done()

    imp = hass.states.get("sensor.saveeye_power_import")
    assert imp is not None and float(imp.state) == 1240
    assert imp.attributes["unit_of_measurement"] == "W"
    energy = hass.states.get("sensor.saveeye_energy_import")
    assert energy.attributes["unit_of_measurement"] == "kWh"
    assert float(energy.state) == pytest.approx(12345.678)
    assert float(hass.states.get("sensor.saveeye_net_power").state) == 1240
    assert float(hass.states.get("sensor.saveeye_current_l1").state) == pytest.approx(3.48)
    # Not sent: no sensor
    assert hass.states.get("sensor.saveeye_voltage_l2") is None
    # A message of another SaveEye on the same topic is ignored
    async_fire_mqtt_message(hass, "saveeye/telemetry", json.dumps(dict(MSG, saveeyeDeviceSerialNumber="OTHER",
                                                                        activeActualConsumption={"total": 5})))
    await hass.async_block_till_done()
    assert float(hass.states.get("sensor.saveeye_power_import").state) == 1240


async def test_discovery_flow(hass, mqtt_mock):
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "mqtt"},
        data=__import__("homeassistant.helpers.service_info.mqtt", fromlist=["MqttServiceInfo"]).MqttServiceInfo(
            topic="saveeye/telemetry", payload=json.dumps(MSG), qos=0, retain=False,
            subscribed_topic="saveeye/telemetry", timestamp=None,
        ),
    )
    assert result["type"] == "form" and result["step_id"] == "confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    assert result["result"].unique_id == "J1ZDOZQ2"


async def test_bad_discovery_aborts(hass, mqtt_mock):
    from homeassistant.helpers.service_info.mqtt import MqttServiceInfo

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "mqtt"},
        data=MqttServiceInfo(topic="saveeye/telemetry", payload="not json", qos=0, retain=False,
                             subscribed_topic="saveeye/telemetry", timestamp=None),
    )
    assert result["type"] == "abort"
