<p align="center">
  <img src="custom_components/treadmill_mgmt/brand/icon.png" alt="Treadmill Mgmt" width="128">
</p>

# Treadmill Mgmt

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.7%2B-blue.svg)](https://www.home-assistant.io/)
[![GitHub Release](https://img.shields.io/github/v/release/bisman-automations/ha-treadmill-mgmt)](https://github.com/bisman-automations/ha-treadmill-mgmt/releases)
[![Test](https://github.com/bisman-automations/ha-treadmill-mgmt/actions/workflows/test.yml/badge.svg)](https://github.com/bisman-automations/ha-treadmill-mgmt/actions/workflows/test.yml)
[![Validate](https://github.com/bisman-automations/ha-treadmill-mgmt/actions/workflows/validate.yml/badge.svg)](https://github.com/bisman-automations/ha-treadmill-mgmt/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/bisman-automations/ha-treadmill-mgmt)](LICENSE)

Live speed, incline, heart rate and distance from touchscreen treadmills
in Home Assistant, over your own Wi-Fi, with no cloud and no fitness
account. It records each workout, so the [Treadmill Healthlink](https://github.com/bisman-automations/treadmill-healthlink)
app can save them to Apple Health.

**Read-only by design.** This integration never changes speed or incline,
and never starts or stops the belt. Someone is standing on a moving machine;
an automation should not be able to move it.

## Requirements

- Home Assistant 2026.7 or newer, on the same network as the treadmill.
- A treadmill whose touchscreen console is an Android tablet, with the
  [TreadLink Console](https://github.com/bisman-automations/treadlink-console)
  app installed on its console (see Setup).

## Installation

### Marketplace (Home Assistant 2026.11 and newer, recommended)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=bisman-automations&repository=ha-treadmill-mgmt&category=integration)

1. Open the Marketplace and search for **Treadmill Mgmt**, or select the button above to open this repository in the Marketplace.
2. Download **Treadmill Mgmt** and restart Home Assistant.

New versions show up under **Settings > Updates**. Already installed Treadmill Mgmt with
HACS? There's nothing to do: Home Assistant moves it into the Marketplace the
first time it starts on 2026.11.

### HACS (Home Assistant 2026.10 and older)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bisman-automations&repository=ha-treadmill-mgmt&category=integration)

1. Open HACS and search for **Treadmill Mgmt**, or select the button above to open this repository in HACS.
2. Download **Treadmill Mgmt** and restart Home Assistant.

### Custom repository

If **Treadmill Mgmt** does not appear in search:

1. In HACS open the menu, choose **Custom repositories**, and add `https://github.com/bisman-automations/ha-treadmill-mgmt` as an **Integration**.
2. Download **Treadmill Mgmt** and restart Home Assistant.

### Manual

1. Download `treadmill_mgmt.zip` from the [latest release](https://github.com/bisman-automations/ha-treadmill-mgmt/releases/latest).
2. Unzip it into `config/custom_components/treadmill_mgmt/` and restart Home Assistant.

## Setup

### 1. Install TreadLink Console on the treadmill (once)

The treadmill's console is an Android tablet. The
[TreadLink Console](https://github.com/bisman-automations/treadlink-console)
app runs on it, follows the treadmill software's own log for the live values, and sends them
straight to Home Assistant on your network. Follow its README to install
it over ADB.

- Updates to the treadmill's own software can remove the app; reinstall it if data stops.
- The app only reads. It has no way to change speed or incline.

### 2. Add the integration and pair

[![Open your Home Assistant instance and start setting up Treadmill Mgmt.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=treadmill_mgmt)

1. Select the button above, or go to **Settings > Devices & services > Add
   integration** and search for **Treadmill Mgmt**, then select **Submit**.
2. Home Assistant shows a six-character code and waits for 10 minutes.
3. On the treadmill, open TreadLink Console. It finds Home Assistant on the
   network (or enter its address, for example `http://homeassistant.local:8123`).
   Type the code and select **Pair**.

Home Assistant adds the treadmill as soon as the code arrives. Pairing gives
the console its own private webhook address; it only works from your home
network, never through Home Assistant Cloud.

To pair again (for example after reinstalling the app), open the
integration's menu and choose **Reconfigure**.

### Upgrading from 2.x

Before 3.0 this integration had a different name and domain, so 3.0 is
added as a new integration:

1. Update TreadLink Console on the treadmill to 0.3.0 or newer.
2. In Home Assistant, delete the old treadmill entry, then remove the old
   integration from HACS (or delete its folder, `custom_components/ifit`)
   and restart.
3. Install **Treadmill Mgmt** and add the treadmill as above.

Workouts and totals recorded by 2.x are not carried over; the ones already
in Apple Health stay there. Entity IDs, the `get_sessions` action and the
workout-finished event now start with `treadmill_mgmt`, so update any
automations and dashboards that used the old names.

## Entities

| Entity | Description |
| --- | --- |
| Speed | Belt speed. km/h by default; change the unit in the entity settings if you prefer mph. |
| Heart rate | From the chest strap or grips the console reads, when it reports one. |
| Incline | Incline in %. Unknown on models that do not report it. |
| Session distance | Distance covered since the treadmill connected, worked out from belt speed. Resets each time it connects. |
| Belt | Running binary sensor, on while the belt moves. |
| Connectivity | Diagnostic: on while the console is sending. It stays available while the treadmill is off, so it also works as "treadmill is switched on". |
| Distance today, Distance this week | Distance of today's and this week's workouts (the week starts on Monday), including one in progress. They start again from 0 at midnight and on Monday, and work in Home Assistant's statistics and history graphs. |
| Odometer, Belt hours | Total distance and time the belt has moved since the treadmill was added. |
| Distance since lubrication, Belt hours since lubrication, Last lubricated | Counting towards the next belt lubrication. |
| Belt lubrication due | Problem binary sensor, on once either lubrication interval (see Options) has been reached. |
| Mark belt lubricated | Button: press it after lubricating the belt to start counting again. It only records the date in Home Assistant. |
| TreadLink Console | Update entity: the app version on the treadmill against the latest release, with its release notes. Install updates over ADB (see the app's README). Unavailable until the treadmill runs TreadLink Console 0.2.0 or newer, which reports its version. |

Speed, incline, heart rate, session distance and belt are unavailable while
the treadmill is off; the totals, lubrication and update entities stay
available.

## Options

On the integration's page, choose **Configure**:

- **Lubricate the belt every (distance / belt time):** the lubrication
  reminder turns on at whichever comes first. The defaults (250 km or 50
  hours) are a starting point; check your treadmill's manual. 0 turns one
  off.
- **Warn when the treadmill hasn't sent anything for:** after this many days
  without data (default 7), Home Assistant raises a repair, because an update to the treadmill's
  own software may have removed TreadLink Console. It clears itself as
  soon as data arrives. 0 turns it off.

## Treadmill dashboard

The integration adds a **Treadmill** page to the sidebar, for every user:

- **Live:** whether the treadmill is on, its speed, incline and heart rate,
  and the time and distance of the workout in progress.
- **Totals** for this week, this month, this year and all time: workouts,
  distance, time and climb.
- **Last 4 weeks:** distance per day.
- **Workouts:** the 20 most recent. Select one to see its speed and incline
  over time.

Distances and speeds follow your Home Assistant unit system (kilometres or
miles). With more than one treadmill, pick one at the top.

## Workouts

A workout starts when the belt starts moving and ends once the belt has been
stopped for two minutes, or when the treadmill disconnects. Anything shorter
than a minute or 50 m is ignored. Home Assistant keeps the last 100 workouts
per treadmill.

When a workout ends, the `treadmill_mgmt_workout_finished` event fires with its
`start`, `end`, `duration_s`, `distance_km`, `avg_speed_kph`,
`max_speed_kph` and `elevation_gain_m`. Use it in automations, for example
to send yourself a summary.

The **Treadmill Mgmt: Get workouts** action (`treadmill_mgmt.get_sessions`) returns
the recorded workouts, optionally only those after a given time, with
speed, incline and distance every 10 seconds.

### Apple Health

The [Treadmill Healthlink](https://github.com/bisman-automations/treadmill-healthlink) iOS and
Apple Watch app reads workouts from this action and saves them to Apple
Health. It can also run a live workout on your Apple Watch, following this
integration's speed and distance.

## Things to know

- **Nothing is sent to the treadmill.** The console sends to Home Assistant,
  never the other way round, so the treadmill's own app keeps working as normal.
- **Off means quiet:** the treadmill counts as off once nothing has arrived
  for 30 seconds.
- **Update check:** the TreadLink Console update entity asks GitHub for the
  latest release every 6 hours. Everything else stays on your network.
- **Apple Health:** Home Assistant cannot write to Apple Health itself; use the
  Treadmill Healthlink app (above).

## How it works

TreadLink Console follows the treadmill software's own log on the console and posts the
latest speed, incline, heart rate and so on as JSON to the treadmill's
webhook, about once a second while anything changes and every 10 seconds
otherwise. Home Assistant records the values; there is no polling of the
treadmill and no cloud. Odometer, belt hours and lubrication are kept in
Home Assistant's storage, so they survive restarts.

## Troubleshooting

- **Diagnostics:** on the integration's page, open the menu and choose
  **Download diagnostics**. Attach the file to an issue (check it first for
  anything you'd rather not share).
- **No data:** check the treadmill is on and TreadLink Console shows it is
  connected. If it says Home Assistant doesn't know it, pair again
  (Reconfigure).
- **Debug logs:** on the integration's page choose **Enable debug logging**,
  reproduce the problem, then **Disable debug logging** to download the log.
- Report problems at [Issues](https://github.com/bisman-automations/ha-treadmill-mgmt/issues).

## Development

```
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
ruff check . && ruff format --check .
pytest
```

CI also tests the oldest supported Home Assistant (`requirements_test_min.txt`)
and runs hassfest and the HACS checks. Releases are drafted automatically from
`CHANGELOG.md` on every push to `main` and published by hand. See
[CLAUDE.md](CLAUDE.md) and [CONTRIBUTING](https://github.com/bisman-automations/.github/blob/main/CONTRIBUTING.md).

## License

[GPL-3.0-or-later](LICENSE). Not affiliated with or endorsed by any
treadmill maker.
