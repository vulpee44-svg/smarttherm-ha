# Changelog

## 0.1.6-alpha

- Add optional type 22 Cloud controls for Manual, Schedule, Off and setpoint adjustment. Existing entries continue monitoring until the owner enrolls their thermostat.
- Add English and Romanian setup instructions. Each owner enters their own local Home Assistant device ID and verifies the Manual setpoint. Home Assistant checks the selected device and cloud entry before accepting commands.
- Check both the device acknowledgement and fresh reported state after a command. An uncertain result is surfaced to the user and can be checked in the entry options.

## 0.1.5-alpha

- Add an on-demand, read-only status check for configured type 22 thermostats. Compare two distinct HTTPS request identifiers with validated status replies and report only aggregate results.
- Exercise temperature increase, decrease, Schedule, Manual and Off through the native DEMO climate services. Cloud continues to expose read-only sensors.

## 0.1.4-alpha

- Add read-only type 22 target temperature, operating mode and reported heating demand to the existing device.
- Read the matched base-status frame or the selected online device's explicit list fields. Keep manual and scheduled targets distinct and leave Off without a setpoint.
- Keep previously confirmed Celsius readings available across unrelated changes to a recognized display byte. Preserve independent confirmation for opaque display flags.
- Add English and Romanian mode labels and tests for polling after mode changes. Physical thermostat services remain outside this release.

## 0.1.3-alpha

- Discover supported online devices across the vendor's paginated list. Additional thermostats can use the existing account and retain their own Celsius confirmation.
- Renew an expired session through Home Assistant reauthentication. Reconfirm a list reading in the same entry when the display configuration changes. Existing entity IDs remain stable.
- Retry transient HTTPS reads with bounded exponential backoff and report distinct validation failures.
- Validate partial and concatenated ASCII frame envelopes while keeping unknown payloads opaque.
- Update DEMO temperature attributes for newer Home Assistant climate entities. Add synthetic HTTPS and native Home Assistant tests, installation instructions and protocol evidence.

## 0.1.2-alpha

Added guarded type 22 room-temperature monitoring from the device list after comparison with the official app. The list source exposes room temperature and reported online status. [Release](https://github.com/vulpee44-svg/smarttherm-ha/releases/tag/v0.1.2-alpha)

## 0.1.1-alpha

Added structural status diagnostics and guarded room-temperature readings for supported device lists. [Release](https://github.com/vulpee44-svg/smarttherm-ha/releases/tag/v0.1.1-alpha)

## 0.1.0-alpha

Published the supplied prototype with a simulated climate entity, experimental HTTPS read-only cloud access, Marketplace/HACS metadata and MIT licensing for original project code. [Release](https://github.com/vulpee44-svg/smarttherm-ha/releases/tag/v0.1.0-alpha)
