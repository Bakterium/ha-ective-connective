"""Binary sensor entities for all ECTIVE connECTIVE Bluetooth devices."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EctiveConfigEntry
from .const import ALARM_BIT_DEFINITIONS
from .coordinator import EctiveCoordinator, EctiveData
from .protocols import DeviceFamily


@dataclass(frozen=True, kw_only=True)
class EctiveBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe an ECTIVE binary sensor entity."""

    is_on_fn: Callable[[Any], bool | None]


# Backwards compatibility alias
EctiveScProBinarySensorEntityDescription = EctiveBinarySensorEntityDescription


# --- 1. SC PRO BINARY SENSORS ---
def _build_sc_pro_binary_sensors() -> tuple[EctiveBinarySensorEntityDescription, ...]:
    descriptions: list[EctiveBinarySensorEntityDescription] = [
        EctiveBinarySensorEntityDescription(
            key="dc_load",
            translation_key="dc_load",
            name="DC Lastausgang",
            device_class=BinarySensorDeviceClass.POWER,
            icon="mdi:power-plug",
            is_on_fn=lambda live: getattr(live, "dc_load_on", None),
        ),
        EctiveBinarySensorEntityDescription(
            key="force_equalizing_charge",
            translation_key="force_equalizing_charge",
            name="Ausgleichsladung aktiv",
            device_class=BinarySensorDeviceClass.RUNNING,
            entity_category=EntityCategory.DIAGNOSTIC,
            icon="mdi:battery-sync",
            is_on_fn=lambda live: getattr(live, "force_equalizing_charge", None),
        ),
        EctiveBinarySensorEntityDescription(
            key="dc_load_short_circuit_protection",
            translation_key="dc_load_short_circuit_protection",
            name="Lastausgang Kurzschlussschutz",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            icon="mdi:shield-check",
            is_on_fn=lambda live: getattr(live, "dc_load_short_circuit_protection", None),
        ),
        EctiveBinarySensorEntityDescription(
            key="any_fault",
            translation_key="any_fault",
            name="Störung / Alarm aktiv",
            device_class=BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
            is_on_fn=lambda live: (
                bool(getattr(live, "active_alarms", []))
                or bool(getattr(live, "failure_alarm_raw", 0))
            ),
        ),
    ]

    for bit_idx, (alarm_key, de_label, _en_label) in ALARM_BIT_DEFINITIONS.items():
        descriptions.append(
            EctiveBinarySensorEntityDescription(
                key=f"alarm_{alarm_key}",
                translation_key=f"alarm_{alarm_key}",
                name=f"Alarm: {de_label}",
                device_class=BinarySensorDeviceClass.PROBLEM,
                entity_category=EntityCategory.DIAGNOSTIC,
                entity_registry_enabled_default=False,
                is_on_fn=lambda live, b=bit_idx: (
                    bool(getattr(live, "failure_alarm_raw", 0) & (1 << b))
                    if live is not None
                    else None
                ),
            )
        )

    return tuple(descriptions)


SC_PRO_BINARY_SENSORS = _build_sc_pro_binary_sensors()
BINARY_SENSOR_DESCRIPTIONS = SC_PRO_BINARY_SENSORS  # Backwards compatibility alias


# --- 2. DSC PRO BINARY SENSORS ---
DSC_PRO_BINARY_SENSORS: tuple[EctiveBinarySensorEntityDescription, ...] = (
    EctiveBinarySensorEntityDescription(
        key="starter_battery_charging",
        translation_key="starter_battery_charging",
        name="Starterbatterie-Ladung aktiv",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        icon="mdi:car-battery",
        is_on_fn=lambda live: getattr(live, "start_battery_charging", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="any_fault",
        translation_key="any_fault",
        name="Störung / Alarm aktiv",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda live: (
            bool(getattr(live, "active_alarms", []))
            or bool(getattr(live, "controller_fault_raw", 0))
        ),
    ),
)


# --- 3. INVERTER PRO BINARY SENSORS ---
INVERTER_PRO_BINARY_SENSORS: tuple[EctiveBinarySensorEntityDescription, ...] = (
    EctiveBinarySensorEntityDescription(
        key="inverter_on",
        translation_key="inverter_on",
        name="Wechselrichter 230V aktiv",
        device_class=BinarySensorDeviceClass.POWER,
        icon="mdi:power",
        is_on_fn=lambda live: getattr(live, "inverter_on", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="power_assist_active",
        translation_key="power_assist_active",
        name="Power-Assist aktiv",
        device_class=BinarySensorDeviceClass.POWER,
        icon="mdi:flash-auto",
        is_on_fn=lambda live: getattr(live, "power_assist_active", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="any_fault",
        translation_key="any_fault",
        name="Störung / Alarm aktiv",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda live: (
            bool(getattr(live, "active_alarms", []))
            or bool(getattr(live, "dsp_fault_raw", 0))
            or bool(getattr(live, "arm_fault_raw", 0))
        ),
    ),
)


# --- 4. BMX BATTERY MONITOR BINARY SENSORS ---
BMX_BINARY_SENSORS: tuple[EctiveBinarySensorEntityDescription, ...] = (
    EctiveBinarySensorEntityDescription(
        key="is_charging",
        translation_key="is_charging",
        name="Batterieladung aktiv",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        icon="mdi:battery-charging",
        is_on_fn=lambda live: getattr(live, "current_direction", "") == "charge",
    ),
    EctiveBinarySensorEntityDescription(
        key="is_discharging",
        translation_key="is_discharging",
        name="Batterieentladung aktiv",
        device_class=BinarySensorDeviceClass.POWER,
        icon="mdi:battery-arrow-down",
        is_on_fn=lambda live: getattr(live, "current_direction", "") == "discharge",
    ),
)


# --- 5. SBB PRO (B2B BOOSTER) BINARY SENSORS ---
SBB_PRO_BINARY_SENSORS: tuple[EctiveBinarySensorEntityDescription, ...] = (
    EctiveBinarySensorEntityDescription(
        key="ignition_on",
        translation_key="ignition_on",
        name="Zündung (D+) Signal aktiv",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:key-wireless",
        is_on_fn=lambda live: getattr(live, "ignition_on", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="any_fault",
        translation_key="any_fault",
        name="Störung / Alarm aktiv",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda live: (
            bool(getattr(live, "active_alarms", []))
            or bool(getattr(live, "fault_code", 0))
        ),
    ),
)


# --- 6. SBC 50 (TRIPLE CHARGER) BINARY SENSORS ---
SBC_BINARY_SENSORS: tuple[EctiveBinarySensorEntityDescription, ...] = (
    EctiveBinarySensorEntityDescription(
        key="ignition_on",
        translation_key="ignition_on",
        name="Zündung (D+) Signal aktiv",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:key-wireless",
        is_on_fn=lambda live: getattr(live, "ignition_on", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="ac_active",
        translation_key="ac_active",
        name="230V Landstrom anliegend",
        device_class=BinarySensorDeviceClass.PLUG,
        icon="mdi:power-plug",
        is_on_fn=lambda live: getattr(live, "ac_voltage", 0.0) > 50.0,
    ),
    EctiveBinarySensorEntityDescription(
        key="solar_active",
        translation_key="solar_active",
        name="Solar-Eingang aktiv",
        device_class=BinarySensorDeviceClass.POWER,
        icon="mdi:solar-power-variant",
        is_on_fn=lambda live: getattr(live, "pv_voltage", 0.0) > 10.0,
    ),
    EctiveBinarySensorEntityDescription(
        key="alternator_active",
        translation_key="alternator_active",
        name="Lichtmaschinen-Eingang aktiv",
        device_class=BinarySensorDeviceClass.POWER,
        icon="mdi:car-electric",
        is_on_fn=lambda live: getattr(live, "alternator_voltage", 0.0) > 12.0,
    ),
    EctiveBinarySensorEntityDescription(
        key="any_fault",
        translation_key="any_fault",
        name="Störung / Alarm aktiv",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda live: (
            bool(getattr(live, "active_alarms", []))
            or bool(getattr(live, "fault_code", 0))
        ),
    ),
)


# --- 7. BATTERY BINARY SENSORS (LFP, JBD, LC) ---
BATTERY_BINARY_SENSORS: tuple[EctiveBinarySensorEntityDescription, ...] = (
    EctiveBinarySensorEntityDescription(
        key="heating_active",
        translation_key="heating_active",
        name="Batterieheizung aktiv",
        device_class=BinarySensorDeviceClass.HEAT,
        icon="mdi:radiator",
        is_on_fn=lambda live: getattr(live, "heating_active", False),
    ),
    EctiveBinarySensorEntityDescription(
        key="charge_mos",
        translation_key="charge_mos",
        name="Lade-Freigabe (MOS)",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        icon="mdi:battery-arrow-up",
        is_on_fn=lambda live: getattr(live, "charge_mos_enabled", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="discharge_mos",
        translation_key="discharge_mos",
        name="Entlade-Freigabe (MOS)",
        device_class=BinarySensorDeviceClass.POWER,
        icon="mdi:battery-arrow-down",
        is_on_fn=lambda live: getattr(live, "discharge_mos_enabled", None),
    ),
    EctiveBinarySensorEntityDescription(
        key="any_fault",
        translation_key="any_fault",
        name="Schutzabschaltung / Alarm aktiv",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        is_on_fn=lambda live: (
            bool(getattr(live, "active_alarms", []))
            or bool(getattr(live, "active_protections", []))
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EctiveConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ECTIVE binary sensors from a config entry."""
    coordinator = entry.runtime_data
    fam = coordinator.family

    descriptions: list[EctiveBinarySensorEntityDescription] = []
    if fam == DeviceFamily.SC_PRO:
        descriptions.extend(SC_PRO_BINARY_SENSORS)
    elif fam == DeviceFamily.DSC_PRO:
        descriptions.extend(DSC_PRO_BINARY_SENSORS)
    elif fam == DeviceFamily.INVERTER_PRO:
        descriptions.extend(INVERTER_PRO_BINARY_SENSORS)
    elif fam == DeviceFamily.BMX:
        descriptions.extend(BMX_BINARY_SENSORS)
    elif fam == DeviceFamily.SBB_PRO:
        descriptions.extend(SBB_PRO_BINARY_SENSORS)
    elif fam == DeviceFamily.SBC:
        descriptions.extend(SBC_BINARY_SENSORS)
    elif fam in (DeviceFamily.LFP, DeviceFamily.JBD, DeviceFamily.LC):
        descriptions.extend(BATTERY_BINARY_SENSORS)
    else:
        descriptions.extend(SC_PRO_BINARY_SENSORS)

    async_add_entities(
        EctiveUniversalBinarySensor(coordinator, description)
        for description in descriptions
    )


class EctiveUniversalBinarySensor(
    CoordinatorEntity[EctiveCoordinator], BinarySensorEntity
):
    """Universal representation of an ECTIVE Binary Sensor."""

    _attr_has_entity_name = True
    entity_description: EctiveBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: EctiveCoordinator,
        description: EctiveBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        live = self.coordinator.data.live
        if live is None:
            return None
        return self.entity_description.is_on_fn(live)


# Backwards compatibility alias
EctiveScProBinarySensor = EctiveUniversalBinarySensor
