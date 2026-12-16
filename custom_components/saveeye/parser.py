"""SaveEye payload: sensor descriptions and the JSON -> value step.

No Home Assistant imports here, so this file can be tested on its own.
The field names come from the SaveEye HA guide (configs/HA-general-config.yml) and from
older firmware (flat fields currentConsumptionWatt / totalConsumptionWh).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

PHASES = ("L1", "L2", "L3")


@dataclass(frozen=True)
class Field:
    """One sensor: where its value is in the JSON and how to show it."""

    key: str  # unique per device, also the translation key
    path: tuple[str, ...]  # path in the JSON
    unit: str | None = None
    device_class: str | None = None  # HA SensorDeviceClass value
    state_class: str | None = None  # HA SensorStateClass value
    display_unit: str | None = None  # suggested unit in HA (kWh, A)
    enabled: bool = True
    diagnostic: bool = False
    precision: int | None = None
    fallback: tuple[str, ...] | None = None  # older firmware: flat field
    phase: str | None = None


def _group(base: str, json_key: str, unit: str, device_class: str, state_class: str, *,
           display_unit: str | None = None, total_on: bool = True, phases_on: bool = True,
           precision: int | None = None, fallback: tuple[str, ...] | None = None) -> list[Field]:
    out = [Field(f"{base}", (json_key, "total"), unit, device_class, state_class, display_unit,
                 total_on, precision=precision, fallback=fallback)]
    out += [Field(f"{base}_{p.lower()}", (json_key, p), unit, device_class, state_class, display_unit,
                  phases_on, precision=precision, phase=p) for p in PHASES]
    return out


FIELDS: list[Field] = [
    # Power now
    *_group("power_import", "activeActualConsumption", "W", "power", "measurement",
            precision=0, fallback=("currentConsumptionWatt",)),
    *_group("power_export", "activeActualProduction", "W", "power", "measurement", precision=0),
    # Energy counters (Energy dashboard: grid import and export)
    *_group("energy_import", "activeTotalConsumption", "Wh", "energy", "total_increasing",
            display_unit="kWh", phases_on=False, precision=3, fallback=("totalConsumptionWh",)),
    *_group("energy_export", "activeTotalProduction", "Wh", "energy", "total_increasing",
            display_unit="kWh", phases_on=False, precision=3),
    # Grid
    *[Field(f"voltage_{p.lower()}", ("rmsVoltage", p), "V", "voltage", "measurement", precision=1, phase=p)
      for p in PHASES],
    *[Field(f"current_{p.lower()}", ("rmsCurrent", p), "mA", "current", "measurement", display_unit="A",
            precision=2, phase=p) for p in PHASES],
    # Off by default: reactive values and power factor
    *_group("reactive_power_import", "reactiveActualConsumption", "var", "reactive_power", "measurement",
            total_on=False, phases_on=False, precision=0),
    *_group("reactive_power_export", "reactiveActualProduction", "var", "reactive_power", "measurement",
            total_on=False, phases_on=False, precision=0),
    *_group("reactive_energy_import", "reactiveTotalConsumption", "Wh", "energy", "total_increasing",
            display_unit="kWh", total_on=False, phases_on=False, precision=3),
    *_group("reactive_energy_export", "reactiveTotalProduction", "Wh", "energy", "total_increasing",
            display_unit="kWh", total_on=False, phases_on=False, precision=3),
    *_group("power_factor", "powerFactor", "%", "power_factor", "measurement",
            total_on=False, phases_on=False, precision=0),
    # Device
    Field("wifi_rssi", ("wifiRssi",), "dBm", "signal_strength", "measurement", diagnostic=True, precision=0),
    Field("meter_type", ("meterType",), diagnostic=True),
    Field("meter_serial", ("meterSerialNumber",), diagnostic=True, enabled=False),
]

FIELDS_BY_KEY = {f.key: f for f in FIELDS}
NET_POWER = "power_net"  # computed: import - export


def _dig(data: Any, path: tuple[str, ...]) -> Any:
    for part in path:
        if not isinstance(data, dict) or part not in data:
            return None
        data = data[part]
    return data


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def serial_of(payload: dict[str, Any]) -> str | None:
    """The SaveEye serial number (the unique id of the device)."""
    s = payload.get("saveeyeDeviceSerialNumber") or payload.get("deviceSerialNumber")
    return str(s).strip() if s else None


def parse(payload: dict[str, Any]) -> dict[str, Any]:
    """All values that are in this message, by sensor key."""
    out: dict[str, Any] = {}
    for f in FIELDS:
        raw = _dig(payload, f.path)
        if raw is None and f.fallback:
            raw = _dig(payload, f.fallback)
        if raw is None:
            continue
        if f.unit is None:  # text (meter type, serial)
            out[f.key] = str(raw)
            continue
        val = _num(raw)
        if val is not None:
            out[f.key] = val
    # Net power: what goes in minus what goes out (negative = export)
    imp, exp = out.get("power_import"), out.get("power_export")
    if imp is not None or exp is not None:
        out[NET_POWER] = (imp or 0.0) - (exp or 0.0)
    return out
