# ECTIVE connECTIVE – Home Assistant Integration

Custom Integration für **ECTIVE Bluetooth-Geräte** in Home Assistant über Bluetooth Low Energy (BLE) – kompatibel mit lokalem Bluetooth-Adapter sowie **ESPHome Bluetooth Proxies**.

Die Protokolle der unterstützten Gerätefamilien wurden aus der offiziellen Android-App **`connECTIVE` v1.8.1** rekonstruiert und per Unit-Tests verifiziert.

---

## Unterstützte Produktfamilien & Geräte

| Kategorie | Gerätefamilie | Unterstützte Modelle & Serien | Bluetooth-Erkennung / GATT |
|---|---|---|---|
| **MPPT-Solarladeregler** | `sc_pro` | ECTIVE SC 20 Pro, SC 30 Pro, **SC 40 Pro** *(live getestet)*, SC 60 Pro | Name: `ChargePro*`, Service: `ffe0` / Service-Data `180a`, Char: `ffe1` |
| **Duo-MPPT-Solarladeregler** | `dsc_pro` | ECTIVE DSC 20 Pro, DSC 30 Pro, DSC 40 Pro, DSC 60 Pro | Name: `DSC*` / `ChargePro*`, Service: `ffe0`, Char: `ffe1` |
| **Wechselrichter & USV** | `inverter_pro` | ECTIVE **CSI 20/30 PA PRO**, **SI 20/30 PA PRO** *(nur Modelle mit integriertem Bluetooth!)* | Service: `0000e0ff-3c17-d293-8e48-14fe2e4da212`, Notify: `ffe2`, Write: `ffe1` |
| **Batteriemonitor** | `bmx` | ECTIVE BMX Basic & BMX Extended *(dynamische Slave-ID aus Gerätename)* | Name: `01-02-03-xxx`, Service: `af30` / `ffe0`, Char: `ffe1` |
| **B2B-Ladebooster** | `sbb_pro` | ECTIVE SBB 30 Pro, SBB 60 Pro | Mfg `ECTIVE` (`0x02`), Service: `fff0` / `ffe1`, Notify: `fff1`, Write: `fff2` |
| **Triple Charger** | `sbc` | ECTIVE SBC 50 (230V Landstrom + B2B + Solar MPPT) | Mfg `ECTIVE` (`0x07`), Service: `fff0` / `ffe1`, Notify: `fff1`, Write: `fff2` |
| **Klassische Laderegler** | `charge` | ECTIVE SC, DSC und BB Serie *(mit Bluetooth / BT-1 Dongle)* | Service: `18f0`, Char: `2af0` |
| **LFP-Batterien** | `lfp` | ECTIVE LFP Lithium-Eisenphosphat-Akkus | Name: `LFP*` / `ECTIVE*`, Service: `ffe0`, Char: `ffe1` |
| **JBD BMS Batterien** | `jbd` | ECTIVE Lithium-Akkus mit JBD BMS | Service: `ff00`, Notify: `ff01`, Write: `ff02` (`0xDD` / `0x77`) |
| **LC Lithium-/Natrium-Akkus** | `lc` | ECTIVE LC, LT, Slim, Underseat & Sodium-Ion Batterien | Mfg-ID `0x0310` / `0x0302` oder Service `ffe1`, Char `ffe2` (Modbus `0xD2`) |

> **Hinweis zu CSI-Wechselrichtern:** Nur die **PA PRO**-Reihe (z. B. *CSI 20 PA PRO*, *CSI 30 PA PRO*) besitzt ein integriertes Bluetooth-Modul. Klassische *CSI PRO (Gen. 2)*-Modelle ohne „PA“ haben lediglich einen kabelgebundenen RJ12-Anschluss für die Fernbedienung *RC PRO* und kein Bluetooth.

---

## Funktionsumfang & Entitäten

### 1. Sensoren (`sensor`)
- **Batterie-Telemetrie**:
  - Ladezustand (SOC in `%`), Spannung (`V`), Lade-/Entladestrom (`A`), Leistung (`W`)
  - Restkapazität (`Ah`), Nennkapazität (`Ah`), Ladezyklen, Restlaufzeit (`min`)
  - Batterie- und Reglertemperatur (`°C`)
  - Einzelzellspannungen (Zelle 1..16 in `mV`), Zelldrift (`ΔV`), Min-/Max-Zellspannung
- **Solar & MPPT**:
  - Solarmodul-Spannung (`V`), Solarstrom (`A`), Solar-Ladeleistung (`W`)
  - Maximalleistung heute (`W`), Tagesertrag & Gesamtertrag (`Wh` / `kWh`, **Energy-Dashboard-kompatibel**)
  - Ladestatus (`no_charge`, `open_charge`, `mppt_charge`, `equalizing_charge`, `boost_charge`, `float_charge`, `current_limit`)
- **Starterbatterie (DSC Pro)**:
  - Starterbatterie-Spannung (`V`), Strom (`A`), Leistung (`W`)
- **Wechselrichter 230V (Inverter PA Pro)**:
  - AC Ausgangsspannung (`V`), Ausgangsstrom (`A`), Ausgangsleistung (`W`)
  - AC Landstrom-Spannung (`V`), Eingangsstrom (`A`), Netzfrequenz (`Hz`), Betriebsmodus
- **Triple Charger (SBC 50)**:
  - Landstrom (230V AC), Lichtmaschine (B2B) und Solar (MPPT) inkl. Quellenstatus
- **Lastausgang (DC Load)**:
  - Lastspannung (`V`), Laststrom (`A`), Lastleistung (`W`), Tagesverbrauch (`Wh`)

### 2. Binärsensoren (`binary_sensor`)
- **Betrieb & Status**: DC Lastausgang, Wechselrichter 230V aktiv, Power-Assist aktiv, Starterbatterie-Ladung, Zündung (D+), 230V Landstrom anliegend, Solar-/Lichtmaschineneingang aktiv, Laden/Entladen aktiv, Batterieheizung aktiv, Lade-/Entlade-MOSFET-Status
- **Alarme & Diagnose**: Sammelalarm (`problem`), 12 einzelne Diagnose-Alarmbits (SC Pro), BMS-Schutzabschaltungen

### 3. Schalter (`switch`)
- **Inverter PA Pro**: Wechselrichter 230V EIN/AUS (Modbus Register `40030`)
- **SBC 50**: Nachtmodus (Flüsterbetrieb) & Erhaltungsladung Starterbatterie
- **JBD & LC Batterien**: Lade-MOSFET & Entlade-MOSFET separat schaltbar

### 4. Konfiguration & Steuerung (`number`, `select`, `button`)
- **SC Pro / DSC Pro**: Ausgleichs-, Stark- (Boost) und Erhaltungsladespannung (Float), Tiefentladeschutz, Alarmspannungen, Ladezeiten, Temperaturkompensation, Lichtsteuerung (automatische 12V/24V/36V/48V-Skalierung), Batterietyp-Auswahl, *Einstellungen neu einlesen* & *Werkseinstellungen zurücksetzen*
- **Inverter PA Pro**: AC Landstrombegrenzung (`1..16 A`), Batteriekapazität, Ladespannungsgrenzen, Lichtmaschinen-Ladestrom `%`, Batterietyp
- **BMX Batteriemonitor**: Nennkapazität, obere/untere Spannungswarnung, Voll-Spannung, Restkapazitätsalarm, Displaybeleuchtungsdauer
- **SBB Pro / SBC 50**: Ladestrombegrenzung (`5..60 A`) & Batterietyp

---

## Installation

### Option 1: Über HACS (Empfohlen)
1. Öffne **HACS** in Home Assistant.
2. Klicke oben rechts auf das Menü (`⋮`) → **Benutzerdefinierte Repositories**.
3. Füge die URL dieses GitHub-Repositories hinzu und wähle als Kategorie **Integration**.
4. Suche in HACS nach **ECTIVE connECTIVE**, klicke auf **Herunterladen** und starte Home Assistant neu.

### Option 2: Manuelle Installation
1. Kopiere den Ordner `custom_components/ective_connective` in das Verzeichnis `<config>/custom_components/ective_connective` deiner Home Assistant Installation.
2. Starte Home Assistant neu.

---

## Einrichtung & Tipps

1. **Automatische Erkennung:** Sobald ein ECTIVE-Gerät in Bluetooth-Reichweite ist (direkt oder über einen ESPHome Bluetooth Proxy), erscheint es unter **Einstellungen → Geräte & Dienste**.
2. **Gerätefamilie prüfen / anpassen:** Da manche Geräte (z. B. SC Pro, DSC Pro und LFP-Batterien) dieselbe Bluetooth-Service-UUID (`ffe0`) nutzen, kannst du die erkannte **Gerätefamilie** sowohl direkt im Bestätigungsdialog als auch jederzeit nachträglich unter **Einstellungen → Geräte & Dienste → ECTIVE connECTIVE → Konfigurieren** anpassen.
3. **Manuelles Hinzufügen:** Über **Integration hinzufügen → ECTIVE connECTIVE** lässt sich jedes gefundene Gerät auswählen oder per Bluetooth-MAC-Adresse manuell hinzufügen.
4. **ESPHome Bluetooth Proxy:** Stelle sicher, dass beim ESPHome Bluetooth Proxy `active: true` gesetzt ist, damit sowohl aktive GATT-Verbindungen als auch Scan-Responses (`local_name`) zuverlässig weitergeleitet werden:
   ```yaml
   bluetooth_proxy:
     active: true
   ```

---

## Entwicklung & Tests

Die Protokoll-Parser, Checksummen, Geräteerkennung und Entitätsdefinitionen werden durch Unit-Tests abgedeckt:

```bash
python -m unittest discover -s tests -v
```

Feedback, Logs (Bluetooth Advertisement Daten) und Pull Requests für weitere ECTIVE-Modelle sind jederzeit willkommen!

---

## Hinweis

Dies ist ein unabhängiges Open-Source-Community-Projekt und steht in keiner offiziellen Verbindung zur Marke ECTIVE oder der batterium GmbH. Alle genannten Produktnamen und Marken gehören den jeweiligen Rechteinhabern.
