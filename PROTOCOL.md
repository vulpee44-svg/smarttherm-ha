# SmartTherm protocol evidence

## Sources and scope

Two independent research archives were compared against the original integration and a passive inspection of the supplied Android package. The first archive contained eight reports and indexes, the second contained three. The application package contains three DEX files with 22,393 class definitions and 25,921,724 bytes in total. The package digest matched the supplied SHA-256. The independent reports are source evidence for the mobile app. Their general examples have a separate status from observations on a thermostat.

| Question | Evidence and implementation |
| --- | --- |
| What lists the account's thermostats? | The first report catalogs several discovery APIs. The second traces the app's device-list screen to `getDeviceListNew`. The client follows that route with the online filter, starting at page 1 with 12 rows per page. |
| What does status return? | The first report inferred a normalized thermostat object. The callback traced by the second report also passes status text to the mobile push dispatcher. A previously observed type 22 returned an opaque `##` status frame. The integration accepts a complete supported JSON status or separately validates a room reading from the list. |
| Which type belongs to the tested thermostat? | One authorized Cloud setup reported type 22. Passive inspection of the Android constants verified distinct values for variants 01, 02, 03, 04 and 22. Type 22 does not establish a retail model or a command mapping. |
| Which field represents room temperature? | The reports distinguish `inside_temparature` from mode-dependent `current_temprature` and scheduled `autoTemp`. For one type 22 the fresh list reading in tenths agreed with the independently displayed room temperature in °C. The app screenshot serves only as a past observation. |
| Does local Wi-Fi discovery establish a thermostat API? | Prior research identified an HF-LPT230 network module. Module discovery and configuration screens identify the network hardware. They supply no verified local thermostat reading or heating command. |

## HTTPS and freshness

The client uses form-encoded HTTPS POST to three allowlisted vendor endpoints. Login sends the account email and password. A supported login response contains a user ID and a token. Device-list and status requests send the account ID and token. Device status is requested for the selected cloud ID. No MAC, private address or serial is used as the ID.

The online device list is read until a short or empty page. Repeated identifiers, oversized pages, malformed entries, an interrupted request, or the 128-page bound abort enumeration with an error. Each poll uses a fresh response for the selected ID. The vendor's timestamp and maximum cache age are unverified. A successful request alone cannot establish when the thermostat measured a temperature. Temporary transport failure retries with exponential backoff from 60 seconds to 15 minutes. A successful read resets the delay.

For list types 01, 02 and 22, setup checks the numeric room field against an independently entered app reading in °C. Type 22 also requires explicit online status and binds the reading to a digest of the display flags. An explicit incompatible unit, a changed signature, or an invalid measurement prevents a current reading. For a complete supported 01/02 JSON status, the existing conservative decoder selects the target field by mode. Physical coverage for those complete status variants remains unverified. Heating request reflects a thermostat report. Burner operation requires independent evidence.

## Frame handling

The supported ASCII envelope starts with `##`, followed by two hexadecimal digits for total length, one message-type character and the remaining payload. The total must be between 5 and 255 printable ASCII characters. `FrameReader.feed()` buffers an incomplete tail and returns complete frames in order. `finish()` checks for truncation and resets an incomplete envelope when a stream ends. Shape diagnostics expose a length or count. Unsupported message types stay opaque. No heater status or temperatures are derived from offsets in these frames.

The reports identify other message families, a persistent push channel and a keepalive exchange. A secure push transport, variant-specific payload meanings, reconnect authentication and readback are unverified. The integration opens no persistent vendor TCP session. The backoff implemented here applies to HTTPS reads only.

The TH-family mode table places Off at 4 and Manual at 5. Some schedule branches use six periods and encode temperatures differently from the room measurement. Applicability to type 22, physical temperature limits, Boost duration, Holiday dates, weekly schedule semantics and confirmation of writes remain open. No vendor write endpoint is present in the client's allowlist. [Related public client field definitions](https://github.com/j-f-d/esi-controls-async/blob/main/src/esi_controls_async/esi_async.py)
