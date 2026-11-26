"""Protocol implementation for ECTIVE LC / LT / Slim / Sodium Batteries.

Reverse-engineered from LcProtocol in libapp.so (connECTIVE v1.8.1).
Supports multi-cell monitoring, collection boards, differential pressure, and MOS switch controls.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc

_LOGGER = logging.getLogger(__name__)

MODBUS_SLAVE_ID = 0xD2  # 210
MODBUS_FC_READ_HOLDING = 0x03
MODBUS_FC_WRITE_SINGLE = 0x06
MODBUS_FC_WRITE_MULTIPLE = 0x10

LC_SERVICE_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
LC_NOTIFY_CHAR_UUID = "0000ffe2-0000-1000-8000-00805f9b34fb"
LC_WRITE_CHAR_UUID = "0000ffe2-0000-1000-8000-00805f9b34fb"

# Modbus Read Requests (FC 0x03)
REQUEST_LC_LIVE = bytes([0xD2, 0x03, 0x00, 0x00, 0x00, 0x3E, 0xD7, 0xB9])  # 62 regs
REQUEST_LC_SETTINGS = bytes([0xD2, 0x03, 0x00, 0x80, 0x00, 0x4E, 0xD7, 0xB5])  # 78 regs

LC_BATTERY_TYPES: dict[int, str] = {
    0: "phosphate",
    1: "ternary",
    2: "titanate",
    3: "sodium",
}


@dataclass
class LcLiveData:
    """Live telemetry for ECTIVE LC Lithium & Sodium-Ion Batteries."""

    voltage: float = 0.0  # V
    current: float = 0.0  # Signed A (Positive = Charging, Negative = Discharging)
    power: int = 0  # Signed W
    soc: int = 0  # 0..100 %
    remaining_capacity: float = 0.0  # Ah
    cycle_count: int = 0
    temperature: int = 0  # °C
    cell_count: int = 4
    cell_voltages: list[int] = field(default_factory=list)  # mV per cell
    max_cell_voltage: int = 0  # mV
    min_cell_voltage: int = 0  # mV
    cell_delta_voltage: int = 0  # mV
    charge_mos_enabled: bool = True
    discharge_mos_enabled: bool = True
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class LcDeviceSettings:
    """Configurable settings for ECTIVE LC Battery."""

    rated_capacity: float = 100.0  # Ah
    battery_type_code: int = 0
    battery_type_name: str = "phosphate"
    charge_mos_enabled: bool = True
    discharge_mos_enabled: bool = True
    cell_high_alarm: float = 3.65  # V
    cell_low_alarm: float = 2.50  # V
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_lc_live_data(frame: bytes | bytearray) -> LcLiveData | None:
    """Parse LC battery live telemetry frame (62 registers = 124 data bytes)."""
    raw = bytes(frame)
    if len(raw) < 25 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s16(offset: int) -> int:
        val = u16(offset)
        return val - 65536 if val > 32767 else val

    v_pack = round(u16(0) * 0.1, 1)
    i_pack = round(s16(2) * 0.01, 2)
    p_pack = int(round(v_pack * i_pack))
    soc = u16(4)
    rem_cap = round(u16(6) * 0.1, 1)
    cycles = u16(8)
    num_cells = data[10] if len(data) > 10 else 4

    # Extract cell voltages (mV)
    cells: list[int] = []
    cell_start = 11
    for idx in range(num_cells):
        o = cell_start + idx * 2
        if o + 1 < len(data):
            cells.append(u16(o))

    max_c = max(cells) if cells else 0
    min_c = min(cells) if cells else 0
    delta_c = max_c - min_c if cells else 0

    # Temperature (offset around 30..34)
    temp = data[30] - 40 if len(data) > 30 else 25

    # MOS states (offset around 40)
    mos_byte = data[40] if len(data) > 40 else 0x03
    chg_mos = (mos_byte & 0x01) != 0
    dis_mos = (mos_byte & 0x02) != 0

    return LcLiveData(
        voltage=v_pack,
        current=i_pack,
        power=p_pack,
        soc=min(100, max(0, soc)),
        remaining_capacity=rem_cap,
        cycle_count=cycles,
        temperature=temp,
        cell_count=num_cells,
        cell_voltages=cells,
        max_cell_voltage=max_c,
        min_cell_voltage=min_c,
        cell_delta_voltage=delta_c,
        charge_mos_enabled=chg_mos,
        discharge_mos_enabled=dis_mos,
        raw_bytes=raw,
    )


def parse_lc_settings(frame: bytes | bytearray) -> LcDeviceSettings | None:
    """Parse LC battery settings frame (starting at register 128)."""
    raw = bytes(frame)
    if len(raw) < 30 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    rated_cap = round(u16(0) * 0.1, 1)
    b_type_code = u16(18) if len(data) > 19 else 0
    b_type_name = LC_BATTERY_TYPES.get(b_type_code, "phosphate")

    cell_high = round(u16(26) * 0.001, 3) if len(data) > 27 else 3.65
    cell_low = round(u16(30) * 0.001, 3) if len(data) > 31 else 2.50

    return LcDeviceSettings(
        rated_capacity=rated_cap,
        battery_type_code=b_type_code,
        battery_type_name=b_type_name,
        cell_high_alarm=cell_high,
        cell_low_alarm=cell_low,
        raw_bytes=raw,
    )


def build_lc_mos_switch_request(is_charge_mos: bool, enable: bool) -> bytes:
    """Build FC 0x06 request to toggle Charge or Discharge MOS tube."""
    reg = 168 if is_charge_mos else 170
    val = 1 if enable else 0
    frame = bytes([
        MODBUS_SLAVE_ID,
        MODBUS_FC_WRITE_SINGLE,
        (reg >> 8) & 0xFF,
        reg & 0xFF,
        (val >> 8) & 0xFF,
        val & 0xFF,
    ])
    return append_modbus_crc(frame)
