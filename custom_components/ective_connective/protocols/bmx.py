"""Protocol implementation for ECTIVE BMX Basic & BMX Extended Battery Monitors.

Reverse-engineered from BmxProtocol in libapp.so (connECTIVE v1.8.1).
Calculates precision state of charge, remaining amp-hours, charge/discharge time, and bidirectional current.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import re

from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc

_LOGGER = logging.getLogger(__name__)

MODBUS_FC_READ_HOLDING = 0x03
MODBUS_FC_WRITE_MULTIPLE = 0x10

BMX_SERVICE_UUID = "0000af30-0000-1000-8000-00805f9b34fb"
BMX_SHORT_SERVICE_UUID = "af30"
BMX_CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


def extract_bmx_slave_address(device_name: str | None) -> int:
    """Extract Modbus slave address from device broadcast name (e.g. '01-02-03-005' -> 5)."""
    if not device_name:
        return 1
    m = re.search(r"\d{2}-\d{2}-\d{2}-(\d{1,3})$", device_name.strip())
    if m:
        try:
            return int(m.group(1))
        except ValueError:
            pass
    return 1


def build_bmx_live_request(slave_id: int) -> bytes:
    """Build Live Data request frame: start 0x0400, 8 registers."""
    frame = bytes([slave_id, MODBUS_FC_READ_HOLDING, 0x04, 0x00, 0x00, 0x08])
    return append_modbus_crc(frame)


def build_bmx_settings_request(slave_id: int, is_extended: bool = True) -> bytes:
    """Build Settings request frame: start 0x0300, 6 regs (extended) or 4 regs (basic)."""
    reg_count = 6 if is_extended else 4
    frame = bytes([slave_id, MODBUS_FC_READ_HOLDING, 0x03, 0x00, 0x00, reg_count])
    return append_modbus_crc(frame)


@dataclass
class BmxLiveData:
    """Live telemetry for ECTIVE BMX Battery Monitor."""

    remaining_capacity: float = 0.0  # Ah
    soc: int = 0  # 0..100 %
    charge_discharge_time_min: int = 0  # Remaining time in minutes
    current_direction: str = "standby"  # "charging", "discharging", "standby"
    current: float = 0.0  # Signed: Positive = Charging, Negative = Discharging
    voltage: float = 0.0  # V
    power: int = 0  # Signed W
    is_extended: bool = False
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class BmxDeviceSettings:
    """Configurable settings for ECTIVE BMX Battery Monitor."""

    capacity: int = 100  # Ah
    voltage_upper_alarm: float = 14.8  # V
    voltage_lower_alarm: float = 11.0  # V
    capacity_alarm: int = 20  # Ah
    voltage_full_alarm: float = 14.4  # V (Extended only)
    lcd_on_time_min: int = 60  # Minutes, 9999 = always on (Extended only)
    is_extended: bool = False
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_bmx_live_data(
    frame: bytes | bytearray, expected_slave_id: int
) -> BmxLiveData | None:
    """Parse BMX live telemetry response frame (21 bytes)."""
    raw = bytes(frame)
    if len(raw) < 21 or raw[0] != expected_slave_id or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s16(offset: int) -> int:
        val = u16(offset)
        return val - 65536 if val > 32767 else val

    rem_cap = round(u16(0) * 0.1, 1)  # Or raw Ah
    pct = u16(2)
    hours = u16(4)
    mins = u16(6)
    total_mins = hours * 60 + mins

    direction_val = u16(8)
    raw_curr = s16(10)
    v_raw = u16(12)
    p_raw = s16(14)

    # In Dart: direction == 0 is charging, else discharging
    is_charging = direction_val == 0
    curr_mag = abs(raw_curr) * 0.01
    current = round(curr_mag if is_charging else -curr_mag, 2)
    if abs(current) < 0.02:
        dir_str = "standby"
        current = 0.0
    else:
        dir_str = "charging" if is_charging else "discharging"

    voltage = round(v_raw * 0.1, 1)
    power = int(round(voltage * current))

    return BmxLiveData(
        remaining_capacity=rem_cap,
        soc=min(100, max(0, pct)),
        charge_discharge_time_min=total_mins,
        current_direction=dir_str,
        current=current,
        voltage=voltage,
        power=power,
        raw_bytes=raw,
    )


def parse_bmx_settings(
    frame: bytes | bytearray, expected_slave_id: int
) -> BmxDeviceSettings | None:
    """Parse BMX settings response frame (13 bytes for basic, 17 bytes for extended)."""
    raw = bytes(frame)
    if len(raw) < 13 or raw[0] != expected_slave_id or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    cap = u16(0)
    v_upper = round(u16(2) * 0.1, 1)
    v_lower = round(u16(4) * 0.1, 1)
    cap_alarm = u16(6)

    is_ext = len(data) >= 12
    v_full = round(u16(8) * 0.1, 1) if is_ext else 14.4
    lcd_time = u16(10) if is_ext else 60

    return BmxDeviceSettings(
        capacity=cap,
        voltage_upper_alarm=v_upper,
        voltage_lower_alarm=v_lower,
        capacity_alarm=cap_alarm,
        voltage_full_alarm=v_full,
        lcd_on_time_min=lcd_time,
        is_extended=is_ext,
        raw_bytes=raw,
    )


def build_bmx_write_settings_request(
    slave_id: int, settings: list[int]
) -> bytes:
    """Build BMX write frame using FC 0x10 without byte-count."""
    count = len(settings)
    frame = bytearray([slave_id, MODBUS_FC_WRITE_MULTIPLE, 0x03, 0x00, (count >> 8) & 0xFF, count & 0xFF])
    for val in settings:
        frame.extend([(val >> 8) & 0xFF, val & 0xFF])
    return append_modbus_crc(frame)
