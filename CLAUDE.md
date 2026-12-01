# Treadmill Mgmt: notes for Claude and other coding agents

Home Assistant custom integration (`treadmill_mgmt`), installed through
HACS. It reads live speed, incline, heart rate and distance from
touchscreen treadmills over Wi-Fi, from the TreadLink Console
Android app on the console (bisman-automations/treadlink-console), which
posts readings to a webhook. It records workouts, and serves them to
the Treadmill Healthlink iOS app (bisman-automations/treadmill-healthlink) for Apple
Health. Read this before changing anything.

## Layout

- `custom_components/treadmill_mgmt/`: the integration.
  - `__init__.py`: setup, unload, removing stored workouts, and refusing
    older entries (version 1 Bluetooth, version 2 QZ Companion).
  - `pairing.py`: `Pairing` (one per hass). Codes waiting for a console and
    the fixed local-only `treadmill_mgmt_pair` webhook, registered only while a code
    is waiting. A matching code gets a new webhook ID back.
  - `models.py`: `ConsoleState` and the webhook JSON keys (`speed_kph`,
    `incline_percent`, `heart_rate`, `watts`, `cadence_rpm`, `resistance`).
  - `coordinator.py`: `TreadmillCoordinator`. The entry's local-only webhook
    (`CONF_WEBHOOK_ID`) plus a 1 s tick that integrates distance, feeds the
    session tracker, and marks the console off after `STALE_AFTER` seconds
    of silence. Stores finished workouts and fires `treadmill_mgmt_workout_finished`.
  - `meter.py`: `Meter`, the totals kept in `treadmill_mgmt.<entry_id>.meter`
    storage (odometer, belt seconds, lubrication baseline, last contact,
    app version). The coordinator adds to it every tick while the belt
    moves, raises the `console_silent_<entry_id>` repair after
    `silent_days` without data, and notifies entities at midnight for the
    day and week totals. Options are read when used (no reload).
  - `button.py` (Mark belt lubricated) and `update.py` (TreadLink Console
    version against its latest GitHub release, polled every 6 hours; no
    install).
  - `session.py`: `SessionTracker`, pure logic that turns telemetry into
    workouts (idle timeout, samples, elevation gain).
  - `services.py`: the `treadmill_mgmt.get_sessions` action (response only).
  - `websocket.py`: `treadmill_mgmt/overview` (live entities, workout in progress,
    totals, daily distance, recent workouts) and `treadmill_mgmt/session` (one workout
    with samples), for the panel. `stats.py` holds the pure totals and daily
    distance logic; `helpers.py` the loaded-entries and entity-ID lookups
    shared with `services.py`.
  - `panel.py` + `frontend/treadmill-mgmt-panel.js`: the Treadmill sidebar
    panel (plain web component, no build step, visible to every user,
    read-only). Registered only when the frontend is loaded.
  - `config_flow.py`: shows a pairing code as a progress step and waits
    (`PAIRING_TIMEOUT`) for the console; reconfigure pairs again and keeps
    the entry. Unique ID is the app's console ID; data is `console_id` and
    `webhook_id`.
  - `sensor.py`, `binary_sensor.py`, `entity.py`, `diagnostics.py`. Entity
    unique IDs are `<entry_id>_<key>`.
- `tests/`: pytest. The `send` fixture posts to the entry's webhook the way
  the app does; config flow tests post codes to `/api/webhook/treadmill_mgmt_pair`.
  `test_panel_frontend.mjs` runs the panel in Node with a fake `hass`
  (`node --test tests/*.mjs`).
- `README.md` is user documentation; `CHANGELOG.md` is the release history.

## Checks

The shared checks below.

## Conventions

- Log parsing lives in the TreadLink Console app. The webhook JSON keys and
  the pairing request/response (`{code, console_id, name}` ->
  `{webhook_id}`) are the contract with it; change them only with a
  matching app change. The app also sends `app_version` (0.2.0+), read
  only for the update entity.
- Both webhooks are `local_only` and POST-only. Keep them that way.
- Read-only: never add entities, actions or panel controls that change
  speed, incline, or start or stop the belt, and never send anything to the
  console.
- The panel escapes every value it puts into HTML (`esc`).
- `treadmill_mgmt.get_sessions` is the contract with the Treadmill Healthlink app. Its
  response keys (`treadmills[].entry_id/name/receiving/entities{speed,
  incline,heart_rate,distance,receiving}/sessions[]`, session `id/start/end/
  duration_s/distance_km/avg_speed_kph/max_speed_kph/elevation_gain_m/
  samples`) are read by the app; change them only with a matching app change.
- License is GPL-3.0-or-later (not the org's usual MIT).
- No treadmill or fitness-platform brand names anywhere in the repo (names,
  IDs, docs, strings): say "touchscreen treadmill" or "the treadmill's own
  software". The only exception is the old `custom_components/ifit` folder
  named in the README's upgrade steps.
- 3.0 renamed the domain from `ifit` to `treadmill_mgmt` (a new
  integration; nothing migrates). Config entry version starts again at 1.

## Open decisions

- Brand images are placeholders.

<!-- BEGIN bisman-automations shared rules -->
<!-- This block is the same in every bisman-automations repo. Edit it in
     bisman-automations/.github (templates/CLAUDE.shared.md) and copy it to
     every repo; the Validate workflow's "standards" job checks it matches. -->

## Shared rules (every bisman-automations repo)

### Releases

- The version lives in `custom_components/<domain>/manifest.json`. Anything
  else that repeats it is called out in the repo-specific notes below and is
  bumped in the same commit.
- Versions follow [Semantic Versioning](https://semver.org): patch for fixes,
  translations, docs and CI; minor for new features, options or entities;
  major when something users rely on is removed or renamed (entities,
  services, events, options) or setup has to be redone.
- Check what is released before choosing a version:
  `git ls-remote --tags origin | awk -F/ '{print $3}' | sort -V | tail -1`
  (`sort -V`: plain sorting puts `v1.10.0` before `v1.9.0`). Never add
  changes to a released version. If the manifest version has no tag yet,
  add to its CHANGELOG section instead of bumping again.
- Every push to `main` ships as a release. In that same commit, named
  `Release X.Y.Z`, bump the manifest version and write the notes directly
  under a new `## [X.Y.Z] - YYYY-MM-DD` heading in `CHANGELOG.md` (Keep a
  Changelog: Added, Changed, Deprecated, Removed, Fixed, Security), with
  that version's compare link at the bottom. There is no `## [Unreleased]`
  section and no `[Unreleased]:` compare link. New work is not collected
  under a holding heading and moved later; the release commit is where the
  heading and the entries are written. The standards check fails if a
  `## [Unreleased]` heading is present.
- Ask Donavan before every push. Push fast-forward only: never force-push,
  rebase or amend anything already pushed, or rewrite history in any other
  way. Rewriting history orphans the release tags (it broke drafting in
  ha-button-actions).
- Pushing to `main` runs **Draft release**, which creates or refreshes a
  draft `vX.Y.Z` with that version's CHANGELOG section as the notes, the
  commits since the last release and `<domain>.zip`. **Donavan publishes
  the draft himself**, and publishing creates the tag. Never create or push
  tags, publish releases, or edit published releases.
- Publishing runs **Release check**: the tag must match the manifest version
  and the CHANGELOG, and be on `main`. If it fails, fix it with a new patch
  release, not by moving the tag.

### Commits

- Author commits as `Donavan Becker <donavan.becker@icloud.com>` (set
  `git config user.name` / `user.email` in the clone). HACS's
  default-repository check needs the submitter to have a fair share of the
  commits. Credit an AI assistant with a `Co-Authored-By:` trailer if you
  like, never as the author.
- Subject lines are plain, imperative and say what changed for the user
  ("Show Pico remotes as unavailable when Lutron isn't running"). No
  `fix:`/`feat:` prefixes. Release commits are "Release X.Y.Z".
- Commit and push only when asked.

### CI (shared workflows)

- `.github/workflows/` holds four thin callers of the reusable workflows in
  [bisman-automations/.github](https://github.com/bisman-automations/.github):
  `test.yml` (lint, frontend, pytest on the oldest supported and the newest
  Home Assistant, plus the upcoming one as information only), `validate.yml`
  (hassfest, HACS, standards), `draft-release.yml` and `release-check.yml`.
  Don't add jobs to the callers. Use the shared workflow's inputs, or change
  the shared workflow so every repo gets the improvement.
- `requirements_test.txt` leaves `pytest-homeassistant-custom-component`
  unpinned (newest Home Assistant) and pins ruff (and mypy where used).
  `requirements_test_min.txt` pins the harness release for the minimum in
  `hacs.json`: the newest harness release of that month. CI fails if they
  drift apart.
- Raising the minimum Home Assistant means changing, together: `hacs.json`,
  `requirements_test_min.txt`, `python-min` in `test.yml` (3.13 up to
  2026.2, 3.14 from 2026.3), the README's Home Assistant badge, and a
  CHANGELOG entry.
- Home Assistant 2026.3 and newer need Python 3.14 (3.14.2+).
- The published hassfest rejects `categories` in `manifest.json` and Pillow
  in `requirements`. Leave both out.
- Dependabot (`.github/dependabot.yml`) proposes action and pinned-tool
  updates weekly. It ignores the test harness on purpose.
- Test and Validate also run every Thursday, the day after Home Assistant's
  betas come out. The **next** test job (newest pre-release harness) is
  information only: when it fails, fix the cause before that release ships.

### Before saying work is done

Run from the repo root, in a Python 3.14 venv with `requirements_test.txt`
installed:

```
ruff check .
ruff format --check .
pytest
```

Also run `node --test tests/*.mjs` when the repo has Node tests, mypy when
the repo-specific notes list it, and the tests in a second venv with
`requirements_test_min.txt` when a change could behave differently on the
oldest supported Home Assistant. The standards check (also in CI) is
`python <path to bisman-automations/.github>/scripts/check_repo.py .`.

### Code and docs

- Support every Home Assistant from the `hacs.json` minimum to the newest
  release. Check for deprecations in the newest release and the beta.
- Keep entity IDs, unique IDs, service names and event names stable. When
  one has to change, migrate it and say so under Changed in the CHANGELOG.
- `strings.json` and `translations/en.json` hold the same keys. Home
  Assistant reads only `translations/`, so change both in the same commit.
- Never put personal details in the repo (README, CHANGELOG, code, tests,
  screenshots): no names, addresses, account or device identifiers, or real
  entity IDs. Use placeholders such as `light.living_room`.
- `README.md` is user documentation with the standard header (badges, HACS
  and "add integration" My buttons) and sections Installation, Setup, ...,
  Troubleshooting, Development, License. Use plain language and show names,
  not entity IDs, wherever the UI does.
<!-- END bisman-automations shared rules -->
