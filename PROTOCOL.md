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

The supported ASCII envelope starts with `##`, followed by two hexadecimal digits for total length, one message-type character and the remaining payload. The total must be between 5 and 255 printable ASCII characters. `FrameReader.feed()` buffers an incomplete tail and returns complete frames in order. `finish()` checks for truncation and resets an incomplete envelope when a stream ends. Shape diagnostics expose a length or count. Only the type 22 base-status layout below has a settings decoder.

The reports identify other message families, a persistent push channel and a keepalive exchange. A secure push transport, variant-specific payload meanings, reconnect authentication and readback are unverified. The integration opens no persistent vendor TCP session. The backoff implemented here applies to HTTPS reads only.

## Type 22 reported settings

The Android device-list screen routes type 22 to its dedicated heat-control activity and fragment. That screen refreshes status and dispatches the returned text to the mobile message decoder. The matching base-status broadcast is applied only when its device identifier equals that of the selected thermostat. It updates the reported work mode, current target, scheduled target, heating request and display flags together.

The integration recognizes one 60-character ASCII `L` base-status envelope for a previously confirmed, online type 22. It checks the complete cloud ID and total length. The manual and schedule fields in this envelope each encode half degrees, while the room measurement continues to come from the separate device-list field. A set Fahrenheit bit withholds the frame target. Earlier confirmations of a two-digit Celsius display byte also work when unrelated bits change. Other flag formats still require an exact confirmed signature.

One poll reads the identified device list and then its status. A valid matching base frame supplies the settings. Other unrecognized message families can fall back to explicit fields in the fresh list row. A malformed recognized base frame or conflicting identity contributes no settings. Each snapshot supplies its own mode and corresponding target. Missing demand stays unknown. Only explicit demand values zero and one are interpreted.

The type 22 screen uses the manual setpoint in Manual, the scheduled setpoint in Schedule, and represents Off with a fixed dial graphic. The integration publishes no target in Off. Reported temporary manual, all-day, holiday and boost combinations have separate mode values. For enrolled thermostats, the controller accepts targets from 5 to 35 °C in half-degree steps and checks the reported device outcome. Supported mode changes are Manual, Schedule and Off. The thermostat owns the schedule table. [Related public client field definitions](https://github.com/j-f-d/esi-controls-async/blob/main/src/esi_controls_async/esi_async.py)

## Checking whether status replies match their requests

The type 22 app can pass a four-character message identifier when requesting status. Its base-frame receiver extracts the last four characters of the 60-character reply as the return identifier. The on-demand diagnostic selects two different identifiers from the app's range and compares each response only with the request that produced it. It checks the full selected device ID, Celsius display, recognized mode, demand and usable temperature fields. It accepts a valid Off frame without an active target. It exposes counts and whether the identifiers repeated. The credentials, raw frames and identifiers stay out of the result.

The mobile app checks acknowledgements separately after sending a control operation. Adjusting the target while in Schedule requests a temporary override, and changing mode can carry a remembered setpoint. Reading two matching identifiers alone establishes neither the hardware control limits nor acknowledgement of a write.
