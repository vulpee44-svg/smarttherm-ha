# SmartTherm HA — v0.1.2-alpha

Experimental Home Assistant custom integration. **Start with DEMO. No real heating commands exist in this release.** This is an independent project, with no claimed endorsement by Home Assistant or OCSTAT.

| Mode | What it does | Validation |
| --- | --- | --- |
| DEMO (default) | Local thermostat simulation, three sensors and two binary sensors | DEMO installation and discovery verified with v0.1.0-alpha on one Home Assistant instance |
| Cloud — experimental read-only | HTTPS login, device listing and status reads | Login and discovery verified on one account with v0.1.0-alpha. The new device-list reading requires a match with the SmartTherm app during setup. |

Cloud mode registers sensors only. The climate entity and its Heat/Off/Auto and temperature controls are registered only in DEMO; they never send thermostat settings. Demo room temperature is fixed at 18.5 °C, Auto is a simulated label, and state resets after reload/restart.

<!-- ha-marketplace:exclude-start -->
## Install this alpha

[![Open SmartTherm in Marketplace or HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=vulpee44-svg&repository=smarttherm-ha&category=integration)

Repository: **https://github.com/vulpee44-svg/smarttherm-ha**

This repository is distributed by custom link. The initial alpha was installed through Marketplace on one Home Assistant instance. Other installations and thermostat models require separate verification.

### Marketplace (Home Assistant 2026.11 and later)

1. Make a Home Assistant backup. Open **Settings → Marketplace → Add from link**.
2. Enter the repository URL above. Select **Integration** if asked, then **Add**. A GitHub connection in Home Assistant is required; connecting GitHub in ChatGPT does not connect it in Home Assistant.
3. This release is marked **pre-release**. On the repository's Marketplace device page, enable its disabled **Pre-release** entity, then turn on the switch. Open the repository and select **Install another version** if needed. Choose **v0.1.2-alpha**.
4. Install and follow any restart instruction. Under **Settings → Devices & services → Add integration**, choose **SmartTherm (Experimental)**, then **DEMO**. On a first install Marketplace may open setup immediately.

### HACS (older Home Assistant installations)

Open **HACS → three-dot menu → Custom repositories**, add the same URL with type **Integration**, and open the repository. Enable pre-releases/beta versions in its available-version controls and select **v0.1.2-alpha**. Install, restart Home Assistant as requested, then add **SmartTherm (Experimental)** and select **DEMO**. Older Home Assistant compatibility is untested.

### Manual fallback

Download the source ZIP from the **v0.1.2-alpha** GitHub release. Copy only `custom_components/smarttherm` to `/config/custom_components/smarttherm` (some editors show `/homeassistant` for the configuration directory). Restart Home Assistant and add the integration in DEMO mode.
<!-- ha-marketplace:exclude-end -->

## Experimental cloud behavior and privacy

Cloud mode must be selected explicitly. It permits only `login`, `getDeviceListNew` and `getDeviceStatus` over verified HTTPS. Redirects are disabled.

Select **Add hub → Cloud**, sign in and choose the thermostat. A supported complete status response uses the original decoder. When the status format is opaque, setup can also read the selected thermostat's `inside_temparature` field from the online device list. This field is expressed in tenths. The source requires a supported thermostat type (01, 02 or 22), a valid measurement and a Celsius reading independently matched against the app. Enter the **measured room temperature** displayed in the SmartTherm app. Home Assistant fetches the list again and enables the source only on an exact match.

A type 22 thermostat returned a proprietary `##` status frame and a separate numeric room measurement in the device list. The measurement matched the Celsius value shown in the SmartTherm app. For this device type, setup also binds the confirmation to the display flags. A change to those flags makes the sensor unavailable until a new comparison with the app.

The device-list source exposes **Room temperature** and **Reported online**. Each refresh matches the selected ID and device type. If the device disappears from the first page, the entities become unavailable. A missing measurement, a conflicting unit or an unrecognized status frame is never converted into a temperature. Setup can show the status structure and selected measurement fields locally to diagnose an unsupported format. Account details and raw messages are excluded from that summary.

The integration does not save the password. A successful cloud setup saves the account ID, device ID and token in Home Assistant's config entry and backups. Protect those files. Authentication refresh and automatic reauthentication are not implemented. Device listing is limited to the first page of 12 online devices using the inherited app filter. Reported heating demand is not physical confirmation that a boiler is firing.

## Verified checks and limits

Offline tests cover model conversion, DEMO changes, HTTPS restrictions, device identity, units, unavailable readings, independent device-list refreshes and redaction of the setup summary. The tests use synthetic data.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m compileall -q custom_components tests
```

[TEST_RESULTS.txt](TEST_RESULTS.txt) records the original v0.1.0-alpha run. GitHub Actions runs the current tests, hassfest and HACS metadata validation. [Actions results](https://github.com/vulpee44-svg/smarttherm-ha/actions)

## Source and license

The [v0.1.0-alpha release](https://github.com/vulpee44-svg/smarttherm-ha/releases/tag/v0.1.0-alpha) preserves the supplied Python sources. The original archive hash and privacy review are in [Provenance and review](docs/PROVENANCE.md). The independently implemented device-list reader also draws on published field definitions in a related client. [Field definitions](https://github.com/j-f-d/esi-controls-async/blob/main/src/esi_controls_async/esi_async.py) and [temperature conversion](https://github.com/j-f-d/esi-controls-async/blob/main/src/esi_controls_async/esi_device.py)

MIT license applies to this original project code and documentation; no APK, firmware, vendor code, account exports or personal device captures are distributed. Dependencies retain their own licenses. SmartTherm and OCSTAT names identify the subject of this independent experiment.

## Publishing references checked on 2026-12-05

- [Current integration publishing guide](https://contributors.home-assistant.io/marketplace/guides/integrations/)
- [Repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/) and [hacs.json](https://contributors.home-assistant.io/marketplace/reference/hacs-json/)
- [Validation checks](https://contributors.home-assistant.io/marketplace/reference/validation/)
- [Release and pre-release behavior](https://contributors.home-assistant.io/marketplace/guides/releases/)
- [Marketplace custom repositories](https://www.home-assistant.io/integrations/marketplace/#custom-repositories) and [repository links](https://contributors.home-assistant.io/marketplace/guides/catalog/#the-link-to-your-repository)
