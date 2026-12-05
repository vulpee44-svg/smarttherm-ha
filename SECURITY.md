# Security and privacy

SmartTherm Cloud authenticates directly to the configured vendor HTTPS origin with certificate validation enabled. Requests reject redirects. The only permitted routes are login, device listing and status. Response bodies are size-limited. Protocol errors and reconnect diagnostics exclude account values, raw messages and credentials.

Enter credentials only through a secure connection to your own Home Assistant instance. The integration retains the session token, account ID, device ID, user-chosen device name and, where needed, a display-configuration digest in its config entry. The password is used at sign-in and discarded. Home Assistant configuration and backups may contain the token. Limit access to them. The type and numeric room field may appear locally during setup to help verify a sensor. Keep those screens private if they identify a household.

The published tree contains synthetic tests and the project's original MIT-licensed work. The vendor application, firmware, proprietary reports and household captures are excluded. The tests generate temporary certificates at runtime. The cloud client has no thermostat write API. The DEMO climate service changes only simulation memory.

To report a sensitive issue, use the repository's private vulnerability reporting option if available. A public issue can include the integration version, the general error category and a minimal synthetic example. Keep tokens, account and device identifiers, names, private network information, real readings and unredacted diagnostic exports out of public reports.
