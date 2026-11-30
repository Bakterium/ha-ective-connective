"""DataUpdateCoordinator for all ECTIVE connECTIVE Bluetooth devices."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any, Callable

from bleak import BleakClient
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection

try:
    from bleak_retry_connector import BleakClientWithServiceCache
except ImportError:  # pragma: no cover - fallback for mocks/older bleak-retry-connector
    BleakClientWithServiceCache = BleakClient

try:
    from bleak_retry_connector import close_stale_connections_by_address
except ImportError:  # pragma: no cover
    async def close_stale_connections_by_address(address: str) -> None:
        """No-op fallback when helper is unavailable."""

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_DEVICE_FAMILY,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE_ID,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MANUFACTURER,
    PRODUCT_ALIASES,
    REQUEST_BASIC_SETTINGS,
    REQUEST_EXTENDED_DATA,
    REQUEST_LIVE_DATA,
    REQUEST_RESTORE_DEFAULT,
    REQUEST_SYSTEM_INFO,
)
from .protocols import (
    BMX_CHAR_UUID,
    BMX_SERVICE_UUID,
    CHARGE_CHAR_UUID,
    CHARGE_SERVICE_UUID,
    INVERTER_NOTIFY_CHAR,
    INVERTER_SERVICE_UUID,
    INVERTER_WRITE_CHAR,
    JBD_NOTIFY_CHAR_UUID,
    JBD_SERVICE_UUID,
    JBD_WRITE_CHAR_UUID,
    LC_NOTIFY_CHAR_UUID,
    LC_SERVICE_UUID,
    LC_WRITE_CHAR_UUID,
    LFP_CHAR_UUID,
    LFP_SERVICE_UUID,
    REQUEST_DSC_INFO,
    REQUEST_DSC_LIVE_MAIN,
    REQUEST_DSC_LIVE_START,
    REQUEST_DSC_SETTINGS,
    REQUEST_INVERTER_INFO,
    REQUEST_INVERTER_LIVE,
    REQUEST_INVERTER_SETTINGS,
    REQUEST_JBD_BASIC_INFO,
    REQUEST_JBD_CELL_VOLTAGES,
    REQUEST_LC_LIVE,
    REQUEST_LC_SETTINGS,
    REQUEST_SBB_LIVE,
    REQUEST_SBB_SETTINGS,
    REQUEST_SBC_LIVE,
    REQUEST_SBC_SETTINGS,
    SBB_NOTIFY_CHAR_UUID,
    SBB_SERVICE_UUID,
    SBB_WRITE_CHAR_UUID,
    SBC_NOTIFY_CHAR_UUID,
    SBC_SERVICE_UUID,
    SBC_WRITE_CHAR_UUID,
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
    ScProSystemInfo,
    assemble_jbd_live_data,
    build_bmx_live_request,
    build_bmx_settings_request,
    build_bmx_write_settings_request,
    build_dsc_write_request,
    build_inverter_write_request,
    build_jbd_mos_write_request,
    build_lc_mos_switch_request,
    build_sbb_write_settings_request,
    build_sbc_write_single_register,
    build_write_registers_request,
    build_write_single_setting_request,
    extract_bmx_slave_address,
    extract_modbus_frames,
    extract_modbus_stream_frames,
    identify_device_family,
    parse_bmx_live_data,
    parse_bmx_settings,
    parse_charge_live_data,
    parse_device_settings,
    parse_dsc_device_settings,
    parse_dsc_live_data,
    parse_inverter_live_data,
    parse_inverter_settings,
    parse_lc_live_data,
    parse_lc_settings,
    parse_lfp_live_data,
    parse_live_data,
    parse_sbb_live_data,
    parse_sbb_settings,
    parse_sbc_live_data,
    parse_sbc_settings,
    parse_system_info,
    verify_restore_default_response,
    verify_write_registers_response,
)

_LOGGER = logging.getLogger(__name__)

SETTINGS_REFRESH_CYCLES = 10
RESPONSE_TIMEOUT_SECONDS = 7.0
POLL_OPERATION_TIMEOUT_SECONDS = 35.0
WRITE_OPERATION_TIMEOUT_SECONDS = 25.0
DISCONNECT_TIMEOUT_SECONDS = 5.0


@dataclass
class EctiveData:
    """Unified telemetry and settings container for any ECTIVE device."""

    family: DeviceFamily = DeviceFamily.SC_PRO
    system_info: ScProSystemInfo | None = None
    live: Any = None
    settings: Any = None


# Backwards compatibility alias
EctiveScProData = EctiveData


class EctiveCoordinator(DataUpdateCoordinator[EctiveData]):
    """Coordinator managing BLE communication with any ECTIVE device."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        address: str,
        device_name: str,
        family: DeviceFamily | str = DeviceFamily.SC_PRO,
        slave_id: int | None = None,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{address}",
            update_interval=timedelta(seconds=scan_interval),
            config_entry=entry,
        )
        self.address = address.upper()
        self.device_name = device_name
        self.family = DeviceFamily(family) if isinstance(family, str) else family
        self.slave_id = slave_id or (
            extract_bmx_slave_address(device_name)
            if self.family == DeviceFamily.BMX
            else 1
        )
        self._lock = asyncio.Lock()
        self._client: BleakClient | None = None
        self._notify_char: BleakGATTCharacteristic | None = None
        self._write_char: BleakGATTCharacteristic | None = None
        self._rx_buffer = bytearray()
        self._frame_queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._disconnected_event = asyncio.Event()
        self._poll_count = 0
        self._consecutive_failures = 0
        self._state = EctiveData(family=self.family)

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant DeviceInfo for this device."""
        model_name = self._resolve_model_name()
        sw_ver = None
        hw_ver = None
        if self._state.system_info:
            sw_ver = self._state.system_info.software_version
            hw_ver = self._state.system_info.hardware_version
        elif hasattr(self._state.live, "firmware_version"):
            sw_ver = getattr(self._state.live, "firmware_version", None)

        return DeviceInfo(
            connections={(CONNECTION_BLUETOOTH, self.address)},
            identifiers={(DOMAIN, self.address)},
            manufacturer=MANUFACTURER,
            name=f"ECTIVE {model_name} ({self.address[-5:].replace(':', '')})",
            model=model_name,
            sw_version=sw_ver,
            hw_version=hw_ver,
        )

    def _resolve_model_name(self) -> str:
        """Map device family and parsed info to a human-readable model name."""
        if self._state.system_info and self._state.system_info.model_name:
            return self._state.system_info.model_name
        if self.family == DeviceFamily.SC_PRO:
            return "SC Pro MPPT"
        if self.family == DeviceFamily.DSC_PRO:
            return "DSC Pro Dual Battery MPPT"
        if self.family == DeviceFamily.INVERTER_PRO:
            return "CSI/SI/PA Pro Inverter"
        if self.family == DeviceFamily.BMX:
            return "BMX Battery Monitor"
        if self.family == DeviceFamily.SBB_PRO:
            return "SBB Pro B2B Booster"
        if self.family == DeviceFamily.SBC:
            return "SBC 50 Triple Charger"
        if self.family == DeviceFamily.CHARGE:
            return "Classic Charge Controller"
        if self.family == DeviceFamily.LFP:
            return "LFP Lithium Battery"
        if self.family == DeviceFamily.JBD:
            return "JBD BMS Lithium Battery"
        if self.family == DeviceFamily.LC:
            return "LC Lithium/Sodium Battery"
        return self.device_name or "Bluetooth Device"

    def _handle_notification(
        self, characteristic: BleakGATTCharacteristic, data: bytearray
    ) -> None:
        """Notification callback from Bleak."""
        payload = bytes(data)
        self._rx_buffer.extend(payload)
        self._frame_queue.put_nowait(payload)

    async def _resolve_characteristics(self, client: BleakClient) -> None:
        """Dynamically identify notify and write characteristics from discovered GATT table."""
        notify_candidates: list[BleakGATTCharacteristic] = []
        write_candidates: list[BleakGATTCharacteristic] = []

        for service in client.services:
            for char in service.characteristics:
                props = char.properties
                if "notify" in props or "indicate" in props:
                    notify_candidates.append(char)
                if "write" in props or "write-without-response" in props:
                    write_candidates.append(char)

        if not notify_candidates:
            raise UpdateFailed(f"Device {self.address} has no notify characteristics")

        # Preferred UUID suffixes per device family
        target_notify = "ffe1"
        target_write = "ffe1"
        if self.family == DeviceFamily.INVERTER_PRO:
            target_notify, target_write = "ffe2", "ffe1"
        elif self.family == DeviceFamily.JBD:
            target_notify, target_write = "ff01", "ff02"
        elif self.family in (DeviceFamily.SBB_PRO, DeviceFamily.SBC):
            target_notify, target_write = "fff1", "fff2"
        elif self.family == DeviceFamily.LC:
            target_notify, target_write = "ffe2", "ffe1"
        elif self.family == DeviceFamily.CHARGE:
            target_notify, target_write = "2af0", "2af0"

        matched_notify = next((c for c in notify_candidates if target_notify in c.uuid.lower()), None)
        matched_write = next((c for c in write_candidates if target_write in c.uuid.lower()), None)

        self._notify_char = matched_notify or notify_candidates[0]
        self._write_char = matched_write or (write_candidates[0] if write_candidates else self._notify_char)

    async def _safe_disconnect(self, client: BleakClient | None) -> None:
        """Stop notifications and disconnect with strict timeouts so cleanup never hangs."""
        if client is None:
            return
        if client.is_connected:
            if self._notify_char is not None:
                try:
                    async with asyncio.timeout(DISCONNECT_TIMEOUT_SECONDS):
                        await client.stop_notify(self._notify_char)
                except Exception:  # noqa: BLE001
                    _LOGGER.debug("%s stop_notify failed during cleanup", self.address)
            try:
                async with asyncio.timeout(DISCONNECT_TIMEOUT_SECONDS):
                    await client.disconnect()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("%s disconnect failed during cleanup", self.address)

    async def async_shutdown(self) -> None:
        """Clean up active BLE client on integration unload."""
        await self._safe_disconnect(self._client)
        self._client = None

    async def _async_update_data(self) -> EctiveData:
        """Fetch latest telemetry and settings over Bluetooth."""
        async with self._lock:
            ble_device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if ble_device is None:
                raise UpdateFailed(f"Device {self.address} not found in BLE range")

            if self._consecutive_failures > 0:
                try:
                    async with asyncio.timeout(DISCONNECT_TIMEOUT_SECONDS):
                        await close_stale_connections_by_address(self.address)
                except Exception:  # noqa: BLE001
                    pass

            self._disconnected_event.clear()
            client: BleakClient | None = None
            try:
                async with asyncio.timeout(POLL_OPERATION_TIMEOUT_SECONDS):
                    client = await establish_connection(
                        BleakClientWithServiceCache,
                        ble_device,
                        name=f"{DOMAIN}_{self.address}",
                        disconnected_callback=self._on_disconnected,
                        max_attempts=3,
                    )
                    self._client = client

                    await self._resolve_characteristics(client)
                    await client.start_notify(self._notify_char, self._handle_notification)
                    await asyncio.sleep(0.15)
                    live_updated = await self._poll_device(client)
            except UpdateFailed:
                self._consecutive_failures += 1
                raise
            except (BleakError, TimeoutError, EOFError, OSError) as err:
                self._consecutive_failures += 1
                try:
                    async with asyncio.timeout(DISCONNECT_TIMEOUT_SECONDS):
                        await close_stale_connections_by_address(self.address)
                except Exception:  # noqa: BLE001
                    pass
                raise UpdateFailed(
                    f"Error communicating with {self.address}: {err}"
                ) from err
            finally:
                await self._safe_disconnect(client)
                self._client = None

            if not live_updated:
                self._consecutive_failures += 1
                raise UpdateFailed(
                    f"No valid telemetry response received from {self.address}"
                )

            self._consecutive_failures = 0
            self._poll_count += 1
            return self._state

    async def _poll_device(self, client: BleakClient) -> bool:
        """Send protocol-specific poll requests and return True if live data was updated."""
        fam = self.family

        if fam == DeviceFamily.SC_PRO:
            return await self._poll_sc_pro(client)
        if fam == DeviceFamily.DSC_PRO:
            return await self._poll_dsc_pro(client)
        if fam == DeviceFamily.INVERTER_PRO:
            return await self._poll_inverter_pro(client)
        if fam == DeviceFamily.BMX:
            return await self._poll_bmx(client)
        if fam == DeviceFamily.SBB_PRO:
            return await self._poll_sbb_pro(client)
        if fam == DeviceFamily.SBC:
            return await self._poll_sbc(client)
        if fam == DeviceFamily.CHARGE:
            return await self._poll_charge_classic(client)
        if fam == DeviceFamily.JBD:
            return await self._poll_jbd(client)
        if fam == DeviceFamily.LC:
            return await self._poll_lc(client)
        if fam == DeviceFamily.LFP:
            return await self._poll_lfp(client)
        return False

    async def _poll_sc_pro(self, client: BleakClient) -> bool:
        """Poll SC Pro MPPT controller."""
        updated = False
        if self._state.system_info is None:
            info_frame = await self._send_and_await_frame(client, REQUEST_SYSTEM_INFO)
            if info_frame:
                self._state.system_info = parse_system_info(info_frame)
            await asyncio.sleep(0.05)

        live_frame = await self._send_and_await_frame(client, REQUEST_LIVE_DATA)
        if live_frame:
            live = parse_live_data(live_frame)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_frame = await self._send_and_await_frame(client, REQUEST_BASIC_SETTINGS)
            if set_frame:
                settings = parse_device_settings(set_frame)
                if settings:
                    self._state.settings = settings
        return updated

    async def _poll_dsc_pro(self, client: BleakClient) -> bool:
        """Poll DSC Pro Dual Battery MPPT controller."""
        updated = False
        main_frame = await self._send_and_await_frame(client, REQUEST_DSC_LIVE_MAIN)
        await asyncio.sleep(0.05)
        start_frame = await self._send_and_await_frame(client, REQUEST_DSC_LIVE_START)
        if main_frame:
            live = parse_dsc_live_data(main_frame, start_frame)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_frame = await self._send_and_await_frame(client, REQUEST_DSC_SETTINGS)
            if set_frame:
                self._state.settings = parse_dsc_device_settings(set_frame)
        return updated

    async def _poll_inverter_pro(self, client: BleakClient) -> bool:
        """Poll CSI / SI / PA Pro Inverter."""
        updated = False
        live_frame = await self._send_and_await_frame(client, REQUEST_INVERTER_LIVE)
        if live_frame:
            live = parse_inverter_live_data(live_frame)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_frame = await self._send_and_await_frame(client, REQUEST_INVERTER_SETTINGS)
            if set_frame:
                self._state.settings = parse_inverter_settings(set_frame)
        return updated

    async def _poll_bmx(self, client: BleakClient) -> bool:
        """Poll BMX Battery Monitor."""
        updated = False
        live_req = build_bmx_live_request(self.slave_id)
        live_frame = await self._send_and_await_frame(client, live_req)
        if live_frame:
            live = parse_bmx_live_data(live_frame, self.slave_id)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_req = build_bmx_settings_request(self.slave_id)
            set_frame = await self._send_and_await_frame(client, set_req)
            if set_frame:
                self._state.settings = parse_bmx_settings(set_frame, self.slave_id)
        return updated

    async def _poll_sbb_pro(self, client: BleakClient) -> bool:
        """Poll SBB Pro B2B Booster."""
        updated = False
        live_frame = await self._send_and_await_frame(client, REQUEST_SBB_LIVE)
        if live_frame:
            live = parse_sbb_live_data(live_frame)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_frame = await self._send_and_await_frame(client, REQUEST_SBB_SETTINGS)
            if set_frame:
                self._state.settings = parse_sbb_settings(set_frame)
        return updated

    async def _poll_sbc(self, client: BleakClient) -> bool:
        """Poll SBC 50 Triple Charger."""
        updated = False
        live_frame = await self._send_and_await_frame(client, REQUEST_SBC_LIVE)
        if live_frame:
            live = parse_sbc_live_data(live_frame)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_frame = await self._send_and_await_frame(client, REQUEST_SBC_SETTINGS)
            if set_frame:
                self._state.settings = parse_sbc_settings(set_frame)
        return updated

    async def _poll_charge_classic(self, client: BleakClient) -> bool:
        """Poll Classic SC/DSC/BB controller."""
        live_frame = await self._send_and_await_frame(client, bytes([0xFF, 0xD1, 0x01, 0xD2]))
        if live_frame:
            live = parse_charge_live_data(live_frame)
            if live:
                self._state.live = live
                return True
        return False

    async def _poll_jbd(self, client: BleakClient) -> bool:
        """Poll JBD BMS Battery."""
        basic_frame = await self._send_and_await_frame(client, REQUEST_JBD_BASIC_INFO)
        await asyncio.sleep(0.05)
        cell_frame = await self._send_and_await_frame(client, REQUEST_JBD_CELL_VOLTAGES)
        if basic_frame:
            live = assemble_jbd_live_data(basic_frame, cell_frame)
            if live:
                self._state.live = live
                return True
        return False

    async def _poll_lc(self, client: BleakClient) -> bool:
        """Poll LC Lithium/Sodium Battery."""
        updated = False
        live_frame = await self._send_and_await_frame(client, REQUEST_LC_LIVE)
        if live_frame:
            live = parse_lc_live_data(live_frame)
            if live:
                self._state.live = live
                updated = True

        if self._state.settings is None or self._poll_count % SETTINGS_REFRESH_CYCLES == 0:
            await asyncio.sleep(0.05)
            set_frame = await self._send_and_await_frame(client, REQUEST_LC_SETTINGS)
            if set_frame:
                self._state.settings = parse_lc_settings(set_frame)
        return updated

    async def _poll_lfp(self, client: BleakClient) -> bool:
        """Poll LFP Battery."""
        try:
            packet = await asyncio.wait_for(self._frame_queue.get(), timeout=3.0)
            live = parse_lfp_live_data(packet)
            if live:
                self._state.live = live
                return True
        except TimeoutError:
            pass
        return False

    async def _send_and_await_frame(
        self, client: BleakClient, request: bytes, timeout: float = RESPONSE_TIMEOUT_SECONDS
    ) -> bytes | None:
        """Send a request frame and collect stream until a complete frame is reassembled."""
        if self._disconnected_event.is_set() or not client.is_connected:
            raise BleakError(f"Device {self.address} disconnected before request")

        self._clear_queue()
        self._rx_buffer.clear()

        use_response = (
            "write" in self._write_char.properties
            and "write-without-response" not in self._write_char.properties
        )
        await client.write_gatt_char(self._write_char, request, response=use_response)

        end_time = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < end_time:
            if self._disconnected_event.is_set() or not client.is_connected:
                raise BleakError(f"Device {self.address} disconnected while awaiting response")

            remaining = end_time - asyncio.get_running_loop().time()
            if remaining <= 0:
                break

            get_task = asyncio.create_task(self._frame_queue.get())
            disc_task = asyncio.create_task(self._disconnected_event.wait())
            try:
                done, pending = await asyncio.wait(
                    {get_task, disc_task},
                    timeout=min(remaining, 1.5),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass

                if disc_task in done:
                    raise BleakError(f"Device {self.address} disconnected during response")

                if get_task in done:
                    packet = get_task.result()
                    # For non-Modbus protocols (Charge Classic / JBD), frame might be in packet directly
                    if request[0] == 0xFF and packet.startswith(b"\xFF"):
                        return packet
                    if request[0] == 0xDD and packet.startswith(b"\xDD"):
                        return packet

                frames = extract_modbus_stream_frames(
                    self._rx_buffer, expected_slave_id=request[0]
                )
                if frames:
                    return frames[0]
            except asyncio.CancelledError:
                get_task.cancel()
                disc_task.cancel()
                raise

        return None

    def _clear_queue(self) -> None:
        """Flush frame queue."""
        while not self._frame_queue.empty():
            try:
                self._frame_queue.get_nowait()
            except asyncio.QueueEmpty:
                break

    def _on_disconnected(self, client: BleakClient) -> None:
        """Handle BLE disconnection."""
        _LOGGER.debug("%s disconnected", self.address)
        self._disconnected_event.set()

    async def async_write_frame(self, write_frame: bytes) -> bool:
        """Send a write frame to modify a setting or toggle a control.

        Enables notifications before writing (matching connECTIVE ScProProtocol.updateSettings),
        waits for the device ACK / Modbus exception, releases the BLE lock, and then triggers a refresh.
        """
        async with self._lock:
            ble_device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if ble_device is None:
                raise HomeAssistantError(f"Device {self.address} not in range")

            self._disconnected_event.clear()
            client: BleakClient | None = None
            ack_frame: bytes | None = None
            try:
                async with asyncio.timeout(WRITE_OPERATION_TIMEOUT_SECONDS):
                    client = await establish_connection(
                        BleakClientWithServiceCache,
                        ble_device,
                        name=f"{DOMAIN}_{self.address}",
                        disconnected_callback=self._on_disconnected,
                        max_attempts=3,
                    )
                    self._client = client
                    await self._resolve_characteristics(client)
                    await client.start_notify(self._notify_char, self._handle_notification)
                    # SC Pro / DSC Pro BLE UART needs a settle pause after enabling notify
                    await asyncio.sleep(
                        0.5 if self.family in (DeviceFamily.SC_PRO, DeviceFamily.DSC_PRO) else 0.2
                    )
                    ack_frame = await self._send_and_await_frame(
                        client, write_frame, timeout=4.0
                    )
            except (BleakError, TimeoutError, EOFError, OSError) as err:
                try:
                    async with asyncio.timeout(DISCONNECT_TIMEOUT_SECONDS):
                        await close_stale_connections_by_address(self.address)
                except Exception:  # noqa: BLE001
                    pass
                raise HomeAssistantError(
                    f"Fehler beim Schreiben an {self.address}: {err}"
                ) from err
            finally:
                await self._safe_disconnect(client)
                self._client = None

            # Check for Modbus exception response (e.g. 0x90 for FC 0x10, 0x86 for FC 0x06)
            if ack_frame and len(ack_frame) >= 3 and ack_frame[1] in (0x86, 0x90):
                exc_code = ack_frame[2]
                raise HomeAssistantError(
                    f"Gerät {self.address} hat die Änderung abgelehnt "
                    f"(Modbus-Fehlercode 0x{exc_code:02X}). "
                    "Hinweis bei SC/DSC Pro: Spannungen lassen sich meist nur ändern, "
                    "wenn der Batterietyp auf 'PRO (User)' steht und die Spannungsgrenzen "
                    "(z. B. Float <= Boost) eingehalten werden."
                )

            if ack_frame is None:
                _LOGGER.warning(
                    "%s: keine Bestätigung auf Schreibbefehl (%s) erhalten",
                    self.address,
                    write_frame.hex(" "),
                )

            # Force settings re-read on the upcoming refresh
            self._state.settings = None

        # IMPORTANT: Refresh MUST run OUTSIDE `async with self._lock:` to avoid deadlock!
        await self.async_request_refresh()
        return True

    async def async_write_setting(
        self, register: int, value: float | int, factor: int | None = None
    ) -> bool:
        """Write single setting register for SC Pro / DSC Pro."""
        if self.family == DeviceFamily.DSC_PRO:
            int_val = round(value * (factor or 1))
            frame = build_dsc_write_request(register, int_val)
        else:
            frame = build_write_single_setting_request(
                register_address=register,
                value=value,
                factor=factor or 1,
            )
        return await self.async_write_frame(frame)

    async def async_write_inverter_register(self, register: int, value: int) -> bool:
        """Write single register to Inverter Pro (Modbus slave 0xF7)."""
        frame = build_inverter_write_request(register_address=register, value=value)
        return await self.async_write_frame(frame)

    async def async_write_sbc_register(self, register: int, value: int) -> bool:
        """Write single register to SBC 50 (Modbus slave 0x07)."""
        frame = build_sbc_write_single_register(register_address=register, value=value)
        return await self.async_write_frame(frame)

    async def async_write_sbb_settings(self, battery_type_code: int, current_limit: int) -> bool:
        """Write battery type and current limit to SBB Pro."""
        frame = build_sbb_write_settings_request(battery_type_code, current_limit)
        return await self.async_write_frame(frame)

    async def async_write_sbb_current_limit(self, current_limit: int) -> bool:
        """Write current limit to SBB Pro keeping existing battery type."""
        b_type = getattr(self._state.settings, "battery_type_code", 1)
        return await self.async_write_sbb_settings(b_type, current_limit)

    async def async_write_sbb_battery_type(self, battery_type_code: int) -> bool:
        """Write battery type to SBB Pro keeping existing current limit."""
        c_lim = getattr(self._state.settings, "current_limit", 30)
        return await self.async_write_sbb_settings(battery_type_code, c_lim)

    async def async_write_bmx_settings(self, settings: list[int]) -> bool:
        """Write settings array to BMX monitor."""
        frame = build_bmx_write_settings_request(self.slave_id, settings)
        return await self.async_write_frame(frame)

    async def async_write_bmx_setting(self, field_name: str, value: float | int) -> bool:
        """Update a specific setting on BMX monitor."""
        cur = self._state.settings
        if not isinstance(cur, BmxDeviceSettings):
            return False

        cap = int(value) if field_name == "capacity" else cur.capacity
        v_upper = float(value) if field_name == "voltage_upper_alarm" else cur.voltage_upper_alarm
        v_lower = float(value) if field_name == "voltage_lower_alarm" else cur.voltage_lower_alarm
        cap_alarm = int(value) if field_name == "capacity_alarm" else cur.capacity_alarm
        v_full = float(value) if field_name == "voltage_full_alarm" else cur.voltage_full_alarm
        lcd_time = int(value) if field_name == "lcd_on_time_min" else cur.lcd_on_time_min

        settings_words = [
            cap,
            round(v_upper * 10),
            round(v_lower * 10),
            cap_alarm,
        ]
        if cur.is_extended:
            settings_words.extend([round(v_full * 10), lcd_time])

        frame = build_bmx_write_settings_request(self.slave_id, settings_words)
        return await self.async_write_frame(frame)

    async def async_set_jbd_mos(
        self, charge: bool | None = None, discharge: bool | None = None
    ) -> bool:
        """Toggle Charge/Discharge MOS on JBD BMS."""
        current_charge = getattr(self._state.live, "charge_mos_enabled", True)
        current_discharge = getattr(self._state.live, "discharge_mos_enabled", True)
        c = charge if charge is not None else current_charge
        d = discharge if discharge is not None else current_discharge
        frame = build_jbd_mos_write_request(charge_enable=c, discharge_enable=d)
        return await self.async_write_frame(frame)

    async def async_set_lc_mos(self, is_charge_mos: bool, enable: bool) -> bool:
        """Toggle Charge or Discharge MOS on LC Battery."""
        frame = build_lc_mos_switch_request(is_charge_mos=is_charge_mos, enable=enable)
        return await self.async_write_frame(frame)

    async def async_refresh_settings(self) -> None:
        """Trigger an immediate read and refresh of device settings."""
        self._poll_count = 0
        if self._state:
            self._state.settings = None
        await self.async_request_refresh()

    async def async_restore_defaults(self) -> bool:
        """Send factory reset command to the device (SC Pro)."""
        if self.family == DeviceFamily.SC_PRO:
            return await self.async_write_frame(REQUEST_RESTORE_DEFAULT)
        _LOGGER.warning("Factory reset not supported for family %s", self.family)
        return False


# Backwards compatibility alias
EctiveScProCoordinator = EctiveCoordinator
