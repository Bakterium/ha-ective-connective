"""Unit tests for ECTIVE connECTIVE entity definitions and lambdas."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
import sys
import types
import unittest

# 1. Setup mock Home Assistant environment before importing integration modules
for mod in [
    "homeassistant",
    "homeassistant.components",
    "homeassistant.components.sensor",
    "homeassistant.components.binary_sensor",
    "homeassistant.components.switch",
    "homeassistant.components.number",
    "homeassistant.components.select",
    "homeassistant.components.button",
    "homeassistant.const",
    "homeassistant.core",
    "homeassistant.helpers",
    "homeassistant.helpers.entity_platform",
    "homeassistant.helpers.update_coordinator",
    "homeassistant.config_entries",
    "homeassistant.components.bluetooth",
    "homeassistant.exceptions",
    "homeassistant.helpers.device_registry",
    "bleak",
    "bleak.backends",
    "bleak.backends.characteristic",
    "bleak.backends.device",
    "bleak.exc",
    "bleak_retry_connector",
]:
    if mod not in sys.modules:
        sys.modules[mod] = types.ModuleType(mod)

sys.modules["bleak"].BleakClient = object
sys.modules["bleak.backends.characteristic"].BleakGATTCharacteristic = object
sys.modules["bleak.backends.device"].BLEDevice = object
sys.modules["bleak.exc"].BleakError = Exception
sys.modules["bleak_retry_connector"].establish_connection = lambda *args, **kwargs: None
sys.modules["bleak_retry_connector"].BleakClientWithServiceCache = object
sys.modules["bleak_retry_connector"].close_stale_connections_by_address = lambda addr: None
sys.modules["homeassistant.helpers.device_registry"].CONNECTION_BLUETOOTH = "bluetooth"
sys.modules["homeassistant.helpers.device_registry"].DeviceInfo = dict


class DummyEnum(str, Enum):
    PASS = "pass"
    ENUM = "enum"
    BATTERY = "battery"
    VOLTAGE = "voltage"
    CURRENT = "current"
    POWER = "power"
    ENERGY = "energy"
    TEMPERATURE = "temperature"
    FREQUENCY = "frequency"
    DURATION = "duration"
    MEASUREMENT = "measurement"
    TOTAL = "total"
    TOTAL_INCREASING = "total_increasing"
    PROBLEM = "problem"
    RUNNING = "running"
    SWITCH = "switch"
    RESTART = "restart"
    HEAT = "heat"
    BATTERY_CHARGING = "battery_charging"
    PLUG = "plug"
    BOX = "box"
    SLIDER = "slider"
    CONFIG = "config"
    DIAGNOSTIC = "diagnostic"


class GenericMock:
    def __class_getitem__(cls, item):
        return cls

from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True, kw_only=True)
class MockEntityDescription:
    key: str = ""
    device_class: Any = None
    entity_category: Any = None
    entity_registry_enabled_default: bool = True
    icon: str | None = None
    name: str | None = None
    translation_key: str | None = None
    native_unit_of_measurement: str | None = None
    state_class: Any = None
    suggested_display_precision: int | None = None
    native_min_value: float | None = None
    native_max_value: float | None = None
    native_step: float | None = None
    mode: Any = None
    options: list[str] | None = None

class MockCoordinatorEntity(GenericMock):
    pass

class MockSensorEntity:
    pass

class MockBinarySensorEntity:
    pass

class MockSwitchEntity:
    pass

class MockNumberEntity:
    pass

class MockSelectEntity:
    pass

class MockButtonEntity:
    pass

sys.modules["homeassistant.components.sensor"].SensorDeviceClass = DummyEnum
sys.modules["homeassistant.components.sensor"].SensorStateClass = DummyEnum
sys.modules["homeassistant.components.sensor"].SensorEntity = MockSensorEntity
sys.modules["homeassistant.components.sensor"].SensorEntityDescription = MockEntityDescription

sys.modules["homeassistant.components.binary_sensor"].BinarySensorDeviceClass = DummyEnum
sys.modules["homeassistant.components.binary_sensor"].BinarySensorEntity = MockBinarySensorEntity
sys.modules["homeassistant.components.binary_sensor"].BinarySensorEntityDescription = MockEntityDescription

sys.modules["homeassistant.components.switch"].SwitchDeviceClass = DummyEnum
sys.modules["homeassistant.components.switch"].SwitchEntity = MockSwitchEntity
sys.modules["homeassistant.components.switch"].SwitchEntityDescription = MockEntityDescription

sys.modules["homeassistant.components.number"].NumberDeviceClass = DummyEnum
sys.modules["homeassistant.components.number"].NumberMode = DummyEnum
sys.modules["homeassistant.components.number"].NumberEntity = MockNumberEntity
sys.modules["homeassistant.components.number"].NumberEntityDescription = MockEntityDescription

sys.modules["homeassistant.components.select"].SelectEntity = MockSelectEntity
sys.modules["homeassistant.components.select"].SelectEntityDescription = MockEntityDescription

sys.modules["homeassistant.components.button"].ButtonDeviceClass = DummyEnum
sys.modules["homeassistant.components.button"].ButtonEntity = MockButtonEntity
sys.modules["homeassistant.components.button"].ButtonEntityDescription = MockEntityDescription

sys.modules["homeassistant.helpers.update_coordinator"].CoordinatorEntity = MockCoordinatorEntity
sys.modules["homeassistant.helpers.update_coordinator"].DataUpdateCoordinator = GenericMock
sys.modules["homeassistant.helpers.update_coordinator"].UpdateFailed = Exception
sys.modules["homeassistant.exceptions"].HomeAssistantError = Exception
sys.modules["homeassistant.core"].HomeAssistant = object
sys.modules["homeassistant.core"].callback = lambda f: f
sys.modules["homeassistant.helpers.entity_platform"].AddEntitiesCallback = object
sys.modules["homeassistant.config_entries"].ConfigEntry = GenericMock
sys.modules["homeassistant.const"].EntityCategory = DummyEnum
sys.modules["homeassistant.const"].Platform = DummyEnum
sys.modules["homeassistant.const"].CONF_NAME = "name"
sys.modules["homeassistant.const"].CONF_ADDRESS = "address"

class UnitOfElectricPotential(str, Enum):
    VOLT = "V"

class UnitOfElectricCurrent(str, Enum):
    AMPERE = "A"

class UnitOfPower(str, Enum):
    WATT = "W"

class UnitOfEnergy(str, Enum):
    WATT_HOUR = "Wh"
    KILO_WATT_HOUR = "kWh"

class UnitOfTemperature(str, Enum):
    CELSIUS = "°C"

class UnitOfTime(str, Enum):
    MINUTES = "min"
    DAYS = "d"

class UnitOfFrequency(str, Enum):
    HERTZ = "Hz"

sys.modules["homeassistant.const"].PERCENTAGE = "%"
sys.modules["homeassistant.const"].UnitOfElectricPotential = UnitOfElectricPotential
sys.modules["homeassistant.const"].UnitOfElectricCurrent = UnitOfElectricCurrent
sys.modules["homeassistant.const"].UnitOfPower = UnitOfPower
sys.modules["homeassistant.const"].UnitOfEnergy = UnitOfEnergy
sys.modules["homeassistant.const"].UnitOfTemperature = UnitOfTemperature
sys.modules["homeassistant.const"].UnitOfTime = UnitOfTime
sys.modules["homeassistant.const"].UnitOfFrequency = UnitOfFrequency

# Setup package path for custom_components.ective_connective
COMPONENT_DIR = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "ective_connective"
)

import importlib.util

pkg = types.ModuleType("custom_components")
pkg.__path__ = [str(COMPONENT_DIR.parent)]
sys.modules["custom_components"] = pkg

ective_pkg = types.ModuleType("custom_components.ective_connective")
ective_pkg.__path__ = [str(COMPONENT_DIR)]
ective_pkg.EctiveConfigEntry = object
sys.modules["custom_components.ective_connective"] = ective_pkg

from custom_components.ective_connective.const import ALARM_BIT_DEFINITIONS
from custom_components.ective_connective.protocols import (
    BmxDeviceSettings,
    BmxLiveData,
    ChargeClassicLiveData,
    DeviceFamily,
    DscProDeviceSettings,
    DscProLiveData,
    InverterProDeviceSettings,
    InverterProLiveData,
    JbdLiveData,
    LcDeviceSettings,
    LcLiveData,
    LfpLiveData,
    SbbProDeviceSettings,
    SbbProLiveData,
    SbcDeviceSettings,
    SbcLiveData,
    ScProDeviceSettings,
    ScProLiveData,
)


def _load_mod(name: str):
    spec = importlib.util.spec_from_file_location(
        f"custom_components.ective_connective.{name}", COMPONENT_DIR / f"{name}.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"custom_components.ective_connective.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


sensor_mod = _load_mod("sensor")
binary_sensor_mod = _load_mod("binary_sensor")
switch_mod = _load_mod("switch")
number_mod = _load_mod("number")
select_mod = _load_mod("select")
button_mod = _load_mod("button")


class TestEntityDefinitions(unittest.TestCase):
    """Test entity definitions and value extractors across all ECTIVE device families."""

    def test_sc_pro_sensors(self) -> None:
        live = ScProLiveData(
            system_voltage_setting=12,
            battery_soc=90,
            battery_voltage=13.6,
            charging_current=15.2,
            charging_power=206,
            controller_temperature=25,
            battery_temperature=24,
            dc_load_voltage=12.5,
            dc_load_current=0.8,
            dc_load_power=10,
            solar_panel_voltage=38.4,
            max_power_today=350,
            power_generation_today=1200,
            electricity_consumption_today=50,
            dc_load_on=True,
            charging_status="mppt_charge",
            failure_alarm_raw=0,
            active_alarms=[],
            total_running_days=10,
            cumulative_power_generation=5000,
            cumulative_power_consumption=200,
            force_equalizing_charge=False,
            dc_load_short_circuit_protection=False,
        )
        for desc in sensor_mod.SC_PRO_SENSORS:
            val = desc.value_fn(live)
            self.assertIsNotNone(desc.key)

        for desc in binary_sensor_mod.SC_PRO_BINARY_SENSORS:
            _ = desc.is_on_fn(live)

    def test_dsc_pro_sensors(self) -> None:
        live = DscProLiveData(
            battery_voltage=13.4,
            charging_current=20.0,
            start_battery_voltage=12.6,
            start_battery_charging=True,
        )
        for desc in sensor_mod.DSC_PRO_SENSORS:
            val = desc.value_fn(live)
            self.assertIsNotNone(desc.key)

        for desc in binary_sensor_mod.DSC_PRO_BINARY_SENSORS:
            _ = desc.is_on_fn(live)

    def test_inverter_pro_sensors(self) -> None:
        live = InverterProLiveData(
            ac_output_voltage=230.1,
            ac_output_power=500,
            ac_grid_voltage=231.0,
            battery_voltage=12.8,
            inverter_on=True,
            power_assist_active=False,
        )
        for desc in sensor_mod.INVERTER_PRO_SENSORS:
            _ = desc.value_fn(live)

        for desc in binary_sensor_mod.INVERTER_PRO_BINARY_SENSORS:
            _ = desc.is_on_fn(live)

        for desc in switch_mod.INVERTER_PRO_SWITCHES:
            self.assertIsNotNone(desc.key)

        for desc in number_mod.INVERTER_PRO_NUMBERS:
            self.assertIsNotNone(desc.key)

    def test_bmx_sensors(self) -> None:
        live = BmxLiveData(
            soc=85,
            remaining_capacity=85.0,
            voltage=13.2,
            current=12.5,
            power=165,
            current_direction="charge",
        )
        for desc in sensor_mod.BMX_SENSORS:
            _ = desc.value_fn(live)

        for desc in binary_sensor_mod.BMX_BINARY_SENSORS:
            _ = desc.is_on_fn(live)

        for desc in number_mod.BMX_NUMBERS:
            self.assertIsNotNone(desc.key)

    def test_sbb_and_sbc_sensors(self) -> None:
        sbb_live = SbbProLiveData(
            alternator_voltage=14.2,
            battery_voltage=13.5,
            battery_current=30.0,
            ignition_on=True,
        )
        for desc in sensor_mod.SBB_PRO_SENSORS:
            _ = desc.value_fn(sbb_live)

        for desc in binary_sensor_mod.SBB_PRO_BINARY_SENSORS:
            _ = desc.is_on_fn(sbb_live)

        sbc_live = SbcLiveData(
            ac_voltage=230.0,
            alternator_voltage=14.0,
            pv_voltage=35.0,
            battery_voltage=13.8,
            battery_current=45.0,
            ignition_on=True,
        )
        for desc in sensor_mod.SBC_SENSORS:
            _ = desc.value_fn(sbc_live)

        for desc in binary_sensor_mod.SBC_BINARY_SENSORS:
            _ = desc.is_on_fn(sbc_live)

        for desc in switch_mod.SBC_SWITCHES:
            self.assertIsNotNone(desc.key)

    def test_battery_sensors(self) -> None:
        jbd = JbdLiveData(
            voltage=13.3,
            current=10.0,
            soc=92,
            remaining_capacity=92.0,
            charge_mos_enabled=True,
            discharge_mos_enabled=True,
            cell_voltages=[3325, 3326, 3324, 3325],
        )
        for desc in sensor_mod.BATTERY_SENSORS:
            _ = desc.value_fn(jbd)

        for desc in binary_sensor_mod.BATTERY_BINARY_SENSORS:
            _ = desc.is_on_fn(jbd)

        for desc in switch_mod.JBD_SWITCHES:
            self.assertIsNotNone(desc.key)

        for desc in switch_mod.LC_SWITCHES:
            self.assertIsNotNone(desc.key)


if __name__ == "__main__":
    unittest.main()
