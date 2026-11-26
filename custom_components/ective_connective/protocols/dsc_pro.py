"""Protocol implementation for ECTIVE DSC Pro Dual Battery MPPT Solar Chargers.

Reverse-engineered from DscProProtocol in libapp.so (connECTIVE v1.8.1).
Supports dual battery systems: Board 1 (Service/Leisure Battery) + Board 2 (Starter/Vehicle Battery).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import append_modbus_crc, calc_modbus_crc, verify_modbus_crc

_LOGGER = logging.getLogger(__name__)

MODBUS_SLAVE_ID = 0x01
MODBUS_FC_READ_HOLDING = 0x03
MODBUS_FC_WRITE_MULTIPLE = 0x10

REQUEST_DSC_INFO = bytes([0x01, 0x03, 0x00, 0x0C, 0x00, 0x10, 0x84, 0x05])
REQUEST_DSC_LIVE_MAIN = bytes([0x01, 0x03, 0x01, 0x00, 0x00, 0x1B, 0x04, 0x3D])
REQUEST_DSC_LIVE_START = bytes([0x01, 0x03, 0x03, 0x00, 0x00, 0x11, 0x85, 0x82])
REQUEST_DSC_SETTINGS = bytes([0x01, 0x03, 0x02, 0x01, 0x00, 0x1A, 0x94, 0x79])

DSC_PRODUCT_ALIASES: dict[str, str] = {
    "DSC20": "DSC 20 Pro",
    "DSC20PRO": "DSC 20 Pro",
    "DSC30": "DSC 30 Pro",
    "DSC30PRO": "DSC 30 Pro",
    "DSC40": "DSC 40 Pro",
    "DSC40PRO": "DSC 40 Pro",
    "DSC60": "DSC 60 Pro",
    "DSC60PRO": "DSC 60 Pro",
}

DSC_CHARGING_MODES: dict[int, str] = {
    0: "boost_charge",
    1: "current_limit",
    2: "equalizing_charge",
    3: "flood",
    4: "mppt_charge",
    5: "no_charge",
    6: "open_charge",
}

DSC_BATTERY_TYPES: dict[int, str] = {
    0: "User (PRO)",
    1: "Flooded (WET)",
    2: "Sealed (AGM)",
    3: "GEL",
    4: "Lithium",
}


@dataclass
class DscProLiveData:
    """Live telemetry for ECTIVE DSC Pro Dual Battery MPPT."""

    # Main (Service) Battery
    battery_voltage: float = 0.0
    charging_current: float = 0.0
    battery_power: int = 0
    battery_temp: int = 0
    controller_temp: int = 0
    system_voltage: int = 12

    # Solar PV
    solar_voltage: float = 0.0
    solar_current: float = 0.0
    solar_power: int = 0
    max_power_today: int = 0

    # DC Load
    load_voltage: float = 0.0
    load_current: float = 0.0
    load_power: int = 0

    # Starter (Vehicle) Battery
    start_battery_voltage: float = 0.0
    start_battery_current: float = 0.0
    start_battery_power: int = 0
    start_battery_charging: bool = False

    # Energy & Statistics
    power_generation_today: float = 0.0
    power_consumption_today: float = 0.0
    cumulative_power_generation: float = 0.0
    cumulative_power_consumption: float = 0.0
    total_running_days: int = 0

    # Status & Diagnostics
    charging_status_code: int = 0
    charging_status_name: str = "no_charge"
    controller_fault_raw: int = 0
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


@dataclass
class DscProDeviceSettings:
    """Configurable settings for ECTIVE DSC Pro."""

    battery_type_code: int = 0
    battery_type_name: str = "User"
    system_voltage_setting: int = 12
    over_voltage_disconnect: float = 16.0
    charging_limit_voltage: float = 15.0
    equalizing_charge_voltage: float = 14.8
    boost_charge_voltage: float = 14.4
    floating_charge_voltage: float = 13.8
    boost_charge_return_voltage: float = 13.2
    over_discharge_return_voltage: float = 12.6
    low_voltage_alarm: float = 12.0
    over_discharge_voltage: float = 11.1
    equalizing_charge_time_min: int = 120
    boost_charge_time_min: int = 120
    temperature_compensation: float = -3.0
    light_control_voltage: float = 5.0
    light_control_delay_time: int = 10
    raw_bytes: bytes = field(repr=False, default=b"")


def parse_dsc_live_data(
    main_frame: bytes | None, start_frame: bytes | None = None
) -> DscProLiveData | None:
    """Parse Main and Start battery telemetry frames."""
    if not main_frame or len(main_frame) < 59 or not verify_modbus_crc(main_frame):
        return None

    data = main_frame[3:57]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s8(byte_val: int) -> int:
        return byte_val - 256 if byte_val > 127 else byte_val

    b_volt = round(u16(2) * 0.1, 2)
    b_curr = round(u16(4) * 0.01, 2)
    b_pow = int(round(b_volt * b_curr))

    c_temp = s8(data[6])
    b_temp = s8(data[7])

    load_volt = round(u16(8) * 0.1, 2)
    load_curr = round(u16(10) * 0.01, 2)
    load_pow = u16(12)

    sol_volt = round(u16(14) * 0.1, 2)
    sol_curr = round(u16(16) * 0.01, 2)
    sol_pow = u16(18)

    max_p_today = u16(24)
    gen_today = round(u16(32) * 0.01, 2)
    con_today = round(u16(34) * 0.01, 2)
    run_days = u16(36)

    cum_gen_wh = (u16(42) << 16) | u16(44)
    cum_gen_kwh = round(cum_gen_wh / 1000.0, 2)

    cum_con_wh = (u16(46) << 16) | u16(48)
    cum_con_kwh = round(cum_con_wh / 1000.0, 2)

    fault_code = (u16(50) << 16) | u16(52)
    chg_status_code = data[50] & 0x07
    chg_status_name = DSC_CHARGING_MODES.get(chg_status_code, "no_charge")

    # Start battery telemetry (from Reg 0x0300 response if available)
    sb_volt = 0.0
    sb_curr = 0.0
    sb_pow = 0
    sb_chg = False

    if start_frame and len(start_frame) >= 11 and verify_modbus_crc(start_frame):
        sdata = start_frame[3:]
        sb_volt = round(((sdata[0] << 8) | sdata[1]) * 0.1, 2)
        sb_curr = round(((sdata[2] << 8) | sdata[3]) * 0.01, 2)
        sb_pow = int(round(sb_volt * sb_curr))
        sb_chg = sb_curr > 0.05

    return DscProLiveData(
        battery_voltage=b_volt,
        charging_current=b_curr,
        battery_power=b_pow,
        battery_temp=b_temp,
        controller_temp=c_temp,
        system_voltage=data[0],
        solar_voltage=sol_volt,
        solar_current=sol_curr,
        solar_power=sol_pow,
        max_power_today=max_p_today,
        load_voltage=load_volt,
        load_current=load_curr,
        load_power=load_pow,
        start_battery_voltage=sb_volt,
        start_battery_current=sb_curr,
        start_battery_power=sb_pow,
        start_battery_charging=sb_chg,
        power_generation_today=gen_today,
        power_consumption_today=con_today,
        cumulative_power_generation=cum_gen_kwh,
        cumulative_power_consumption=cum_con_kwh,
        total_running_days=run_days,
        charging_status_code=chg_status_code,
        charging_status_name=chg_status_name,
        controller_fault_raw=fault_code,
        raw_bytes=main_frame,
    )


def parse_dsc_device_settings(frame: bytes | bytearray) -> DscProDeviceSettings | None:
    """Parse DSC Pro basic settings frame (Reg 0x0201, 52 bytes payload)."""
    raw = bytes(frame)
    if len(raw) < 57 or raw[1] != MODBUS_FC_READ_HOLDING or not verify_modbus_crc(raw):
        return None

    data = raw[3:55]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s8(byte_val: int) -> int:
        return byte_val - 256 if byte_val > 127 else byte_val

    b_type = data[5]
    b_type_name = DSC_BATTERY_TYPES.get(b_type, f"Unknown ({b_type})")

    return DscProDeviceSettings(
        battery_type_code=b_type,
        battery_type_name=b_type_name,
        system_voltage_setting=data[4],
        over_voltage_disconnect=round(u16(6) * 0.1, 2),
        charging_limit_voltage=round(u16(8) * 0.1, 2),
        equalizing_charge_voltage=round(u16(10) * 0.1, 2),
        boost_charge_voltage=round(u16(12) * 0.1, 2),
        floating_charge_voltage=round(u16(14) * 0.1, 2),
        boost_charge_return_voltage=round(u16(16) * 0.1, 2),
        over_discharge_return_voltage=round(u16(18) * 0.1, 2),
        low_voltage_alarm=round(u16(20) * 0.1, 2),
        over_discharge_voltage=round(u16(22) * 0.1, 2),
        equalizing_charge_time_min=u16(28),
        boost_charge_time_min=u16(30),
        temperature_compensation=round(s8(data[35]) * 1.0, 2),
        light_control_voltage=round(u16(36) * 0.1, 2),
        light_control_delay_time=u16(38),
        raw_bytes=raw,
    )


def build_dsc_write_request(register_address: int, value: int) -> bytes:
    """Build FC 0x10 write request for DSC Pro."""
    header = [
        MODBUS_SLAVE_ID,
        MODBUS_FC_WRITE_MULTIPLE,
        (register_address >> 8) & 0xFF,
        register_address & 0xFF,
        0x00,
        0x01,  # 1 register
        0x02,  # 2 bytes
        (value >> 8) & 0xFF,
        value & 0xFF,
    ]
    return append_modbus_crc(bytes(header))
