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

Live speed, incline and distance from iFIT treadmills (ProForm, NordicTrack,
Freemotion) in Home Assistant, over Bluetooth, with no cloud and no iFIT
account. It records each workout, so the [Treadmill Healthlink](https://github.com/bisman-automations/ifit-health)
app can save them to Apple Health.

**Read-only by design.** This integration never changes speed or incline,
and never starts or stops the belt. Someone is standing on a moving machine;
an automation should not be able to move it.

## Requirements

- Home Assistant 2026.7 or newer.
- Bluetooth set up in Home Assistant: a local adapter, or an
  [ESPHome Bluetooth proxy](https://esphome.io/components/bluetooth_proxy.html)
  near the treadmill that can make active connections.
- A ProForm, NordicTrack or Freemotion treadmill whose console advertises
  over Bluetooth as `I_TL…` or `I_IT…`. Touchscreen and LCD consoles both
  work if they advertise.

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

[![Open your Home Assistant instance and start setting up iFIT Treadmill.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ifit)

1. Switch the treadmill on. Close the iFIT app on your phone or tablet, and
   any other app that connects to it (QZ, Zwift and so on). A treadmill
   accepts only one Bluetooth connection at a time.
2. Home Assistant discovers it and shows a notification. If it does not,
   select the button above, or go to **Settings > Devices & services > Add
   integration** and search for **iFIT Treadmill**.
3. Pick your model. The connection handshake differs from model to model,
   and sometimes between firmware versions. The model number is on the
   sticker on the frame (it starts with `PFTL`, `NTL` or similar).
4. Home Assistant connects and waits for live data. If it reports *sent no
   data*, try a model with a similar name or firmware version, or
   *Other / not listed*.

To change the model later, open the integration's menu and choose **Reconfigure**.

## Entities

| Entity | Description |
| --- | --- |
| Speed | Belt speed. km/h by default; change the unit in the entity settings if you prefer mph. |
| Incline | Incline in %. Unknown on models that do not report it. |
| Session distance | Distance covered since the treadmill connected, worked out from belt speed. Resets each time it connects. |
| Belt | Running binary sensor, on while the belt moves. |
| Connectivity | Diagnostic: on while Home Assistant is connected. It stays available while the treadmill is off, so it also works as "treadmill is switched on". |
| Hold connection | Configuration switch, on by default. Turn it off and Home Assistant disconnects and leaves the treadmill alone, so another app can connect. The Treadmill Healthlink app does this for you during a live workout. |

Speed, incline, distance and belt are unavailable while the treadmill is off.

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
Health. It can also run a live workout, with heart rate from your Apple
Watch, by switching off **Hold connection** while it is connected.

## Things to know

- **The iFIT app cannot connect while Home Assistant is connected.** To use the
  iFIT app on your phone or tablet, turn off **Hold connection** first (the
  touchscreen console itself is not affected).
- **Apple Health:** Home Assistant cannot write to Apple Health itself; use the
  Treadmill Healthlink app (above).
- **Supported models** are listed in the setup dropdown: 60 at the moment,
  including *Other / not listed*. If yours works with *Other* or with a
  similarly named model, please open an issue saying which one, so it can be
  labelled properly.

## How it works

The iFIT Bluetooth protocol is undocumented. The handshake for each model
was captured by the community of
[qdomyos-zwift](https://github.com/cagnulein/qdomyos-zwift) (QZ), by Roberto
Viola. The protocol code lives in the
[`ifit-ble`](https://github.com/bisman-automations/python-ifit-ble) library,
which is generated from QZ's driver. This integration connects Home
Assistant to that library.

## Troubleshooting

- **Diagnostics:** on the integration's page, open the menu and choose
  **Download diagnostics**. Attach the file to an issue (check it first for
  anything you'd rather not share).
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

[GPL-3.0-or-later](LICENSE). The protocol data in `ifit-ble` is derived from
qdomyos-zwift, which is GPL-3.0. ProForm, NordicTrack, Freemotion and iFIT
are trademarks of iFIT Inc.; this project is not affiliated with or endorsed
by them.
