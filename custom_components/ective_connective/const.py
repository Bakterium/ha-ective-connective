"""Constants for the ECTIVE connECTIVE integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "ective_connective"
MANUFACTURER: Final = "ECTIVE"

# Configuration options
CONF_DEVICE_FAMILY: Final = "device_family"
CONF_SLAVE_ID: Final = "slave_id"
CONF_SCAN_INTERVAL: Final = "scan_interval"
DEFAULT_SCAN_INTERVAL: Final = 15

# GATT UUID constants
SERVICE_UUID_SC_PRO: Final = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID_SC_PRO: Final = "0000ffe1-0000-1000-8000-00805f9b34fb"

SERVICE_UUID_INVERTER: Final = "0000e0ff-3c17-d293-8e48-14fe2e4da212"
CHAR_UUID_INVERTER_NOTIFY: Final = "0000ffe2-0000-1000-8000-00805f9b34fb"
CHAR_UUID_INVERTER_WRITE: Final = "0000ffe1-0000-1000-8000-00805f9b34fb"

SERVICE_UUID_BMX: Final = "0000af30-0000-1000-8000-00805f9b34fb"
CHAR_UUID_BMX: Final = "0000ffe1-0000-1000-8000-00805f9b34fb"

SERVICE_UUID_SBB_SBC: Final = "0000fff0-0000-1000-8000-00805f9b34fb"
CHAR_UUID_SBB_NOTIFY: Final = "0000fff1-0000-1000-8000-00805f9b34fb"
CHAR_UUID_SBB_WRITE: Final = "0000fff2-0000-1000-8000-00805f9b34fb"

SERVICE_UUID_CHARGE_CLASSIC: Final = "000018f0-0000-1000-8000-00805f9b34fb"
CHAR_UUID_CHARGE_CLASSIC: Final = "00002af0-0000-1000-8000-00805f9b34fb"

SERVICE_UUID_JBD: Final = "0000ff00-0000-1000-8000-00805f9b34fb"
CHAR_UUID_JBD_NOTIFY: Final = "0000ff01-0000-1000-8000-00805f9b34fb"
CHAR_UUID_JBD_WRITE: Final = "0000ff02-0000-1000-8000-00805f9b34fb"

SERVICE_UUID_LC: Final = "0000ffe1-0000-1000-8000-00805f9b34fb"
CHAR_UUID_LC: Final = "0000ffe2-0000-1000-8000-00805f9b34fb"

# Modbus Constants
MODBUS_SLAVE_ID: Final = 0x01
MODBUS_FC_READ_HOLDING: Final = 0x03
MODBUS_FC_WRITE_SINGLE: Final = 0x06
MODBUS_FC_WRITE_MULTIPLE: Final = 0x10
MODBUS_FC_READ_EXCEPTION: Final = 0x83
MODBUS_FC_RESTORE_DEFAULT: Final = 0x78

# SC Pro Pre-built Requests
REQUEST_BASIC_SETTINGS: Final = bytes([0x01, 0x03, 0x02, 0x01, 0x00, 0x11, 0xD5, 0xBE])
REQUEST_SYSTEM_INFO: Final = bytes([0x01, 0x03, 0x00, 0x0C, 0x00, 0x10, 0x84, 0x05])
REQUEST_LIVE_DATA: Final = bytes([0x01, 0x03, 0x01, 0x00, 0x00, 0x1B, 0x04, 0x3D])
REQUEST_EXTENDED_DATA: Final = bytes([0x01, 0x03, 0x03, 0x00, 0x00, 0x11, 0x85, 0x82])
REQUEST_RESTORE_DEFAULT: Final = bytes([0x01, 0x78, 0x00, 0x00, 0x00, 0x01, 0x60, 0x00])

# SC Pro Register Addresses
REG_SYSTEM_VOLTAGE: Final = 0x0202
REG_BATTERY_TYPE: Final = 0x0203
REG_EQUALIZING_CHARGE_VOLTAGE: Final = 0x0204
REG_BOOST_CHARGE_VOLTAGE: Final = 0x0205
REG_FLOAT_CHARGE_VOLTAGE: Final = 0x0206
REG_BOOST_CHARGE_RETURN_VOLTAGE: Final = 0x0207
REG_OVER_DISCHARGE_RETURN_VOLTAGE: Final = 0x0208
REG_ALARM_VOLTAGE: Final = 0x0209
REG_OVER_DISCHARGE_VOLTAGE: Final = 0x020A
REG_EQUALIZING_CHARGE_TIME: Final = 0x020B
REG_BOOST_CHARGE_TIME: Final = 0x020C
REG_LIGHT_CONTROL_DELAY_TIME: Final = 0x020D
REG_LIGHT_CONTROL_VOLTAGE: Final = 0x020E
REG_LOAD_WORKING_MODE: Final = 0x020F
REG_TEMP_COMPENSATION_COEFF: Final = 0x0210
REG_EQUALIZING_CHARGE_INTERVAL: Final = 0x0211

# Inverter Pro Registers
REG_INVERTER_AC_LIMIT: Final = 40018
REG_INVERTER_CAPACITY: Final = 40023
REG_INVERTER_MAX_VOLT: Final = 40026
REG_INVERTER_MIN_VOLT: Final = 40027
REG_INVERTER_SWITCH: Final = 40030
REG_INVERTER_ALT_PCT: Final = 40033

# Mappings & Enums
PRODUCT_ALIASES: Final[dict[str, str]] = {
    "M2420N": "SC 20 Pro",
    "SC20PRO": "SC 20 Pro",
    "M2430N": "SC 30 Pro",
    "SC30PRO": "SC 30 Pro",
    "M2440N": "SC 40 Pro",
    "SC40PRO": "SC 40 Pro",
    "M4860N": "SC 60 Pro",
    "SC60PRO": "SC 60 Pro",
    "DSC20": "DSC 20 Pro",
    "DSC20PRO": "DSC 20 Pro",
    "DSC30": "DSC 30 Pro",
    "DSC30PRO": "DSC 30 Pro",
    "DSC40": "DSC 40 Pro",
    "DSC40PRO": "DSC 40 Pro",
    "DSC60": "DSC 60 Pro",
    "DSC60PRO": "DSC 60 Pro",
    "CSI20PAPL": "CSI 20 Pro",
    "CSI30PROFI": "CSI 30 Pro",
    "SBC50": "SBC 50 Triple Charger",
}

CHARGING_MODES: Final[dict[int, str]] = {
    0: "no_charge",
    1: "open_charge",
    2: "mppt_charge",
    3: "equalizing_charge",
    4: "boost_charge",
    5: "float_charge",
    6: "current_limit",
}

BATTERY_TYPES: Final[dict[int, str]] = {
    0: "PRO (User)",
    1: "WET (FLD)",
    2: "AGM (SEL)",
    3: "GEL",
    4: "Lithium",
}

BATTERY_TYPES_REVERSE: Final[dict[str, int]] = {
    v: k for k, v in BATTERY_TYPES.items()
}

ALARM_BIT_DEFINITIONS: Final[dict[int, tuple[str, str, str]]] = {
    0: ("battery_over_discharge", "Batterie Tiefentladung", "Battery Over-Discharge"),
    1: ("battery_over_voltage", "Batterie Überspannung", "Battery Over-Voltage"),
    2: ("battery_under_voltage_warning", "Batterie Unterspannungswarnung", "Battery Under-Voltage Warning"),
    3: ("short_circuit_on_load", "Kurzschluss am Lastausgang", "Short Circuit on Load"),
    4: ("load_over_current", "Überstrom am Lastausgang", "Load Over-Current"),
    5: ("high_temperature_controller", "Übertemperatur Laderegler", "Controller Over-Temperature"),
    6: ("high_temperature_battery", "Übertemperatur Batterie", "Battery Over-Temperature"),
    7: ("pv_input_over_power", "Solar-Eingang Überleistung", "PV Input Over-Power"),
    8: ("pv_input_short_circuit", "Solar-Eingang Kurzschluss", "PV Input Short-Circuit"),
    9: ("pv_input_over_voltage", "Solar-Eingang Überspannung", "PV Input Over-Voltage"),
    10: ("pv_counter_current", "Rückstrom in Solarmodul", "PV Counter-Current"),
    11: ("solar_panel_reverse_polarity", "Solarmodul Verpolung", "Solar Panel Reverse Polarity"),
    12: ("battery_reverse_polarity", "Batterie Verpolung", "Battery Reverse Polarity"),
}
