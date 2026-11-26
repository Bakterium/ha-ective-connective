"""Base classes, checksums, and identification for ECTIVE protocols."""

from __future__ import annotations

from enum import StrEnum
import logging
import re
from typing import Any

_LOGGER = logging.getLogger(__name__)


class DeviceFamily(StrEnum):
    """ECTIVE device family / protocol type."""

    SC_PRO = "sc_pro"  # SC 20/30/40/60 Pro MPPT
    DSC_PRO = "dsc_pro"  # DSC 20/30/40/60 Pro Dual Battery MPPT
    INVERTER_PRO = "inverter_pro"  # CSI / SI / PA Pro Inverter & Charger
    BMX = "bmx"  # BMX Basic & Extended Battery Monitor
    SBB_PRO = "sbb_pro"  # SBB 30/60 Pro B2B Booster
    SBC = "sbc"  # SBC 50 Triple Charger
    CHARGE = "charge"  # Classic SC / DSC / BB series
    LFP = "lfp"  # ECTIVE LFP Lithium Batteries
    JBD = "jbd"  # JBD BMS Lithium Batteries
    LC = "lc"  # LC / LT / Slim / Sodium Batteries


def calc_modbus_crc(data: bytes | bytearray | list[int]) -> tuple[int, int]:
    """Calculate standard Modbus RTU CRC-16 (returns low_byte, high_byte)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte & 0xFF
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    crc_lo = crc & 0xFF
    crc_hi = (crc >> 8) & 0xFF
    return crc_lo, crc_hi


def append_modbus_crc(data: bytes | bytearray | list[int]) -> bytes:
    """Append Modbus CRC-16 (low byte first, then high byte) to data."""
    raw = bytes(data)
    crc_lo, crc_hi = calc_modbus_crc(raw)
    return raw + bytes([crc_lo, crc_hi])


def verify_modbus_crc(data: bytes | bytearray | list[int]) -> bool:
    """Verify that a frame ends with valid Modbus CRC-16 bytes."""
    raw = bytes(data)
    if len(raw) < 3:
        return False
    payload = raw[:-2]
    expected_lo, expected_hi = calc_modbus_crc(payload)
    return raw[-2] == expected_lo and raw[-1] == expected_hi


def calc_jbd_checksum(payload: bytes | bytearray) -> int:
    """Calculate JBD BMS 16-bit big-endian checksum (0x10000 - sum(payload))."""
    return (0x10000 - sum(payload)) & 0xFFFF


def verify_jbd_checksum(frame: bytes | bytearray) -> bool:
    """Verify JBD BMS frame structure: 0xDD, cmd, status, len, data..., cksum_hi, cksum_lo, 0x77."""
    if len(frame) < 7:
        return False
    if frame[0] != 0xDD or frame[-1] != 0x77:
        return False
    data_len = frame[3]
    if len(frame) != 7 + data_len:
        return False
    payload = frame[2 : 4 + data_len]
    expected = calc_jbd_checksum(payload)
    actual = (frame[-3] << 8) | frame[-2]
    return expected == actual


def calc_sum_checksum(data: bytes | bytearray) -> int:
    """Calculate 8-bit sum checksum."""
    return sum(data) & 0xFF


def extract_modbus_frames(
    buffer: bytearray, expected_slave_id: int | None = None
) -> list[bytes]:
    """Scan byte stream buffer for valid Modbus RTU frames."""
    frames: list[bytes] = []
    i = 0
    while i < len(buffer):
        if expected_slave_id is not None and buffer[i] != expected_slave_id:
            i += 1
            continue

        slave_id = buffer[i]
        if i + 2 >= len(buffer):
            break

        fc = buffer[i + 1]

        # Read Holding Registers Response (FC 0x03)
        if fc == 0x03:
            byte_count = buffer[i + 2]
            frame_len = 3 + byte_count + 2
            if i + frame_len <= len(buffer):
                candidate = bytes(buffer[i : i + frame_len])
                if verify_modbus_crc(candidate):
                    frames.append(candidate)
                    i += frame_len
                    continue

        # Write Multiple Registers Response (FC 0x10)
        elif fc == 0x10:
            frame_len = 8
            if i + frame_len <= len(buffer):
                candidate = bytes(buffer[i : i + frame_len])
                if verify_modbus_crc(candidate):
                    frames.append(candidate)
                    i += frame_len
                    continue

        # Write Single Register Response (FC 0x06)
        elif fc == 0x06:
            frame_len = 8
            if i + frame_len <= len(buffer):
                candidate = bytes(buffer[i : i + frame_len])
                if verify_modbus_crc(candidate):
                    frames.append(candidate)
                    i += frame_len
                    continue

        # Exception response
        elif fc in (0x83, 0x90, 0x86):
            frame_len = 5
            if i + frame_len <= len(buffer):
                candidate = bytes(buffer[i : i + frame_len])
                if verify_modbus_crc(candidate):
                    frames.append(candidate)
                    i += frame_len
                    continue

        i += 1

    del buffer[:i]
    return frames


_BMX_NAME_REGEX = re.compile(r"^\d{2}-\d{2}-\d{2}-\d{3}$")
_ECTIVE_MANUFACTURER_BYTES = b"ECTIVE"


def identify_device_family(
    name: str | None,
    service_uuids: list[str],
    manufacturer_data: dict[int, bytes] | None = None,
    service_data: dict[str, bytes] | None = None,
) -> DeviceFamily | None:
    """Identify ECTIVE device family based on connECTIVE BLE discovery logic."""
    name_str = (name or "").strip()
    norm_uuids = [u.lower() for u in service_uuids]
    first_uuid = norm_uuids[0] if norm_uuids else ""

    # 1. BMX: Name matches 00-00-00-000 AND (service == af30 or contains af30/ffe0)
    if _BMX_NAME_REGEX.match(name_str) and (
        "af30" in first_uuid
        or any("af30" in u for u in norm_uuids)
        or any("ffe0" in u for u in norm_uuids)
    ):
        return DeviceFamily.BMX

    # 2. Charge Classic: serviceUuids.first == '18f0'
    if "18f0" in first_uuid:
        return DeviceFamily.CHARGE

    # Check manufacturer data for ECTIVE markers
    mfg_bytes = b""
    if manufacturer_data:
        for val in manufacturer_data.values():
            if _ECTIVE_MANUFACTURER_BYTES in val:
                mfg_bytes = val
                break

    # 3. SBB Pro: service 'ffe1' / 'fff0' AND mfg contains ECTIVE with subtype 0x02
    if ("ffe1" in first_uuid or "fff0" in first_uuid or any("fff0" in u for u in norm_uuids)) and (
        b"\x02" in mfg_bytes or "sbb" in name_str.lower()
    ):
        return DeviceFamily.SBB_PRO

    # 4. SBC 50: service 'ffe1' / 'fff0' AND mfg contains ECTIVE with subtype 0x07 (or 'sbc' in name)
    if ("ffe1" in first_uuid or "fff0" in first_uuid or any("fff0" in u for u in norm_uuids)) and (
        b"\x07" in mfg_bytes or "sbc" in name_str.lower()
    ):
        return DeviceFamily.SBC

    # 5. LC / Sodium Battery: service contains 'ffe1' or name contains LC / Sodium
    if any("ffe1" in u for u in norm_uuids) and (
        any(k in name_str.upper() for k in ["LC", "LT", "SLIM", "SODIUM"])
    ):
        return DeviceFamily.LC

    # 6. Inverter Pro (CSI / SI / PA Pro): service 0000e0ff-3c17-d293-8e48-14fe2e4da212
    if any("0000e0ff-3c17-d293-8e48-14fe2e4da212" in u for u in norm_uuids) or (
        any(k in name_str.upper() for k in ["CSI", "PA PRO", "SI PRO", "INVERTER"])
    ):
        return DeviceFamily.INVERTER_PRO

    # 7. JBD Lithium Battery: service ff00
    if "ff00" in first_uuid or any("ff00" in u for u in norm_uuids) or "jbd" in name_str.lower():
        return DeviceFamily.JBD

    # 8. SC Pro MPPT: name == 'ChargePro' AND (service == 'ffe0' or serviceData has '180a')
    if name_str == "ChargePro" and (
        "ffe0" in first_uuid
        or any("ffe0" in u for u in norm_uuids)
        or (service_data and any("180a" in k.lower() for k in service_data))
    ):
        return DeviceFamily.SC_PRO

    # 9. DSC Pro MPPT: name contains DSC or dual battery
    if any(k in name_str.upper() for k in ["DSC", "DSCPRO", "DSC20", "DSC30", "DSC40", "DSC60"]):
        return DeviceFamily.DSC_PRO

    # 10. LFP Battery: service 'ffe0' (and not ChargePro)
    if "ffe0" in first_uuid or any("ffe0" in u for u in norm_uuids):
        if "LFP" in name_str.upper() or "BATTERY" in name_str.upper():
            return DeviceFamily.LFP
        if "charge" not in name_str.lower():
            return DeviceFamily.LFP

    return None
