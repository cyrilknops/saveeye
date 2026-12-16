"""Tests for the SaveEye payload parser (no Home Assistant needed)."""

import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "saveeye_parser", Path(__file__).parents[1] / "custom_components" / "saveeye" / "parser.py"
)
parser = importlib.util.module_from_spec(_spec)
sys.modules['saveeye_parser'] = parser
_spec.loader.exec_module(parser)

THREE_PHASE = {
    "saveeyeDeviceSerialNumber": "J1ZDOZQ2",
    "meterType": "Fluvius",
    "meterSerialNumber": "1SAG1100000000",
    "timestamp": "2026-12-16T22:10:00Z",
    "wifiRssi": -61,
    "activeActualConsumption": {"total": 1240, "L1": 800, "L2": 240, "L3": 200},
    "activeActualProduction": {"total": 0, "L1": 0, "L2": 0, "L3": 0},
    "activeTotalConsumption": {"total": 12345678, "L1": 4000000, "L2": 4000000, "L3": 4345678},
    "activeTotalProduction": {"total": 2345678},
    "rmsVoltage": {"L1": 231.4, "L2": 229.9, "L3": 232.0},
    "rmsCurrent": {"L1": 3480, "L2": 1050, "L3": 870},
    "powerFactor": {"total": 97},
}


def test_three_phase():
    v = parser.parse(THREE_PHASE)
    assert v["power_import"] == 1240
    assert v["power_import_l1"] == 800
    assert v["power_export"] == 0
    assert v["power_net"] == 1240
    assert v["energy_import"] == 12345678
    assert v["energy_export"] == 2345678
    assert v["voltage_l2"] == 229.9
    assert v["current_l1"] == 3480
    assert v["wifi_rssi"] == -61
    assert v["meter_type"] == "Fluvius"
    assert v["power_factor"] == 97
    assert "energy_export_l1" not in v
    assert parser.serial_of(THREE_PHASE) == "J1ZDOZQ2"


def test_export_makes_net_negative():
    p = dict(THREE_PHASE, activeActualConsumption={"total": 0}, activeActualProduction={"total": 1800})
    assert parser.parse(p)["power_net"] == -1800


def test_one_phase_has_no_l2_l3():
    p = {"saveeyeDeviceSerialNumber": "X", "activeActualConsumption": {"total": 500, "L1": 500},
         "rmsVoltage": {"L1": 230}}
    v = parser.parse(p)
    assert "power_import_l2" not in v and "voltage_l3" not in v
    assert v["voltage_l1"] == 230


def test_old_firmware_flat_fields():
    p = {"saveeyeDeviceSerialNumber": "X", "currentConsumptionWatt": "312", "totalConsumptionWh": 99887}
    v = parser.parse(p)
    assert v["power_import"] == 312
    assert v["energy_import"] == 99887
    assert v["power_net"] == 312


def test_bad_values_are_skipped():
    p = {"activeActualConsumption": {"total": "n/a", "L1": None}, "wifiRssi": True}
    assert parser.parse(p) == {}


def test_keys_are_unique():
    keys = [f.key for f in parser.FIELDS]
    assert len(keys) == len(set(keys))
