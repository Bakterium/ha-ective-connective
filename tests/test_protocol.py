"""Unit tests for the reverse-engineered ECTIVE SC Pro MPPT protocol (`protocol.py`)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types
import unittest

# Load const.py and protocol.py directly without requiring homeassistant installed
COMPONENT_DIR = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "ective_connective"
)

pkg = types.ModuleType("ective_connective")
pkg.__path__ = [str(COMPONENT_DIR)]
sys.modules["ective_connective"] = pkg


def _load_submodule(name: str):
    spec = importlib.util.spec_from_file_location(
        f"ective_connective.{name}", COMPONENT_DIR / f"{name}.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"ective_connective.{name}"] = mod
    spec.loader.exec_module(mod)
    return mod


const = _load_submodule("const")
protocol = _load_submodule("protocol")


class TestScProProtocol(unittest.TestCase):
    """Test Modbus CRC, frame extraction, request builders, and response parsers."""

    def test_precomputed_request_frames_crc(self) -> None:
        """Verify all 5 hardcoded request frames from libapp.so have valid Modbus CRC-16."""
        self.assertTrue(
            protocol.is_valid_modbus_frame(const.REQUEST_BASIC_SETTINGS)
        )
        self.assertEqual(
            const.REQUEST_BASIC_SETTINGS,
            protocol.append_crc16([0x01, 0x03, 0x02, 0x01, 0x00, 0x11]),
        )

        self.assertTrue(
            protocol.is_valid_modbus_frame(const.REQUEST_SYSTEM_INFO)
        )
        self.assertEqual(
            const.REQUEST_SYSTEM_INFO,
            protocol.append_crc16([0x01, 0x03, 0x00, 0x0C, 0x00, 0x10]),
        )

        self.assertTrue(
            protocol.is_valid_modbus_frame(const.REQUEST_LIVE_DATA)
        )
        self.assertEqual(
            const.REQUEST_LIVE_DATA,
            protocol.append_crc16([0x01, 0x03, 0x01, 0x00, 0x00, 0x1B]),
        )

        self.assertTrue(
            protocol.is_valid_modbus_frame(const.REQUEST_EXTENDED_DATA)
        )
        self.assertEqual(
            const.REQUEST_EXTENDED_DATA,
            protocol.append_crc16([0x01, 0x03, 0x03, 0x00, 0x00, 0x11]),
        )

        # Note: restoreDefault in libapp.so sends [0x01, 0x78, 0x00, 0x00, 0x00, 0x01, 0x60, 0x00]
        self.assertEqual(
            const.REQUEST_RESTORE_DEFAULT,
            bytes([0x01, 0x78, 0x00, 0x00, 0x00, 0x01, 0x60, 0x00]),
        )
        self.assertTrue(
            protocol.is_valid_modbus_frame(const.REQUEST_RESTORE_DEFAULT)
        )

    def test_parse_system_info_sc40pro(self) -> None:
        """Test decoding of SC 40 Pro (`M2440N`) system info response."""
        # Build 32-byte payload for registers 0x000C..0x001B:
        # Bytes 0..15 (frame[3..19]): ASCII product alias "   MT2440N      " or "M2440N          "
        alias_bytes = b"M2440N          "
        self.assertEqual(len(alias_bytes), 16)
        # Bytes 16..17 (frame[19..20]): Hardware version 102 -> 1.02
        # Bytes 18..19 (frame[21..22]): Software version 115 -> 1.15
        rest = bytearray(16)
        rest[0] = 0x00
        rest[1] = 102  # HW 1.02
        rest[2] = 0x00
        rest[3] = 115  # SW 1.15

        frame = protocol.append_crc16(
            bytes([0x01, 0x03, 0x20]) + alias_bytes + bytes(rest)
        )
        self.assertEqual(len(frame), 37)

        info = protocol.parse_system_info(frame)
        self.assertEqual(info.raw_product_alias, "M2440N")
        self.assertEqual(info.model_name, "SC 40 Pro")
        self.assertEqual(info.hardware_version, "1.02")
        self.assertEqual(info.software_version, "1.15")

    def test_parse_live_data_59_bytes(self) -> None:
        """Test decoding of all 22 live data characteristics from a 59-byte response."""
        data = bytearray(57)
        data[0] = 0x01
        data[1] = 0x03
        data[2] = 0x36  # 54 bytes

        # 1. system_voltage_setting (3, 4) = 12V
        data[3], data[4] = 0x00, 12
        # 2. battery_soc (5, 6) = 85%
        data[5], data[6] = 0x00, 85
        # 3. battery_voltage (7, 8) = 134 -> 13.4V
        data[7], data[8] = 0x00, 134
        # 4. charging_current (9, 10) = 2450 -> 24.50A
        data[9], data[10] = (2450 >> 8) & 0xFF, 2450 & 0xFF
        # 5. charging_power (11, 12) = 328W
        data[11], data[12] = (328 >> 8) & 0xFF, 328 & 0xFF
        # 6. controller_temperature (13) = 32°C, 7. battery_temperature (14) = -5°C (0x85)
        data[13] = 32
        data[14] = 0x80 | 5
        # 8. dc_load_voltage (15, 16) = 133 -> 13.3V
        data[15], data[16] = 0x00, 133
        # 9. dc_load_current (17, 18) = 125 -> 1.25A
        data[17], data[18] = 0x00, 125
        # 10. dc_load_power (19, 20) = 17W
        data[19], data[20] = 0x00, 17
        # 11. solar_panel_voltage (21, 22) = 198 -> 19.8V
        data[21], data[22] = 0x00, 198
        # 12. max_power_today (23, 24) = 410W
        data[23], data[24] = (410 >> 8) & 0xFF, 410 & 0xFF
        # 13. power_generation_today (25, 26) = 1420Wh
        data[25], data[26] = (1420 >> 8) & 0xFF, 1420 & 0xFF
        # 14. electricity_consumption_today (27, 28) = 210Wh
        data[27], data[28] = 0x00, 210
        # 15. dc_load_on (29==0 and 30>0), 16. charging_status (30) = 2 (mppt_charge)
        data[29], data[30] = 0x00, 2
        # 17. failure_alarm_word (31, 32) = bit 1 (battery_over_voltage) | bit 5 (high_temperature_controller)
        alarm_word = (1 << 1) | (1 << 5)
        data[31], data[32] = (alarm_word >> 8) & 0xFF, alarm_word & 0xFF
        # 18. total_running_days (33, 34) = 365
        data[33], data[34] = (365 >> 8) & 0xFF, 365 & 0xFF
        # 19. cumulative_power_generation (35..38) = 125000 Wh
        gen_total = 125000
        data[35] = (gen_total >> 24) & 0xFF
        data[36] = (gen_total >> 16) & 0xFF
        data[37] = (gen_total >> 8) & 0xFF
        data[38] = gen_total & 0xFF
        # 20. cumulative_power_consumption (39..42) = 45000 Wh
        con_total = 45000
        data[39] = (con_total >> 24) & 0xFF
        data[40] = (con_total >> 16) & 0xFF
        data[41] = (con_total >> 8) & 0xFF
        data[42] = con_total & 0xFF
        # 21. force_equalizing_charge (55) = 1 (True)
        # 22. dc_load_short_circuit_protection (56) = 0 (True)
        data[55] = 1
        data[56] = 0

        frame = protocol.append_crc16(data)
        self.assertEqual(len(frame), 59)

        live = protocol.parse_live_data(frame)
        self.assertEqual(live.system_voltage_setting, 12)
        self.assertEqual(live.battery_soc, 85)
        self.assertEqual(live.battery_voltage, 13.4)
        self.assertEqual(live.charging_current, 24.5)
        self.assertEqual(live.charging_power, 328)
        self.assertEqual(live.controller_temperature, 32)
        self.assertEqual(live.battery_temperature, -5)
        self.assertEqual(live.dc_load_voltage, 13.3)
        self.assertEqual(live.dc_load_current, 1.25)
        self.assertEqual(live.dc_load_power, 17)
        self.assertEqual(live.solar_panel_voltage, 19.8)
        self.assertEqual(live.max_power_today, 410)
        self.assertEqual(live.power_generation_today, 1420)
        self.assertEqual(live.electricity_consumption_today, 210)
        self.assertTrue(live.dc_load_on)
        self.assertEqual(live.charging_status, "mppt_charge")
        self.assertEqual(
            live.active_alarms,
            ["battery_over_voltage", "high_temperature_controller"],
        )
        self.assertEqual(live.total_running_days, 365)
        self.assertEqual(live.cumulative_power_generation, 125000)
        self.assertEqual(live.cumulative_power_consumption, 45000)
        self.assertTrue(live.force_equalizing_charge)
        self.assertTrue(live.dc_load_short_circuit_protection)

    def test_parse_device_settings_and_write_request(self) -> None:
        """Test decoding of 39-byte settings response and building FC 0x10 write frames."""
        data = bytearray(37)
        data[0] = 0x01
        data[1] = 0x03
        data[2] = 0x22  # 34 data bytes (17 registers 0x0201..0x0211)

        # reg 0x0201 (3, 4): skipped
        # reg 0x0202 (5, 6): system_voltage = 12V
        data[5], data[6] = 0x00, 12
        # reg 0x0203 (7, 8): battery_type = 4 (Lithium)
        data[7], data[8] = 0x00, 4
        # reg 0x0204 (9, 10): equalizing_charge_voltage = 146 -> 14.6V
        data[9], data[10] = 0x00, 146
        # reg 0x0205 (11, 12): boost_charge_voltage = 144 -> 14.4V
        data[11], data[12] = 0x00, 144
        # reg 0x0206 (13, 14): float_charge_voltage = 138 -> 13.8V
        data[13], data[14] = 0x00, 138
        # reg 0x0207 (15, 16): boost_charge_return_voltage = 132 -> 13.2V
        data[15], data[16] = 0x00, 132
        # reg 0x0208 (17, 18): over_discharge_return_voltage = 126 -> 12.6V
        data[17], data[18] = 0x00, 126
        # reg 0x0209 (19, 20): alarm_voltage = 120 -> 12.0V
        data[19], data[20] = 0x00, 120
        # reg 0x020A (21, 22): over_discharge_voltage = 111 -> 11.1V
        data[21], data[22] = 0x00, 111
        # reg 0x020B (23, 24): equalizing_charge_time = 60 min
        data[23], data[24] = 0x00, 60
        # reg 0x020C (25, 26): boost_charge_time = 120 min
        data[25], data[26] = 0x00, 120
        # reg 0x020D (27, 28): light_control_delay_time = 10 min
        data[27], data[28] = 0x00, 10
        # reg 0x020E (29, 30): light_control_voltage = 5 V
        data[29], data[30] = 0x00, 5
        # reg 0x020F (31, 32): load_working_mode = 15
        data[31], data[32] = 0x00, 15
        # reg 0x0210 (33, 34): temp_compensation_coefficient = 3
        data[33], data[34] = 0x00, 3
        # reg 0x0211 (35, 36): equalizing_charge_duration = 30
        data[35], data[36] = 0x00, 30

        frame = protocol.append_crc16(data)
        self.assertEqual(len(frame), 39)

        settings = protocol.parse_device_settings(frame)
        self.assertEqual(settings.system_voltage, 12)
        self.assertEqual(settings.battery_type_code, 4)
        self.assertEqual(settings.battery_type, "Lithium")
        self.assertEqual(settings.equalizing_charge_voltage, 14.6)
        self.assertEqual(settings.boost_charge_voltage, 14.4)
        self.assertEqual(settings.float_charge_voltage, 13.8)
        self.assertEqual(settings.boost_charge_return_voltage, 13.2)
        self.assertEqual(settings.over_discharge_return_voltage, 12.6)
        self.assertEqual(settings.alarm_voltage, 12.0)
        self.assertEqual(settings.over_discharge_voltage, 11.1)
        self.assertEqual(settings.temp_compensation_coefficient, 3)

        # Test building FC 0x10 write frame for Boost Charge Voltage (0x0205) = 14.2V (factor 10 -> 142 = 0x008E)
        write_frame = protocol.build_write_single_setting_request(
            const.REG_BOOST_CHARGE_VOLTAGE, 14.2, factor=10
        )
        self.assertTrue(protocol.is_valid_modbus_frame(write_frame))
        self.assertEqual(
            write_frame[:-2],
            bytes([0x01, 0x10, 0x02, 0x05, 0x00, 0x01, 0x02, 0x00, 0x8E]),
        )

        # Test verifying FC 0x10 ack response
        ack_frame = protocol.append_crc16(
            [0x01, 0x10, 0x02, 0x05, 0x00, 0x01]
        )
        self.assertTrue(
            protocol.verify_write_registers_response(
                ack_frame, const.REG_BOOST_CHARGE_VOLTAGE, 1
            )
        )

    def test_extract_modbus_frames_from_chunked_ble_stream(self) -> None:
        """Test stream reassembly when BLE splits frames across 20-byte MTU packets."""
        info_frame = protocol.append_crc16(
            bytes([0x01, 0x03, 0x20]) + b"M2440N          " + bytes(16)
        )
        # Prepend noise bytes and split into 20-byte chunks
        stream = b"\xff\x00" + info_frame + b"\x01\x03"
        buf = bytearray()
        extracted: list[bytes] = []
        for i in range(0, len(stream), 20):
            buf.extend(stream[i : i + 20])
            frames, buf = protocol.extract_modbus_frames(buf)
            extracted.extend(frames)

        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0], info_frame)
        self.assertEqual(bytes(buf), b"\x01\x03")

    def test_extract_modbus_stream_frames_preserves_chunked_20b_packets(self) -> None:
        """Verify base.extract_modbus_frames (used by coordinator) preserves 20-byte BLE MTU chunks."""
        # 59-byte SC 40 Pro live data frame (slave 0x01, FC 0x03, 54 payload bytes)
        live_frame = protocol.append_crc16(bytes([0x01, 0x03, 54]) + bytes(range(54)))
        self.assertEqual(len(live_frame), 59)

        buf = bytearray()
        extracted: list[bytes] = []
        # Feed 20-byte BLE MTU chunks (20, 20, 19)
        for i in range(0, len(live_frame), 20):
            buf.extend(live_frame[i : i + 20])
            extracted.extend(
                protocol.extract_modbus_stream_frames(buf, expected_slave_id=0x01)
            )

        self.assertEqual(len(extracted), 1)
        self.assertEqual(extracted[0], live_frame)
        self.assertEqual(len(buf), 0)

        # Also verify non-0x01 slave ID (e.g. Inverter Pro 0xF7) split across chunks
        inv_frame = protocol.append_modbus_crc(bytes([0xF7, 0x03, 20]) + bytes(20))
        buf2 = bytearray(b"\x00\xff")
        extracted2: list[bytes] = []
        for i in range(0, len(inv_frame), 10):
            buf2.extend(inv_frame[i : i + 10])
            extracted2.extend(
                protocol.extract_modbus_stream_frames(buf2, expected_slave_id=0xF7)
            )
        self.assertEqual(extracted2, [inv_frame])


class TestDeviceIdentification(unittest.TestCase):
    """Test automatic device family identification from BLE advertisement characteristics."""

    def test_identify_sc_pro(self) -> None:
        family = protocol.identify_device_family("ChargePro", ["ffe0"], None, {"180a": b""})
        self.assertEqual(family, protocol.DeviceFamily.SC_PRO)

    def test_identify_sc_pro_variants_not_misidentified_as_lfp(self) -> None:
        """Verify SC 40 Pro advertisements are never misidentified as LFP battery."""
        # Full 128-bit UUID, trailing whitespace / null bytes, suffix, case variants
        for name in (
            "ChargePro",
            "ChargePro ",
            "ChargePro\x00",
            "chargepro",
            "ChargePro-1234",
            "SC40PRO",
            "SC 40 Pro",
            "M2440N",
        ):
            fam = protocol.identify_device_family(
                name, ["0000ffe0-0000-1000-8000-00805f9b34fb"]
            )
            self.assertEqual(
                fam, protocol.DeviceFamily.SC_PRO, f"Failed for name={name!r}"
            )

        # SC Pro with 180a service_data before local_name arrives (MAC placeholder)
        fam = protocol.identify_device_family(
            "AA:BB:CC:DD:EE:FF",
            ["0000ffe0-0000-1000-8000-00805f9b34fb"],
            None,
            {"0000180a-0000-1000-8000-00805f9b34fb": b"\x01\x02"},
        )
        self.assertEqual(fam, protocol.DeviceFamily.SC_PRO)

        # Incomplete ADV_IND packet (no local_name yet / MAC placeholder only) MUST NOT match LFP
        for mac_or_empty in (None, "", "AA:BB:CC:DD:EE:FF", "AA-BB-CC-DD-EE-FF", "HM-10"):
            fam = protocol.identify_device_family(
                mac_or_empty, ["0000ffe0-0000-1000-8000-00805f9b34fb"]
            )
            self.assertIsNone(fam, f"Should not match LFP for name={mac_or_empty!r}")

    def test_identify_lc_by_manufacturer_id(self) -> None:
        self.assertEqual(
            protocol.identify_device_family("Unknown", [], {0x0310: b"\x01"}),
            protocol.DeviceFamily.LC,
        )
        self.assertEqual(
            protocol.identify_device_family("Unknown", [], {0x0302: b"\x01"}),
            protocol.DeviceFamily.LC,
        )

    def test_identify_dsc_pro(self) -> None:
        family = protocol.identify_device_family("DSC40PRO", ["ffe0"])
        self.assertEqual(family, protocol.DeviceFamily.DSC_PRO)

    def test_identify_inverter_pro(self) -> None:
        family = protocol.identify_device_family(
            "CSI30PRO", ["0000e0ff-3c17-d293-8e48-14fe2e4da212"]
        )
        self.assertEqual(family, protocol.DeviceFamily.INVERTER_PRO)

    def test_identify_bmx(self) -> None:
        family = protocol.identify_device_family("23-01-05-001", ["af30"])
        self.assertEqual(family, protocol.DeviceFamily.BMX)

    def test_identify_sbb_pro(self) -> None:
        family = protocol.identify_device_family(
            "SBB30PRO", ["ffe1"], {0: b"ECTIVE\x02"}
        )
        self.assertEqual(family, protocol.DeviceFamily.SBB_PRO)

    def test_identify_sbc(self) -> None:
        family = protocol.identify_device_family(
            "SBC50", ["ffe1"], {0: b"ECTIVE\x07"}
        )
        self.assertEqual(family, protocol.DeviceFamily.SBC)

    def test_identify_charge_classic(self) -> None:
        family = protocol.identify_device_family("SC40", ["18f0"])
        self.assertEqual(family, protocol.DeviceFamily.CHARGE)

    def test_identify_jbd_battery(self) -> None:
        family = protocol.identify_device_family("JBD-SP04S", ["ff00"])
        self.assertEqual(family, protocol.DeviceFamily.JBD)

    def test_identify_lc_battery(self) -> None:
        family = protocol.identify_device_family("LC100BT", ["ffe1"])
        self.assertEqual(family, protocol.DeviceFamily.LC)

    def test_identify_lfp_battery(self) -> None:
        family = protocol.identify_device_family("ECTIVE-LFP", ["ffe0"])
        self.assertEqual(family, protocol.DeviceFamily.LFP)


class TestDscProProtocol(unittest.TestCase):
    """Test DSC Pro Dual Battery MPPT protocol parsing and writing."""

    def test_parse_dsc_live_data(self) -> None:
        main_data = bytearray(57)
        main_data[0] = 0x01
        main_data[1] = 0x03
        main_data[2] = 0x36
        main_data[3] = 12  # system voltage
        main_data[5], main_data[6] = 0x00, 132  # 13.2V battery
        main_data[7], main_data[8] = 0x05, 0xDC  # 15.00A current
        main_data[9] = 28  # controller temp
        main_data[10] = 22  # battery temp
        main_data[17], main_data[18] = 0x00, 205  # 20.5V solar
        main_data[19], main_data[20] = 0x03, 0xE8  # 10.00A solar
        main_data[21], main_data[22] = 0x00, 205  # 205W solar
        main_frame = protocol.append_modbus_crc(main_data)

        # Starter battery frame (Reg 0x0300)
        start_data = bytearray([0x01, 0x03, 0x08, 0x00, 126, 0x00, 150, 0x00, 0x13])
        start_frame = protocol.append_modbus_crc(start_data)

        live = protocol.parse_dsc_live_data(main_frame, start_frame)
        self.assertIsNotNone(live)
        self.assertEqual(live.battery_voltage, 13.2)
        self.assertEqual(live.charging_current, 15.0)
        self.assertEqual(live.solar_voltage, 20.5)
        self.assertEqual(live.start_battery_voltage, 12.6)
        self.assertEqual(live.start_battery_current, 1.5)
        self.assertTrue(live.start_battery_charging)

    def test_build_dsc_write_request(self) -> None:
        req = protocol.build_dsc_write_request(0x0205, 144)  # Boost charge 14.4V
        self.assertTrue(protocol.verify_modbus_crc(req))
        self.assertEqual(req[0], 0x01)
        self.assertEqual(req[1], 0x10)


class TestInverterProProtocol(unittest.TestCase):
    """Test Inverter Pro (CSI / SI / PA Pro) protocol."""

    def test_parse_inverter_live_data(self) -> None:
        data = bytearray(61)
        data[0] = 0xF7
        data[1] = 0x03
        data[2] = 58
        data[3], data[4] = 0x09, 0x06  # AC output 231.0V (2310)
        data[5], data[6] = 0x00, 0x28  # AC output 4.0A (40)
        data[11], data[12] = 0x09, 0x06  # AC grid 231.0V
        data[19], data[20] = 0x00, 135  # Battery 13.5V
        data[21], data[22] = 0x00, 120  # Battery current 12.0A
        data[25], data[26] = 0x00, 0x01  # Mode 1: AC to Load and Charging
        frame = protocol.append_modbus_crc(data)

        live = protocol.parse_inverter_live_data(frame)
        self.assertIsNotNone(live)
        self.assertEqual(live.ac_output_voltage, 231.0)
        self.assertEqual(live.ac_output_current, 4.0)
        self.assertEqual(live.battery_voltage, 13.5)
        self.assertEqual(live.battery_current, 12.0)
        self.assertEqual(live.working_mode, "ac_to_load_and_charging")
        self.assertTrue(live.inverter_on)

    def test_build_inverter_write_request(self) -> None:
        req = protocol.build_inverter_write_request(40030, 1)  # Turn Inverter On
        self.assertTrue(protocol.verify_modbus_crc(req))
        self.assertEqual(req[0], 0xF7)
        self.assertEqual(req[1], 0x06)


class TestBmxProtocol(unittest.TestCase):
    """Test BMX Battery Monitor protocol."""

    def test_bmx_slave_address(self) -> None:
        self.assertEqual(protocol.extract_bmx_slave_address("23-01-05-001"), 1)
        self.assertEqual(protocol.extract_bmx_slave_address("23-01-05-025"), 25)

    def test_parse_bmx_live_data(self) -> None:
        data = bytearray(19)
        data[0] = 0x01
        data[1] = 0x03
        data[2] = 16
        data[3], data[4] = 0x03, 0xE8  # Rem cap 100.0 Ah (1000)
        data[5], data[6] = 0x00, 85  # SOC 85%
        data[7], data[8] = 0x00, 3  # 3 hours
        data[9], data[10] = 0x00, 20  # 20 mins
        data[11], data[12] = 0x00, 0x01  # Direction: discharging
        data[13], data[14] = 0x04, 0x1A  # 10.50A current (1050)
        data[15], data[16] = 0x00, 128  # 12.8V
        frame = protocol.append_modbus_crc(data)

        live = protocol.parse_bmx_live_data(frame, 1)
        self.assertIsNotNone(live)
        self.assertEqual(live.remaining_capacity, 100.0)
        self.assertEqual(live.soc, 85)
        self.assertEqual(live.charge_discharge_time_min, 200)
        self.assertEqual(live.current_direction, "discharging")
        self.assertEqual(live.current, -10.5)
        self.assertEqual(live.voltage, 12.8)


class TestSbbAndSbcProtocol(unittest.TestCase):
    """Test SBB Pro and SBC 50 protocols."""

    def test_parse_sbb_live_data(self) -> None:
        data = bytearray(27)
        data[0] = 0x02
        data[1] = 0x03
        data[2] = 24
        data[3], data[4] = 0x05, 0x82  # Alt voltage 14.10V (1410)
        data[5], data[6] = 0x05, 0x50  # Bat voltage 13.60V (1360)
        data[7], data[8] = 0x0B, 0xB8  # Current 30.00A (3000)
        data[10] = 25  # Temp 25°C
        data[11], data[12] = 0x00, 0x00  # PV voltage
        data[13], data[14] = 0x00, 0x00  # Device state charging (0)
        data[15], data[16] = 0x00, 12  # Bulk mode (12)
        data[17], data[18] = 0x00, 0x01  # Ignition ON
        frame = protocol.append_modbus_crc(data)

        live = protocol.parse_sbb_live_data(frame)
        self.assertIsNotNone(live)
        self.assertEqual(live.alternator_voltage, 14.10)
        self.assertEqual(live.battery_voltage, 13.60)
        self.assertEqual(live.battery_current, 30.0)
        self.assertEqual(live.charging_modus, "bulk")
        self.assertTrue(live.ignition_on)

    def test_parse_sbc_live_data(self) -> None:
        data = bytearray(30)
        data[0] = 0x07
        data[1] = 0x03
        data[2] = 26
        data[3], data[4] = 0x05, 0x82  # Alt 14.10V
        data[7], data[8] = 0x07, 0xD0  # PV 20.00V
        data[11], data[12] = 0x05, 0x50  # Bat 13.60V
        data[13], data[14] = 0x13, 0x88  # Bat current 50.00A
        data[19], data[20] = 0x09, 0x06  # AC 231.0V
        frame = protocol.append_modbus_crc(data)

        live = protocol.parse_sbc_live_data(frame)
        self.assertIsNotNone(live)
        self.assertEqual(live.alternator_voltage, 14.10)
        self.assertEqual(live.pv_voltage, 20.00)
        self.assertEqual(live.battery_voltage, 13.60)
        self.assertEqual(live.battery_current, 50.0)
        self.assertEqual(live.ac_voltage, 231.0)


class TestBatteryProtocols(unittest.TestCase):
    """Test LFP, JBD, and LC Battery protocols."""

    def test_jbd_checksum_and_parse(self) -> None:
        # Test basic info frame for JBD: 0xDD, cmd=0x03, status=0x00, len=22, data..., cksum_hi, cksum_lo, 0x77
        data = bytearray(22)
        data[0], data[1] = 0x05, 0x32  # 13.30V (1330)
        data[2], data[3] = 0x07, 0xD0  # 20.00A (2000)
        data[4], data[5] = 0x27, 0x10  # Rem cap 100.00Ah (10000)
        data[6], data[7] = 0x27, 0x10  # Nom cap 100.00Ah (10000)
        data[8], data[9] = 0x00, 25  # 25 cycles
        data[19] = 95  # RSOC 95%
        data[20] = 0x03  # Both MOS ON

        frame_bytes = bytearray([0xDD, 0x03, 0x00, len(data)]) + data
        # Checksum is calculated over status, length, and data bytes
        cksum = protocol.calc_jbd_checksum(frame_bytes[2:])
        frame_bytes.extend([(cksum >> 8) & 0xFF, cksum & 0xFF, 0x77])

        self.assertTrue(protocol.verify_jbd_checksum(frame_bytes))
        parsed = protocol.parse_jbd_basic_data(frame_bytes)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["voltage"], 13.3)
        self.assertEqual(parsed["current"], 20.0)
        self.assertEqual(parsed["remaining_capacity"], 100.0)
        self.assertEqual(parsed["soc"], 95)
        self.assertTrue(parsed["charge_mos_enabled"])
        self.assertTrue(parsed["discharge_mos_enabled"])

    def test_parse_lc_live_data(self) -> None:
        data = bytearray(28)
        data[0] = 0xD2
        data[1] = 0x03
        data[2] = 24
        data[3], data[4] = 0x00, 133  # 13.3V
        data[5], data[6] = 0x09, 0xC4  # 25.00A (2500)
        data[7], data[8] = 0x00, 88  # SOC 88%
        data[9], data[10] = 0x03, 0x70  # Rem cap 88.0Ah
        data[11], data[12] = 0x00, 42  # 42 cycles
        data[13] = 4  # 4 cells
        data[14], data[15] = 0x0C, 0xF8  # Cell 1: 3320 mV
        data[16], data[17] = 0x0C, 0xF5  # Cell 2: 3317 mV
        data[18], data[19] = 0x0C, 0xF9  # Cell 3: 3321 mV
        data[20], data[21] = 0x0C, 0xF6  # Cell 4: 3318 mV
        frame = protocol.append_modbus_crc(data)

        live = protocol.parse_lc_live_data(frame)
        self.assertIsNotNone(live)
        self.assertEqual(live.voltage, 13.3)
        self.assertEqual(live.current, 25.0)
        self.assertEqual(live.soc, 88)
        self.assertEqual(live.cell_count, 4)
        self.assertEqual(len(live.cell_voltages), 4)
        self.assertEqual(live.max_cell_voltage, 3321)
        self.assertEqual(live.min_cell_voltage, 3317)
        self.assertEqual(live.cell_delta_voltage, 4)

    def test_build_bmx_write_settings(self) -> None:
        frame = protocol.build_bmx_write_settings_request(1, [100, 148, 110, 20, 144, 60])
        self.assertTrue(protocol.verify_modbus_crc(frame))
        self.assertEqual(frame[0], 1)
        self.assertEqual(frame[1], 0x10)
        self.assertEqual(frame[2], 0x03)
        self.assertEqual(frame[3], 0x00)

    def test_build_sbb_and_sbc_write_requests(self) -> None:
        sbb_frame = protocol.build_sbb_write_settings_request(1, 45)
        self.assertTrue(protocol.verify_modbus_crc(sbb_frame))
        self.assertEqual(sbb_frame[0], 0x02)

        sbc_frame = protocol.build_sbc_write_single_register(50, 40)
        self.assertTrue(protocol.verify_modbus_crc(sbc_frame))
        self.assertEqual(sbc_frame[0], 0x07)
        self.assertEqual(sbc_frame[1], 0x06)

    def test_build_mos_control_requests(self) -> None:
        jbd_frame = protocol.build_jbd_mos_write_request(charge_enable=True, discharge_enable=False)
        self.assertEqual(jbd_frame[0], 0xDD)
        self.assertEqual(jbd_frame[1], 0x5A)
        self.assertEqual(jbd_frame[-1], 0x77)
        self.assertTrue(protocol.verify_jbd_checksum(jbd_frame))

        lc_frame = protocol.build_lc_mos_switch_request(is_charge_mos=True, enable=True)
        self.assertTrue(protocol.verify_modbus_crc(lc_frame))
        self.assertEqual(lc_frame[0], 0xD2)


if __name__ == "__main__":
    unittest.main()
