# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.0.0] - 2026-12-01

### Changed

- Renamed to **Treadmill Mgmt** (repository `ha-treadmill-mgmt`, domain `treadmill_mgmt`). This is a new integration: delete the old treadmill entry and integration, install Treadmill Mgmt and pair again (see the README's upgrade steps). Entity IDs, the `treadmill_mgmt.get_sessions` action, the `treadmill_mgmt_workout_finished` event and the panel's websocket commands all use the new name. Needs TreadLink Console 0.3.0 or newer, which pairs through the new name.
- The device no longer names a manufacturer; its model is TreadLink Console.

### Removed

- Workouts, odometer and lubrication totals from 2.x are not carried over.

## [2.1.0] - 2026-12-01

### Added

- Belt maintenance: Odometer, Belt hours, Distance and Belt hours since lubrication, Last lubricated, a Belt lubrication due problem sensor and a Mark belt lubricated button. Kept across restarts.
- Distance today and Distance this week sensors, for Home Assistant's statistics and history graphs.
- A TreadLink Console update entity that compares the app version on the treadmill (reported by TreadLink Console 0.2.0 and newer) with its latest release on GitHub, checked every 6 hours.
- A repair when the treadmill hasn't sent anything for 7 days, since an iFIT software update may have removed TreadLink Console. Clears itself when data arrives.
- Options for the lubrication intervals (default 250 km or 50 belt hours) and the silence warning (default 7 days, 0 to turn off).

## [2.0.0] - 2026-12-01

### Changed

- The treadmill now sends its readings to Home Assistant itself, through the new [TreadLink Console](https://github.com/bisman-automations/treadlink-console) app on the console, in place of QZ Companion. Setup shows a code to type on the treadmill; Reconfigure pairs again. Entries from 1.x show a migration error: install TreadLink Console, delete the old entry and add the treadmill again.

### Removed

- QZ Companion support and listening on UDP port 8002, along with the ifit-console library requirement.

## [1.1.1] - 2026-11-30

### Fixed

- The Treadmill page showed the live speed too low with the imperial unit system (for example 1.6 mph for 2.5 mph): it converted the Speed sensor, already in mph, a second time.

## [1.1.0] - 2026-11-30

### Added

- Treadmill page in the sidebar: live speed, incline, heart rate and the workout in progress; totals for this week, month, year and all time; distance per day for the last 4 weeks; and recent workouts, each with a chart of its speed and incline.

## [1.0.1] - 2026-11-30

### Fixed

- Installing 1.0.0 failed: it required a version of the ifit-console library that was never published. It now requires ifit-console 0.1.0.

## [1.0.0] - 2026-11-30

### Changed

- The treadmill is now read over Wi-Fi from [QZ Companion](https://github.com/cagnulein/QZCompanionNordictrackTreadmill) on the console, not Bluetooth. Setup listens for the console, or takes its IP address; Reconfigure changes the IP address. Entries from 0.1 show a migration error: delete them and add the treadmill again.
- The Get workouts action returns each treadmill's `receiving` state and its entity IDs (`entities`), in place of the Bluetooth connection fields.

### Added

- Heart rate sensor, from the chest strap or grips the console reads.

### Removed

- Bluetooth discovery and connection, the treadmill model picker, and the Hold connection switch: the console broadcasts to every listener, so nothing needs to hold or release it.

## [0.1.1] - 2026-11-30

### Changed

- The companion iPhone and Apple Watch app is now called Treadmill Healthlink; the Get workouts action's description and the README say so.

## [0.1.0] - 2026-11-30

### Added

- Bluetooth discovery of iFIT treadmills (ProForm, NordicTrack, Freemotion) that advertise as `I_TL…` or `I_IT…`.
- Model selection during setup, checked against live data from the treadmill; Reconfigure to change it.
- Speed, Incline, Session distance, Belt and Connectivity entities.
- Workouts: a workout starts when the belt moves and ends once it has been stopped for two minutes, or when the treadmill disconnects. The last 100 are kept.
- `ifit_workout_finished` event with each workout's start, end, duration, distance, average and top speed, and elevation gain.
- **Get workouts** action (`ifit.get_sessions`), returning recorded workouts with a sample every 10 seconds, for the iFIT Health app to save to Apple Health.
- Hold connection switch, to let another app (the iFIT Health app, the iFIT app) connect to the treadmill.
- Read-only by design: never changes speed or incline, and never starts or stops the belt.

[3.0.0]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v2.1.0...v3.0.0
[2.1.0]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v2.0.0...v2.1.0
[2.0.0]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v1.1.1...v2.0.0
[1.1.1]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v1.0.1...v1.1.0
[1.0.1]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v0.1.1...v1.0.0
[0.1.1]: https://github.com/bisman-automations/ha-treadmill-mgmt/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/bisman-automations/ha-treadmill-mgmt/releases/tag/v0.1.0
