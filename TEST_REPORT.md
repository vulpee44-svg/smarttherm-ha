# Test report and development checklist

## Optional thermostat controls in 0.1.6-alpha

The standalone suite passed 82 tests using synthetic devices. It covers changing modes and targets, refusing writes after loss of the device binding, lock and stale-state checks, and confirmation after a command. The Home Assistant suite also exercises manual device ID entry, rejection of a different thermostat, confirmation of the Manual setpoint and disabling controls.

## Status replies in 0.1.5-alpha

The v0.1.4-alpha baseline passed 60 standalone tests. The updated suite passed 67 locally on CPython 3.12.14. Seven synthetic cases cover two matching identifiers, a repeated reference, one match, unusable or foreign frames, transport failure, eligibility and authentication rejection. The native suite includes the read-only action plus increasing and decreasing the DEMO target and selecting each of its three modes. Per-revision results are available from the workflow. [Validation runs](https://github.com/vulpee44-svg/smarttherm-ha/actions)

## Type 22 settings in 0.1.4-alpha

The 0.1.3-alpha baseline passed 50 standalone tests before this change. The new suite passed 60 on CPython 3.12.14, including ten new synthetic cases for type 22 settings. They cover the matched base frame, manual versus scheduled targets, Off, boost overlays, rejection of foreign or malformed status, Fahrenheit, missing demand, a partial status outage and previously confirmed display flags. The six-test native suite includes a simulated device changing from Manual through Schedule to Off. Native execution and repository validation are reported per revision. [Validation runs](https://github.com/vulpee44-svg/smarttherm-ha/actions)

The Android package was inspected offline. The dedicated type 22 screen, its base-status receiver and the state decoder were traced. The package, implementation and private household observations are excluded from this repository.

## Results on 2026-12-05

| Build and scope | Result | Environment or evidence |
| --- | --- | --- |
| Original supplied v0.1.0 archive | 20 passed | Existing tests rerun before changes |
| Published v0.1.2-alpha baseline | 34 passed | Pristine public checkout, rerun before changes |
| 0.1.3-alpha unit and HTTPS integration suite | 50 passed | CPython 3.12.14, aiohttp 3.14.5 and trustme 1.2.1. An isolated server exercised real TLS sockets with fictional credentials. |
| Candidate Python compilation and diff whitespace | Passed | Component and test files |
| Public vendor HTTPS handshake | Hostname and certificate verified, TLS 1.2 | Unauthenticated handshake from the development workstation on 2026-12-05. No account data or application request was sent. |
| Native Home Assistant integration suite | 5 passed | Ubuntu with Home Assistant Core 2026.10.4. The standalone 50-test result excludes these five tests. |
| Repository validation | hassfest and HACS passed | The same revision also passed the 50-test suite on Ubuntu and compiled successfully. |

The unit and transport suite covers later pages, duplicate and malformed rows, interrupted enumeration, independent refreshes, identity, Celsius guards and invalid measurements. Frame tests exercise every split of a synthetic sequence, byte-by-byte delivery, maximum length, invalid hex, truncation, cleanup and opaque types. TLS tests cover a valid certificate, a rejected certificate before application data is received, and a redirect that is never followed. [GitHub validation runs](https://github.com/vulpee44-svg/smarttherm-ha/actions)

The native suite exercised DEMO services, the Cloud entity registry, app-based reconfirmation, account isolation during reauthentication, retry delays and discovery of a second synthetic device. The first runner attempt stopped in test-fixture setup. After enabling asynchronous fixture handling, all five tests executed and passed. [Completed four-job validation for the tested code](https://github.com/vulpee44-svg/smarttherm-ha/actions/runs/47578409469)

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python -m compileall -q custom_components tests
```

In a separate Linux environment with Python 3.14:

```sh
python -m pip install -r requirements-ha-test.txt
python -m pytest -q tests/ha
```

## Hardware and distribution evidence

An earlier released integration was installed through custom Marketplace on one Home Assistant instance. The DEMO entity appeared. An authorized HTTPS login and enumeration succeeded on one account. Under v0.1.2-alpha the room sensor from a type 22 matched the Celsius room reading reported by the user in the official app. A later check showed unavailable entities and a generic secure-read/validation error on that installation. These observations represent different times. They establish neither continuous availability nor support for another retail model. Synthetic tests in this report send no commands to physical hardware.

The supplied Android package and both named research archives were inspected privately. Their differing status interpretations and the limits of version and model identification are documented separately. [Protocol evidence](PROTOCOL.md) · [Original prototype audit](docs/PROVENANCE.md)

## Development checklist

- [x] Compare both research archives, verify the supplied package digest and audit the original prototype.
- [x] Retain the native custom integration, original MIT license, Marketplace/HACS metadata and versioned public history.
- [x] Add complete online pagination, per-device stable identity, Celsius confirmation and fresh HTTPS polling.
- [x] Add reauthentication, discovery for additional supported online thermostats, reconfirmation and bounded retries.
- [x] Add a buffered envelope decoder and tests for connection boundaries. Check the release tree for household information and credentials before publication.
- [ ] Establish whether a vendor measurement timestamp or offline inventory exists and measure actual token expiry behavior.
- [ ] Identify the exact thermostat model and validate additional frame layouts and firmware fields against independent read-only evidence.
- [x] Trace type 22 reported setpoint, mode, heat request and boost indicators to the dedicated app screen and cover the read path using synthetic data.
- [ ] Validate physical control limits, command acknowledgements and schedule editing. Obtain separate approval before any hardware write test.
- [ ] Establish secure push transport before building a live push client. A Wi-Fi module discovery response establishes only the presence of the module.
