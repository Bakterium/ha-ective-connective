"""Switch entities for controllable ECTIVE connECTIVE devices."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import (
    SwitchDeviceClass,
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EctiveConfigEntry
from .coordinator import EctiveCoordinator
from .protocols import DeviceFamily


@dataclass(frozen=True, kw_only=True)
class EctiveSwitchEntityDescription(SwitchEntityDescription):
    """Describe an ECTIVE switch entity."""

    is_on_fn: Callable[[EctiveCoordinator], bool | None]
    turn_on_fn: Callable[[EctiveCoordinator], Awaitable[None]]
    turn_off_fn: Callable[[EctiveCoordinator], Awaitable[None]]


# --- 1. INVERTER PRO SWITCHES ---
INVERTER_PRO_SWITCHES: tuple[EctiveSwitchEntityDescription, ...] = (
    EctiveSwitchEntityDescription(
        key="inverter_switch",
        translation_key="inverter_switch",
        name="Wechselrichter 230V Ausgang",
        device_class=SwitchDeviceClass.SWITCH,
        icon="mdi:power",
        is_on_fn=lambda coord: (
            bool(coord.data.live.inverter_on)
            if coord.data.live is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_write_inverter_register(40030, 1),
        turn_off_fn=lambda coord: coord.async_write_inverter_register(40030, 0),
    ),
)


# --- 2. SBC 50 SWITCHES ---
SBC_SWITCHES: tuple[EctiveSwitchEntityDescription, ...] = (
    EctiveSwitchEntityDescription(
        key="night_mode",
        translation_key="night_mode",
        name="Nachtmodus (Flüsterbetrieb)",
        device_class=SwitchDeviceClass.SWITCH,
        icon="mdi:weather-night",
        is_on_fn=lambda coord: (
            bool(getattr(coord.data.settings, "night_mode_enabled", False))
            if coord.data.settings is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_write_sbc_register(67, 1),
        turn_off_fn=lambda coord: coord.async_write_sbc_register(67, 0),
    ),
    EctiveSwitchEntityDescription(
        key="maintenance_charging",
        translation_key="maintenance_charging",
        name="Erhaltungsladung Starterbatterie",
        device_class=SwitchDeviceClass.SWITCH,
        icon="mdi:car-battery",
        is_on_fn=lambda coord: (
            bool(getattr(coord.data.settings, "maintenance_charging_enabled", False))
            if coord.data.settings is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_write_sbc_register(58, 1),
        turn_off_fn=lambda coord: coord.async_write_sbc_register(58, 0),
    ),
)


# --- 3. JBD BMS SWITCHES ---
JBD_SWITCHES: tuple[EctiveSwitchEntityDescription, ...] = (
    EctiveSwitchEntityDescription(
        key="charge_mos",
        translation_key="charge_mos",
        name="Lade-MOSFET Freigabe",
        device_class=SwitchDeviceClass.SWITCH,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:battery-arrow-up",
        is_on_fn=lambda coord: (
            bool(getattr(coord.data.live, "charge_mos_enabled", True))
            if coord.data.live is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_set_jbd_mos(charge=True),
        turn_off_fn=lambda coord: coord.async_set_jbd_mos(charge=False),
    ),
    EctiveSwitchEntityDescription(
        key="discharge_mos",
        translation_key="discharge_mos",
        name="Entlade-MOSFET Freigabe",
        device_class=SwitchDeviceClass.SWITCH,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:battery-arrow-down",
        is_on_fn=lambda coord: (
            bool(getattr(coord.data.live, "discharge_mos_enabled", True))
            if coord.data.live is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_set_jbd_mos(discharge=True),
        turn_off_fn=lambda coord: coord.async_set_jbd_mos(discharge=False),
    ),
)


# --- 4. LC BATTERY SWITCHES ---
LC_SWITCHES: tuple[EctiveSwitchEntityDescription, ...] = (
    EctiveSwitchEntityDescription(
        key="charge_mos",
        translation_key="charge_mos",
        name="Lade-MOSFET Freigabe",
        device_class=SwitchDeviceClass.SWITCH,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:battery-arrow-up",
        is_on_fn=lambda coord: (
            bool(getattr(coord.data.live, "charge_mos_enabled", True))
            if coord.data.live is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_set_lc_mos(is_charge_mos=True, enable=True),
        turn_off_fn=lambda coord: coord.async_set_lc_mos(is_charge_mos=True, enable=False),
    ),
    EctiveSwitchEntityDescription(
        key="discharge_mos",
        translation_key="discharge_mos",
        name="Entlade-MOSFET Freigabe",
        device_class=SwitchDeviceClass.SWITCH,
        entity_category=EntityCategory.CONFIG,
        icon="mdi:battery-arrow-down",
        is_on_fn=lambda coord: (
            bool(getattr(coord.data.live, "discharge_mos_enabled", True))
            if coord.data.live is not None
            else None
        ),
        turn_on_fn=lambda coord: coord.async_set_lc_mos(is_charge_mos=False, enable=True),
        turn_off_fn=lambda coord: coord.async_set_lc_mos(is_charge_mos=False, enable=False),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EctiveConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ECTIVE switch entities from a config entry."""
    coordinator = entry.runtime_data
    fam = coordinator.family

    descriptions: list[EctiveSwitchEntityDescription] = []
    if fam == DeviceFamily.INVERTER_PRO:
        descriptions.extend(INVERTER_PRO_SWITCHES)
    elif fam == DeviceFamily.SBC:
        descriptions.extend(SBC_SWITCHES)
    elif fam == DeviceFamily.JBD:
        descriptions.extend(JBD_SWITCHES)
    elif fam == DeviceFamily.LC:
        descriptions.extend(LC_SWITCHES)

    if descriptions:
        async_add_entities(
            EctiveUniversalSwitch(coordinator, desc) for desc in descriptions
        )


class EctiveUniversalSwitch(
    CoordinatorEntity[EctiveCoordinator], SwitchEntity
):
    """Universal representation of an ECTIVE Switch."""

    _attr_has_entity_name = True
    entity_description: EctiveSwitchEntityDescription

    def __init__(
        self,
        coordinator: EctiveCoordinator,
        description: EctiveSwitchEntityDescription,
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def is_on(self) -> bool | None:
        """Return true if switch is on."""
        return self.entity_description.is_on_fn(self.coordinator)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn switch on."""
        await self.entity_description.turn_on_fn(self.coordinator)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn switch off."""
        await self.entity_description.turn_off_fn(self.coordinator)
