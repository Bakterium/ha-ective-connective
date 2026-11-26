"""Number entities for configuring ECTIVE connECTIVE holding registers."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EctiveConfigEntry
from .const import (
    REG_ALARM_VOLTAGE,
    REG_BOOST_CHARGE_RETURN_VOLTAGE,
    REG_BOOST_CHARGE_TIME,
    REG_BOOST_CHARGE_VOLTAGE,
    REG_EQUALIZING_CHARGE_INTERVAL,
    REG_EQUALIZING_CHARGE_TIME,
    REG_EQUALIZING_CHARGE_VOLTAGE,
    REG_FLOAT_CHARGE_VOLTAGE,
    REG_LIGHT_CONTROL_DELAY_TIME,
    REG_LIGHT_CONTROL_VOLTAGE,
    REG_OVER_DISCHARGE_RETURN_VOLTAGE,
    REG_OVER_DISCHARGE_VOLTAGE,
    REG_TEMP_COMPENSATION_COEFF,
)

REG_EQUALIZING_CHARGE_DURATION = REG_EQUALIZING_CHARGE_INTERVAL
from .coordinator import EctiveCoordinator, EctiveData
from .protocols import DeviceFamily


@dataclass(frozen=True, kw_only=True)
class EctiveNumberEntityDescription(NumberEntityDescription):
    """Describe an ECTIVE writable holding register number entity."""

    value_fn: Callable[[EctiveData], float | int | None]
    set_value_fn: Callable[[EctiveCoordinator, float], Awaitable[None]]
    scale_with_system_voltage: bool = False


# Backwards compatibility alias
EctiveScProNumberEntityDescription = EctiveNumberEntityDescription


# --- 1. SC PRO & DSC PRO NUMBERS ---
SC_PRO_NUMBER_DESCRIPTIONS: tuple[EctiveNumberEntityDescription, ...] = (
    EctiveNumberEntityDescription(
        key="equalizing_charge_voltage",
        translation_key="equalizing_charge_voltage",
        name="Ausgleichsladespannung",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:flash-triangle-outline",
        value_fn=lambda d: getattr(d.settings, "equalizing_charge_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_EQUALIZING_CHARGE_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="boost_charge_voltage",
        translation_key="boost_charge_voltage",
        name="Starkladespannung (Boost)",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-arrow-up",
        value_fn=lambda d: getattr(d.settings, "boost_charge_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_BOOST_CHARGE_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="float_charge_voltage",
        translation_key="float_charge_voltage",
        name="Erhaltungsladespannung (Float)",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-charging-100",
        value_fn=lambda d: getattr(d.settings, "float_charge_voltage", getattr(d.settings, "floating_charge_voltage", None)),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_FLOAT_CHARGE_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="boost_charge_return_voltage",
        translation_key="boost_charge_return_voltage",
        name="Rückkehrspannung Starkladung",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:restart",
        value_fn=lambda d: getattr(d.settings, "boost_charge_return_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_BOOST_CHARGE_RETURN_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="over_discharge_return_voltage",
        translation_key="over_discharge_return_voltage",
        name="Rückkehrspannung Tiefentladung",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-heart-variant",
        value_fn=lambda d: getattr(d.settings, "over_discharge_return_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_OVER_DISCHARGE_RETURN_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="over_discharge_voltage",
        translation_key="over_discharge_voltage",
        name="Tiefentladeschutzspannung",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-alert",
        value_fn=lambda d: getattr(d.settings, "over_discharge_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_OVER_DISCHARGE_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="alarm_voltage",
        translation_key="alarm_voltage",
        name="Unterspannungswarnung",
        scale_with_system_voltage=True,
        native_min_value=7.0,
        native_max_value=15.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:alert-outline",
        value_fn=lambda d: getattr(d.settings, "alarm_voltage", getattr(d.settings, "low_voltage_alarm", None)),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_ALARM_VOLTAGE, val, 10
        ),
    ),
    EctiveNumberEntityDescription(
        key="equalizing_charge_time",
        translation_key="equalizing_charge_time",
        name="Ausgleichsladezeit",
        native_min_value=0,
        native_max_value=180,
        native_step=10,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:timer-outline",
        value_fn=lambda d: getattr(d.settings, "equalizing_charge_time", getattr(d.settings, "equalizing_charge_time_min", None)),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_EQUALIZING_CHARGE_TIME, val, None
        ),
    ),
    EctiveNumberEntityDescription(
        key="boost_charge_time",
        translation_key="boost_charge_time",
        name="Starkladezeit",
        native_min_value=10,
        native_max_value=300,
        native_step=10,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:timer-sand",
        value_fn=lambda d: getattr(d.settings, "boost_charge_time", getattr(d.settings, "boost_charge_time_min", None)),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_BOOST_CHARGE_TIME, val, None
        ),
    ),
    EctiveNumberEntityDescription(
        key="equalizing_charge_duration",
        translation_key="equalizing_charge_duration",
        name="Ausgleichslade-Intervall",
        native_min_value=0,
        native_max_value=30,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:calendar-sync",
        value_fn=lambda d: getattr(d.settings, "equalizing_charge_duration", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_EQUALIZING_CHARGE_DURATION, val, None
        ),
    ),
    EctiveNumberEntityDescription(
        key="temp_compensation_coefficient",
        translation_key="temp_compensation_coefficient",
        name="Temperaturkompensationskoeffizient",
        native_min_value=0,
        native_max_value=5,
        native_step=1,
        native_unit_of_measurement="mV/°C/2V",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:thermometer-chevron-down",
        value_fn=lambda d: getattr(d.settings, "temp_compensation_coefficient", getattr(d.settings, "temperature_compensation", None)),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_TEMP_COMPENSATION_COEFF, val, None
        ),
    ),
    EctiveNumberEntityDescription(
        key="light_control_delay_time",
        translation_key="light_control_delay_time",
        name="Lichtsteuerung Verzögerungszeit",
        native_min_value=0,
        native_max_value=60,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:clock-start",
        value_fn=lambda d: getattr(d.settings, "light_control_delay_time", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_LIGHT_CONTROL_DELAY_TIME, val, None
        ),
    ),
    EctiveNumberEntityDescription(
        key="light_control_voltage",
        translation_key="light_control_voltage",
        name="Lichtsteuerung Schwellenspannung",
        native_min_value=5,
        native_max_value=11,
        native_step=1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:white-balance-sunny",
        value_fn=lambda d: getattr(d.settings, "light_control_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_setting(
            REG_LIGHT_CONTROL_VOLTAGE, val, None
        ),
    ),
)
NUMBER_DESCRIPTIONS = SC_PRO_NUMBER_DESCRIPTIONS  # Backwards compatibility alias


# --- 2. INVERTER PRO NUMBERS ---
INVERTER_PRO_NUMBERS: tuple[EctiveNumberEntityDescription, ...] = (
    EctiveNumberEntityDescription(
        key="ac_input_current_limit",
        translation_key="ac_input_current_limit",
        name="AC Eingangsstrombegrenzung",
        native_min_value=1,
        native_max_value=16,
        native_step=1,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=NumberDeviceClass.CURRENT,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:current-ac",
        value_fn=lambda d: getattr(d.settings, "ac_input_current_limit", None),
        set_value_fn=lambda coord, val: coord.async_write_inverter_register(40018, int(val)),
    ),
    EctiveNumberEntityDescription(
        key="battery_capacity",
        translation_key="battery_capacity",
        name="Batterie Nennkapazität",
        native_min_value=10,
        native_max_value=1000,
        native_step=5,
        native_unit_of_measurement="Ah",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-plus-variant",
        value_fn=lambda d: getattr(d.settings, "battery_capacity", None),
        set_value_fn=lambda coord, val: coord.async_write_inverter_register(40023, int(val)),
    ),
    EctiveNumberEntityDescription(
        key="max_charge_voltage",
        translation_key="max_charge_voltage",
        name="Maximale Ladespannung",
        native_min_value=10.0,
        native_max_value=60.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:arrow-up-bold-box-outline",
        value_fn=lambda d: getattr(d.settings, "max_charge_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_inverter_register(40026, round(val * 10)),
    ),
    EctiveNumberEntityDescription(
        key="min_charge_voltage",
        translation_key="min_charge_voltage",
        name="Minimale Ladespannung",
        native_min_value=10.0,
        native_max_value=60.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:arrow-down-bold-box-outline",
        value_fn=lambda d: getattr(d.settings, "min_charge_voltage", None),
        set_value_fn=lambda coord, val: coord.async_write_inverter_register(40027, round(val * 10)),
    ),
    EctiveNumberEntityDescription(
        key="alternator_current_percent",
        translation_key="alternator_current_percent",
        name="Lichtmaschinen-Ladestrom",
        native_min_value=0,
        native_max_value=100,
        native_step=5,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:car-electric",
        value_fn=lambda d: getattr(d.settings, "alternator_current_percent", None),
        set_value_fn=lambda coord, val: coord.async_write_inverter_register(40033, int(val)),
    ),
)


# --- 3. BMX BATTERY MONITOR NUMBERS ---
BMX_NUMBERS: tuple[EctiveNumberEntityDescription, ...] = (
    EctiveNumberEntityDescription(
        key="battery_capacity",
        translation_key="battery_capacity",
        name="Batterie Nennkapazität",
        native_min_value=1,
        native_max_value=1000,
        native_step=1,
        native_unit_of_measurement="Ah",
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-plus-variant",
        value_fn=lambda d: getattr(d.settings, "capacity", None),
        set_value_fn=lambda coord, val: coord.async_write_bmx_setting("capacity", val),
    ),
    EctiveNumberEntityDescription(
        key="voltage_upper_alarm",
        translation_key="voltage_upper_alarm",
        name="Obere Spannungswarnung",
        native_min_value=0.0,
        native_max_value=100.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:chevron-double-up",
        value_fn=lambda d: getattr(d.settings, "voltage_upper_alarm", None),
        set_value_fn=lambda coord, val: coord.async_write_bmx_setting("voltage_upper_alarm", val),
    ),
    EctiveNumberEntityDescription(
        key="voltage_lower_alarm",
        translation_key="voltage_lower_alarm",
        name="Untere Spannungswarnung",
        native_min_value=0.0,
        native_max_value=100.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:chevron-double-down",
        value_fn=lambda d: getattr(d.settings, "voltage_lower_alarm", None),
        set_value_fn=lambda coord, val: coord.async_write_bmx_setting("voltage_lower_alarm", val),
    ),
    EctiveNumberEntityDescription(
        key="capacity_alarm",
        translation_key="capacity_alarm",
        name="Restkapazität Alarm",
        native_min_value=0,
        native_max_value=100,
        native_step=1,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-alert-variant",
        value_fn=lambda d: getattr(d.settings, "capacity_alarm", None),
        set_value_fn=lambda coord, val: coord.async_write_bmx_setting("capacity_alarm", val),
    ),
    EctiveNumberEntityDescription(
        key="voltage_full_alarm",
        translation_key="voltage_full_alarm",
        name="Voll-Ladespannung",
        native_min_value=0.0,
        native_max_value=100.0,
        native_step=0.1,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        device_class=NumberDeviceClass.VOLTAGE,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:battery-charging-100",
        value_fn=lambda d: getattr(d.settings, "voltage_full_alarm", None),
        set_value_fn=lambda coord, val: coord.async_write_bmx_setting("voltage_full_alarm", val),
    ),
    EctiveNumberEntityDescription(
        key="lcd_on_time_min",
        translation_key="lcd_on_time_min",
        name="Display Beleuchtungsdauer",
        native_min_value=0,
        native_max_value=240,
        native_step=5,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:television-stop",
        value_fn=lambda d: getattr(d.settings, "lcd_on_time_min", None),
        set_value_fn=lambda coord, val: coord.async_write_bmx_setting("lcd_on_time_min", val),
    ),
)


# --- 4. SBB PRO (B2B BOOSTER) NUMBERS ---
SBB_PRO_NUMBERS: tuple[EctiveNumberEntityDescription, ...] = (
    EctiveNumberEntityDescription(
        key="current_limit",
        translation_key="current_limit",
        name="Ladestrombegrenzung",
        native_min_value=5,
        native_max_value=60,
        native_step=1,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=NumberDeviceClass.CURRENT,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:current-dc",
        value_fn=lambda d: getattr(d.settings, "current_limit", None),
        set_value_fn=lambda coord, val: coord.async_write_sbb_current_limit(int(val)),
    ),
)


# --- 5. SBC 50 (TRIPLE CHARGER) NUMBERS ---
SBC_NUMBERS: tuple[EctiveNumberEntityDescription, ...] = (
    EctiveNumberEntityDescription(
        key="current_limit",
        translation_key="current_limit",
        name="Ladestrombegrenzung",
        native_min_value=5,
        native_max_value=50,
        native_step=1,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        device_class=NumberDeviceClass.CURRENT,
        entity_category=EntityCategory.CONFIG,
        mode=NumberMode.BOX,
        icon="mdi:current-dc",
        value_fn=lambda d: getattr(d.settings, "current_limit", None),
        set_value_fn=lambda coord, val: coord.async_write_sbc_register(50, int(val)),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EctiveConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ECTIVE number entities from a config entry."""
    coordinator = entry.runtime_data
    fam = coordinator.family

    descriptions: list[EctiveNumberEntityDescription] = []
    if fam in (DeviceFamily.SC_PRO, DeviceFamily.DSC_PRO):
        descriptions.extend(SC_PRO_NUMBER_DESCRIPTIONS)
    elif fam == DeviceFamily.INVERTER_PRO:
        descriptions.extend(INVERTER_PRO_NUMBERS)
    elif fam == DeviceFamily.BMX:
        descriptions.extend(BMX_NUMBERS)
    elif fam == DeviceFamily.SBB_PRO:
        descriptions.extend(SBB_PRO_NUMBERS)
    elif fam == DeviceFamily.SBC:
        descriptions.extend(SBC_NUMBERS)

    if descriptions:
        async_add_entities(
            EctiveUniversalNumber(coordinator, description)
            for description in descriptions
        )


class EctiveUniversalNumber(
    CoordinatorEntity[EctiveCoordinator], NumberEntity
):
    """Universal representation of an ECTIVE configurable holding register."""

    _attr_has_entity_name = True
    entity_description: EctiveNumberEntityDescription

    def __init__(
        self,
        coordinator: EctiveCoordinator,
        description: EctiveNumberEntityDescription,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    def _get_system_voltage_factor(self) -> int:
        """Return system voltage multiplier (`system_voltage // 12`)."""
        data = self.coordinator.data
        sys_v = 12
        if data.settings and getattr(data.settings, "system_voltage", None) in (12, 24, 36, 48):
            sys_v = data.settings.system_voltage
        elif data.live and getattr(data.live, "system_voltage_setting", None) in (12, 24, 36, 48):
            sys_v = data.live.system_voltage_setting
        return max(1, sys_v // 12)

    @property
    def native_min_value(self) -> float:
        """Return the minimum value, scaled by system voltage if applicable."""
        base_min = float(self.entity_description.native_min_value or 0.0)
        if self.entity_description.scale_with_system_voltage:
            return round(base_min * self._get_system_voltage_factor(), 1)
        return base_min

    @property
    def native_max_value(self) -> float:
        """Return the maximum value, scaled by system voltage if applicable."""
        base_max = float(self.entity_description.native_max_value or 100.0)
        if self.entity_description.scale_with_system_voltage:
            return round(base_max * self._get_system_voltage_factor(), 1)
        return base_max

    @property
    def native_value(self) -> float | None:
        """Return the current register value."""
        val = self.entity_description.value_fn(self.coordinator.data)
        return float(val) if val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        """Write new value to the controller holding register."""
        await self.entity_description.set_value_fn(self.coordinator, value)


# Backwards compatibility alias
EctiveScProNumber = EctiveUniversalNumber
