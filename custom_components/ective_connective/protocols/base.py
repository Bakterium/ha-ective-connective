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
    """Scan byte stream buffer for valid Modbus RTU frames.

    Preserves incomplete trailing frames across chunked BLE MTU notifications.
    """
    frames: list[bytes] = []

    # Prevent unbounded growth on corrupted streams
    if len(buffer) > 512:
        del buffer[:-256]

    i = 0
    buf_len = len(buffer)
    while i < buf_len:
        if expected_slave_id is not None and buffer[i] != expected_slave_id:
            i += 1
            continue

        if i + 3 > buf_len:
            # Wait for more bytes to inspect header
            break

        fc = buffer[i + 1]

        # Read Holding Registers Response (FC 0x03)
        if fc == 0x03:
            byte_count = buffer[i + 2]
            if 0 < byte_count <= 250:
                frame_len = 3 + byte_count + 2
                if i + frame_len > buf_len:
                    # Incomplete frame at end of stream: wait for remaining BLE chunks
                    break
                candidate = bytes(buffer[i : i + frame_len])
                if verify_modbus_crc(candidate):
                    frames.append(candidate)
                    i += frame_len
                    continue

        # Write Multiple Registers (FC 0x10) / Write Single Register (FC 0x06) Response
        elif fc in (0x10, 0x06):
            frame_len = 8
            if i + frame_len > buf_len:
                break
            candidate = bytes(buffer[i : i + frame_len])
            if verify_modbus_crc(candidate):
                frames.append(candidate)
                i += frame_len
                continue

        # Exception response
        elif fc in (0x83, 0x90, 0x86):
            frame_len = 5
            if i + frame_len > buf_len:
                break
            candidate = bytes(buffer[i : i + frame_len])
            if verify_modbus_crc(candidate):
                frames.append(candidate)
                i += frame_len
                continue

        i += 1

    if i > 0:
        del buffer[:i]
    return frames


_BMX_NAME_REGEX = re.compile(r"^\d{2}-\d{2}-\d{2}-\d{3}$")
_MAC_NAME_REGEX = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
_ECTIVE_MANUFACTURER_BYTES = b"ECTIVE"
_LC_LITHIUM_MFG_ID = 0x0310  # 784 in libapp.so Bluetooth._isLcBatteryDevice
_LC_SODIUM_MFG_ID = 0x0302   # 770 in libapp.so Bluetooth._isLcBatteryDevice


def _is_mac_placeholder(name: str) -> bool:
    """Return True if BLE name is empty or just a MAC address placeholder."""
    return not name or bool(_MAC_NAME_REGEX.match(name))


def identify_device_family(
    name: str | None,
    service_uuids: list[str],
    manufacturer_data: dict[int, bytes] | None = None,
    service_data: dict[str, bytes] | None = None,
) -> DeviceFamily | None:
    """Identify ECTIVE device family based on connECTIVE BLE discovery logic."""
    name_str = (name or "").replace("\x00", "").strip()
    name_lower = name_str.lower()
    name_upper = name_str.upper()
    name_compact = re.sub(r"[\s_-]+", "", name_upper)
    norm_uuids = [u.lower() for u in service_uuids]
    first_uuid = norm_uuids[0] if norm_uuids else ""
    norm_service_data = [k.lower() for k in (service_data or {})]

    # 1. BMX: Name matches 00-00-00-000 AND (service == af30 or contains af30/ffe0)
    if _BMX_NAME_REGEX.match(name_str) and (
        "af30" in first_uuid
        or any("af30" in u for u in norm_uuids)
        or any("ffe0" in u for u in norm_uuids)
    ):
        return DeviceFamily.BMX

    # 2. Charge Classic: serviceUuids contains '18f0'
    if "18f0" in first_uuid or any("18f0" in u for u in norm_uuids):
        return DeviceFamily.CHARGE

    # Check manufacturer data for ECTIVE markers & LC manufacturer IDs
    mfg_bytes = b""
    mfg_ids = set(manufacturer_data.keys()) if manufacturer_data else set()
    if manufacturer_data:
        for val in manufacturer_data.values():
            if _ECTIVE_MANUFACTURER_BYTES in val:
                mfg_bytes = val
                break

    has_fff0_or_ffe1 = (
        any("fff0" in u or "ffe1" in u for u in norm_uuids)
        or any("ffe1" in k for k in norm_service_data)
    )

    # 3. SBB Pro: service 'ffe1' / 'fff0' AND mfg contains ECTIVE with subtype 0x02
    if has_fff0_or_ffe1 and (
        (_ECTIVE_MANUFACTURER_BYTES in mfg_bytes and (b"\x00\x02" in mfg_bytes or b"\x02" in mfg_bytes))
        or "sbb" in name_lower
    ):
        return DeviceFamily.SBB_PRO

    # 4. SBC 50: service 'ffe1' / 'fff0' AND mfg contains ECTIVE with subtype 0x07 (or 'sbc' in name)
    if has_fff0_or_ffe1 and (
        (_ECTIVE_MANUFACTURER_BYTES in mfg_bytes and (b"\x00\x07" in mfg_bytes or b"\x07" in mfg_bytes))
        or "sbc" in name_lower
    ):
        return DeviceFamily.SBC

    # 5. LC / Sodium Battery: manufacturer ID 0x0310 / 0x0302 or ffe1 + LC/LT/Slim/Sodium name
    if (_LC_LITHIUM_MFG_ID in mfg_ids or _LC_SODIUM_MFG_ID in mfg_ids) or (
        any("ffe1" in u for u in norm_uuids)
        and any(k in name_upper for k in ["LC", "LT", "SLIM", "SODIUM"])
    ):
        return DeviceFamily.LC

    # 6. Inverter Pro (CSI / SI / PA Pro): service 0000e0ff-3c17-d293-8e48-14fe2e4da212
    if any("0000e0ff-3c17-d293-8e48-14fe2e4da212" in u for u in norm_uuids) or (
        any(k in name_upper for k in ["CSI", "PA PRO", "SI PRO", "INVERTER"])
    ):
        return DeviceFamily.INVERTER_PRO

    # 7. JBD Lithium Battery: service ff00
    if "ff00" in first_uuid or any("ff00" in u for u in norm_uuids) or "jbd" in name_lower:
        return DeviceFamily.JBD

    # 8. DSC Pro MPPT (check BEFORE SC Pro so 'DSC40' doesn't match 'SC40')
    if any(k in name_compact for k in ["DSC", "DUOCHARGE"]):
        return DeviceFamily.DSC_PRO

    # 9. SC Pro MPPT: name contains 'ChargePro' / model alias, OR serviceData has '180a'
    has_ffe0 = "ffe0" in first_uuid or any("ffe0" in u for u in norm_uuids)
    has_180a = any("180a" in k for k in norm_service_data)
    if (
        "CHARGEPRO" in name_compact
        or any(
            k in name_compact
            for k in [
                "SC20",
                "SC30",
                "SC40",
                "SC60",
                "SCPRO",
                "M2420",
                "M2430",
                "M2440",
                "M4860",
                "MPPT",
            ]
        )
        or has_180a
    ):
        return DeviceFamily.SC_PRO

    # 10. LFP Battery: service 'ffe0', ONLY with a real battery-like local name
    # (Never match unnamed / MAC-only ADV_IND packets before SCAN_RSP arrives,
    #  otherwise SC 40 Pro / generic ffe0 devices get misidentified as LFP!)
    if has_ffe0 and not _is_mac_placeholder(name_str):
        if "charge" in name_lower or "solar" in name_lower:
            return None
        if any(
            k in name_upper
            for k in ["LFP", "LIFEPO", "BATTERY", "BAT", "AKKU", "ECTIVE", "12V", "24V", "AH"]
        ):
            return DeviceFamily.LFP

    return None
