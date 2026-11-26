"""Config flow for ECTIVE connECTIVE integration."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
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

MAC_REGEX = re.compile(r"^([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}$")


class EctiveConnectiveConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for ECTIVE connECTIVE Bluetooth devices."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._discovered_devices: dict[str, tuple[str, DeviceFamily]] = {}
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
        """Confirm a Bluetooth discovery."""
        assert self._discovered_info is not None
        info = self._discovered_info

        family = identify_device_family(
            info.name,
            info.service_uuids or [],
            info.manufacturer_data,
            info.service_data,
        ) or DeviceFamily.SC_PRO

        slave_id = 1
        if family == DeviceFamily.BMX:
            slave_id = extract_bmx_slave_address(info.name)

        if user_input is not None:
            return self.async_create_entry(
                title=f"ECTIVE {family.value.replace('_', ' ').upper()} ({info.address[-5:].replace(':', '')})",
                data={
                    CONF_ADDRESS: info.address,
                    CONF_NAME: info.name or f"ECTIVE {family.value.upper()}",
                    CONF_DEVICE_FAMILY: family.value,
                    CONF_SLAVE_ID: slave_id,
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                },
            )

        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={
                "name": info.name or "ECTIVE Device",
                "address": info.address,
                "family": family.value,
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
                family_str = user_input.get(CONF_DEVICE_FAMILY, DeviceFamily.SC_PRO.value)

                # If selected from dropdown, pull cached info
                if address in self._discovered_devices:
                    name_found, detected_fam = self._discovered_devices[address]
                    chosen_name = chosen_name or name_found
                    family_str = detected_fam.value

                slave_id = 1
                if family_str == DeviceFamily.BMX.value:
                    slave_id = extract_bmx_slave_address(chosen_name)

                return self.async_create_entry(
                    title=f"ECTIVE {family_str.upper()} ({address[-5:].replace(':', '')})",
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
        configured_addresses = {
            entry.data[CONF_ADDRESS].upper() for entry in self._async_current_entries()
        }

        for info in async_discovered_service_info(self.hass, connectable=True):
            addr = info.address.upper()
            if addr in configured_addresses:
                continue

            fam = identify_device_family(
                info.name,
                info.service_uuids or [],
                info.manufacturer_data,
                info.service_data,
            )
            if fam is not None:
                self._discovered_devices[addr] = (info.name or "ECTIVE", fam)
                device_choices[addr] = f"{info.name or 'ECTIVE'} ({addr}) [{fam.value}]"

        family_options = [f.value for f in DeviceFamily]

        if device_choices:
            schema = vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(device_choices),
                    vol.Optional(CONF_DEVICE_FAMILY, default=DeviceFamily.SC_PRO.value): vol.In(family_options),
                    vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                        vol.Coerce(int), vol.Clamp(min=5, max=120)
                    ),
                }
            )
        else:
            schema = vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME, default="ECTIVE Device"): str,
                    vol.Required(CONF_DEVICE_FAMILY, default=DeviceFamily.SC_PRO.value): vol.In(family_options),
                    vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): vol.All(
                        vol.Coerce(int), vol.Clamp(min=5, max=120)
                    ),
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

        current_interval = self._config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self._config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=current_interval,
                    ): vol.All(vol.Coerce(int), vol.Clamp(min=5, max=120)),
                }
            ),
        )
