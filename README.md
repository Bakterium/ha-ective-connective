# ECTIVE connECTIVE – Universelle Home Assistant Integration

Custom Integration für die **gesamte ECTIVE Bluetooth-Produktpalette** über Bluetooth Low Energy (BLE), direkt kompatibel mit lokalem Bluetooth sowie **ESPHome Bluetooth Proxies**.

Alle Protokolle wurden vollständig und verlustfrei aus der offiziellen Android-App **`connECTIVE` v1.8.1** (`com.ective.connective`, `libapp.so` Dart 3.10.9 AOT Snapshot) rekonstruiert.

---

## Unterstützte Produktfamilien & Geräte

| Kategorie | Gerätefamilie | Unterstützte Modelle & Serien | Bluetooth-Erkennung / Service-UUID |
|---|---|---|---|
| **MPPT-Solarladeregler** | `sc_pro` | ECTIVE SC 20 Pro, SC 30 Pro, SC 40 Pro, SC 60 Pro | Name: `ChargePro`, Service: `ffe0`, Char: `ffe1` |
| **Duo-MPPT-Solarladeregler** | `dsc_pro` | ECTIVE DSC 20 Pro, DSC 30 Pro, DSC 40 Pro, DSC 60 Pro | Name: `DuoChargePro`, Service: `ffe0`, Char: `ffe1` |
| **Wechselrichter & USV** | `inverter_pro` | ECTIVE CSI 20 Pro, CSI 30 Pro, SI 20 Pro, SI 30 Pro, PA 20 Pro, PA 30 Pro | Service: `0000e0ff-3c17-d293-8e48-14fe2e4da212`, Notify: `ffe2`, Write: `ffe1` |
| **Batteriemonitor** | `bmx` | ECTIVE BMX Basic & BMX Extended (inkl. dynamischer Slave-Adresse `\d{2}-\d{2}-\d{2}-(\d{3})`) | Name: `01-02-03-xxx`, Service: `af30` / `ffe0`, Char: `ffe1` |
| **B2B-Ladebooster** | `sbb_pro` | ECTIVE SBB 30 Pro, SBB 60 Pro | Name: `SBB-Pro` / Mfg `ECTIVE\x02`, Service: `fff0`, Notify: `fff1`, Write: `fff2` |
| **Triple Charger** | `sbc` | ECTIVE SBC 50 (230V Landstrom + B2B + Solar MPPT) | Name: `SBC-Pro` / Mfg `ECTIVE\x07`, Service: `fff0`, Notify: `fff1`, Write: `fff2` |
| **Klassische Laderegler** | `charge` | ECTIVE SC, DSC und BB Serie (Klassisch) | Service: `18f0`, Char: `2af0` |
| **LFP-Batterien** | `lfp` | ECTIVE LFP Lithium-Eisenphosphat-Akkus | Name: `LFP...` / Service: `ffe0`, Char: `ffe1` |
| **JBD BMS Batterien** | `jbd` | ECTIVE Lithium-Akkus mit JBD BMS | Service: `ff00`, Notify: `ff01`, Write: `ff02` (Framing `0xDD` / `0x77`) |
| **LC Lithium/Natrium-Akkus** | `lc` | ECTIVE LC, LT, Slim, Underseat & Sodium-Ion Batterien | Name: `LC...` / `LT...` / Service: `ffe1`, Char: `ffe2` (Modbus `0xD2`) |

---

## Funktionsumfang & Entitäten

### 1. Sensoren (`sensor`)
- **Batterie-Telemetrie**:
  - Batterie Ladezustand (SOC, `%`)
  - Batteriespannung (`V`), Lade-/Entladestrom (signed `A`), Ladeleistung (`W`)
  - Verbleibende Kapazität (`Ah`), Nennkapazität (`Ah`), Ladezyklen, Restlaufzeit (min)
  - Batterietemperatur & Reglertemperatur (`°C`)
  - Einzelne Zellspannungen (Zelle 1..16 in `mV`), Zellendrift ($\Delta V$), Min-/Max-Zellspannung
- **Solar & MPPT**:
  - Solarmodul-Spannung (`V`), Solarstrom (`A`), Solar-Ladeleistung (`W`)
  - Maximalleistung heute (`W`), Erzeugte Energie heute (`Wh` / `kWh`, Energy-Dashboard-kompatibel), Gesamtertrag (`kWh`)
  - Ladestatus (MPPT, Boost, Float, Equalize, Current Limit)
- **Duo-Ladung (Starterbatterie bei DSC Pro & Duo)**:
  - Starterbatteriespannung (`V`), Starterbatteriestrom (`A`), Starterbatterieleistung (`W`)
- **Wechselrichter 230V (Inverter Pro)**:
  - AC Ausgangsspannung (`V`), Ausgangsstrom (`A`), AC Ausgangsleistung (`W`)
  - AC Netz/Landstrom Spannung (`V`), Eingangsstrom (`A`), Netzfrequenz (`Hz`)
  - Betriebsmodus (Netz, Inverter, Standby, USV)
- **Triple Charger (SBC 50)**:
  - Multi-Quellen-Überwachung: Landstrom (230V AC), Lichtmaschine (B2B), Solarmodul (MPPT)
  - Eingangsquellenstatus & Ladephase
- **Lastausgang (DC Load)**:
  - DC Lastspannung (`V`), Laststrom (`A`), Lastleistung (`W`), Tagesverbrauch (`Wh`)

### 2. Binärsensoren (`binary_sensor`)
- **Betrieb & Status**:
  - 230V Wechselrichter aktiv (`inverter_on`)
  - Power-Assist aktiv (`power_assist_active`)
  - DC Lastausgang aktiv (`dc_load`)
  - Starterbatterieladung aktiv (`starter_battery_charging`)
  - Zündungssignal D+ aktiv (`ignition_on`)
  - 230V Landstrom anliegend (`ac_active`)
  - Solar- & Lichtmaschineneingang aktiv (`solar_active`, `alternator_active`)
  - Batterieladung / Batterieentladung aktiv (`is_charging`, `is_discharging`)
  - Batterieheizung aktiv (`heating_active`)
  - Lade- & Entladefreigabe MOSFETs (`charge_mos`, `discharge_mos`)
- **Alarme & Diagnose**:
  - Sammelalarm (`any_fault` / Problem-DeviceClass)
  - 12 SC Pro Diagnose-Bits (Überspannung, Tiefentladung, Übertemperatur, Kurzschluss etc.)
  - Schutzabschaltungen für Lithium- und Natrium-Akkus

### 3. Schalter (`switch`)
- **Wechselrichter 230V EIN / AUS**: Direktes Ein- und Ausschalten des 230V Sinus-Wechselrichters via Modbus Register 40030
- **Nachtmodus (Flüsterbetrieb)**: SBC 50 Lüfterdrosselung und geräuschloser Betrieb
- **Erhaltungsladung Starterbatterie**: SBC 50 Ladeerhaltung für die Fahrzeugbatterie
- **BMS Lade-/Entlade-Freigabe**: MOSFET-Schalter für JBD und LC Lithiumbatterien

### 4. Konfiguration & Steuerung (`number` & `select`)
- **Strombegrenzungen & Leistungsgrenzen**:
  - AC Eingangsstrombegrenzung (1..16 A für Inverter Pro / Landstromabsicherung)
  - B2B & Triple-Charger Ladestrombegrenzung (5..60 A)
  - Lichtmaschinen-Ladestrom % (0..100 %)
- **Ladespannungen & Kennlinien (SC Pro, DSC Pro, Inverter Pro)**:
  - Starkladespannung (Boost), Erhaltungsladespannung (Float), Ausgleichsladespannung (Equalize)
  - Tiefentladeschutzspannung, Unterspannungswarnung, Rückkehrspannungen
  - Starkladezeit, Ausgleichsladezeit, Temperaturkompensation
  - Automatische 12V / 24V / 36V / 48V Spannungsskalierung
- **BMX Batteriemonitor-Einstellungen**:
  - Nennkapazität (1..1000 Ah), Obere & Untere Spannungswarnung, Voll-Spannung, Alarm-Restkapazität, Displaybeleuchtungsdauer
- **Batterietyp-Auswahl**:
  - Vorkonfigurierte Kennlinien (Lithium/LiFePO4, AGM, GEL, Blei-Säure/WET, User/PRO)

### 5. Buttons (`button`)
- **Einstellungen neu einlesen**: Aktualisiert sofort alle Halteregister und Parameter über Bluetooth
- **Auf Werkseinstellungen zurücksetzen**: Setzt Reglerparameter auf Werkseinstellungen zurück (SC Pro / DSC Pro)

---

## Installation & Einrichtung

1. Kopiere den Ordner `custom_components/ective_connective` in das Verzeichnis `<config>/custom_components/ective_connective` deiner Home Assistant Installation.
2. Starte Home Assistant neu.
3. Sobald sich ein ECTIVE-Gerät in Bluetooth-Reichweite befindet (direkt oder über einen ESPHome Bluetooth Proxy), wird es automatisch unter **Einstellungen → Geräte & Dienste** zur Einrichtung vorgeschlagen.
4. Alternativ: Wähle **Integration hinzufügen → ECTIVE connECTIVE**, wähle dein Gerät aus der Liste der gefundenen BLE-Geräte aus oder gib die MAC-Adresse manuell ein. Die Integration erkennt die Gerätefamilie automatisch!
