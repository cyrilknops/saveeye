# SaveEye for Home Assistant

Custom integration for the **SaveEye** energy meter module. It reads the SaveEye **locally over MQTT**:
no cloud, no YAML. Home Assistant finds the SaveEye by itself as soon as it sends its first message.

## What you get

| Sensor | Unit | On by default |
|---|---|---|
| Power import / export, total and per phase | W | yes |
| Net power (import − export) | W | yes |
| Energy import / export (for the Energy dashboard) | kWh | yes |
| Energy import / export per phase | kWh | no |
| Voltage and current per phase | V, A | yes |
| Wi-Fi signal, meter type | dBm | yes (diagnostic) |
| Reactive power and energy, power factor | var, kWh, % | no |

Sensors only appear for the values your meter sends (a one-phase meter gets no L2/L3 sensors).
When the SaveEye stops sending for 5 minutes, the sensors are unavailable.

## Install

1. You need an MQTT broker in Home Assistant, for example the **Mosquitto broker** add-on, and the **MQTT** integration.
2. Install this integration with HACS (custom repository `cyrilknops/saveeye`, type *Integration*), or copy
   `custom_components/saveeye` to `config/custom_components/saveeye`. Restart Home Assistant.
3. In the **SaveEye app**, open the MQTT settings of the device:
   - Broker: the IP address of Home Assistant (or `mqtt://homeassistant.local`), port `1883`
   - User name and password: a Home Assistant user that may use the broker (make a separate user for this)
   - Note: SaveEye stores these settings on its server in plain text.
4. Within a minute Home Assistant shows **SaveEye** under *Settings → Devices & services → Discovered*. Click **Add**.

No discovery? Add the integration by hand and give the topic (default `saveeye/telemetry`).

## Energy dashboard

*Settings → Dashboards → Energy → Electricity grid*: choose **Energy import** as "Grid consumption" and
**Energy export** as "Return to grid".

## Data format

The integration reads the JSON that the SaveEye sends on `saveeye/telemetry`
(fields such as `activeActualConsumption.total`, `activeTotalConsumption.total`, `rmsVoltage.L1`),
and also the flat fields of older firmware (`currentConsumptionWatt`, `totalConsumptionWh`).

## Licence

MIT
