"""Sensor entities for all ECTIVE connECTIVE Bluetooth devices."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EctiveConfigEntry
from .const import ALARM_BIT_DEFINITIONS, CHARGING_MODES
from .coordinator import EctiveCoordinator, EctiveData
from .protocols import DeviceFamily


@dataclass(frozen=True, kw_only=True)
class EctiveSensorEntityDescription(SensorEntityDescription):
    """Describe an ECTIVE sensor entity."""

    value_fn: Callable[[Any], Any]
    extra_attrs_fn: Callable[[Any], dict[str, Any]] | None = None


# --- 1. SC PRO SENSORS ---
SC_PRO_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="battery_soc",
        translation_key="battery_soc",
        name="Batterie Ladezustand (SOC)",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "battery_soc", None),
    ),
    EctiveSensorEntityDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        name="Batteriespannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "battery_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="charging_current",
        translation_key="charging_current",
        name="Ladestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "charging_current", None),
    ),
    EctiveSensorEntityDescription(
        key="charging_power",
        translation_key="charging_power",
        name="Ladeleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "charging_power", None),
    ),
    EctiveSensorEntityDescription(
        key="solar_panel_voltage",
        translation_key="solar_panel_voltage",
        name="Solarmodulspannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "solar_panel_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="controller_temperature",
        translation_key="controller_temperature",
        name="Reglertemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda live: getattr(live, "controller_temperature", None),
    ),
    EctiveSensorEntityDescription(
        key="battery_temperature",
        translation_key="battery_temperature",
        name="Batterietemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "battery_temperature", None),
    ),
    EctiveSensorEntityDescription(
        key="dc_load_voltage",
        translation_key="dc_load_voltage",
        name="Lastausgangsspannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "dc_load_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="dc_load_current",
        translation_key="dc_load_current",
        name="Lastausgangsstrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "dc_load_current", None),
    ),
    EctiveSensorEntityDescription(
        key="dc_load_power",
        translation_key="dc_load_power",
        name="Lastausgangsleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "dc_load_power", None),
    ),
    EctiveSensorEntityDescription(
        key="power_generation_today",
        translation_key="power_generation_today",
        name="Ertrag Heute",
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda live: getattr(live, "power_generation_today", None),
    ),
    EctiveSensorEntityDescription(
        key="cumulative_power_generation",
        translation_key="cumulative_power_generation",
        name="Ertrag Gesamt",
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda live: getattr(live, "cumulative_power_generation", None),
    ),
    EctiveSensorEntityDescription(
        key="charging_status",
        translation_key="charging_status",
        name="Ladestatus",
        device_class=SensorDeviceClass.ENUM,
        options=list(CHARGING_MODES.values()),
        value_fn=lambda live: (
            val
            if (val := getattr(live, "charging_status", None)) in CHARGING_MODES.values()
            else None
        ),
    ),
)

# --- 2. DSC PRO SENSORS ---
DSC_PRO_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="dsc_battery_voltage",
        translation_key="battery_voltage",
        name="Versorgerbatterie Spannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "battery_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_charging_current",
        translation_key="charging_current",
        name="Versorgerbatterie Ladestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "charging_current", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_battery_power",
        translation_key="battery_power",
        name="Versorgerbatterie Ladeleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "battery_power", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_start_battery_voltage",
        translation_key="start_battery_voltage",
        name="Starterbatterie Spannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "start_battery_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_start_battery_current",
        translation_key="start_battery_current",
        name="Starterbatterie Ladestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "start_battery_current", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_solar_voltage",
        translation_key="solar_voltage",
        name="Solarmodulspannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "solar_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_solar_power",
        translation_key="solar_power",
        name="Solarleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "solar_power", None),
    ),
    EctiveSensorEntityDescription(
        key="dsc_charging_status",
        translation_key="charging_status",
        name="Ladestatus",
        device_class=SensorDeviceClass.ENUM,
        options=["boost_charge", "current_limit", "equalizing_charge", "flood", "mppt_charge", "no_charge", "open_charge"],
        value_fn=lambda live: getattr(live, "charging_status_name", None),
    ),
)

# --- 3. INVERTER PRO SENSORS ---
INVERTER_PRO_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="ac_output_voltage",
        translation_key="ac_output_voltage",
        name="AC Ausgangsspannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "ac_output_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="ac_output_current",
        translation_key="ac_output_current",
        name="AC Ausgangsstrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "ac_output_current", None),
    ),
    EctiveSensorEntityDescription(
        key="ac_output_power",
        translation_key="ac_output_power",
        name="AC Ausgangsleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "ac_output_power", None),
    ),
    EctiveSensorEntityDescription(
        key="ac_grid_voltage",
        translation_key="ac_grid_voltage",
        name="Landstrom Netzspannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "ac_grid_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="ac_grid_power",
        translation_key="ac_grid_power",
        name="Landstrom Netzleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "ac_grid_power", None),
    ),
    EctiveSensorEntityDescription(
        key="ac_grid_frequency",
        translation_key="ac_grid_frequency",
        name="Netzfrequenz",
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "ac_grid_frequency", None),
    ),
    EctiveSensorEntityDescription(
        key="inverter_battery_voltage",
        translation_key="battery_voltage",
        name="Batteriespannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "battery_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="inverter_battery_current",
        translation_key="battery_current",
        name="Batteriestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "battery_current", None),
    ),
    EctiveSensorEntityDescription(
        key="inverter_working_mode",
        translation_key="working_mode",
        name="Betriebsmodus",
        device_class=SensorDeviceClass.ENUM,
        options=["ac_to_load", "ac_to_load_and_charging", "battery_to_load", "charging_only", "fault", "stop"],
        value_fn=lambda live: getattr(live, "working_mode", None),
    ),
)

# --- 4. BMX BATTERY MONITOR SENSORS ---
BMX_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="bmx_soc",
        translation_key="battery_soc",
        name="Batterie Ladezustand (SOC)",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "soc", None),
    ),
    EctiveSensorEntityDescription(
        key="bmx_remaining_capacity",
        translation_key="remaining_capacity",
        name="Restkapazität",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "remaining_capacity", None),
    ),
    EctiveSensorEntityDescription(
        key="bmx_voltage",
        translation_key="battery_voltage",
        name="Spannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="bmx_current",
        translation_key="battery_current",
        name="Strom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "current", None),
    ),
    EctiveSensorEntityDescription(
        key="bmx_power",
        translation_key="power",
        name="Leistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "power", None),
    ),
    EctiveSensorEntityDescription(
        key="bmx_time_remaining",
        translation_key="time_remaining",
        name="Restlaufzeit",
        native_unit_of_measurement=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "charge_discharge_time_min", None),
    ),
)

# --- 5. SBB PRO SENSORS ---
SBB_PRO_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="sbb_alternator_voltage",
        translation_key="alternator_voltage",
        name="Lichtmaschine / Starterbatterie",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "alternator_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="sbb_battery_voltage",
        translation_key="battery_voltage",
        name="Versorgerbatterie Spannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "battery_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="sbb_battery_current",
        translation_key="charging_current",
        name="B2B Ladestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "battery_current", None),
    ),
    EctiveSensorEntityDescription(
        key="sbb_battery_power",
        translation_key="charging_power",
        name="B2B Ladeleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "battery_power", None),
    ),
    EctiveSensorEntityDescription(
        key="sbb_charging_modus",
        translation_key="charging_status",
        name="Ladestatus",
        device_class=SensorDeviceClass.ENUM,
        options=["standby", "bulk", "absorption", "float", "unknown"],
        value_fn=lambda live: getattr(live, "charging_modus", None),
    ),
)

# --- 6. SBC 50 TRIPLE CHARGER SENSORS ---
SBC_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="sbc_ac_voltage",
        translation_key="ac_voltage",
        name="Landstrom 230V Eingang",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "ac_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="sbc_alternator_voltage",
        translation_key="alternator_voltage",
        name="Lichtmaschine Eingang",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "alternator_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="sbc_pv_voltage",
        translation_key="solar_voltage",
        name="Solar Eingang",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "pv_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="sbc_battery_voltage",
        translation_key="battery_voltage",
        name="Batteriespannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "battery_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="sbc_battery_current",
        translation_key="charging_current",
        name="Gesamtladestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "battery_current", None),
    ),
    EctiveSensorEntityDescription(
        key="sbc_input_source",
        translation_key="input_source",
        name="Aktive Energiequelle",
        device_class=SensorDeviceClass.ENUM,
        options=["none", "ac", "alternator", "solar", "alternator_and_solar", "unknown"],
        value_fn=lambda live: getattr(live, "input_source", None),
    ),
)

# --- 7. BATTERY SENSORS (LFP, JBD, LC) ---
BATTERY_SENSORS: tuple[EctiveSensorEntityDescription, ...] = (
    EctiveSensorEntityDescription(
        key="bat_soc",
        translation_key="battery_soc",
        name="Ladezustand (SOC)",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "soc", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_voltage",
        translation_key="battery_voltage",
        name="Batteriespannung",
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_current",
        translation_key="battery_current",
        name="Batteriestrom",
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=SensorDeviceClass.CURRENT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_fn=lambda live: getattr(live, "current", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_power",
        translation_key="battery_power",
        name="Batterieleistung",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "power", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_remaining_capacity",
        translation_key="remaining_capacity",
        name="Restkapazität",
        native_unit_of_measurement="Ah",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda live: getattr(live, "remaining_capacity", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_cycles",
        translation_key="cycle_count",
        name="Ladezyklen",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda live: getattr(live, "cycle_count", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_temperature",
        translation_key="battery_temperature",
        name="Batterietemperatur",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda live: getattr(live, "temperature", getattr(live, "battery_temp", None)),
    ),
    EctiveSensorEntityDescription(
        key="bat_max_cell_voltage",
        translation_key="max_cell_voltage",
        name="Höchste Zellspannung",
        native_unit_of_measurement="mV",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda live: getattr(live, "max_cell_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_min_cell_voltage",
        translation_key="min_cell_voltage",
        name="Niedrigste Zellspannung",
        native_unit_of_measurement="mV",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda live: getattr(live, "min_cell_voltage", None),
    ),
    EctiveSensorEntityDescription(
        key="bat_cell_delta_voltage",
        translation_key="cell_delta_voltage",
        name="Zelldifferenzspannung (Delta)",
        native_unit_of_measurement="mV",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda live: getattr(live, "cell_delta_voltage", None),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EctiveConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ECTIVE sensors based on device family."""
    coordinator = entry.runtime_data
    fam = coordinator.family

    descriptions: list[EctiveSensorEntityDescription] = []
    if fam == DeviceFamily.SC_PRO:
        descriptions.extend(SC_PRO_SENSORS)
    elif fam == DeviceFamily.DSC_PRO:
        descriptions.extend(DSC_PRO_SENSORS)
    elif fam == DeviceFamily.INVERTER_PRO:
        descriptions.extend(INVERTER_PRO_SENSORS)
    elif fam == DeviceFamily.BMX:
        descriptions.extend(BMX_SENSORS)
    elif fam == DeviceFamily.SBB_PRO:
        descriptions.extend(SBB_PRO_SENSORS)
    elif fam == DeviceFamily.SBC:
        descriptions.extend(SBC_SENSORS)
    elif fam in (DeviceFamily.LFP, DeviceFamily.JBD, DeviceFamily.LC):
        descriptions.extend(BATTERY_SENSORS)
    else:
        descriptions.extend(SC_PRO_SENSORS)

    entities = [
        EctiveUniversalSensor(coordinator, desc) for desc in descriptions
    ]
    async_add_entities(entities)


class EctiveUniversalSensor(CoordinatorEntity[EctiveCoordinator], SensorEntity):
    """Universal representation of an ECTIVE sensor."""

    entity_description: EctiveSensorEntityDescription

    def __init__(
        self,
        coordinator: EctiveCoordinator,
        description: EctiveSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def native_value(self) -> Any:
        """Return the current sensor value."""
        if self.coordinator.data is None or self.coordinator.data.live is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data.live)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        if (
            self.coordinator.data is None
            or self.coordinator.data.live is None
            or self.entity_description.extra_attrs_fn is None
        ):
            return None
        return self.entity_description.extra_attrs_fn(self.coordinator.data.live)
