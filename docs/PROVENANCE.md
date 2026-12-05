# Source provenance and publication review

Reviewed 2026-12-05.

- Supplied archive: `SmartTherm_HA_v0.1.0.zip` (18 UTF-8 text files).
- Archive SHA-256: `1a46a7f94c3f4e0f2e95d81eac04932ed1b947eed87dc92c8266368eb44475f7`.
- Original Python integration files and `tests/test_smarttherm.py` are unchanged. Manifest changes: alpha version, documentation URL, issue tracker and public GitHub codeowner. Added HACS metadata, MIT license, installation documentation, CI and a generic icon.
- The original README and test report are preserved under `docs/original/` as historical source material, not proof of the current run. Referenced APK analysis archives were not available for independent review here. No APK, vendor implementation, binary dependency or firmware is included.
- Manual inspection covered every original file. A pattern scan checked the publication tree for credential formats, private-key blocks, personal email addresses, IP/MAC addresses, local user paths, and sensitive file names. No real secrets or personal identifiers were found. Test emails use `example.invalid`; tokens, passwords, account IDs and device IDs in tests are explicit synthetic fixtures. Public project URLs and the GitHub codeowner are intentional publishing metadata.
- Demo controls stay local. Cloud calls remain restricted to HTTPS authentication and read endpoints. No real account, thermostat, credentials or heating commands were used for this review.
- This review does not certify security or compatibility. No Home Assistant/HAOS installation, real cloud login, live protocol response or thermostat control was tested. No minimum compatible Home Assistant version is asserted in `hacs.json`.

MIT was selected for the supplied original project. The archive contained no third-party source files or conflicting license notices. The license does not purport to license a vendor's APK, firmware, service or trademarks.
