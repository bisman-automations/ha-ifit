# iFIT Treadmill for Home Assistant

Live speed, incline and distance from iFIT treadmills (ProForm, NordicTrack,
Freemotion) in Home Assistant, over Bluetooth, with no cloud and no iFIT
account.

It connects when you switch the treadmill on and lets go when you switch it
off, so you can graph workouts, or run automations like "fan on when the belt
starts".

**Read-only by design.** This integration never changes speed or incline,
and never starts or stops the belt. Someone is standing on a moving machine;
an automation should not be able to move it.

## Requirements

- Home Assistant 2026.6 or newer, with Bluetooth set up: a local adapter, or
  an [ESPHome Bluetooth proxy](https://esphome.io/components/bluetooth_proxy.html)
  near the treadmill. The proxy must be able to make active connections.
- A ProForm, NordicTrack or Freemotion treadmill whose console advertises
  over Bluetooth as `I_TL…` or `I_IT…`. Touchscreen and LCD consoles both
  work if they advertise.

## Installation

### Marketplace (HACS)

1. In Home Assistant, open the **Marketplace** (HACS), open the menu and choose **Custom repositories**.
2. Add `https://github.com/bisman-automations/ha-ifit` with type **Integration**.
3. Install **iFIT Treadmill** and restart Home Assistant.

### Manual

Copy `custom_components/ifit` into your Home Assistant `config/custom_components`
folder and restart.

## Setup

1. Switch the treadmill on. Close the iFIT app on your phone or tablet, and
   any other app that connects to it (QZ, Zwift and so on). A treadmill
   accepts only one Bluetooth connection at a time.
2. Home Assistant discovers it and shows a notification. If it does not, go to
   **Settings → Devices & services → Add integration → iFIT Treadmill**.
3. Pick your model. The connection handshake differs from model to model,
   and sometimes between firmware versions. The model number is on the
   sticker on the frame, for example `PFTL99720`.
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

Speed, incline, distance and belt are unavailable while the treadmill is off.

## Things to know

- **The iFIT app cannot connect while Home Assistant is connected.** To use the
  iFIT app on your phone or tablet, disable this integration first (the
  touchscreen console itself is not affected).
- **Apple Health and other fitness apps:** this integration does not write
  workouts to Apple Health, Strava or Garmin. Home Assistant cannot write to
  Apple Health.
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

Turn on debug logging for `custom_components.ifit` and `ifit_ble`, reproduce
the problem, and attach the log and the integration's diagnostics to an
issue.

## License

GPL-3.0-or-later. The protocol data is derived from qdomyos-zwift, which is
GPL-3.0. ProForm, NordicTrack, Freemotion and iFIT are trademarks of iFIT
Inc.; this project is not affiliated with or endorsed by them.
