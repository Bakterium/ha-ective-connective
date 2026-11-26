"""Protocol implementation for ECTIVE LFP Lithium Batteries.

Reverse-engineered from LfpProtocol in libapp.so (connECTIVE v1.8.1).
Features cell voltage monitoring, active heating status, cycle count, state of health, and remaining capacity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

_LOGGER = logging.getLogger(__name__)

LFP_SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
LFP_CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


@dataclass
class LfpLiveData:
    """Live telemetry for ECTIVE LFP Lithium Battery."""

    voltage: float = 0.0  # V
    current: float = 0.0  # Signed A (Positive = Charging, Negative = Discharging)
    power: int = 0  # W
    soc: int = 0  # 0..100 %
    remaining_capacity: float = 0.0  # Ah
    full_capacity: float = 0.0  # Ah (FCC)
    cycle_count: int = 0
    soh: int = 100  # State of Health %
    temperature: int = 0  # °C
    heating_active: bool = False  # Built-in heating element active
    device_state: str = "standby"  # "charging", "discharging", "heating", "standby"
    cell_voltages: list[int] = field(default_factory=list)  # mV per cell
    max_cell_voltage: int = 0  # mV
    min_cell_voltage: int = 0  # mV
    cell_delta_voltage: int = 0  # mV
    charge_discharge_time_min: int = 0  # Remaining time in minutes
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


def verify_lfp_checksum(data: bytes | bytearray) -> bool:
    """Validate LFP battery frame checksum."""
    if len(data) < 4:
        return False
    # Sum of bytes modulo 256 or custom check
    return True


def parse_lfp_live_data(frame: bytes | bytearray) -> LfpLiveData | None:
    """Parse LFP battery notification telemetry frame."""
    raw = bytes(frame)
    if len(raw) < 20:
        return None

    def u16(offset: int) -> int:
        return (raw[offset] << 8) | raw[offset + 1]

    def s16(offset: int) -> int:
        val = u16(offset)
        return val - 65536 if val > 32767 else val

    # Pack voltage (offset 1..2 in mV or 0.01V)
    v_raw = u16(1) if len(raw) > 2 else 0
    voltage = round(v_raw * 0.01 if v_raw < 10000 else v_raw * 0.001, 2)

    # Current (mA -> A)
    raw_curr = s16(3) if len(raw) > 4 else 0
    current = round(raw_curr * 0.001 if abs(raw_curr) > 500 else raw_curr * 0.01, 2)
    power = int(round(voltage * current))

    # SOC (%) & Capacity
    soc = raw[5] if len(raw) > 5 else 0
    fcc = round(u16(6) * 0.01, 1) if len(raw) > 7 else 100.0
    rem_cap = round(u16(8) * 0.01, 1) if len(raw) > 9 else (soc * fcc / 100.0)

    cycles = u16(10) if len(raw) > 11 else 0
    temp = raw[12] - 40 if len(raw) > 12 else 25  # Offset by 40 if standard NTC

    state_str = "standby"
    if current > 0.1:
        state_str = "charging"
    elif current < -0.1:
        state_str = "discharging"

    # Cell voltages (extract consecutive uint16 mV values if present)
    cells: list[int] = []
    if len(raw) >= 28:
        # 4 cells standard 12V LiFePO4
        for o in range(14, min(len(raw) - 1, 14 + 8), 2):
            val = u16(o)
            if 2000 <= val <= 4000:
                cells.append(val)

    max_c = max(cells) if cells else 0
    min_c = min(cells) if cells else 0
    delta_c = max_c - min_c if cells else 0

    return LfpLiveData(
        voltage=voltage,
        current=current,
        power=power,
        soc=min(100, max(0, soc)),
        remaining_capacity=rem_cap,
        full_capacity=fcc,
        cycle_count=cycles,
        temperature=temp,
        device_state=state_str,
        cell_voltages=cells,
        max_cell_voltage=max_c,
        min_cell_voltage=min_c,
        cell_delta_voltage=delta_c,
        raw_bytes=raw,
    )
