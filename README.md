# SmartTherm for Home Assistant

SmartTherm is an independent, experimental Home Assistant integration for OCSTAT thermostats. Select **Cloud** for temperature monitoring or **DEMO** for a simulated thermostat. Cloud communicates with the vendor over verified HTTPS. The project is distributed as a custom Marketplace/HACS repository.

| Feature | Cloud | DEMO |
| --- | --- | --- |
| Room temperature | Measured value when the source is verified | Fixed simulated temperature |
| Target, mode, heating request | Type 22 reads the selected thermostat's base-status response or explicit fields in its device-list record. Supported complete 01/02 JSON states retain their existing reader. | Simulated |
| Thermostat controls | Optional on supported type 22 thermostats. Manual, Schedule, Off and temperature adjustments in 0.5 °C steps. | Set temperature, Heat, Off and Auto |
| Temperature history | Home Assistant Recorder stores the room sensor's readings | Home Assistant can record simulated readings separately |

<!-- ha-marketplace:exclude-start -->
## Installation

[![Open SmartTherm in Marketplace or HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=vulpee44-svg&repository=smarttherm-ha&category=integration)

Open the custom repository, enable pre-releases and select the desired release. After installation, go to **Settings → Devices & services → Add integration → SmartTherm (Experimental)**. Existing entries keep their identifiers on upgrade. [Installation, upgrades and troubleshooting](INSTALL.md) · [Repository](https://github.com/vulpee44-svg/smarttherm-ha) · [Versioned releases](https://github.com/vulpee44-svg/smarttherm-ha/releases)
<!-- ha-marketplace:exclude-end -->

## Connect a thermostat

1. Select **Cloud** and sign in to your SmartTherm account using a secure Home Assistant connection.
2. Select your thermostat from the vendor's online list. SmartTherm follows the vendor's pagination and matches the cloud device identifier each time it reads a measurement.
3. When prompted, refresh the official app and enter the **measured room temperature in °C**. Setup fetches another reading for the same device and checks it against your entry. For type 22 it also binds the confirmation to the display configuration.
4. Look for additional supported online thermostats under **Discovered**. Each uses the existing account. A device that relies on the list reader needs its own temperature confirmation.

For type 22, **Reported target temperature**, **Operating mode** and **Reported heating request** update on the normal polling cycle, usually about once per minute. Manual and scheduled setpoints have separate sources. Off has no reported target. A change made in the official app appears once the vendor reports it and Home Assistant completes its next poll.

### Enable controls for your thermostat

1. In a browser, open **Settings → Devices & services → Devices** and open your SmartTherm thermostat. Copy the 32 characters immediately following `/config/devices/device/` in its address.
2. Under **Settings → Devices & services → Integrations → SmartTherm (Experimental)**, choose **Configure** for the same Cloud entry. Paste your Home Assistant device ID into the empty field.
3. Select **Manual** on the thermostat or in the SmartTherm app. Enter the **target temperature** shown there in °C. Setup verifies a fresh reading for that thermostat. Switching to Manual on the thermostat takes effect immediately.
4. Open the thermostat device or add its climate entity to your dashboard. **Heat** selects Manual, **Auto** resumes the thermostat's schedule and **Off** turns heating off. The temperature control works in 0.5 °C steps. Adjusting the target in Auto creates a temporary override. Select your preferred mode after setup.

### Cum introduci ID-ul termostatului tău

1. În browser, deschide **Setări → Dispozitive și servicii → Dispozitive** și alege termostatul SmartTherm. Din bara de adrese copiază cele 32 de caractere imediat după `/config/devices/device/`.
2. Revino la **Integrări → SmartTherm (Experimental)**, apasă **Configurează** lângă termostatul Cloud ales și lipește ID-ul în câmpul gol.
3. Selectează **Manual** pe termostat sau în aplicația SmartTherm. Introdu **temperatura țintă** afișată în °C. Integrarea o compară cu o citire nouă. Trecerea pe Manual se aplică imediat pe termostat.
4. Pe pagina dispozitivului sau în cardul termostatului poți regla temperatura în trepte de **0,5 °C**. **Încălzire / Heat** activează Manual, **Automat / Auto** reia Programul, iar **Oprit / Off** oprește încălzirea. Dacă reglezi temperatura în Program, schimbarea este temporară. După configurare alege modul dorit.

The room sensor becomes unavailable when its reading cannot be verified. **Reconfigure** lets you confirm Celsius again while keeping its history. HTTP authentication rejection starts Home Assistant's reauthentication flow. A successful sign-in with the same account renews its configured thermostats. The integration stores the session token in Home Assistant. [Protocol evidence and limits](PROTOCOL.md) · [Privacy and transport](SECURITY.md)

## Development

Administrators can use **Developer tools → Actions → SmartTherm: Check thermostat status replies** for a configured type 22 thermostat. The action sends two individually identified read requests over the existing HTTPS session. Its result shows how many status replies matched their requests. Running this check leaves the thermostat settings untouched. [How to read the result](INSTALL.md#check-thermostat-status-replies)

The standalone test suite uses synthetic data, including an HTTPS server with an ephemeral test certificate. A separate suite exercises Home Assistant's config flow, entity registry, services and coordinator. [Test report and development checklist](TEST_REPORT.md) · [Changes](CHANGELOG.md) · [CI results](https://github.com/vulpee44-svg/smarttherm-ha/actions)

The supplied v0.1.0 prototype and subsequent releases remain identifiable by their Git tags. The MIT license covers original project code and documentation. Dependencies retain their own licenses. [Original provenance](docs/PROVENANCE.md) · [MIT license](LICENSE)
