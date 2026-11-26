"""Button entities for all ECTIVE connECTIVE Bluetooth devices."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EctiveConfigEntry
from .coordinator import EctiveCoordinator
from .protocols import DeviceFamily


@dataclass(frozen=True, kw_only=True)
class EctiveButtonEntityDescription(ButtonEntityDescription):
    """Describe an ECTIVE button entity."""

    press_fn: Callable[[EctiveCoordinator], Awaitable[None]]


# Backwards compatibility alias
EctiveScProButtonEntityDescription = EctiveButtonEntityDescription


BUTTON_REFRESH_SETTINGS = EctiveButtonEntityDescription(
    key="refresh_settings",
    translation_key="refresh_settings",
    name="Einstellungen neu einlesen",
    entity_category=EntityCategory.DIAGNOSTIC,
    icon="mdi:refresh",
    press_fn=lambda coord: coord.async_refresh_settings(),
)

BUTTON_RESTORE_DEFAULTS = EctiveButtonEntityDescription(
    key="restore_defaults",
    translation_key="restore_defaults",
    name="Auf Werkseinstellungen zurücksetzen",
    device_class=ButtonDeviceClass.RESTART,
    entity_category=EntityCategory.CONFIG,
    entity_registry_enabled_default=False,
    icon="mdi:factory",
    press_fn=lambda coord: coord.async_restore_defaults(),
)

BUTTON_DESCRIPTIONS = (BUTTON_REFRESH_SETTINGS, BUTTON_RESTORE_DEFAULTS)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EctiveConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ECTIVE button entities from a config entry."""
    coordinator = entry.runtime_data
    fam = coordinator.family

    buttons: list[EctiveButtonEntityDescription] = []
    # All devices that have settings can refresh them
    if fam in (
        DeviceFamily.SC_PRO,
        DeviceFamily.DSC_PRO,
        DeviceFamily.INVERTER_PRO,
        DeviceFamily.BMX,
        DeviceFamily.SBB_PRO,
        DeviceFamily.SBC,
        DeviceFamily.LC,
    ):
        buttons.append(BUTTON_REFRESH_SETTINGS)

    # Factory reset supported on SC Pro / DSC Pro
    if fam in (DeviceFamily.SC_PRO, DeviceFamily.DSC_PRO):
        buttons.append(BUTTON_RESTORE_DEFAULTS)

    if buttons:
        async_add_entities(
            EctiveUniversalButton(coordinator, description)
            for description in buttons
        )


class EctiveUniversalButton(
    CoordinatorEntity[EctiveCoordinator], ButtonEntity
):
    """Universal representation of an ECTIVE action button."""

    _attr_has_entity_name = True
    entity_description: EctiveButtonEntityDescription

    def __init__(
        self,
        coordinator: EctiveCoordinator,
        description: EctiveButtonEntityDescription,
    ) -> None:
        """Initialize the button entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.address}_{description.key}"
        self._attr_device_info = coordinator.device_info

    async def async_press(self) -> None:
        """Execute button action."""
        await self.entity_description.press_fn(self.coordinator)


# Backwards compatibility alias
EctiveScProButton = EctiveUniversalButton
