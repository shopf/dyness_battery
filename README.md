# Dyness Battery – Home Assistant Integration

[![Marketplace Custom Repository](https://img.shields.io/badge/Marketplace-Custom-orange.svg)](https://www.home-assistant.io/integrations/marketplace)
[![GitHub Release](https://img.shields.io/github/release/shopf/dyness_battery.svg)](https://github.com/shopf/dyness_battery/releases)
[![HA Version](https://img.shields.io/badge/Home%20Assistant-2023.1%2B-blue.svg)](https://www.home-assistant.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Eine Community-Integration für Home Assistant für **Dyness Batteriespeicher** über die Dyness Cloud API.

> **Hinweis:** Standard ist der Cloud-Mode über die Dyness Open API (Internet erforderlich). Optional gibt es den Local Mode (Beta), der zwingend einen lokalen DNS-Rewrite voraussetzt.\
> **Note:** The default is Cloud Mode via the Dyness Open API (internet required). An optional Local Mode (Beta) is available and requires a local DNS rewrite.

---

## 🇩🇪 Deutsch

### Unterstützte Geräte

| Gerät | Status |
|-------|--------|
| Dyness AquaVolt D2.5-LAC / D3.6-LAC | ✅ Getestet |
| Dyness Cygni 10.0HS | ✅ Getestet |
| Dyness DL5.0C | ✅ Getestet |
| Dyness DL5.0F | ✅ Getestet |
| Dyness Junior Box | ✅ Getestet + Steuerung möglich |
| Dyness Powerbox G2 / Pro | ✅ Getestet |
| Dyness PowerBrick / Plus / PRO / SC | ✅ Getestet |
| Dyness PowerDepot G2 / H5B | ✅ Getestet |
| Dyness PowerHaus | ✅ Getestet |
| Dyness Stack100 | ✅ Getestet |
| Dyness Tower Pro TP7 / TP11 / TP15 / TP19 | ✅ Getestet |
| Dyness Tower T14 / T17 | ✅ Getestet |
| Andere Dyness-Modelle mit WiFi-Dongle | ⚠️ Nicht getestet – Feedback willkommen |

> Die Integration erkennt das Gerät automatisch über die API und registriert nur die Sensoren, die für das jeweilige Gerät verfügbar sind.

---

### Verfügbare Sensoren

#### Pack-Ebene (Haupt-Device)

Die folgenden Sensoren sind für **alle Geräte** verfügbar:

| Sensor | Einheit |
|--------|---------|
| Ladestand (SOC) | % |
| Leistung | W |
| Strom | A |
| Batteriestatus (Charging / Discharging / Standby) | – |
| Letzte Aktualisierung | Zeitstempel |
| Verbindungsstatus | Online / Offline |
| Betriebsstatus | – |
| Firmware-Version | – |

Weitere Sensoren werden automatisch aktiviert, sofern das Gerät die Daten liefert:

| Sensor | Einheit | Junior Box | Tower T14/T17/TP | DL5.0C / Stack100 / PowerBox Pro | PowerDepot G2 / H5B | PowerHaus | Powerbox G2 | PowerBrick / PRO | PowerBrick SC / Plus | AquaVolt D2.5-LAC / D3.6-LAC |
|--------|---------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Pack-Spannung | V | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Batteriezustand (SOH) | % | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – | ✅ |
| Temperatur | °C | – | – | – | – | – | ✅ | – | – | ✅ |
| Temperatur Max | °C | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Temperatur Min | °C | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| MOSFET-Temperatur | °C | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| BMS-Temperatur Max | °C | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| BMS-Temperatur Min | °C | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Zellspannung Max | V | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Zellspannung Min | V | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Zellspannungsdifferenz | mV | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Zelle 01–16 (Einzelspannungen) | V | – | – | – | – ³ | – | – | ✅ ² | ✅ ² | – |
| Nutzbare Kapazität | kWh | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Verbleibende Energie | kWh | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Ladezyklen | – | – | ✅ | ✅ | ✅ | ✅ | – | ✅ | ✅ | – |
| Heute geladen | kWh | ✅ | – | ✅ | – | – | – | – | – | ✅ |
| Heute entladen | kWh | ✅ | – | ✅ | – | – | – | – | – | ✅ |
| Gesamt geladen | kWh | ✅ | ✅ | ✅ | – | – | – | – | – | ✅ |
| Gesamt entladen | kWh | ✅ | – | ✅ | – | – | – | – | – | ✅ |
| Balancing-Status | – | ✅ | – | ✅ | – | – | – | – | – | – |
| Alarmstatus | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – | – |
| Ladespannungsgrenze | V | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | – |
| Entladespannungsgrenze | V | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | – |
| Max. Ladestrom | A | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | ✅ |
| Max. Entladestrom | A | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | ✅ |

> ² Einzelne Zellspannungen (Zelle 01–16) sind standardmäßig **deaktiviert** und können in HA unter Einstellungen → Geräte & Dienste → Dyness Battery → Gerät → Entitäten aktiviert werden.

> ³ PowerDepot G2 / H5B: Einzelzellspannungen (Zelle 01–16) sind auf Modul-Ebene (Sub-Module Devices) verfügbar — nicht auf Pack-Ebene.

#### Modul-Ebene (Sub-Module Devices)

Geräte mit mehreren Modulen (DL5.0C, Stack100, PowerBox Pro, Tower T14, Tower Pro TP7/TP11/TP15/TP19) erstellen automatisch ein eigenes Device pro Modul:

| Sensor | Einheit | DL5.0C / Stack100 / PowerBox Pro / PowerDepot | Tower T14/T17 / TP |
|--------|---------|:---:|:---:|
| Ladestand Modul (SOC) | % | ✅ | – ¹ |
| Batteriezustand Modul (SOH) | % | ✅ | – ¹ |
| Modul-Spannung | V | ✅ | – ¹ |
| Modul-Strom | A | ✅ | – ¹ |
| Ladezyklen Modul | – | ✅ | – ¹ |
| Zellspannung Max | V | ✅ | ✅ |
| Zellspannung Min | V | ✅ | ✅ |
| Zellspannungsdifferenz | mV | ✅ | ✅ |
| Zelltemperatur 1 | °C | ✅ | ✅ |
| Zelltemperatur 2 | °C | ✅ | ✅ |
| Zelle 01–16 (DL5.0C / Stack100 / PowerBox Pro) | V | ✅ ² | – |
| Zelle 01–30 (Tower T14/T17 / TP7/TP11/TP15/TP19) | V | – | ✅ ² |

> ¹ Tower T14/T17 / TP: SOC, SOH, Spannung, Strom und Zyklen sind nur auf Systemebene (Haupt-Device) verfügbar — die API liefert diese Werte nicht pro Modul.

> ² Einzelne Zellspannungen sind standardmäßig **deaktiviert** und können in HA unter Einstellungen → Geräte & Dienste → Dyness Battery → Gerät → Entitäten aktiviert werden.

---

### Voraussetzungen

1. Dyness Batterie ist bereits in der **Dyness App** eingerichtet und online

### Schritt 1: API-Zugangsdaten im Dyness Portal erstellen

1. Öffne **Dyness Benutzer Smart Monitoring** [https://ems.dyness.com/login](https://ems.dyness.com/login)
2. Melde dich mit deinem Dyness-Konto an (dasselbe wie in der App)
3. Wähle im Menü links **Entwicklerzentrum** → **API-Verwaltung**
4. Klicke auf **API Key erstellen**
5. Notiere **App ID** und **App Secret** – das Secret wird nur einmal angezeigt!

### Installation

#### Über den Marketplace (Home Assistant 2026.11 oder neuer, empfohlen)

[![Repository im Home Assistant Marketplace öffnen.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=shopf&repository=dyness_battery&category=integration)

Der Button öffnet deine Home-Assistant-Instanz und bietet an, dieses Repository hinzuzufügen. Alternativ von Hand:

1. **Einstellungen → Marketplace** öffnen
2. Oben rechts **Über Link hinzufügen** wählen
3. `https://github.com/shopf/dyness_battery` einfügen
4. **Dyness Battery** installieren
5. Home Assistant neu starten, falls der Marketplace dazu auffordert
6. **Einstellungen → Geräte & Dienste → Integration hinzufügen** → „Dyness Battery“ suchen

> ℹ️ Zum Hinzufügen eigener Repositories braucht der Marketplace ein verbundenes GitHub-Konto. Die Anmeldung läuft über einen Code, den du auf GitHub bestätigst.

##### Ältere Home-Assistant-Versionen (bis 2026.10): HACS

- **HACS → Integrationen → ⋮ → Benutzerdefinierte Repositories**
- Repository-URL einfügen, Kategorie **Integration**, installieren
- Home Assistant neu starten

#### Manuelle Installation

1. Lade die ZIP von [Releases](https://github.com/shopf/dyness_battery/releases) herunter
2. Entpacke und kopiere `custom_components/dyness_battery/` nach `config/custom_components/`
3. Home Assistant neu starten

### Konfiguration

1. **Einstellungen** → **Geräte & Dienste** → **Integration hinzufügen**
2. Nach **Dyness Battery** suchen
3. Nur **API ID** und **API Secret** eintragen — das Gerät wird automatisch erkannt

> **Mehrere Batterien:** Bei mehreren Batterien auf einem Account einfach die Integration erneut hinzufügen — dieselben API-Zugangsdaten, das zweite Gerät wird separat erkannt.

### Local Mode (Beta)

Im Local Mode sendet der Dyness WiFi-Logger seine Daten direkt an Home Assistant statt an die Dyness Cloud.

| Modus | Datenweg |
|-------|----------|
| Cloud-Mode (Standard) | Logger → Dyness Cloud → Home Assistant |
| Local Mode (Beta) | Logger → Home Assistant |

> ⚠️ **Zwingende Voraussetzung:** ein lokaler DNS-Server mit DNS-Rewrites (z. B. Pi-hole, AdGuard Home, Unbound oder Dnsmasq). Ohne DNS-Rewrite funktioniert der Local Mode nicht.

**Einrichtung**

1. Im lokalen DNS-Server **beide** Domains auf die IP-Adresse von Home Assistant umleiten: `logger.dyness.com` und `cloud.raymoniot.com`
2. Sicherstellen, dass der Logger Home Assistant auf TCP-Port `5005` erreicht
3. In den Optionen der Integration **Lokale Auslesung der Batterie (Beta)** aktivieren
4. Falls sich der Logger nicht verbindet, den Logger neu starten

**Gut zu wissen**

- Solange die Umleitung aktiv ist, erhält die Dyness Cloud keine Daten vom Logger. Die Dyness App wird nicht aktualisiert.
- API ID und API Secret werden weiterhin benötigt (Einrichtung und statische Gerätedaten).
- Ohne lokale Daten greift die Integration auf die Cloud API zurück. Bei aktiver Umleitung sind die Cloud-Werte veraltet.
- Es werden nur Verbindungen aus privaten Netzen angenommen. Eine Authentifizierung gibt es nicht.

**Testen:** `python3 tools/dyness_local_test.py` prüft DNS-Umleitung und Verbindung. Feedback ist willkommen.

### API Rate Limit & Scan-Intervall

| Module | Intervall |
|--------|-----------|
| 1–2 | 5 Minuten |
| 3–4 | 10 Minuten |
| 5+ | 15 Minuten |

### Bekannte Einschränkungen

- **Nur Monitoring (außer Junior Box)** – Steuerung (Basis-Einstellungen, Zeitfenster) ist nur für die Junior Box umgesetzt, bei allen anderen Geräten ist nur Monitoring möglich
- **Internetabhängig** – Im Cloud-Mode zwingend. Eine lokale Verbindung gibt es nur im Local Mode (Beta) mit DNS-Rewrite

### Neues Modell hinzufügen

Du hast ein anderes Dyness-Modell und möchtest es hinzufügen lassen? Erstelle ein [Issue](https://github.com/shopf/dyness_battery/issues) mit der Ausgabe des API-Testscripts `tools/dyness_test.py`.

---

## 🇬🇧 English

### Supported Devices

| Device | Status |
|--------|--------|
| Dyness AquaVolt D2.5-LAC / D3.6-LAC | ✅ Tested |
| Dyness Cygni 10.0HS | ✅ Tested |
| Dyness DL5.0C | ✅ Tested |
| Dyness DL5.0F | ✅ Tested |
| Dyness Junior Box | ✅ Tested + controllable |
| Dyness Powerbox G2 / Pro | ✅ Tested |
| Dyness PowerBrick / Plus / PRO / SC | ✅ Tested |
| Dyness PowerDepot G2 / H5B | ✅ Tested |
| Dyness PowerHaus | ✅ Tested |
| Dyness Stack100 | ✅ Tested |
| Dyness Tower Pro TP7 / TP11 / TP15 / TP19 | ✅ Tested |
| Dyness Tower T14 / T17 | ✅ Tested |
| Other Dyness models with WiFi dongle | ⚠️ Not tested – feedback welcome |

> The integration automatically detects the device via the API and only registers sensors available for that specific device.

---

### Available Sensors

#### Pack Level (Main Device)

Available for **all devices**:

| Sensor | Unit |
|--------|------|
| State of Charge (SOC) | % |
| Power | W |
| Current | A |
| Battery Status (Charging / Discharging / Standby) | – |
| Last Update | Timestamp |
| Communication Status | Online / Offline |
| Work Status | – |
| Firmware Version | – |

Additional sensors enabled automatically if provided by the device:

| Sensor | Unit | Junior Box | Tower T14/T17/TP | DL5.0C / Stack100 / PowerBox Pro | PowerDepot G2 / H5B | PowerHaus | Powerbox G2 | PowerBrick / PRO | PowerBrick SC / Plus | AquaVolt D2.5-LAC / D3.6-LAC |
|--------|------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| Pack Voltage | V | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| State of Health (SOH) | % | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – | ✅ |
| Temperature | °C | – | – | – | – | – | ✅ | – | – | ✅ |
| Temperature Max | °C | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Temperature Min | °C | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| MOSFET Temperature | °C | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| BMS Temperature Max | °C | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| BMS Temperature Min | °C | ✅ | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Cell Voltage Max | V | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Cell Voltage Min | V | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Cell Voltage Spread | mV | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – |
| Cell 01–16 (individual voltages) | V | – | – | – | – ³ | – | – | ✅ ² | ✅ ² | – |
| Usable Capacity | kWh | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Energy Remaining | kWh | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Cycle Count | – | – | ✅ | ✅ | ✅ | ✅ | – | ✅ | ✅ | – |
| Energy Charged Today | kWh | ✅ | – | ✅ | – | – | – | – | – | ✅ |
| Energy Discharged Today | kWh | ✅ | – | ✅ | – | – | – | – | – | ✅ |
| Energy Charged Total | kWh | ✅ | ✅ | ✅ | – | – | – | – | – | ✅ |
| Energy Discharged Total | kWh | ✅ | – | ✅ | – | – | – | – | – | ✅ |
| Balancing Status | – | ✅ | – | ✅ | – | – | – | – | – | – |
| Alarm Status | – | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | – | – |
| Charge Voltage Limit | V | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | – |
| Discharge Voltage Limit | V | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | – |
| Max Charge Current | A | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | ✅ |
| Max Discharge Current | A | – | – | ✅ | ✅ | – | ✅ | ✅ | ✅ | ✅ |

> ² Individual cell voltages (Cell 01–16) are **disabled by default** and can be enabled in HA under Settings → Devices & Services → Dyness Battery → Device → Entities.

> ³ PowerDepot G2 / H5B: Individual cell voltages (Cell 01–16) are available at module level (Sub-Module Devices) — not at pack level.

#### Module Level (Sub-Module Devices)

Devices with multiple modules (DL5.0C, Stack100, PowerBox Pro, Tower T14, Tower Pro TP7/TP11/TP15/TP19) automatically create a separate device per module:

| Sensor | Unit | DL5.0C / Stack100 / PowerBox Pro / PowerDepot | Tower T14/T17 / TP |
|--------|------|:---:|:---:|
| Module SOC | % | ✅ | – ¹ |
| Module SOH | % | ✅ | – ¹ |
| Module Voltage | V | ✅ | – ¹ |
| Module Current | A | ✅ | – ¹ |
| Module Cycle Count | – | ✅ | – ¹ |
| Cell Voltage Max | V | ✅ | ✅ |
| Cell Voltage Min | V | ✅ | ✅ |
| Cell Voltage Spread | mV | ✅ | ✅ |
| Cell Temperature 1 | °C | ✅ | ✅ |
| Cell Temperature 2 | °C | ✅ | ✅ |
| Cell 01–16 (DL5.0C / Stack100 / PowerBox Pro) | V | ✅ ² | – |
| Cell 01–30 (Tower T14/T17 / TP7/TP11/TP15/TP19) | V | – | ✅ ² |

> ¹ Tower T14/T17 / TP: SOC, SOH, Voltage, Current and Cycle Count are only available at system level (main device) — the API does not provide these values per module.

> ² Individual cell voltages are **disabled by default** and can be enabled in HA under Settings → Devices & Services → Dyness Battery → Device → Entities.

---

### Prerequisites

1. Your Dyness battery is already set up in the **Dyness App** and online

### Step 1: Create API Credentials in the Dyness Portal

1. Open **Dyness User Smart Monitoring** [https://ems.dyness.com/login](https://ems.dyness.com/login)
2. Log in with your Dyness account (same as the app)
3. Select **Developer Center** → **API Management** from the left menu
4. Click **Create API Key**
5. Note down **App ID** and **App Secret** – the secret is only shown once!

### Installation

#### Via the Marketplace (Home Assistant 2026.11 or newer, recommended)

[![Open this repository in the Home Assistant Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=shopf&repository=dyness_battery&category=integration)

The button opens your Home Assistant instance and offers to add this repository. Or do it by hand:

1. Open **Settings → Marketplace**
2. At the top right, choose **Add from link**
3. Paste `https://github.com/shopf/dyness_battery`
4. Install **Dyness Battery**
5. Restart Home Assistant if the Marketplace asks for it
6. **Settings → Devices & Services → Add Integration** → search for "Dyness Battery"

> ℹ️ To add your own repository, the Marketplace needs a connected GitHub account. Sign-in works through a code that you confirm on GitHub.

##### Older Home Assistant versions (up to 2026.10): HACS

- **HACS → Integrations → ⋮ → Custom repositories**
- Paste the repository URL, category **Integration**, install
- Restart Home Assistant

#### Manual Installation

1. Download the ZIP from [Releases](https://github.com/shopf/dyness_battery/releases)
2. Extract and copy `custom_components/dyness_battery/` to `config/custom_components/`
3. Restart Home Assistant

### Configuration

1. **Settings** → **Devices & Services** → **Add Integration**
2. Search for **Dyness Battery**
3. Enter only your **API ID** and **API Secret** — the device is discovered automatically

> **Multiple batteries:** Simply add the integration again with the same credentials to set up additional batteries on the same account.

### Local Mode (Beta)

In Local Mode the Dyness WiFi logger sends its data directly to Home Assistant instead of the Dyness Cloud.

| Mode | Data path |
|------|-----------|
| Cloud Mode (default) | Logger → Dyness Cloud → Home Assistant |
| Local Mode (Beta) | Logger → Home Assistant |

> ⚠️ **Mandatory requirement:** a local DNS server with DNS rewrites (e.g. Pi-hole, AdGuard Home, Unbound or Dnsmasq). Local Mode does not work without a DNS rewrite.

**Setup**

1. In your local DNS server, rewrite **both** domains to the IP address of Home Assistant: `logger.dyness.com` and `cloud.raymoniot.com`
2. Make sure the logger can reach Home Assistant on TCP port `5005`
3. Enable **Local Battery Polling (Beta)** in the integration options
4. Restart the logger if it does not connect

**Good to know**

- While the redirect is active, the Dyness Cloud receives no data from the logger. The Dyness app will not update.
- API ID and API Secret are still required (setup and static device data).
- Without local data the integration falls back to the Cloud API. Cloud values are outdated while the redirect is active.
- Only connections from private networks are accepted. There is no authentication.

**Testing:** `python3 tools/dyness_local_test.py` checks the DNS rewrite and the connection. Feedback is welcome.

### API Rate Limit & Scan Interval

| Modules | Interval |
|---------|----------|
| 1–2 | 5 minutes |
| 3–4 | 10 minutes |
| 5+ | 15 minutes |

### Known Limitations

- **Monitoring only (except Junior Box)** – Control (base settings, time windows) is only implemented for the Junior Box; all other devices are monitoring only
- **Cloud dependent** – Always in Cloud Mode. A local connection is only available in Local Mode (Beta) with a DNS rewrite

### Adding a New Model

Open an [Issue](https://github.com/shopf/dyness_battery/issues) with the output of the API test script `tools/dyness_test.py`.

---

## Technical Details

Uses the **Dyness Open API v1.1** (plus selected v2 endpoints) with HmacSHA1 authentication.

Endpoints used:
- `POST /v1/device/storage/list` – Auto-discover device SN and work status
- `POST /v1/device/bindSn` – Bind device to API key
- `POST /v1/device/realTime/data` – Real-time BMS data (every 5 min)
- `POST /v1/device/getLastPowerDataBySn` – Current power data (every 5 min)
- `POST /v1/station/info` – Station info (battery capacity)
- `POST /v1/device/household/storage/detail` – Device details (firmware, status)
- `POST /v1/device/getLastRunningDataBySn` – Runtime data (firmware version)
- `POST /v2/GetRealTimeDataBySN` – Battery status, SOC/SOH and current limits (supplementary source for several models)
- `POST /v2/SetBaseSetting`, `POST /v2/SetWorkModeSetting` – Junior Box control (base settings, work schedule)

---

## Community & Support

| | |
|---|---|
| 💬 **Questions & Ideas** | [GitHub Discussions](https://github.com/shopf/dyness_battery/discussions) |
| 🐛 **Bug Reports** | [GitHub Issues](https://github.com/shopf/dyness_battery/issues) |
| 🔌 **New Device** | Open an Issue with your `dyness_test.py` output |

---

## Languages

| Language | Code | Status |
|----------|------|--------|
| German | `de` | ✅ Complete |
| English | `en` | ✅ Complete |
| French | `fr` | ✅ Complete |
| Spanish | `es` | ✅ Complete |
| Portuguese | `pt` | ✅ Complete |

Want a new language or spotted a small translation error? Just open a [Discussion](https://github.com/shopf/dyness_battery/discussions) or submit a Pull Request directly – contributions are very welcome!

---

## License

MIT License – see [LICENSE](LICENSE)
