"""Protocol implementation for ECTIVE CSI / SI / PA Pro Inverters & Inverter Chargers.

Reverse-engineered from InverterProProtocol in libapp.so (connECTIVE v1.8.1).
Features pure sine wave inverter control, AC grid shore monitoring, and battery charger integration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc

_LOGGER = logging.getLogger(__name__)

MODBUS_SLAVE_ID = 0xF7  # 247
MODBUS_FC_READ_HOLDING = 0x03
MODBUS_FC_WRITE_SINGLE = 0x06

INVERTER_SERVICE_UUID = "0000e0ff-3c17-d293-8e48-14fe2e4da212"
INVERTER_NOTIFY_CHAR = "0000ffe2-0000-1000-8000-00805f9b34fb"
INVERTER_WRITE_CHAR = "0000ffe1-0000-1000-8000-00805f9b34fb"

# Modbus Poll Requests (FC 0x03)
REQUEST_INVERTER_INFO = bytes([0xF7, 0x03, 0x27, 0x3B, 0x00, 0x14, 0x2A, 0x2A])  # Reg 10043, 20 regs
REQUEST_INVERTER_LIVE = bytes([0xF7, 0x03, 0x75, 0x30, 0x00, 0x1D, 0x8B, 0x56])  # Reg 30000, 29 regs
REQUEST_INVERTER_SETTINGS = bytes([0xF7, 0x03, 0x9C, 0x52, 0x00, 0x15, 0x1F, 0x12])  # Reg 40018, 21 regs

# Configurable Registers for FC 0x06 write
REG_AC_INPUT_LIMIT = 40018  # 1..16 A
REG_BATTERY_CAPACITY = 40023  # 0..5000 Ah
REG_MAX_CHARGE_VOLTAGE = 40026  # factor 10, e.g. 144 = 14.4 V
REG_MIN_CHARGE_VOLTAGE = 40027  # factor 10, e.g. 120 = 12.0 V
REG_INVERTER_SWITCH = 40030  # 1 = On, 0 = Off
REG_ALTERNATOR_PERCENT = 40033  # 10..100 %

WORKING_MODES: dict[int, str] = {
    0: "ac_to_load",
    1: "ac_to_load_and_charging",
    2: "battery_to_load",
    3: "charging_only",
    4: "fault",
    5: "stop",
}

BATTERY_TYPES: dict[int, str] = {
    0: "lithium",
    1: "lead_acid",
}


@dataclass
class InverterProLiveData:
    """Live telemetry for ECTIVE CSI / SI / PA Pro Inverter."""

    # AC Output (Inverter -> Load)
    ac_output_voltage: float = 0.0
    ac_output_current: float = 0.0
    ac_output_power: int = 0

    # AC Grid / Shore Input
    ac_grid_voltage: float = 0.0
    ac_grid_current: float = 0.0
    ac_grid_power: int = 0
    ac_grid_frequency: float = 0.0

    # Battery
    battery_voltage: float = 0.0
    battery_current: float = 0.0  # Positive = Charging, Negative = Inverting/Discharging
    battery_power: int = 0
    battery_type: str = "lithium"

    # Inverter Operation
    working_mode_code: int = 0
    working_mode: str = "stop"
    inverter_on: bool = False
    power_assist_active: bool = False

    # Faults & Alarms
    dsp_fault_raw: int = 0
    arm_fault_raw: int = 0
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class InverterProDeviceSettings:
    """Settings read from register 40018 for ECTIVE Inverter Pro."""

    ac_input_current_limit: int = 16
    battery_capacity: int = 100
    max_charge_voltage: float = 14.4
    min_charge_voltage: float = 12.0
    inverter_switch: bool = True
    alternator_current_percent: int = 100
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_inverter_live_data(frame: bytes | bytearray) -> InverterProLiveData | None:
    """Parse live data response frame (FC 0x03, 58 data bytes)."""
    raw = bytes(frame)
    if len(raw) < 63 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s16(offset: int) -> int:
        val = u16(offset)
        return val - 65536 if val > 32767 else val

    ac_out_v = round(u16(0) * 0.1, 1)
    ac_out_i = round(u16(2) * 0.1, 1)
    ac_out_p = int(round(ac_out_v * ac_out_i))

    ac_grid_v = round(u16(8) * 0.1, 1)
    ac_grid_i = round(u16(10) * 0.1, 1)
    ac_grid_p = int(round(ac_grid_v * ac_grid_i))
    ac_grid_f = round(u16(14) * 0.01, 2)

    b_v = round(u16(16) * 0.1, 1)
    raw_b_i = s16(18)
    mode = u16(22)
    mode_str = WORKING_MODES.get(mode, f"mode_{mode}")

    # Adjust signed battery current based on operating mode
    # Mode 2 is Battery to Load (inverting / discharging)
    # Mode 1 & 3 are Charging
    b_i = round(raw_b_i * 0.1, 1)
    if mode == 2 and b_i > 0:
        b_i = -b_i
    elif (mode == 1 or mode == 3) and b_i < 0:
        b_i = abs(b_i)

    b_p = int(round(b_v * b_i))

    dsp_fault = (u16(24) << 16) | u16(26)
    power_assist = u16(34) == 1
    b_type_code = u16(50)
    b_type = BATTERY_TYPES.get(b_type_code, "lithium")
    arm_fault = (u16(54) << 16) | u16(56)

    is_on = mode in (0, 1, 2, 3)

    alarms: list[str] = []
    if dsp_fault:
        alarms.append(f"dsp_fault_{dsp_fault:#08x}")
    if arm_fault:
        alarms.append(f"arm_fault_{arm_fault:#08x}")

    return InverterProLiveData(
        ac_output_voltage=ac_out_v,
        ac_output_current=ac_out_i,
        ac_output_power=ac_out_p,
        ac_grid_voltage=ac_grid_v,
        ac_grid_current=ac_grid_i,
        ac_grid_power=ac_grid_p,
        ac_grid_frequency=ac_grid_f,
        battery_voltage=b_v,
        battery_current=b_i,
        battery_power=b_p,
        battery_type=b_type,
        working_mode_code=mode,
        working_mode=mode_str,
        inverter_on=is_on,
        power_assist_active=power_assist,
        dsp_fault_raw=dsp_fault,
        arm_fault_raw=arm_fault,
        active_alarms=alarms,
        raw_bytes=raw,
    )


def parse_inverter_settings(frame: bytes | bytearray) -> InverterProDeviceSettings | None:
    """Parse settings response frame starting at 40018."""
    raw = bytes(frame)
    if len(raw) < 47 or raw[0] != MODBUS_SLAVE_ID or raw[1] != MODBUS_FC_READ_HOLDING:
        return None
    if not verify_modbus_crc(raw):
        return None

    data = raw[3:-2]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    # Reg 40018: offset 0
    ac_limit = u16(0)
    # Reg 40023: offset 10
    capacity = u16(10)
    # Reg 40026: offset 16
    max_v = round(u16(16) * 0.1, 1)
    # Reg 40027: offset 18
    min_v = round(u16(18) * 0.1, 1)
    # Reg 40030: offset 24
    sw_on = u16(24) == 1
    # Reg 40033: offset 30
    alt_pct = u16(30)

    return InverterProDeviceSettings(
        ac_input_current_limit=ac_limit,
        battery_capacity=capacity,
        max_charge_voltage=max_v,
        min_charge_voltage=min_v,
        inverter_switch=sw_on,
        alternator_current_percent=alt_pct,
        raw_bytes=raw,
    )


def build_inverter_write_request(register_address: int, value: int) -> bytes:
    """Build Modbus Function Code 0x06 Write Single Register request."""
    frame = bytes([
        MODBUS_SLAVE_ID,
        MODBUS_FC_WRITE_SINGLE,
        (register_address >> 8) & 0xFF,
        register_address & 0xFF,
        (value >> 8) & 0xFF,
        value & 0xFF,
    ])
    return append_modbus_crc(frame)
