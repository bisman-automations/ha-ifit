<p align="center">
  <img src="custom_components/ifit/brand/icon.png" alt="iFIT Treadmill" width="128">
</p>

# iFIT Treadmill

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.7%2B-blue.svg)](https://www.home-assistant.io/)
[![GitHub Release](https://img.shields.io/github/v/release/bisman-automations/ha-ifit)](https://github.com/bisman-automations/ha-ifit/releases)
[![Test](https://github.com/bisman-automations/ha-ifit/actions/workflows/test.yml/badge.svg)](https://github.com/bisman-automations/ha-ifit/actions/workflows/test.yml)
[![Validate](https://github.com/bisman-automations/ha-ifit/actions/workflows/validate.yml/badge.svg)](https://github.com/bisman-automations/ha-ifit/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/bisman-automations/ha-ifit)](LICENSE)

Live speed, incline, heart rate and distance from iFIT touchscreen
treadmills (ProForm, NordicTrack) in Home Assistant, over your own Wi-Fi,
with no cloud and no iFIT account. It records each workout, so the [Treadmill Healthlink](https://github.com/bisman-automations/ifit-health)
app can save them to Apple Health.

**Read-only by design.** This integration never changes speed or incline,
and never starts or stops the belt. Someone is standing on a moving machine;
an automation should not be able to move it.

## Requirements

- Home Assistant 2026.7 or newer, on the same network as the treadmill.
  Home Assistant listens on UDP port 8002; in Docker, use host networking.
- An iFIT touchscreen treadmill (ProForm, NordicTrack) with
  [QZ Companion](https://github.com/cagnulein/QZCompanionNordictrackTreadmill)
  installed on its console (see Setup).

## Installation

### Marketplace (Home Assistant 2026.11 and newer, recommended)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=bisman-automations&repository=ha-ifit&category=integration)

1. Open the Marketplace and search for **iFIT Treadmill**, or select the button above to open this repository in the Marketplace.
2. Download **iFIT Treadmill** and restart Home Assistant.

New versions show up under **Settings > Updates**. Already installed iFIT Treadmill with
HACS? There's nothing to do: Home Assistant moves it into the Marketplace the
first time it starts on 2026.11.

### HACS (Home Assistant 2026.10 and older)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bisman-automations&repository=ha-ifit&category=integration)

1. Open HACS and search for **iFIT Treadmill**, or select the button above to open this repository in HACS.
2. Download **iFIT Treadmill** and restart Home Assistant.

### Custom repository

If **iFIT Treadmill** does not appear in search:

1. In HACS open the menu, choose **Custom repositories**, and add `https://github.com/bisman-automations/ha-ifit` as an **Integration**.
2. Download **iFIT Treadmill** and restart Home Assistant.

### Manual

1. Download `ifit.zip` from the [latest release](https://github.com/bisman-automations/ha-ifit/releases/latest).
2. Unzip it into `config/custom_components/ifit/` and restart Home Assistant.

## Setup

### 1. Install QZ Companion on the console (once)

The treadmill's console is an Android tablet. QZ Companion runs on it and
broadcasts iFIT's live values on your network; this integration listens.
Follow QZ Companion's README: enter iFIT's privileged mode on the console,
enable ADB, and install the app. In QZ Companion, choose your treadmill
model and leave it running.

- Give the console a fixed IP address in your router.
- iFIT software updates can remove QZ Companion; reinstall it if data stops.
- QZ Companion also accepts commands that change speed and incline from
  anything on your network. Keep the treadmill on a network you trust.

### 2. Add the integration

[![Open your Home Assistant instance and start setting up iFIT Treadmill.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ifit)

1. Switch the treadmill on.
2. Select the button above, or go to **Settings > Devices & services > Add
   integration** and search for **iFIT Treadmill**.
3. Select **Submit**. Home Assistant listens for 10 seconds and adds the
   console it hears. If it hears none, enter the console's IP address.

To change the IP address later, open the integration's menu and choose
**Reconfigure**.

### Upgrading from 0.1

Version 1.0 no longer uses Bluetooth. Delete the old **iFIT Treadmill**
entry (it shows a migration error) and add the treadmill again as above.

## Entities

| Entity | Description |
| --- | --- |
| Speed | Belt speed. km/h by default; change the unit in the entity settings if you prefer mph. |
| Heart rate | From the chest strap or grips the console reads, when it reports one. |
| Incline | Incline in %. Unknown on models that do not report it. |
| Session distance | Distance covered since the treadmill connected, worked out from belt speed. Resets each time it connects. |
| Belt | Running binary sensor, on while the belt moves. |
| Connectivity | Diagnostic: on while the console is broadcasting. It stays available while the treadmill is off, so it also works as "treadmill is switched on". |

Speed, incline, distance and belt are unavailable while the treadmill is off.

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

When a workout ends, the `ifit_workout_finished` event fires with its
`start`, `end`, `duration_s`, `distance_km`, `avg_speed_kph`,
`max_speed_kph` and `elevation_gain_m`. Use it in automations, for example
to send yourself a summary.

The **iFIT Treadmill: Get workouts** action (`ifit.get_sessions`) returns
the recorded workouts, optionally only those after a given time, with
speed, incline and distance every 10 seconds.

### Apple Health

The [Treadmill Healthlink](https://github.com/bisman-automations/ifit-health) iOS and
Apple Watch app reads workouts from this action and saves them to Apple
Health. It can also run a live workout on your Apple Watch, following this
integration's speed and distance.

## Things to know

- **Nothing is sent to the treadmill.** The console broadcasts and Home
  Assistant only listens, so the iFIT app, QZ and Home Assistant all work at
  the same time.
- **Off means quiet:** the treadmill counts as off once nothing has arrived
  for 30 seconds.
- **Apple Health:** Home Assistant cannot write to Apple Health itself; use the
  Treadmill Healthlink app (above).

## How it works

QZ Companion, by Roberto Viola, follows iFIT's own log on the console and
broadcasts the latest speed, incline, heart rate and so on to UDP port 8002.
The [`ifit-console`](https://github.com/bisman-automations/python-ifit-console)
library parses those broadcasts; this integration connects Home Assistant
to it.

## Troubleshooting

- **Diagnostics:** on the integration's page, open the menu and choose
  **Download diagnostics**. Attach the file to an issue (check it first for
  anything you'd rather not share).
- **No data:** check the treadmill is on, QZ Companion is running on the console,
  and the IP address is right (Reconfigure). Make sure UDP port 8002 isn't
  blocked between the console and Home Assistant.
- **Debug logs:** on the integration's page choose **Enable debug logging**,
  reproduce the problem, then **Disable debug logging** to download the log.
- Report problems at [Issues](https://github.com/bisman-automations/ha-ifit/issues).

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

[GPL-3.0-or-later](LICENSE). Not affiliated with or endorsed by the QZ
project. ProForm, NordicTrack, Freemotion and iFIT
are trademarks of iFIT Inc.; this project is not affiliated with or endorsed
by them.
