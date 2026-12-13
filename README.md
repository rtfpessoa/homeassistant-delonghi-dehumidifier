# DeLonghi Dehumidifier (API)

Use Home Assistant to check room humidity, adjust the humidity target and control a supported De’Longhi dehumidifier through the De’Longhi cloud. An internet connection and a De’Longhi account with access to the appliance are required.

[![Repository validation](https://github.com/rtfpessoa/homeassistant-delonghi-dehumidifier/actions/workflows/validate.yml/badge.svg)](https://github.com/rtfpessoa/homeassistant-delonghi-dehumidifier/actions/workflows/validate.yml)

[![HACS custom repository][hacsbadge]][hacs-custom]

## Installation

### HACS

Requires Home Assistant 2025.2.4 or newer and an installed, configured [HACS][hacs].
See the HACS instructions for [downloading][hacs-download] and [setting up][hacs-setup] HACS.

1. In Home Assistant, open **HACS** from the sidebar.
2. Open the three-dot menu in the top right and select **Custom repositories**.
3. Enter `https://github.com/rtfpessoa/homeassistant-delonghi-dehumidifier`, select
   **Integration** as the type, and select **Add**.
4. Find **DeLonghi Dehumidifier (API)** in HACS, open it, and select **Download**.
5. Restart Home Assistant.

Once installed, go to **Settings > Devices & services**, select **Add integration**,
and search for **DeLonghi Dehumidifier (API)**. You can also use My Home Assistant:

[![Add DeLonghi Dehumidifier (API)][add-integration-badge]][add-integration]

### Manual installation

1. Update Home Assistant to version 2025.2.4 or newer.
2. Clone this repository.
3. Copy the `custom_components/delonghi_dehumidifier_api` folder into your Home Assistant's `custom_components` folder.
4. Restart Home Assistant, then follow the configuration steps below.

The automated tests cover Home Assistant 2025.2.4 and 2026.10.3 with a mocked cloud API.

### Versions

Home Assistant shows the installed integration's manifest version on its page
under **Settings > Devices & services**. Without a published GitHub release,
HACS tracks the default branch and identifies updates by commit hash. Publishing
a GitHub release is a separate step from changing the manifest version. Branch
snapshots can share the same manifest version, so include the installed commit
hash when reporting an issue with a branch installation. See the
[release notes](RELEASE_NOTES.md) for upgrade precautions.

### Configuring

1. Add `DeLonghi Dehumidifier (API)` integration via UI.
2. Enter DeLonghi language, cloud email and password.
3. Select the intended device from the discovered IDs. Any matching Home
   Assistant device names are also shown. If there are several devices,
   privately verify which ID belongs to the intended appliance; cloud list
   order alone does not identify it. Do not continue if you cannot verify it.
4. Add another integration entry to use another device with the same account.

| Setup field | What to enter |
| --- | --- |
| De’Longhi account language | The language code used with the De’Longhi account, for example `en` (the default) or `de`. Home Assistant uses its own language for entity names. |
| Email and password | The credentials you use to sign in to the De’Longhi app that lists the appliance. |
| Device | Choose the identifier of the appliance you want this entry to control. The choices come from your signed-in account. |

To change account settings, open **Settings > Devices & services**, open the appliance entry menu and choose **Reconfigure**. **Configure** opens the same form. Enter the account language, email and current password for an account that can access the same appliance.

Each entry remains bound to its selected device. Changing credentials or the
account language requires that the same device is accessible to the new account.
Devices shared with an account may be read-only; a denied command is reported
without retrying it or switching devices. Discovery does not establish device
type or supported capabilities.

On upgrade, use each entry's Repairs issue to confirm its device, even if the
registry identifies only one. The selector shows known Home Assistant device
names and IDs, or discovers IDs from the account if no association is known.
Existing entries retain their registry device and entity identities when the
account still has access. Privately verify the ID and explicitly choose an
owner. Review the confirmation carefully:
Home Assistant may reassociate existing entities with that owner. Historical
associations are retained, and deleting an entry can trigger Home Assistant's
own cleanup of its entities. A device already bound to an entry cannot be
silently replaced; restore access or add a separate entry for another device.

If platform forwarding or cleanup fails or is interrupted, restart Home
Assistant before loading, repairing or adding the affected device again.
Entities left behind by a failed cleanup may be unavailable.

Before upgrading, persistently disable every entry of this integration, restart
Home Assistant, and verify that the entries remain disabled. Then retain a full
Home Assistant backup including the matching integration,
configuration, registries and ownership journal
(`.storage/delonghi_dehumidifier_api.claims`, if present). You can re-enable
the entries after taking this backup. Restore these components together.
An absent journal may mean a first upgrade, deletion, or an incomplete restore;
each device without its own matching claim requires confirmation, even when
another device has a claim. Missing, mismatched or corrupt claims block control
until recovery or restoration of a matching backup. A complete but stale backup
cannot be distinguished from current data: restoring it intentionally rolls
back the configuration.

Before downgrading, disable or unload all entries of this integration and stop
Home Assistant. While it is stopped, restore the matching pre-upgrade integration
and backup with its entries persistently disabled, including its journal if
present. Verify the entries remain disabled on the first startup after restoring,
then restart Home Assistant again and verify they are still disabled. Restoring
a backup can restore enabled entries, so disabling them before restoration is
not enough.
If the only backup has enabled entries, block De'Longhi/Ayla cloud access at the
network boundary throughout restoration and startup until the entries are
persistently disabled and verified after restart; otherwise, do not restore it.
Never run old integration code with the new multi-entry configuration:
older code ignores the binding and can command a different device if cloud
order changes. Even with a matching pre-upgrade backup, keep old entries
disabled or unloaded while the account has multiple devices. Run old code only
if the account is reliably restricted to the intended single device, or the old
code has been fixed and tested to pin that device. Checking the list order once
does not make subsequent commands safe. Changes made after the backup may need
separate recovery; do not silently overwrite history.

If you also have the `delonghi_dehumidifier_wifi` integration, it has a separate
Home Assistant entry. Adding this API integration does not automatically migrate
the WiFi entities or automations that reference them.

### Removing the integration

1. Open **Settings > Devices & services** and select **DeLonghi Dehumidifier (API)**.
2. Open the menu on the entry for the appliance you want to remove, then choose **Delete**. Check dashboards and automations that reference its entities. Each appliance has its own entry.
3. To uninstall the component, delete its remaining entries, remove the download in HACS (or delete `custom_components/delonghi_dehumidifier_api` for a manual install), then restart Home Assistant.

Deleting an entry removes its Home Assistant configuration. The appliance remains in your De’Longhi account. Keep the ownership journal with your backups. If you add the appliance again, follow the device selection and recovery steps above.

## Supported appliances

- Tasciugo AriaDry Multi (DDSX220WFA)

Requires account created in DeLonghi cloud.

## Limitations

- Capabilities are established only for the tested appliance, not every device
  the cloud account returns. Vendor behavior has not been verified for all
  shared devices or account combinations.

## Supported entities

This custom component creates following entities for the dehumidifier:

| Platform     | Description                                                                                                                      |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| `humidifier` | Dehumidifier entity with selectable modes `DEHUMIDIFY`, `DRY_CLOTHES`, and `PURIFIER`; `REAL_FEEL` on the tested DDSX220 firmware. |
| `sensor`     | Sensors for current relative humidity measured by dehumidifier.                                                                  |
| `sensor`     | Sensors for target humidity set in the dehumidifier.                                                                             |
| `sensor`     | Diagnostic sensor for the raw `current_speed` cloud value.                                                                       |
| `sensor`     | Sensors for filter status.                                                                                                       |
| `sensor`     | Sensors for room temperature.                                                                                                    |
| `sensor`     | Sensors for heat exchanger temperature.                                                                                          |
| `sensor`     | Diagnostic sensor for the cloud's raw mode value.                                                                                |
| `sensor`     | Sensors for dehumidifier status.                                                                                                 |
| `sensor`     | Sensors for eco mode.                                                                                                            |
| `sensor`     | Sensors for swing mode.                                                                                                          |
| `sensor`     | Sensors for filter change alarm.                                                                                                 |
| `sensor`     | Sensors for filter life.                                                                                                         |
| `binary_sensor` | Device alarm using observed alarm values.                                                                                      |
| `switch`     | Switch to enable eco mode.                                                                                                       |
| `switch`     | Switch to enable fan swing.                                                                                                      |
| `select`     | Selector (`1`, `2`, `3`) to adjust fan speed when in `PURIFIER` mode (unknown in other modes).                                    |

New registry entries for **Current speed (raw)** and **Cloud mode (raw)** are
initially disabled. To collect their values and history, open the dehumidifier
under **Settings > Devices & services > Devices**, show its disabled entities,
and enable the sensors you want in their entity settings. An upgrade preserves
the enabled or disabled setting of each existing sensor.

The **Current speed (raw)** diagnostic sensor reports the cloud's
`current_speed` number without a unit; its meaning and scale are not established.
It replaces the former **Current Speed** sensor, which labeled the number as m/s
without verification. The old entity and its settings and statistics remain, but it no
longer reports live values. Its m/s label does not establish the meaning of its
history. The new sensor has a separate history; update dashboards and
automations to use its new entity ID.

The **Cloud mode (raw)** diagnostic sensor shows the cloud's `device_mode`
value as a name. On the tested DDSX220, it can read `DEHUMIDIFY` while Real Feel
is active. The humidifier's mode selector shows the integration's best-effort
estimate instead.
Existing entity IDs and user-assigned names stay unchanged. For a new install,
Home Assistant generates the entity ID from the new label.

On a DDSX220 with firmware 1.0, the humidifier offers `REAL_FEEL` in its mode
selector. Selecting `DEHUMIDIFY` while Real Feel is reported sends the tested
exit request; otherwise the integration uses the ordinary mode command. Before
selecting `DEHUMIDIFY`, the integration reads fresh cloud data and rejects the
request if the identity or mode cannot be determined. Entering Real Feel and
exiting to Dehumidify have been observed on one such device. Transitions involving
Purifier have not been verified on the appliance.

The mode is a best-effort estimate based on the cloud's mode value and last
command echo, not a confirmed appliance state. The cloud may lag the appliance,
so check the appliance or De'Longhi app if the modes disagree. After a mode request,
Home Assistant may show an unknown mode while waiting for a matching cloud update.
After two minutes the integration requests another cloud update; a slow or failed
read can leave the mode unknown or unavailable longer. A Dehumidify request may
be rejected during the wait. A different ordinary mode reported by the cloud can
end the wait early; this too is only an estimate. Cloud data can remain stale even
after the wait. Changes from the app do not start this waiting period.

The **Request exit from Real Feel** button has been removed. Update automations
that pressed it to call `humidifier.set_mode` with `DEHUMIDIFY` on the humidifier;
the selector applies its own validation and may reject a request while waiting
for cloud data. Other models and firmware versions do not advertise Real Feel in
the selector. The existing direct `REAL_FEEL` action remains available;
its behavior on other devices and firmware versions has not been established.

The main dehumidifier control takes the device name. On upgrade its default
friendly name loses the former “Unit” suffix (“Gerät” in German). Existing
entity IDs, user-assigned names and automations targeting those IDs are preserved.
Templates that compare `friendly_name` may need updating. On new installations,
Home Assistant generates the main entity ID from the device name. The other
entities use names in Home Assistant’s system language.

For a DDSX220, the device alarm uses the API's `alarm_state`: integers `0` and
`4` are off, integer `3` is on, and other or missing values are unknown. The
value `4` was observed for about three minutes at a time while the appliance
defrosted its coil, which is normal operation. This mapping
is based on observations of one device: `3` was observed with a full tank and
with the tank removed. The sensor cannot distinguish these conditions, and
other causes for `3` have not been ruled out. Other or missing models report
unknown until their alarm values are understood.

While this alarm is active on a DDSX220 that is switched on, the cloud stops
reporting an ordinary status. The **Device Status** sensor then shows `ALARM` and
the humidifier stays `on`, which means switched on, not removing water. Use the
device alarm to detect that the appliance has stopped. An appliance that is
switched off still shows `off` during an alarm.

Eco and swing switches update from the cloud during polling. After the cloud
accepts a command, the switch initially shows the requested state; later updates
show the state reported by the cloud, which may lag the device and does not
confirm actuation.

After a Home Assistant control action, the integration requests a shared cloud
update about four seconds after the last action finishes. Rapid actions are
combined into one update. Cloud delays or a failed request can make values take
longer to change. Changes made outside Home Assistant are checked during normal
one-minute polling.

## Automation examples

Replace the example entity IDs with the ones on your appliance’s device page. Paste each example into the YAML editor for a separate automation.

### Lower the humidity target when the room gets damp

When the room humidity crosses 65%, set the target to 50% and turn on the dehumidifier. A shared account needs permission to control the appliance.

```yaml
alias: Dehumidify a damp room
triggers:
  - trigger: numeric_state
    entity_id: sensor.basement_current_humidity
    above: 65
actions:
  - action: humidifier.set_humidity
    target:
      entity_id: humidifier.basement
    data:
      humidity: 50
  - action: humidifier.turn_on
    target:
      entity_id: humidifier.basement
```

### Show a notification when the appliance reports an alarm

On a tested DDSX220, an active alarm has been observed when the tank is full or removed. Check the appliance to identify the cause.

```yaml
alias: Check the dehumidifier
triggers:
  - trigger: state
    entity_id: binary_sensor.basement_device_alarm
    from: "off"
    to: "on"
actions:
  - action: persistent_notification.create
    data:
      title: Dehumidifier alarm
      message: Check the dehumidifier and its water tank.
```

## Troubleshooting

If setup finds no devices, check that the appliance appears under the same account in the De’Longhi app. If Home Assistant requests reauthentication, enter the current account password. A cloud read that cannot connect is repeated once, and every read ends within 55 seconds, so entities can briefly lag before they become unavailable. If the cloud rejects an access token early, the integration requests a new one and repeats the read. Commands are never repeated automatically. For an unavailable device, first check that the appliance is online in the app and that Home Assistant can reach the internet. Follow any device ownership issue under **Settings > System > Repairs** before retrying control.

To investigate tank alarms, switch synchronization or operating modes, download
diagnostics from the integration's menu under **Settings > Devices & services**.
Take snapshots after the device has reported each condition, and describe what
you observed. Diagnostics include the raw `alarm_state`, `device_status` and
`filter_status` integers.

The first time one of those three properties has a value the integration does not
recognize, it logs a warning such as `Unrecognized DeLonghi alarm_state: 7`. The
warning also lists the other two values and the raw heat exchanger temperature in
tenths of a degree. Each value is logged once until the integration reloads. Text
from the cloud is never logged. If you see this warning, open an issue with the
message and what the appliance was doing at the time.

Allow time for the normal one-minute polling cycle after each change. The
integration includes selected numeric property values, acknowledgement status,
and Real Feel command comparisons from its last successful poll.
`cache_age_seconds` measures time since the request completed, while
`request_age_seconds` measures time since it started.
Home Assistant also includes system and integration information in the download.
For `device_mode`, only integer values from 0 to 255 are shown; other integer
values are indicated by `value_out_of_range` without showing the number.
For `activate_realfeel`, `matches_activation_command` compares the cached value
with this integration's existing activation command.
`matches_candidate_deactivation_command` compares it with a possible exit
command. Neither comparison exports the value, and a match alone does not
confirm the device's mode or the command's effect. A nonmatch does not prove
Real Feel is off.

Debug logging can be activated without going through setup process:

[![Logging service][ha-service-badge]][ha-service]

On entry page, paste following content:

```yaml
service: logger.set_level
data:
  custom_components.delonghi_dehumidifier_api: DEBUG
```

It is possible to activate debug logging on Home Assistent start. To do this, open Home Assistant's `configuration.yaml` file on your machine, and add following to `logger` configuration:

```yaml
logger:
  # Begging of lines to add
  logs:
    custom_components.delonghi_dehumidifier_api: debug
  # End of lines to add
```

Home Assistant needs to be restarted after this change.

Before sharing diagnostics or logs in an [issue](https://github.com/rtfpessoa/homeassistant-delonghi-dehumidifier/issues/new?assignees=&labels=&template=issue.md), inspect and redact them. Remove device identifiers, addresses, credentials, tokens and other private information. Include only excerpts relevant to the problem, not the full Home Assistant log.

The integration's diagnostics contain a limited selection of data, but Home Assistant may add system and integration details to the download. The integration's logging controls do not sanitize logs from Home Assistant or other components, including logs containing chained exceptions.

[![Home Assistant Logs][ha-logs-badge]][ha-logs]

## Home Assistant quality scale

Home Assistant displays **Custom** for integrations installed manually or through HACS. Platinum is a cumulative Core tier. Bronze covers setup and basic documentation, Silver adds reliability and testing, Gold adds features and a fuller user guide, and Platinum adds an asynchronous dependency, an injected HTTP session and strict typing. [Home Assistant quality scale](https://www.home-assistant.io/docs/quality_scale/) · [Rules by tier](https://contributors.home-assistant.io/core/quality-scale/rules/)

This repository tracks readiness in its [rule checklist](custom_components/delonghi_dehumidifier_api/quality_scale.yaml). To receive an official tier, the integration would need a suitable, publicly maintained typed protocol library released on PyPI, a Core integration and documentation contribution, and approval by the Core team. The cloud authentication path currently lives in this component. A maintainer preparing the library needs to establish permission to use the vendor application credentials and endpoints, or obtain supported credentials. [Library requirements](https://contributors.home-assistant.io/core/integrations/api-library/) · [How tiers are reviewed](https://contributors.home-assistant.io/core/quality-scale/)

## UI

Following Lovelace cards work well with this integration:

https://github.com/MiguelCosta/Dehumidifier_Comfee_Card

[add-integration]: https://my.home-assistant.io/redirect/config_flow_start?domain=delonghi_dehumidifier_api
[add-integration-badge]: https://my.home-assistant.io/badges/config_flow_start.svg
[hacs]: https://hacs.xyz
[hacs-custom]: https://hacs.xyz/docs/faq/custom_repositories/
[hacs-download]: https://hacs.xyz/docs/use/download/download/
[hacs-setup]: https://hacs.xyz/docs/use/configuration/basic/
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-blue.svg?style=flat
[ha-logs]: https://my.home-assistant.io/redirect/logs
[ha-logs-badge]: https://my.home-assistant.io/badges/logs.svg
[ha-service]: https://my.home-assistant.io/redirect/developer_call_service/?service=logger.set_level
[ha-service-badge]: https://my.home-assistant.io/badges/developer_call_service.svg
[maintenance-shield]: https://img.shields.io/badge/maintainer-Nenad%20Bogojević-blue.svg?style=flat
