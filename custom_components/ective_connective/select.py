"""Select entities for ECTIVE connECTIVE devices."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EctiveConfigEntry
from .const import BATTERY_TYPES, BATTERY_TYPES_REVERSE, REG_BATTERY_TYPE
from .coordinator import EctiveCoordinator
from .protocols import DeviceFamily


@dataclass(frozen=True, kw_only=True)
class EctiveSelectEntityDescription(SelectEntityDescription):
    """Describe an ECTIVE select entity."""

    current_option_fn: Callable[[EctiveCoordinator], str | None]
    select_option_fn: Callable[[EctiveCoordinator, str], Awaitable[None]]


# Mapping dictionaries
DSC_BATTERY_OPTIONS = {
    0: "User (PRO)",
    1: "Flooded (WET)",
    2: "Sealed (AGM)",
    3: "GEL",
    4: "Lithium",
}
DSC_BATTERY_OPTIONS_REV = {v: k for k, v in DSC_BATTERY_OPTIONS.items()}

INVERTER_BATTERY_OPTIONS = {
    0: "Lithium",
    1: "Lead-Acid",
}
INVERTER_BATTERY_OPTIONS_REV = {v: k for k, v in INVERTER_BATTERY_OPTIONS.items()}

SBB_BATTERY_OPTIONS = {
    0: "User",
    1: "AGM",
    2: "GEL",
    3: "WET",
    4: "Lithium",
}
SBB_BATTERY_OPTIONS_REV = {v: k for k, v in SBB_BATTERY_OPTIONS.items()}


# --- SELECT DESCRIPTIONS ---
SC_PRO_SELECTS: tuple[EctiveSelectEntityDescription, ...] = (
    EctiveSelectEntityDescription(
        key="battery_type",
        translation_key="battery_type",
        name="Batterietyp Auswahl",
        icon="mdi:car-battery",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        options=list(BATTERY_TYPES.values()),
        current_option_fn=lambda coord: (
            BATTERY_TYPES.get(coord.data.settings.battery_type_code)
            if coord.data.settings is not None
            else None
        ),
        select_option_fn=lambda coord, opt: coord.async_write_setting(
            register=REG_BATTERY_TYPE,
            value=BATTERY_TYPES_REVERSE[opt],
            factor=None,
        ),
    ),
)

DSC_PRO_SELECTS: tuple[EctiveSelectEntityDescription, ...] = (
    EctiveSelectEntityDescription(
        key="battery_type",
        translation_key="battery_type",
        name="Batterietyp Auswahl",
        icon="mdi:car-battery",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        options=list(DSC_BATTERY_OPTIONS.values()),
        current_option_fn=lambda coord: (
            DSC_BATTERY_OPTIONS.get(coord.data.settings.battery_type_code)
            if coord.data.settings is not None
            else None
        ),
        select_option_fn=lambda coord, opt: coord.async_write_setting(
            register=REG_BATTERY_TYPE,
            value=DSC_BATTERY_OPTIONS_REV[opt],
            factor=None,
        ),
    ),
)

INVERTER_PRO_SELECTS: tuple[EctiveSelectEntityDescription, ...] = (
    EctiveSelectEntityDescription(
        key="battery_type",
        translation_key="battery_type",
        name="Batterietyp Auswahl",
        icon="mdi:car-battery",
        entity_category=EntityCategory.CONFIG,
        options=list(INVERTER_BATTERY_OPTIONS.values()),
        current_option_fn=lambda coord: (
            INVERTER_BATTERY_OPTIONS.get(
                0 if "lithium" in str(getattr(coord.data.live, "battery_type", "")).lower() else 1
            )
            if coord.data.live is not None
            else None
        ),
        select_option_fn=lambda coord, opt: coord.async_write_inverter_register(
            register=40022,
            value=INVERTER_BATTERY_OPTIONS_REV[opt],
        ),
    ),
)

SBB_PRO_SELECTS: tuple[EctiveSelectEntityDescription, ...] = (
    EctiveSelectEntityDescription(
        key="battery_type",
        translation_key="battery_type",
        name="Batterietyp Auswahl",
        icon="mdi:car-battery",
        entity_category=EntityCategory.CONFIG,
        options=list(SBB_BATTERY_OPTIONS.values()),
        current_option_fn=lambda coord: (
            SBB_BATTERY_OPTIONS.get(getattr(coord.data.settings, "battery_type_code", None))
            if coord.data.settings is not None
            else None
        ),
        select_option_fn=lambda coord, opt: coord.async_write_sbb_battery_type(
            battery_type_code=SBB_BATTERY_OPTIONS_REV[opt],
        ),
    ),
)

SBC_SELECTS: tuple[EctiveSelectEntityDescription, ...] = (
    EctiveSelectEntityDescription(
        key="battery_type",
        translation_key="battery_type",
        name="Batterietyp Auswahl",
        icon="mdi:car-battery",
        entity_category=EntityCategory.CONFIG,
        options=list(SBB_BATTERY_OPTIONS.values()),
        current_option_fn=lambda coord: (
            SBB_BATTERY_OPTIONS.get(getattr(coord.data.settings, "battery_type_code", None))
            if coord.data.settings is not None
            else None
        ),
        select_option_fn=lambda coord, opt: coord.async_write_sbc_register(
            register=51,
            value=SBB_BATTERY_OPTIONS_REV[opt],
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EctiveConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ECTIVE select entities from a config entry."""
    coordinator = entry.runtime_data
    fam = coordinator.family

    descriptions: list[EctiveSelectEntityDescription] = []
    if fam == DeviceFamily.SC_PRO:
        descriptions.extend(SC_PRO_SELECTS)
    elif fam == DeviceFamily.DSC_PRO:
        descriptions.extend(DSC_PRO_SELECTS)
    elif fam == DeviceFamily.INVERTER_PRO:
        descriptions.extend(INVERTER_PRO_SELECTS)
    elif fam == DeviceFamily.SBB_PRO:
        descriptions.extend(SBB_PRO_SELECTS)
    elif fam == DeviceFamily.SBC:
        descriptions.extend(SBC_SELECTS)

    if descriptions:
        async_add_entities(
            EctiveUniversalSelect(coordinator, desc) for desc in descriptions
        )


class EctiveUniversalSelect(
    CoordinatorEntity[EctiveCoordinator], SelectEntity
):
    """Universal representation of an ECTIVE select entity."""

    _attr_has_entity_name = True
    entity_description: EctiveSelectEntityDescription

    def __init__(
        self,
        coordinator: EctiveCoordinator,
        description: EctiveSelectEntityDescription,
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    @property
    def current_option(self) -> str | None:
        """Return the current selected option."""
        return self.entity_description.current_option_fn(self.coordinator)

    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        await self.entity_description.select_option_fn(self.coordinator, option)


# Backwards compatibility alias
class EctiveScProBatteryTypeSelect(EctiveUniversalSelect):
    """Backwards compatibility alias for SC Pro Battery Type Select."""

    def __init__(self, coordinator: EctiveCoordinator) -> None:
        super().__init__(coordinator, SC_PRO_SELECTS[0])
