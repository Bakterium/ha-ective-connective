"""Protocol implementation for ECTIVE Classic Charge Controllers (SC, DSC, BB series).

Reverse-engineered from ChargeProtocol in libapp.so (connECTIVE v1.8.1).
Communicates via Bluetooth Service 18f0 / Characteristic 2af0.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import logging

from .base import calc_sum_checksum

_LOGGER = logging.getLogger(__name__)

CHARGE_SERVICE_UUID = "000018f0-0000-1000-8000-00805f9b34fb"
CHARGE_CHAR_UUID = "00002af0-0000-1000-8000-00805f9b34fb"

# Pre-built read requests
REQUEST_CHARGE_LIVE = bytes([0xFF, 0xD1, 0x01, 0xD2])
REQUEST_CHARGE_INFO = bytes([0xFF, 0xE1, 0x01, 0xE2])
REQUEST_CHARGE_EXT = bytes([0xFF, 0xE2, 0x02, 0xE4])

CONTROLLER_MODELS: dict[int, str] = {
    13: "DSC",
    15: "SC",
    16: "BB",
    17: "SBB",
    21: "Unknown",
}

CHARGING_METHODS: dict[int, str] = {
    0: "Solar (MPPT)",
    1: "B2B (Booster)",
    4: "Unknown",
}


@dataclass
class ChargeClassicLiveData:
    """Live telemetry for ECTIVE Classic SC / DSC / BB Charge Controllers."""

    battery_1_voltage: float = 0.0  # V (Service Battery)
    battery_1_current: float = 0.0  # A
    battery_1_power: int = 0  # W
    battery_2_voltage: float = 0.0  # V (Starter Battery if dual)
    battery_2_current: float = 0.0  # A
    battery_2_power: int = 0  # W
    pv_voltage: float = 0.0  # V
    pv_power: int = 0  # W
    load_voltage: float = 0.0  # V
    load_current: float = 0.0  # A
    load_power: int = 0  # W
    start_battery_voltage: float = 0.0  # V
    charging_capacity_1: int = 0  # Ah
    charging_energy_1: float = 0.0  # kWh
    charging_capacity_2: int = 0  # Ah
    charging_energy_2: float = 0.0  # kWh
    device_status_code: int = 0
    charging_status_code: int = 0
    output_voltage_setting: float = 12.0  # V
    max_output_current: int = 30  # A
    active_alarms: list[str] = field(default_factory=list)
    raw_bytes: bytes = field(repr=False, default=b"")


def verify_charge_checksum(frame: bytes | bytearray) -> bool:
    """Verify 8-bit sum checksum of Classic Charge frame."""
    if len(frame) < 4 or frame[0] != 0xFF:
        return False
    expected = sum(frame[:-1]) & 0xFF
    return frame[-1] == expected


def parse_charge_live_data(frame: bytes | bytearray) -> ChargeClassicLiveData | None:
    """Parse Classic Charge live response frame (cmd 0xD1)."""
    raw = bytes(frame)
    if len(raw) < 25 or raw[0] != 0xFF or raw[1] != 0xD1:
        return None
    if not verify_charge_checksum(raw):
        return None

    def u16(offset: int) -> int:
        return (raw[offset] << 8) | raw[offset + 1]

    def u32(offset: int) -> int:
        return (raw[offset] << 24) | (raw[offset + 1] << 16) | (raw[offset + 2] << 8) | raw[offset + 3]

    b1_i = round(u16(3) * 0.1, 1)
    b1_v = round(u16(5) * 0.01, 2)
    b1_p = int(round(b1_v * b1_i))

    b2_i = round(u16(7) * 0.1, 1)
    b2_v = round(u16(9) * 0.01, 2)
    b2_p = int(round(b2_v * b2_i))

    pv_p = u16(11)
    pv_v = round(u16(13) * 0.1, 1)

    load_i = round(u16(15) * 0.1, 1)
    load_v = round(u16(17) * 0.1, 1)
    load_p = u16(19)

    dev_status = raw[21] if len(raw) > 21 else 0
    chg_status = raw[22] if len(raw) > 22 else 0

    cap1 = u16(23) if len(raw) > 24 else 0
    energy1 = round(u32(25) * 0.001, 2) if len(raw) > 28 else 0.0
    cap2 = u16(29) if len(raw) > 30 else 0
    energy2 = round(u32(31) * 0.001, 2) if len(raw) > 34 else 0.0

    start_v = round(u16(35) * 0.1, 1) if len(raw) > 36 else 0.0
    out_v_set = round(u16(37) * 0.1, 1) if len(raw) > 38 else 12.0
    max_i = raw[39] if len(raw) > 39 else 30

    alarms: list[str] = []
    if dev_status != 0:
        alarms.append(f"malfunction_{dev_status:#02x}")

    return ChargeClassicLiveData(
        battery_1_voltage=b1_v,
        battery_1_current=b1_i,
        battery_1_power=b1_p,
        battery_2_voltage=b2_v,
        battery_2_current=b2_i,
        battery_2_power=b2_p,
        pv_voltage=pv_v,
        pv_power=pv_p,
        load_voltage=load_v,
        load_current=load_i,
        load_power=load_p,
        start_battery_voltage=start_v,
        charging_capacity_1=cap1,
        charging_energy_1=energy1,
        charging_capacity_2=cap2,
        charging_energy_2=energy2,
        device_status_code=dev_status,
        charging_status_code=chg_status,
        output_voltage_setting=out_v_set,
        max_output_current=max_i,
        active_alarms=alarms,
        raw_bytes=raw,
    )
