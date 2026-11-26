"""Protocol implementation for ECTIVE SC Pro MPPT solar chargers (SC20/SC30/SC40/SC60 Pro).

Reverse-engineered from libapp.so (Dart 3.10.9 AOT snapshot) of com.ective.connective v1.8.1:
- ScProProtocol (package:connective/utils/protocols/sc_pro.dart)
- ModbusHelper (package:connective/utils/protocols/helpers/modbus.dart)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from ..const import (
    ALARM_BIT_DEFINITIONS,
    BATTERY_TYPES,
    CHARGING_MODES,
    MODBUS_FC_READ_EXCEPTION,
    MODBUS_FC_READ_HOLDING,
    MODBUS_FC_RESTORE_DEFAULT,
    MODBUS_FC_WRITE_MULTIPLE,
    MODBUS_SLAVE_ID,
    PRODUCT_ALIASES,
    REQUEST_BASIC_SETTINGS,
    REQUEST_EXTENDED_DATA,
    REQUEST_LIVE_DATA,
    REQUEST_RESTORE_DEFAULT,
    REQUEST_SYSTEM_INFO,
)
from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc


def calculate_crc16_modbus(data: bytes | bytearray | list[int]) -> tuple[int, int]:
    """Calculate Modbus RTU CRC-16 (returns (crc_lo, crc_hi))."""
    return calc_modbus_crc(bytes(data))


def append_crc16(payload: bytes | bytearray | list[int]) -> bytes:
    """Append little-endian Modbus CRC-16 to a frame payload."""
    return append_modbus_crc(bytes(payload))


def is_valid_modbus_frame(frame: bytes | bytearray | list[int]) -> bool:
    """Validate Modbus frame length and CRC-16."""
    return verify_modbus_crc(bytes(frame))


def extract_modbus_frames(buffer: bytes | bytearray) -> tuple[list[bytes], bytearray]:
    """Extract complete, CRC-validated Modbus frames from a BLE notification stream buffer.

    Matches `ScProProtocol._extractModbusFrames` (@ 0x450da8).
    Returns `(valid_frames, remaining_buffer)`.
    """
    buf = bytearray(buffer)
    frames: list[bytes] = []

    while len(buf) >= 3:
        try:
            start_idx = buf.index(MODBUS_SLAVE_ID)
        except ValueError:
            buf.clear()
            break

        if start_idx > 0:
            del buf[:start_idx]

        if len(buf) < 3:
            break

        func_code = buf[1]

        if func_code == MODBUS_FC_READ_EXCEPTION or func_code == (
            MODBUS_FC_WRITE_MULTIPLE | 0x80
        ):
            frame_len = 5
            if len(buf) < frame_len:
                break
            candidate = bytes(buf[:frame_len])
            if is_valid_modbus_frame(candidate):
                frames.append(candidate)
                del buf[:frame_len]
            else:
                del buf[0]

        elif func_code == MODBUS_FC_READ_HOLDING:
            byte_count = buf[2]
            frame_len = byte_count + 5
            if byte_count == 0 or byte_count > 250:
                del buf[0]
                continue
            if len(buf) < frame_len:
                break
            candidate = bytes(buf[:frame_len])
            if is_valid_modbus_frame(candidate):
                frames.append(candidate)
                del buf[:frame_len]
            else:
                del buf[0]

        elif func_code in (MODBUS_FC_WRITE_MULTIPLE, MODBUS_FC_RESTORE_DEFAULT):
            frame_len = 8
            if len(buf) < frame_len:
                break
            candidate = bytes(buf[:frame_len])
            if is_valid_modbus_frame(candidate):
                frames.append(candidate)
                del buf[:frame_len]
            else:
                del buf[0]

        else:
            del buf[0]

    return frames, buf


@dataclass
class ScProSystemInfo:
    """System information returned from Modbus read starting at register 0x000C."""

    raw_product_alias: str
    model_name: str
    software_version: str
    hardware_version: str
    serial_number: str = ""
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class ScProLiveData:
    """Live telemetry data returned from Modbus read starting at register 0x0100."""

    system_voltage_setting: int
    battery_soc: int
    battery_voltage: float
    charging_current: float
    charging_power: int
    controller_temperature: int
    battery_temperature: int
    dc_load_voltage: float
    dc_load_current: float
    dc_load_power: int
    solar_panel_voltage: float
    max_power_today: int
    power_generation_today: int
    electricity_consumption_today: int
    dc_load_on: bool
    charging_status: str
    failure_alarm_raw: int
    active_alarms: list[str]
    total_running_days: int
    cumulative_power_generation: int
    cumulative_power_consumption: int
    force_equalizing_charge: bool
    dc_load_short_circuit_protection: bool
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class ScProDeviceSettings:
    """Configurable settings read starting at register 0x0201 (17 registers)."""

    system_voltage: int
    battery_type_code: int
    battery_type: str
    equalizing_charge_voltage: float
    boost_charge_voltage: float
    float_charge_voltage: float
    boost_charge_return_voltage: float
    over_discharge_return_voltage: float
    alarm_voltage: float
    over_discharge_voltage: float
    equalizing_charge_time: int
    boost_charge_time: int
    light_control_delay_time: int
    light_control_voltage: int
    load_working_mode: int
    temp_compensation_coefficient: int
    equalizing_charge_duration: int
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_system_info(frame: bytes | bytearray) -> ScProSystemInfo | None:
    """Parse System Info frame (FC 0x03, 32 data bytes)."""
    raw = bytes(frame)
    if len(raw) < 37 or raw[1] != MODBUS_FC_READ_HOLDING or raw[2] != 32:
        return None
    if not is_valid_modbus_frame(raw):
        return None

    data = raw[3:35]
    alias_bytes = data[0:16]
    alias_str = alias_bytes.decode("ascii", errors="ignore").replace("\x00", "").strip()
    model_name = PRODUCT_ALIASES.get(alias_str, f"SC Pro ({alias_str})")

    hw_val = (data[16] << 8) | data[17]
    hw_version = f"{hw_val // 100}.{hw_val % 100:02d}"

    sw_val = (data[18] << 8) | data[19]
    sw_version = f"{sw_val // 100}.{sw_val % 100:02d}"

    serial_bytes = data[20:28]
    serial_hex = serial_bytes.hex().upper()

    return ScProSystemInfo(
        raw_product_alias=alias_str,
        model_name=model_name,
        software_version=sw_version,
        hardware_version=hw_version,
        serial_number=serial_hex,
        raw_bytes=raw,
    )


def parse_live_data(frame: bytes | bytearray) -> ScProLiveData | None:
    """Parse Live Data frame (FC 0x03, 54 data bytes)."""
    raw = bytes(frame)
    if len(raw) < 59 or raw[1] != MODBUS_FC_READ_HOLDING or raw[2] != 54:
        return None
    if not is_valid_modbus_frame(raw):
        return None

    data = raw[3:57]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s8(byte_val: int) -> int:
        return -(byte_val & 0x7F) if (byte_val & 0x80) else byte_val

    sys_v_set = u16(0)
    b_soc = u16(2)
    b_volt = round(u16(4) * 0.1, 1)
    chg_curr = round(u16(6) * 0.01, 2)
    chg_pow = u16(8)

    ctrl_temp = s8(data[10])
    bat_temp = s8(data[11])

    load_v = round(u16(12) * 0.1, 1)
    load_i = round(u16(14) * 0.01, 2)
    load_p = u16(16)

    sol_v = round(u16(18) * 0.1, 1)
    max_p = u16(20)
    p_gen = u16(22)
    p_con = u16(24)

    dc_load_on = (data[26] == 0) and (data[27] > 0)
    chg_status_code = data[27]
    chg_status = CHARGING_MODES.get(chg_status_code, f"unknown_{chg_status_code}")

    alarm_word = u16(28)
    run_days = u16(30)
    cum_gen = (data[32] << 24) | (data[33] << 16) | (data[34] << 8) | data[35]
    cum_con = (data[36] << 24) | (data[37] << 16) | (data[38] << 8) | data[39]

    force_eq = data[52] == 1 if len(data) > 52 else False
    short_circ = data[53] == 0 if len(data) > 53 else True

    active_alarms: list[str] = []
    for bit in range(16):
        if alarm_word & (1 << bit):
            if bit in ALARM_BIT_DEFINITIONS:
                active_alarms.append(ALARM_BIT_DEFINITIONS[bit][0])
            else:
                active_alarms.append(f"alarm_bit_{bit}")

    return ScProLiveData(
        system_voltage_setting=sys_v_set,
        battery_soc=b_soc,
        battery_voltage=b_volt,
        charging_current=chg_curr,
        charging_power=chg_pow,
        controller_temperature=ctrl_temp,
        battery_temperature=bat_temp,
        dc_load_voltage=load_v,
        dc_load_current=load_i,
        dc_load_power=load_p,
        solar_panel_voltage=sol_v,
        max_power_today=max_p,
        power_generation_today=p_gen,
        electricity_consumption_today=p_con,
        dc_load_on=dc_load_on,
        charging_status=chg_status,
        failure_alarm_raw=alarm_word,
        active_alarms=active_alarms,
        total_running_days=run_days,
        cumulative_power_generation=cum_gen,
        cumulative_power_consumption=cum_con,
        force_equalizing_charge=force_eq,
        dc_load_short_circuit_protection=short_circ,
        raw_bytes=raw,
    )


def parse_device_settings(frame: bytes | bytearray) -> ScProDeviceSettings | None:
    """Parse Basic Settings frame (FC 0x03, 34 data bytes)."""
    raw = bytes(frame)
    if len(raw) < 39 or raw[1] != MODBUS_FC_READ_HOLDING or raw[2] != 34:
        return None
    if not is_valid_modbus_frame(raw):
        return None

    data = raw[3:37]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    sys_v = u16(2)
    b_type_code = u16(4)
    b_type = BATTERY_TYPES.get(b_type_code, f"Unknown ({b_type_code})")

    eq_v = round(u16(6) * 0.1, 1)
    boost_v = round(u16(8) * 0.1, 1)
    float_v = round(u16(10) * 0.1, 1)
    boost_ret_v = round(u16(12) * 0.1, 1)
    over_dis_ret_v = round(u16(14) * 0.1, 1)
    alarm_v = round(u16(16) * 0.1, 1)
    over_dis_v = round(u16(18) * 0.1, 1)

    eq_time = u16(20)
    boost_time = u16(22)
    light_delay = u16(24)
    light_v = u16(26)
    load_mode = u16(28)
    temp_comp = u16(30)
    eq_duration = u16(32)

    return ScProDeviceSettings(
        system_voltage=sys_v,
        battery_type_code=b_type_code,
        battery_type=b_type,
        equalizing_charge_voltage=eq_v,
        boost_charge_voltage=boost_v,
        float_charge_voltage=float_v,
        boost_charge_return_voltage=boost_ret_v,
        over_discharge_return_voltage=over_dis_ret_v,
        alarm_voltage=alarm_v,
        over_discharge_voltage=over_dis_v,
        equalizing_charge_time=eq_time,
        boost_charge_time=boost_time,
        light_control_delay_time=light_delay,
        light_control_voltage=light_v,
        load_working_mode=load_mode,
        temp_compensation_coefficient=temp_comp,
        equalizing_charge_duration=eq_duration,
        raw_bytes=raw,
    )


def build_write_registers_request(
    start_register: int, register_values: list[int]
) -> bytes:
    """Build Modbus Function Code 0x10 request frame."""
    reg_count = len(register_values)
    byte_count = reg_count * 2

    header = [
        MODBUS_SLAVE_ID,
        MODBUS_FC_WRITE_MULTIPLE,
        (start_register >> 8) & 0xFF,
        start_register & 0xFF,
        (reg_count >> 8) & 0xFF,
        reg_count & 0xFF,
        byte_count & 0xFF,
    ]

    payload: list[int] = list(header)
    for val in register_values:
        payload.append((val >> 8) & 0xFF)
        payload.append(val & 0xFF)

    return append_crc16(payload)


def build_write_single_setting_request(
    register_address: int, value: float | int, factor: int = 1
) -> bytes:
    """Build FC 0x10 request to write a single setting register."""
    int_val = int(round(value * factor))
    return build_write_registers_request(register_address, [int_val])


def verify_write_registers_response(
    response: bytes | bytearray, expected_start_register: int, expected_count: int
) -> bool:
    """Verify that a response frame acknowledges a Function Code 0x10 write."""
    raw = bytes(response)
    if len(raw) < 8 or raw[0] != MODBUS_SLAVE_ID:
        return False
    if raw[1] != MODBUS_FC_WRITE_MULTIPLE:
        return False
    if not is_valid_modbus_frame(raw):
        return False

    resp_start = (raw[2] << 8) | raw[3]
    resp_count = (raw[4] << 8) | raw[5]
    return resp_start == expected_start_register and resp_count == expected_count


def verify_restore_default_response(response: bytes | bytearray) -> bool:
    """Verify that a response frame acknowledges FC 0x78 restore default command."""
    raw = bytes(response)
    if len(raw) < 8 or raw[0] != MODBUS_SLAVE_ID:
        return False
    if raw[1] != MODBUS_FC_RESTORE_DEFAULT:
        return False
    return is_valid_modbus_frame(raw)
