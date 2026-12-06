# Install SmartTherm

## Marketplace or HACS

1. Make a Home Assistant backup. Connect GitHub in Marketplace or HACS if prompted.
2. Open the custom repository link, or use **Settings → Marketplace → Add from link**. In standalone HACS use **Custom repositories**, enter the repository URL and select **Integration**. [Open SmartTherm in your instance](https://my.home-assistant.io/redirect/hacs_repository/?owner=vulpee44-svg&repository=smarttherm-ha&category=integration) · [Repository URL](https://github.com/vulpee44-svg/smarttherm-ha)
3. Enable pre-releases. In native Marketplace, enable the repository device's **Pre-release** entity if disabled, then turn on the switch. Use the version selector to choose a published tag. Match the displayed version to the public release page. [Published versions](https://github.com/vulpee44-svg/smarttherm-ha/releases)
4. Install and follow any Home Assistant restart prompt at a suitable time. A Core restart temporarily interrupts automations. For an existing installation, keep the current SmartTherm config entry to preserve its entity IDs and history.
5. For a first installation, open **Settings → Devices & services → Add integration → SmartTherm (Experimental)**. Select **DEMO** for the local simulation or **Cloud** to monitor your thermostat. Use HTTPS for the browser connection before entering your account credentials.

To enable controls on a verified type 22 Cloud entry, copy the local device ID and confirm the Manual setpoint in the entry's **Configure** dialog. Instructions are available in [English](README.md#enable-controls-for-your-thermostat) and [română](README.md#cum-introduci-id-ul-termostatului-tău). Each thermostat requires separate enrollment.

Native Marketplace and standalone HACS have separate interfaces. This project uses the custom repository distribution route. [Home Assistant integration publishing guide](https://contributors.home-assistant.io/marketplace/guides/integrations/) · [Required repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/) · [HACS integration requirements](https://www.hacs.xyz/docs/publish/integration/)

## Manual installation and rollback

Extract the versioned source archive. Copy its `custom_components/smarttherm` directory to the directory of the same name under the Home Assistant configuration directory. Restart Core once, then add or reload the integration. Preserve the existing config entry when upgrading. Core loads custom integration Python during startup. Reloading the browser refreshes the dashboard only.

To roll back, choose the previous tag in Marketplace/HACS, or restore its component directory from the matching release, and restart Core. Restore the backup if configuration also needs to be recovered. The previous type 22 release is available here. [v0.1.2-alpha](https://github.com/vulpee44-svg/smarttherm-ha/releases/tag/v0.1.2-alpha)

## Configuration and troubleshooting

| What Home Assistant shows | What to check |
| --- | --- |
| Empty device list | Refresh the official app and check that the thermostat is listed online in the same account. The integration uses the vendor's online filter. Devices that the vendor omits cannot be imported from this list. |
| Another thermostat in **Discovered** | Select it to verify its sensors. The existing account supplies the session. A list-based sensor requires a fresh Celsius comparison for this device. A reload of the account's first active entry repeats discovery. |
| **Room temperature** is unavailable | Check the official app, the **Reported online** entity and the SmartTherm error in **Settings → System → Logs**. A failed cloud read also makes Reported online unavailable. Only an explicit offline value sets it to off. |
| Display settings changed | Open the entry menu and choose **Reconfigure**. Refresh the official app, then enter the measured room value in °C. A matching fresh reading updates the confirmation without replacing the entry. |
| Sign-in requested | Open the existing entry's reauthentication prompt through a secure Home Assistant connection. Use the original account. The integration replaces the session for entries tied to that account. |
| Only two entities on type 22 | Check the installed version and complete any requested Core restart. Starting in 0.1.4-alpha the existing type 22 entry gains three read-only entities for target temperature, operating mode and reported heating request. |
| The target is blank | Off has no reported target. Unavailable, malformed, out-of-range or unit-conflicting data also leaves the target unknown. Open the mode and target entity details to see which cloud source supplied them. |
| History graph is empty | Open the room sensor's history and check Recorder availability, exclusions and retention. New history starts when Recorder receives measurements. Unavailable intervals can appear as gaps. |
| Heating controls appear | The DEMO climate entity operates the simulation. A Cloud climate entity operates the thermostat explicitly enrolled under **Configure**. Open the device to see which entity you are using. |
| Unconfirmed command | Check the current setting on your thermostat. Open the Cloud entry's **Configure → Check an unconfirmed command** to verify its state with two reads. |
| Disable controls | Choose **Configure → Disable controls**. Monitoring continues. This setting does not change the thermostat's current operating mode. |

Use the room sensor in a native Sensor or History Graph card. Entity IDs are assigned by the local Home Assistant instance. The last known value is available in History even when there is no current verified reading, subject to Recorder retention. [Home Assistant History Graph](https://www.home-assistant.io/dashboards/history-graph/)

## Check thermostat status replies

In **Developer tools → Actions**, select **SmartTherm: Check thermostat status replies**, choose the Cloud entry for the type 22 thermostat and perform the action once. The normal polling cycle continues independently.

| Result | Meaning |
| --- | --- |
| `requests_sent` | Number of tagged HTTPS status reads attempted. A completed check attempts two. |
| `valid_status_replies` | Number of supported Celsius status frames from the selected device with a readable reference and usable settings. |
| `matching_request_ids` | Number that carried the reference sent with that particular read. Two matches show request correlation on this read path. |
| `repeated_reply_id` | True when both valid frames returned the same reference. A blank value means fewer than two valid frames were received. |
| `transport_errors` | Number of status reads that encountered a transport failure. |

These are read requests. No heating command is transmitted or acknowledged during the check.
