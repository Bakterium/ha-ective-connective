"""Protocol implementation for ECTIVE SBC 50 Triple Charger.

Reverse-engineered from SbcProtocol in libapp.so (connECTIVE v1.8.1).
Handles simultaneous multi-source inputs: 230V AC Mains + Alternator (B2B) + Solar (MPPT).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc

_LOGGER = logging.getLogger(__name__)

MODBUS_SLAVE_ID = 0x07
MODBUS_FC_READ_HOLDING = 0x03
MODBUS_FC_WRITE_MULTIPLE = 0x10
MODBUS_FC_WRITE_SINGLE = 0x06

SBC_SERVICE_UUID = "0000fff0-0000-1000-8000-00805f9b34fb"
SBC_NOTIFY_CHAR_UUID = "0000fff1-0000-1000-8000-00805f9b34fb"
SBC_WRITE_CHAR_UUID = "0000fff2-0000-1000-8000-00805f9b34fb"

# Modbus Poll Requests (FC 0x03)
REQUEST_SBC_LIVE = append_modbus_crc(bytes([MODBUS_SLAVE_ID, MODBUS_FC_READ_HOLDING, 0x00, 0x08, 0x00, 0x37]))  # 55 regs
REQUEST_SBC_SETTINGS = append_modbus_crc(bytes([MODBUS_SLAVE_ID, MODBUS_FC_READ_HOLDING, 0x00, 0x32, 0x00, 0x12]))  # 18 regs

SBC_INPUT_SOURCES: dict[int, str] = {
    0: "none",
    1: "ac",
    2: "alternator",
    3: "solar",
    4: "alternator_and_solar",
    5: "unknown",
}

SBC_INPUT_STATUSES: dict[int, str] = {
    0: "inactive",
    1: "connected",
    2: "voltage_error",
    3: "active",
    4: "unknown",
}

SBC_CHARGING_MODES: dict[int, str] = {
    0: "charger_mode",
    1: "power_supply_mode",
    2: "reverse_charging_mode",
    3: "maintenance_charging_mode",
    4: "unknown",
}

SBC_CHARGING_MODUS: dict[int, str] = {
    11: "standby",
    12: "bulk",
    13: "absorption",
    14: "float",
    15: "standby_reverse",
    16: "power_reverse",
    17: "standby_maintenance",
    18: "power_maintenance",
    19: "unknown",
}


@dataclass
class SbcLiveData:
    """Live telemetry for ECTIVE SBC 50 Triple Charger."""

    # AC Mains Input
    ac_voltage: float = 0.0  # V
    ac_status: str = "inactive"

    # Alternator (B2B) Input
    alternator_voltage: float = 0.0  # V
    alternator_status: str = "inactive"

    # Solar PV Input
    pv_voltage: float = 0.0  # V
    solar_status: str = "inactive"

    # Battery Output
    battery_voltage: float = 0.0  # V
    battery_current: float = 0.0  # A
    battery_power: int = 0  # W
    battery_temp: int = 0  # °C
    ntc_temp: int = 0  # °C

    # Operation State
    input_source: str = "none"
    charging_mode: str = "charger_mode"
    charging_modus: str = "standby"
    device_state: str = "standby"
    ignition_on: bool = False
    fault_code: int = 0
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class SbcDeviceSettings:
    """Configurable settings for ECTIVE SBC 50."""

    battery_type_code: int = 1
    current_limit: int = 50  # A
    maintenance_charging_enabled: bool = False
    night_mode_enabled: bool = False
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_sbc_live_data(frame: bytes | bytearray) -> SbcLiveData | None:
    """Parse SBC 50 live data response frame (55 registers = 110 data bytes)."""
    raw = bytes(frame)
    if len(raw) < 25 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s8(byte_val: int) -> int:
        return byte_val - 256 if byte_val > 127 else byte_val

    # Alternator
    alt_v = round(u16(0) * 0.01, 2)
    alt_st_raw = u16(2)
    alt_st = SBC_INPUT_STATUSES.get(alt_st_raw, "inactive")

    # Solar
    pv_v = round(u16(4) * 0.01, 2)
    sol_st_raw = u16(6)
    sol_st = SBC_INPUT_STATUSES.get(sol_st_raw, "inactive")

    # Battery
    bat_v = round(u16(8) * 0.01, 2)
    bat_i = round(u16(10) * 0.01, 2)
    bat_p = int(round(bat_v * bat_i))
    bat_t = s8(data[13]) if len(data) > 13 else 25
    ntc_t = s8(data[15]) if len(data) > 15 else 25

    # AC Mains (around offset 16..20 if present)
    ac_v = round(u16(16) * 0.1, 1) if len(data) > 17 else 0.0
    ac_st_raw = u16(18) if len(data) > 19 else 0
    ac_st = SBC_INPUT_STATUSES.get(ac_st_raw, "inactive")

    # Source & Operation
    src_raw = u16(20) if len(data) > 21 else 0
    src = SBC_INPUT_SOURCES.get(src_raw, "none")

    modus_raw = u16(24) if len(data) > 25 else 11
    modus = SBC_CHARGING_MODUS.get(modus_raw, "standby")

    ignition = (u16(26) == 1) if len(data) > 27 else False
    fault = u16(28) if len(data) > 29 else 0

    alarms: list[str] = []
    if fault:
        alarms.append(f"fault_{fault:#04x}")

    return SbcLiveData(
        ac_voltage=ac_v,
        ac_status=ac_st,
        alternator_voltage=alt_v,
        alternator_status=alt_st,
        pv_voltage=pv_v,
        solar_status=sol_st,
        battery_voltage=bat_v,
        battery_current=bat_i,
        battery_power=bat_p,
        battery_temp=bat_t,
        ntc_temp=ntc_t,
        input_source=src,
        charging_modus=modus,
        ignition_on=ignition,
        fault_code=fault,
        active_alarms=alarms,
        raw_bytes=raw,
    )


def parse_sbc_settings(frame: bytes | bytearray) -> SbcDeviceSettings | None:
    """Parse SBC 50 settings response frame starting at register 50."""
    raw = bytes(frame)
    if len(raw) < 15 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    # Reg 50: battery type
    b_type = u16(0)
    # Reg 51: current limit
    limit = u16(2)
    # Reg 58 (offset 16): maintenance charging
    maint = u16(16) == 1 if len(data) > 17 else False
    # Reg 67 (offset 34): night mode
    night = u16(34) == 1 if len(data) > 35 else False

    return SbcDeviceSettings(
        battery_type_code=b_type,
        current_limit=limit,
        maintenance_charging_enabled=maint,
        night_mode_enabled=night,
        raw_bytes=raw,
    )


def build_sbc_write_single_register(register_address: int, value: int) -> bytes:
    """Build FC 0x06 write request for SBC 50."""
    frame = bytes([
        MODBUS_SLAVE_ID,
        MODBUS_FC_WRITE_SINGLE,
        (register_address >> 8) & 0xFF,
        register_address & 0xFF,
        (value >> 8) & 0xFF,
        value & 0xFF,
    ])
    return append_modbus_crc(frame)
