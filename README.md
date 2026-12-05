# SmartTherm HA — v0.1.0-alpha

Experimental Home Assistant custom integration. **Start with DEMO. No real heating commands exist in this release.** This is an independent project, with no claimed endorsement by Home Assistant or OCSTAT.

| Mode | What it does | Validation |
| --- | --- | --- |
| DEMO (default) | Local thermostat simulation, three sensors and two binary sensors | Model/API unit tests with synthetic data; Home Assistant installation not tested |
| Cloud — experimental read-only | Explicit HTTPS login, device listing and status reads | Mock responses only; live HTTPS, authentication, thermostat models and status formats unverified |

Cloud mode registers sensors only. The climate entity and its Heat/Off/Auto and temperature controls are registered only in DEMO; they never send thermostat settings. Demo room temperature is fixed at 18.5 °C, Auto is a simulated label, and state resets after reload/restart.

<!-- ha-marketplace:exclude-start -->
## Install this alpha

[![Open SmartTherm in Marketplace or HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=vulpee44-svg&repository=smarttherm-ha&category=integration)

Repository: **https://github.com/vulpee44-svg/smarttherm-ha**

This repository is distributed by custom link; it has not been submitted to or accepted into the default catalog. Metadata and layout follow the current publishing documentation; installation and runtime compatibility are not yet verified.

### Marketplace (Home Assistant 2026.11 and later)

1. Make a Home Assistant backup. Open **Settings → Marketplace → Add from link**.
2. Enter the repository URL above. Select **Integration** if asked, then **Add**. A GitHub connection in Home Assistant is required; connecting GitHub in ChatGPT does not connect it in Home Assistant.
3. This release is marked **pre-release**. On the repository's Marketplace device page, enable its disabled **Pre-release** entity, then turn on the switch. Open the repository and select **Install another version** if needed; explicitly choose **v0.1.0-alpha**.
4. Install and follow any restart instruction. Under **Settings → Devices & services → Add integration**, choose **SmartTherm (Experimental)**, then **DEMO**. On a first install Marketplace may open setup immediately.

### HACS (older Home Assistant installations)

Open **HACS → three-dot menu → Custom repositories**, add the same URL with type **Integration**, and open the repository. Enable pre-releases/beta versions in its available-version controls and select **v0.1.0-alpha**. Install, restart Home Assistant as requested, then add **SmartTherm (Experimental)** and select **DEMO**. Older Home Assistant compatibility is untested.

### Manual fallback

Download the source ZIP from the **v0.1.0-alpha** GitHub release. Copy only `custom_components/smarttherm` to `/config/custom_components/smarttherm` (some editors show `/homeassistant` for the configuration directory). Restart Home Assistant and add the integration in DEMO mode. Do not copy the repository root over your configuration directory.
<!-- ha-marketplace:exclude-end -->

## Experimental cloud behavior and privacy

Cloud mode must be selected explicitly. It permits only `login`, `getDeviceListNew` and `getDeviceStatus`, using HTTPS with certificate validation, no redirects and no HTTP fallback. Unsupported proprietary frames fail closed. No live server request was made while preparing this release, and no credentials are needed for DEMO or tests.

The integration does not save the password. A successful cloud setup saves the account ID, device ID and token in Home Assistant's config entry and backups. Protect those files. Authentication refresh and automatic reauthentication are not implemented. Device listing is limited to the first page of 12 online devices using the inherited app filter. Reported heating demand is not physical confirmation that a boiler is firing.

## Verified checks and limits

The supplied **20 offline unit tests passed** on Windows with Python **3.12.14** and aiohttp **3.14.5** on 2026-12-05. Python syntax compilation also passed. Tests cover synthetic model conversion, demo changes and mocked cloud responses, including rejected write endpoints and redirects. They do not import the running Home Assistant platforms, install into HAOS or validate any real thermostat, network API or heating system.

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m compileall -q custom_components tests
```

[TEST_RESULTS.txt](TEST_RESULTS.txt) records the current local run. GitHub Actions runs offline tests, hassfest and HACS metadata validation; see the actual [Actions results](https://github.com/vulpee44-svg/smarttherm-ha/actions) before relying on them. A metadata check is not a runtime compatibility test.

## Source and license

All original Python integration code and the supplied test file are preserved byte-for-byte from `SmartTherm_HA_v0.1.0.zip`. Changes for publication are metadata, documentation, CI and a generic project icon. [Provenance and review](docs/PROVENANCE.md) includes the archive hash and privacy review. The [original Romanian README](docs/original/README.md) and its historical test report are archived as supplied; their APK research claims were not independently repeated for this release. Use this README for current installation instructions.

MIT license applies to this original project code and documentation; no APK, firmware, vendor code, account exports or personal device captures are distributed. Dependencies retain their own licenses. SmartTherm and OCSTAT names identify the subject of this independent experiment.

## Publishing references checked on 2026-12-05

- [Current integration publishing guide](https://contributors.home-assistant.io/marketplace/guides/integrations/)
- [Repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/) and [hacs.json](https://contributors.home-assistant.io/marketplace/reference/hacs-json/)
- [Validation checks](https://contributors.home-assistant.io/marketplace/reference/validation/)
- [Release and pre-release behavior](https://contributors.home-assistant.io/marketplace/guides/releases/)
- [Marketplace custom repositories](https://www.home-assistant.io/integrations/marketplace/#custom-repositories) and [repository links](https://contributors.home-assistant.io/marketplace/guides/catalog/#the-link-to-your-repository)
