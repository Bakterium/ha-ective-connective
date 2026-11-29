"""Config flow for ECTIVE connECTIVE integration."""

from __future__ import annotations

import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
    async_last_service_info,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import callback

from .const import (
    CONF_DEVICE_FAMILY,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .protocols import DeviceFamily, extract_bmx_slave_address, identify_device_family

_LOGGER = logging.getLogger(__name__)

MAC_REGEX = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")

AUTO_DETECT_VALUE = "auto"

DEVICE_FAMILY_LABELS: dict[str, str] = {
    DeviceFamily.SC_PRO.value: "SC Pro MPPT (SC 20/30/40/60 Pro)",
    DeviceFamily.DSC_PRO.value: "DSC Pro Duo MPPT (DSC 20/30/40/60 Pro)",
    DeviceFamily.INVERTER_PRO.value: "Inverter Pro (CSI / SI / PA Pro)",
    DeviceFamily.BMX.value: "BMX Batteriemonitor (Basic & Extended)",
    DeviceFamily.SBB_PRO.value: "SBB Pro B2B Ladebooster (SBB 30/60 Pro)",
    DeviceFamily.SBC.value: "SBC 50 Triple Charger",
    DeviceFamily.CHARGE.value: "Klassischer Laderegler (SC / DSC / BB)",
    DeviceFamily.LFP.value: "LFP Lithium-Batterie",
    DeviceFamily.JBD.value: "JBD BMS Lithium-Batterie",
    DeviceFamily.LC.value: "LC / LT / Sodium Batterie",
}


class EctiveConnectiveConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ECTIVE connECTIVE Bluetooth devices."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._discovered_devices: dict[str, tuple[str, DeviceFamily | None]] = {}
        self._discovered_info: BluetoothServiceInfoBleak | None = None

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle discovery initiated by the Bluetooth integration."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()

        family = identify_device_family(
            discovery_info.name,
            discovery_info.service_uuids or [],
            discovery_info.manufacturer_data,
            discovery_info.service_data,
        )
        _LOGGER.debug(
            "BLE discovery for %s (name=%r, uuids=%s, service_data=%s, mfg=%s) -> family=%s",
            discovery_info.address,
            discovery_info.name,
            discovery_info.service_uuids,
            list((discovery_info.service_data or {}).keys()),
            list((discovery_info.manufacturer_data or {}).keys()),
            family,
        )
        if family is None:
            return self.async_abort(reason="not_supported")

        self._discovered_info = discovery_info
        dev_name = discovery_info.name or f"ECTIVE {family.value.upper()}"
        self.context["title_placeholders"] = {
            "name": dev_name,
            "address": discovery_info.address,
        }
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm a Bluetooth discovery and allow verifying/adjusting device family."""
        assert self._discovered_info is not None
        info = self._discovered_info

        # Refresh from HA Bluetooth cache in case SCAN_RSP (e.g. 'ChargePro') arrived meanwhile
        latest_info = async_last_service_info(self.hass, info.address, connectable=True)
        if latest_info is not None:
            info = latest_info
            self._discovered_info = latest_info

        detected_family = identify_device_family(
            info.name,
            info.service_uuids or [],
            info.manufacturer_data,
            info.service_data,
        ) or DeviceFamily.SC_PRO

        if user_input is not None:
            chosen_family_str = user_input.get(CONF_DEVICE_FAMILY, detected_family.value)
            chosen_family = DeviceFamily(chosen_family_str)
            scan_interval = user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

            slave_id = 1
            if chosen_family == DeviceFamily.BMX:
                slave_id = extract_bmx_slave_address(info.name)

            return self.async_create_entry(
                title=f"ECTIVE {chosen_family.value.replace('_', ' ').upper()} ({info.address[-5:].replace(':', '')})",
                data={
                    CONF_ADDRESS: info.address,
                    CONF_NAME: info.name or f"ECTIVE {chosen_family.value.upper()}",
                    CONF_DEVICE_FAMILY: chosen_family.value,
                    CONF_SLAVE_ID: slave_id,
                    CONF_SCAN_INTERVAL: scan_interval,
                },
            )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_DEVICE_FAMILY, default=detected_family.value
                ): vol.In(DEVICE_FAMILY_LABELS),
                vol.Optional(
                    CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                ): vol.All(vol.Coerce(int), vol.Clamp(min=5, max=120)),
            }
        )

        return self.async_show_form(
            step_id="bluetooth_confirm",
            data_schema=schema,
            description_placeholders={
                "name": info.name or "ECTIVE Device",
                "address": info.address,
                "family": DEVICE_FAMILY_LABELS.get(detected_family.value, detected_family.value),
            },
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle user-initiated setup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            address = user_input.get(CONF_ADDRESS, "").strip().upper()
            if not MAC_REGEX.match(address):
                errors["base"] = "invalid_mac"
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()

                chosen_name = user_input.get(CONF_NAME, "")
                family_str = user_input.get(CONF_DEVICE_FAMILY, AUTO_DETECT_VALUE)

                # Pull discovered name, and only apply auto-detected family if user chose 'auto'
                if address in self._discovered_devices:
                    name_found, detected_fam = self._discovered_devices[address]
                    chosen_name = chosen_name or name_found
                    if family_str == AUTO_DETECT_VALUE:
                        family_str = (
                            detected_fam.value
                            if detected_fam is not None
                            else DeviceFamily.SC_PRO.value
                        )
                elif family_str == AUTO_DETECT_VALUE:
                    family_str = DeviceFamily.SC_PRO.value

                slave_id = 1
                if family_str == DeviceFamily.BMX.value:
                    slave_id = extract_bmx_slave_address(chosen_name)

                return self.async_create_entry(
                    title=f"ECTIVE {family_str.replace('_', ' ').upper()} ({address[-5:].replace(':', '')})",
                    data={
                        CONF_ADDRESS: address,
                        CONF_NAME: chosen_name or f"ECTIVE {family_str.upper()}",
                        CONF_DEVICE_FAMILY: family_str,
                        CONF_SLAVE_ID: slave_id,
                        CONF_SCAN_INTERVAL: user_input.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                    },
                )

        # Scan for nearby ECTIVE Bluetooth devices
        device_choices: dict[str, str] = {}
        self._discovered_devices.clear()
        configured_addresses = {
            entry.data[CONF_ADDRESS].upper() for entry in self._async_current_entries()
        }

        for info in async_discovered_service_info(self.hass, connectable=True):
            addr = info.address.upper()
            if addr in configured_addresses:
                continue

            uuids_lower = [u.lower() for u in (info.service_uuids or [])]
            fam = identify_device_family(
                info.name,
                info.service_uuids or [],
                info.manufacturer_data,
                info.service_data,
            )
            if fam is not None:
                self._discovered_devices[addr] = (info.name or "ECTIVE", fam)
                fam_label = DEVICE_FAMILY_LABELS.get(fam.value, fam.value)
                device_choices[addr] = f"{info.name or 'ECTIVE'} ({addr}) [{fam_label}]"
            elif any("ffe0" in u for u in uuids_lower):
                # Show ambiguous ffe0 BLE devices in manual picker so user can select SC Pro / LFP
                self._discovered_devices[addr] = (info.name or "ECTIVE", None)
                device_choices[addr] = f"{info.name or addr} ({addr}) [BLE ffe0 – Typ bitte wählen]"

        if device_choices:
            user_family_options = {
                AUTO_DETECT_VALUE: "Automatisch erkanntes Gerät verwenden",
                **DEVICE_FAMILY_LABELS,
            }
            schema = vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(device_choices),
                    vol.Required(
                        CONF_DEVICE_FAMILY, default=AUTO_DETECT_VALUE
                    ): vol.In(user_family_options),
                    vol.Optional(
                        CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                    ): vol.All(vol.Coerce(int), vol.Clamp(min=5, max=120)),
                }
            )
        else:
            schema = vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME, default="ECTIVE Device"): str,
                    vol.Required(
                        CONF_DEVICE_FAMILY, default=DeviceFamily.SC_PRO.value
                    ): vol.In(DEVICE_FAMILY_LABELS),
                    vol.Optional(
                        CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL
                    ): vol.All(vol.Coerce(int), vol.Clamp(min=5, max=120)),
                }
            )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Get the options flow for this handler."""
        return EctiveConnectiveOptionsFlowHandler(config_entry)


class EctiveConnectiveOptionsFlowHandler(OptionsFlow):
    """Handle options for ECTIVE connECTIVE integration."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_family = self._config_entry.options.get(
            CONF_DEVICE_FAMILY,
            self._config_entry.data.get(CONF_DEVICE_FAMILY, DeviceFamily.SC_PRO.value),
        )
        current_interval = self._config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self._config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DEVICE_FAMILY,
                        default=current_family,
                    ): vol.In(DEVICE_FAMILY_LABELS),
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=current_interval,
                    ): vol.All(vol.Coerce(int), vol.Clamp(min=5, max=120)),
                }
            ),
        )
