// Tests for the Treadmill sidebar panel (custom_components/treadmill_mgmt/frontend).
//
// The panel is a plain web component; it runs in Node with a tiny stand-in
// for HTMLElement. Home Assistant is a fake `hass`.
//
// Run with: node --test tests/*.mjs
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.HTMLElement = class {
  attachShadow() {
    this.shadowRoot = {
      innerHTML: "",
      getElementById: () => null,
      addEventListener() {},
    };
    return this.shadowRoot;
  }
};

const { TreadmillMgmtPanel, esc, units, duration, dailyChart, sessionChart, speedKph } = await import(
  "../custom_components/treadmill_mgmt/frontend/treadmill-mgmt-panel.js"
);

const OVERVIEW = {
  treadmills: [
    {
      entry_id: "entry1",
      name: 'Basement <b>"tread"</b>',
      receiving: true,
      entities: {
        speed: "sensor.treadmill_speed",
        incline: "sensor.treadmill_incline",
        heart_rate: "sensor.treadmill_heart_rate",
        distance: "sensor.treadmill_session_distance",
        receiving: "binary_sensor.treadmill_connectivity",
      },
      active: { start: new Date(Date.now() - 65_000).toISOString(), distance_km: 0.12, duration_s: 65 },
      totals: {
        week: { workouts: 2, distance_km: 3.5, duration_s: 1800, elevation_gain_m: 20 },
        month: { workouts: 2, distance_km: 3.5, duration_s: 1800, elevation_gain_m: 20 },
        year: { workouts: 5, distance_km: 10, duration_s: 6000, elevation_gain_m: 50 },
        all: { workouts: 1, distance_km: 12, duration_s: 7000, elevation_gain_m: 60 },
      },
      daily: Array.from({ length: 28 }, (_, i) => ({ date: `2026-11-${String(i + 1).padStart(2, "0")}`, distance_km: i % 3 }) ),
      recent: [
        {
          id: "s1",
          start: "2026-11-26T12:00:00+00:00",
          end: "2026-11-26T12:30:00+00:00",
          duration_s: 1800,
          distance_km: 3.0,
          avg_speed_kph: 6.0,
          max_speed_kph: 8.0,
          elevation_gain_m: 15,
        },
      ],
    },
  ],
};

function fakeHass({ imperial = false, receiving = "on" } = {}) {
  const calls = [];
  return {
    calls,
    config: { unit_system: { length: imperial ? "mi" : "km" } },
    states: {
      // Home Assistant shows the speed sensor in the user's units.
      "sensor.treadmill_speed": imperial
        ? { state: "2.5", attributes: { unit_of_measurement: "mph" } }
        : { state: "8.0", attributes: { unit_of_measurement: "km/h" } },
      "sensor.treadmill_incline": { state: "2.5" },
      "sensor.treadmill_heart_rate": { state: "unavailable" },
      "binary_sensor.treadmill_connectivity": { state: receiving },
    },
    connection: { subscribeEvents: () => Promise.resolve(() => {}) },
    callWS: async (msg) => {
      calls.push(msg);
      if (msg.type === "treadmill_mgmt/overview") return OVERVIEW;
      if (msg.type === "treadmill_mgmt/session") return { id: msg.session_id, samples: [[0, 6, 1, 0], [10, 7, 2, 0.02], [20, 8, 0, 0.04]] };
      throw new Error("unknown");
    },
  };
}

async function panelWith(hass) {
  const panel = new TreadmillMgmtPanel();
  panel.hass = hass;
  await new Promise((r) => setTimeout(r, 0));
  return panel;
}

test("escapes text", () => {
  assert.equal(esc('<a href="x">&\''), "&lt;a href=&quot;x&quot;&gt;&amp;&#39;");
});

test("durations", () => {
  assert.equal(duration(65), "1:05");
  assert.equal(duration(3725), "1:02:05");
  assert.equal(duration(-3), "0:00");
});

test("units follow Home Assistant", () => {
  const metric = units({ config: { unit_system: { length: "km" } } });
  const imperial = units({ config: { unit_system: { length: "mi" } } });
  assert.equal(metric.distance(1.609344), "1.61 km");
  assert.equal(imperial.distance(1.609344), "1.00 mi");
  assert.equal(imperial.speed(16.09344), "10.0 mph");
  assert.equal(imperial.climb(3.048), "10 ft");
  assert.equal(metric.speed(null), "–");
});

test("renders live readings, totals, chart and workouts", async () => {
  const panel = await panelWith(fakeHass());
  const html = panel.renderBody();
  assert.match(html, /8\.0 km\/h/);
  assert.match(html, /2\.5 %/);
  assert.match(html, /Workout in progress/);
  assert.match(html, /This week/);
  assert.match(html, /2 workouts/);
  assert.match(html, /1 workout ·/);
  assert.match(html, /<svg class="chart bars"/);
  assert.match(html, /data-action="workout" data-id="s1"/);
  // Heart rate unavailable shows a dash, not "NaN".
  assert.doesNotMatch(html, /NaN/);
  // The treadmill's name is escaped.
  assert.match(html, /Basement &lt;b&gt;&quot;tread&quot;&lt;\/b&gt;/);
  assert.doesNotMatch(html, /<b>"tread"<\/b>/);
});

test("off treadmill says so", async () => {
  const panel = await panelWith(fakeHass({ receiving: "off" }));
  const html = panel.renderBody();
  assert.match(html, /status ">Off/);
  assert.match(html, /TreadLink Console/);
});

test("imperial units", async () => {
  const panel = await panelWith(fakeHass({ imperial: true }));
  const html = panel.renderBody();
  // The sensor already says 2.5 mph: shown as is, not converted twice.
  assert.match(html, /2\.5 mph/);
  assert.doesNotMatch(html, /1\.6 mph/);
  assert.match(html, / mi</);
  assert.doesNotMatch(html, /km\/h/);
});

test("opening a workout loads and draws it", async () => {
  const hass = fakeHass();
  const panel = await panelWith(hass);
  await panel._toggleWorkout("s1");
  const html = panel.renderBody();
  assert.ok(hass.calls.some((c) => c.type === "treadmill_mgmt/session" && c.session_id === "s1" && c.entry_id === "entry1"));
  assert.match(html, /<svg class="chart workout"/);
  assert.match(html, /Top speed 8\.0 km\/h/);
  await panel._toggleWorkout("s1");
  assert.doesNotMatch(panel.renderBody(), /chart workout/);
});

test("charts handle empty data", () => {
  const u = units({});
  assert.equal(dailyChart([], u), "");
  assert.match(sessionChart([[0, 1, 0, 0]], u), /Not enough samples/);
});

test("no treadmills", async () => {
  const hass = fakeHass();
  hass.callWS = async () => ({ treadmills: [] });
  const panel = await panelWith(hass);
  assert.match(panel.renderBody(), /No treadmill is set up/);
});

test("speed sensor units", () => {
  const hass = (state, unit) => ({ states: { s: { state, attributes: unit ? { unit_of_measurement: unit } : {} } } });
  assert.equal(speedKph(hass("8", "km/h"), "s"), 8);
  assert.ok(Math.abs(speedKph(hass("2.5", "mph"), "s") - 4.02336) < 1e-6);
  assert.ok(Math.abs(speedKph(hass("1", "m/s"), "s") - 3.6) < 1e-9);
  assert.equal(speedKph(hass("8"), "s"), 8);
  assert.equal(speedKph(hass("unavailable", "mph"), "s"), null);
});
