# SmartTherm for Home Assistant

SmartTherm is an independent, experimental Home Assistant integration for OCSTAT thermostats. Select **Cloud** for temperature monitoring or **DEMO** for a simulated thermostat. Cloud communicates with the vendor over verified HTTPS. The project is distributed as a custom Marketplace/HACS repository.

| Feature | Cloud | DEMO |
| --- | --- | --- |
| Room temperature | Measured value when the source is verified | Fixed simulated temperature |
| Target, mode, heating request | Type 22 reads the selected thermostat's base-status response or explicit fields in its device-list record. Supported complete 01/02 JSON states retain their existing reader. | Simulated |
| Thermostat controls | Read-only | Set temperature, Heat, Off and Auto |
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

For type 22, **Reported target temperature**, **Operating mode** and **Reported heating request** update on the normal polling cycle, usually about once per minute. Manual and scheduled setpoints have separate sources. Off has no reported target. A change made in the official app appears once the vendor reports it and Home Assistant completes its next poll. The cloud integration registers sensors only.

The room sensor becomes unavailable when its reading cannot be verified. **Reconfigure** lets you confirm Celsius again while keeping its history. HTTP authentication rejection starts Home Assistant's reauthentication flow. A successful sign-in with the same account renews its configured thermostats. The integration stores the session token in Home Assistant. [Protocol evidence and limits](PROTOCOL.md) · [Privacy and transport](SECURITY.md)

## Development

Administrators can use **Developer tools → Actions → SmartTherm: Check thermostat status replies** for a configured type 22 thermostat. The action sends two individually identified read requests over the existing HTTPS session. Its result shows how many status replies matched their requests. Running this check leaves the thermostat settings untouched. [How to read the result](INSTALL.md#check-thermostat-status-replies)

The standalone test suite uses synthetic data, including an HTTPS server with an ephemeral test certificate. A separate suite exercises Home Assistant's config flow, entity registry, services and coordinator. [Test report and development checklist](TEST_REPORT.md) · [Changes](CHANGELOG.md) · [CI results](https://github.com/vulpee44-svg/smarttherm-ha/actions)

The supplied v0.1.0 prototype and subsequent releases remain identifiable by their Git tags. The MIT license covers original project code and documentation. Dependencies retain their own licenses. [Original provenance](docs/PROVENANCE.md) · [MIT license](LICENSE)
