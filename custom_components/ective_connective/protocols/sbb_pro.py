"""Protocol implementation for ECTIVE SBB Pro Battery-to-Battery (B2B) Booster.

Reverse-engineered from SbbProProtocol in libapp.so (connECTIVE v1.8.1).
Monitors alternator starter voltage, leisure battery voltage, charging current, ignition (D+), and PV voltage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc

_LOGGER = logging.getLogger(__name__)

MODBUS_SLAVE_ID = 0x02
MODBUS_FC_READ_HOLDING = 0x03
MODBUS_FC_WRITE_MULTIPLE = 0x10

SBB_SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
SBB_NOTIFY_CHAR_UUID = "0000fff1-0000-1000-8000-00805f9b34fb"
SBB_WRITE_CHAR_UUID = "0000fff2-0000-1000-8000-00805f9b34fb"

# Modbus Poll Requests (FC 0x03)
REQUEST_SBB_LIVE = append_modbus_crc(bytes([MODBUS_SLAVE_ID, MODBUS_FC_READ_HOLDING, 0x00, 0x08, 0x00, 0x0C]))
REQUEST_SBB_SETTINGS = append_modbus_crc(bytes([MODBUS_SLAVE_ID, MODBUS_FC_READ_HOLDING, 0x00, 0x32, 0x00, 0x02]))

SBB_BATTERY_TYPES: dict[int, str] = {
    0: "user",
    1: "agm",
    2: "gel",
    3: "wet",
    4: "lithium",
}

SBB_CHARGING_MODES: dict[int, str] = {
    11: "standby",
    12: "bulk",
    13: "absorption",
    14: "float",
    19: "unknown",
}

SBB_DEVICE_STATES: dict[int, str] = {
    0: "charging",
    3: "standby",
    4: "unknown",
}


@dataclass
class SbbProLiveData:
    """Live telemetry for ECTIVE SBB Pro B2B Booster."""

    alternator_voltage: float = 0.0  # V (Starter battery / alternator)
    battery_voltage: float = 0.0  # V (Service battery)
    battery_current: float = 0.0  # A
    battery_power: int = 0  # W
    battery_temp: int = 0  # °C
    pv_voltage: float = 0.0  # V (Solar input if equipped)
    device_state: str = "standby"
    charging_modus: str = "standby"
    ignition_on: bool = False  # D+ input
    fault_code: int = 0
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class SbbProDeviceSettings:
    """Configurable settings for ECTIVE SBB Pro."""

    battery_type_code: int = 1
    battery_type_name: str = "agm"
    current_limit: int = 30  # A
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_sbb_live_data(frame: bytes | bytearray) -> SbbProLiveData | None:
    """Parse SBB Pro live data frame (Reg 8..19)."""
    raw = bytes(frame)
    if len(raw) < 29 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s8(byte_val: int) -> int:
        return byte_val - 256 if byte_val > 127 else byte_val

    alt_v = round(u16(0) * 0.01, 2)
    bat_v = round(u16(2) * 0.01, 2)
    bat_i = round(u16(4) * 0.01, 2)
    bat_p = int(round(bat_v * bat_i))
    bat_t = s8(data[7])
    pv_v = round(u16(8) * 0.01, 2)

    dev_state_raw = u16(10)
    dev_state = SBB_DEVICE_STATES.get(dev_state_raw, "unknown")

    chg_mode_raw = u16(12)
    chg_mode = SBB_CHARGING_MODES.get(chg_mode_raw, "unknown")

    ignition = u16(14) == 1
    fault = u16(16)

    alarms: list[str] = []
    if fault:
        alarms.append(f"fault_{fault:#04x}")

    return SbbProLiveData(
        alternator_voltage=alt_v,
        battery_voltage=bat_v,
        battery_current=bat_i,
        battery_power=bat_p,
        battery_temp=bat_t,
        pv_voltage=pv_v,
        device_state=dev_state,
        charging_modus=chg_mode,
        ignition_on=ignition,
        fault_code=fault,
        active_alarms=alarms,
        raw_bytes=raw,
    )


def parse_sbb_settings(frame: bytes | bytearray) -> SbbProDeviceSettings | None:
    """Parse SBB Pro settings frame (Reg 50..51)."""
    raw = bytes(frame)
    if len(raw) < 9 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]
    b_type_code = (data[0] << 8) | data[1]
    b_type = SBB_BATTERY_TYPES.get(b_type_code, "user")
    limit = (data[2] << 8) | data[3]

    return SbbProDeviceSettings(
        battery_type_code=b_type_code,
        battery_type_name=b_type,
        current_limit=limit,
        raw_bytes=raw,
    )


def build_sbb_write_settings_request(battery_type_code: int, current_limit: int) -> bytes:
    """Build FC 0x10 request to write SBB Pro settings to registers 50 & 51."""
    header = [
        MODBUS_SLAVE_ID,
        MODBUS_FC_WRITE_MULTIPLE,
        0x00,
        0x32,  # Start Reg 50
        0x00,
        0x02,  # 2 registers
        0x04,  # 4 bytes
        (battery_type_code >> 8) & 0xFF,
        battery_type_code & 0xFF,
        (current_limit >> 8) & 0xFF,
        current_limit & 0xFF,
    ]
    return append_modbus_crc(bytes(header))
