"""Protocol implementation for ECTIVE JBD / Xiaoxiang BMS Lithium Batteries.

Reverse-engineered from JbdProtocol in libapp.so (connECTIVE v1.8.1).
Supports comprehensive battery management: pack voltage, current, cell balancing, MOS controls, and protection states.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import calc_jbd_checksum, verify_jbd_checksum

_LOGGER = logging.getLogger(__name__)

JBD_SERVICE_UUID = "0000ff00-0000-1000-8000-00805f9b34fb"
JBD_NOTIFY_CHAR_UUID = "0000ff01-0000-1000-8000-00805f9b34fb"
JBD_WRITE_CHAR_UUID = "0000ff02-0000-1000-8000-00805f9b34fb"

# JBD Read Request Frames
REQUEST_JBD_BASIC_INFO = bytes([0xDD, 0xA5, 0x03, 0x00, 0xFF, 0xFD, 0x77])
REQUEST_JBD_CELL_VOLTAGES = bytes([0xDD, 0xA5, 0x04, 0x00, 0xFF, 0xFC, 0x77])
REQUEST_JBD_HARDWARE_INFO = bytes([0xDD, 0xA5, 0x05, 0x00, 0xFF, 0xFB, 0x77])

JBD_PROTECTION_BITS: dict[int, str] = {
    0: "cell_over_voltage",
    1: "cell_under_voltage",
    2: "pack_over_voltage",
    3: "pack_under_voltage",
    4: "charge_over_temp",
    5: "charge_under_temp",
    6: "discharge_over_temp",
    7: "discharge_under_temp",
    8: "charge_over_current",
    9: "discharge_over_current",
    10: "short_circuit",
    11: "frontend_ic_error",
    12: "software_lock_mos",
}


@dataclass
class JbdLiveData:
    """Live telemetry for ECTIVE JBD Lithium Battery."""

    voltage: float = 0.0  # V
    current: float = 0.0  # Signed A (Positive = Charging, Negative = Discharging)
    power: int = 0  # Signed W
    soc: int = 0  # 0..100 %
    remaining_capacity: float = 0.0  # Ah
    nominal_capacity: float = 0.0  # Ah
    cycle_count: int = 0
    production_date: str = ""
    temperatures: list[float] = field(default_factory=list)  # °C per sensor
    battery_temp: float = 0.0  # °C (average / primary)
    charge_mos_enabled: bool = True
    discharge_mos_enabled: bool = True
    cell_voltages: list[int] = field(default_factory=list)  # mV per cell
    max_cell_voltage: int = 0  # mV
    min_cell_voltage: int = 0  # mV
    cell_delta_voltage: int = 0  # mV
    balancing_cell_mask: int = 0  # Bitmask of balancing cells
    protection_raw: int = 0
    active_protections: list[str] = field(default_factory=list)
    firmware_version: str = ""
    raw_bytes: bytes = field(repr=False, default=b"")


def build_jbd_read_request(command: int) -> bytes:
    """Build JBD BMS read frame: 0xDD, 0xA5, cmd, 0x00, cksum_hi, cksum_lo, 0x77."""
    payload = bytes([command, 0x00])
    cksum = calc_jbd_checksum(payload)
    return bytes([0xDD, 0xA5, command, 0x00, (cksum >> 8) & 0xFF, cksum & 0xFF, 0x77])


def build_jbd_mos_write_request(charge_enable: bool, discharge_enable: bool) -> bytes:
    """Build JBD BMS write frame to toggle charge/discharge MOS."""
    # Command 0xE1 (MOS control): 0 = both off, 1 = charge on, 2 = discharge on, 3 = both on
    mos_val = (1 if charge_enable else 0) | (2 if discharge_enable else 0)
    data = bytes([0xE1, 0x02, 0x00, mos_val])
    cksum = calc_jbd_checksum(data)
    return bytes([0xDD, 0x5A, 0xE1, 0x02, 0x00, mos_val, (cksum >> 8) & 0xFF, cksum & 0xFF, 0x77])


def parse_jbd_basic_data(frame: bytes | bytearray) -> dict[str, any] | None:
    """Parse JBD command 0x03 response frame (System Info)."""
    raw = bytes(frame)
    if not verify_jbd_checksum(raw) or raw[1] != 0x03 or raw[2] != 0x00:
        return None

    data_len = raw[3]
    data = raw[4 : 4 + data_len]

    def u16(offset: int) -> int:
        return (data[offset] << 8) | data[offset + 1]

    def s16(offset: int) -> int:
        val = u16(offset)
        return val - 65536 if val > 32767 else val

    volt = round(u16(0) * 0.01, 2)
    curr = round(s16(2) * 0.01, 2)
    rem_cap = round(u16(4) * 0.01, 2)
    nom_cap = round(u16(6) * 0.01, 2)
    cycles = u16(8)

    date_raw = u16(10)
    year = 2000 + (date_raw >> 9)
    month = (date_raw >> 5) & 0x0F
    day = date_raw & 0x1F
    date_str = f"{year:04d}-{month:02d}-{day:02d}"

    balance_mask = (u16(12) << 16) | u16(14)
    prot_raw = u16(16)
    fw_ver = f"v{(data[18] >> 4) & 0x0F}.{data[18] & 0x0F}"
    rsoc = data[19]
    mos_status = data[20]
    chg_mos = (mos_status & 0x01) != 0
    dis_mos = (mos_status & 0x02) != 0

    ntc_count = data[21]
    temps: list[float] = []
    for idx in range(ntc_count):
        t_raw = (data[22 + idx * 2] << 8) | data[23 + idx * 2]
        # Kelvin tenths to Celsius: (K*10 - 2731) / 10.0
        t_c = round((t_raw - 2731) * 0.1, 1)
        temps.append(t_c)

    avg_temp = round(sum(temps) / len(temps), 1) if temps else 25.0

    protections: list[str] = []
    for bit, name in JBD_PROTECTION_BITS.items():
        if prot_raw & (1 << bit):
            protections.append(name)

    return {
        "voltage": volt,
        "current": curr,
        "power": int(round(volt * curr)),
        "remaining_capacity": rem_cap,
        "nominal_capacity": nom_cap,
        "cycle_count": cycles,
        "production_date": date_str,
        "balancing_cell_mask": balance_mask,
        "protection_raw": prot_raw,
        "active_protections": protections,
        "firmware_version": fw_ver,
        "soc": min(100, max(0, rsoc)),
        "charge_mos_enabled": chg_mos,
        "discharge_mos_enabled": dis_mos,
        "temperatures": temps,
        "battery_temp": avg_temp,
    }


def parse_jbd_cell_voltages(frame: bytes | bytearray) -> list[int] | None:
    """Parse JBD command 0x04 response frame (Cell Voltages in mV)."""
    raw = bytes(frame)
    if not verify_jbd_checksum(raw) or raw[1] != 0x04 or raw[2] != 0x00:
        return None

    data_len = raw[3]
    data = raw[4 : 4 + data_len]
    cell_count = data_len // 2

    cells: list[int] = []
    for i in range(cell_count):
        mv = (data[i * 2] << 8) | data[i * 2 + 1]
        cells.append(mv)
    return cells


def assemble_jbd_live_data(
    basic_frame: bytes | None, cells_frame: bytes | None
) -> JbdLiveData | None:
    """Assemble complete JbdLiveData object from basic info and cell voltage frames."""
    if not basic_frame:
        return None
    basic_dict = parse_jbd_basic_data(basic_frame)
    if not basic_dict:
        return None

    cells = parse_jbd_cell_voltages(cells_frame) if cells_frame else []
    max_c = max(cells) if cells else 0
    min_c = min(cells) if cells else 0
    delta_c = max_c - min_c if cells else 0

    return JbdLiveData(
        voltage=basic_dict["voltage"],
        current=basic_dict["current"],
        power=basic_dict["power"],
        soc=basic_dict["soc"],
        remaining_capacity=basic_dict["remaining_capacity"],
        nominal_capacity=basic_dict["nominal_capacity"],
        cycle_count=basic_dict["cycle_count"],
        production_date=basic_dict["production_date"],
        temperatures=basic_dict["temperatures"],
        battery_temp=basic_dict["battery_temp"],
        charge_mos_enabled=basic_dict["charge_mos_enabled"],
        discharge_mos_enabled=basic_dict["discharge_mos_enabled"],
        cell_voltages=cells,
        max_cell_voltage=max_c,
        min_cell_voltage=min_c,
        cell_delta_voltage=delta_c,
        balancing_cell_mask=basic_dict["balancing_cell_mask"],
        protection_raw=basic_dict["protection_raw"],
        active_protections=basic_dict["active_protections"],
        firmware_version=basic_dict["firmware_version"],
        raw_bytes=basic_frame,
    )
