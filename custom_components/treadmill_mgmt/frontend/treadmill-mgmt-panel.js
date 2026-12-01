// Treadmill sidebar panel. Plain web component, no build step.
// Live readings come from the integration's entities (hass.states); totals,
// daily distance and workouts from the treadmill_mgmt/overview and treadmill_mgmt/session
// websocket commands. Read-only: it never changes anything.

const PERIODS = [
  { id: "week", label: "This week" },
  { id: "month", label: "This month" },
  { id: "year", label: "This year" },
  { id: "all", label: "All time" },
];

const KM_PER_MILE = 1.609344;
const M_PER_FT = 0.3048;

export const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** Units follow Home Assistant's unit system: km or miles. */
export function units(hass) {
  const imperial = hass?.config?.unit_system?.length === "mi";
  return {
    imperial,
    distance: (km, digits = 2) =>
      km == null ? "–" : `${(imperial ? km / KM_PER_MILE : km).toFixed(digits)} ${imperial ? "mi" : "km"}`,
    speed: (kph) =>
      kph == null ? "–" : `${(imperial ? kph / KM_PER_MILE : kph).toFixed(1)} ${imperial ? "mph" : "km/h"}`,
    climb: (m) =>
      m == null ? "–" : `${Math.round(imperial ? m / M_PER_FT : m)} ${imperial ? "ft" : "m"}`,
    distanceValue: (km) => (imperial ? km / KM_PER_MILE : km),
    distanceUnit: imperial ? "mi" : "km",
    speedValue: (kph) => (imperial ? kph / KM_PER_MILE : kph),
    speedUnit: imperial ? "mph" : "km/h",
  };
}

export function duration(seconds) {
  const total = Math.max(0, Math.round(seconds || 0));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
}

// Speed sensors report in whatever unit Home Assistant shows them in (km/h,
// or mph with the imperial unit system); turn that back into km/h.
const TO_KPH = { "km/h": 1, mph: KM_PER_MILE, "m/s": 3.6, kn: 1.852, "ft/s": 1.09728 };

export function speedKph(hass, entityId) {
  const value = numberState(hass, entityId);
  if (value == null) return null;
  const unit = hass.states[entityId]?.attributes?.unit_of_measurement ?? "km/h";
  return value * (TO_KPH[unit] ?? 1);
}

function numberState(hass, entityId) {
  const state = entityId && hass?.states?.[entityId]?.state;
  if (state == null || state === "unavailable" || state === "unknown") return null;
  const value = Number(state);
  return Number.isFinite(value) ? value : null;
}

/** Bar chart of distance per day. */
export function dailyChart(daily, u) {
  if (!daily?.length) return "";
  const width = 560;
  const height = 120;
  const gap = 2;
  const values = daily.map((d) => u.distanceValue(d.distance_km));
  const max = Math.max(...values, 0.001);
  const bar = width / values.length - gap;
  const bars = values
    .map((v, i) => {
      const h = v > 0 ? Math.max(2, (v / max) * (height - 16)) : 0;
      const x = i * (bar + gap);
      const day = daily[i].date;
      return `<rect x="${x.toFixed(1)}" y="${(height - h).toFixed(1)}" width="${bar.toFixed(1)}" height="${h.toFixed(1)}" rx="2"><title>${esc(day)}: ${v.toFixed(2)} ${u.distanceUnit}</title></rect>`;
    })
    .join("");
  return `<svg class="chart bars" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="Distance per day, last ${daily.length} days">${bars}</svg>
    <div class="axis"><span>${esc(daily[0].date)}</span><span>Today</span></div>`;
}

/** Speed (line) and incline (shaded) over a workout. */
export function sessionChart(samples, u) {
  const points = (samples || []).filter((s) => Array.isArray(s) && s.length >= 4);
  if (points.length < 2) return `<p class="muted">Not enough samples to draw this workout.</p>`;
  const width = 560;
  const height = 140;
  const end = points[points.length - 1][0] || 1;
  const speeds = points.map((p) => u.speedValue(p[1] || 0));
  const maxSpeed = Math.max(...speeds, 0.1);
  const inclines = points.map((p) => Math.max(0, p[2] || 0));
  const maxIncline = Math.max(...inclines, 1);
  const x = (t) => ((t / end) * width).toFixed(1);
  const y = (v, max) => (height - 4 - (v / max) * (height - 12)).toFixed(1);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(p[0])},${y(speeds[i], maxSpeed)}`).join(" ");
  const area =
    `M0,${height} ` + points.map((p, i) => `L${x(p[0])},${y(inclines[i], maxIncline)}`).join(" ") + ` L${width},${height} Z`;
  return `<svg class="chart workout" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="Speed and incline over the workout">
      <path class="incline" d="${area}"></path>
      <path class="speed" d="${line}"></path>
    </svg>
    <div class="legend"><span class="key speed"></span> Speed (top ${maxSpeed.toFixed(1)} ${u.speedUnit})
      <span class="key incline"></span> Incline (top ${maxIncline.toFixed(1)} %)</div>`;
}

const STYLE = `
:host { display: block; height: 100%; background: var(--primary-background-color); color: var(--primary-text-color); }
.toolbar { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 12px; background: var(--app-header-background-color, var(--primary-color)); color: var(--app-header-text-color, var(--text-primary-color)); font-size: 20px; }
main { padding: 16px; display: grid; gap: 16px; max-width: 960px; margin: 0 auto; }
.card { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px); box-shadow: var(--ha-card-box-shadow, none); border: 1px solid var(--divider-color); padding: 16px; display: grid; gap: 12px; }
.card h2 { margin: 0; font-size: 16px; font-weight: 500; display: flex; align-items: center; gap: 8px; }
.status { font-size: 12px; padding: 2px 8px; border-radius: 10px; background: var(--secondary-background-color); color: var(--secondary-text-color); }
.status.on { background: var(--success-color, #43a047); color: #fff; }
.metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 12px; }
.metric .value { font-size: 24px; font-variant-numeric: tabular-nums; }
.metric .label { font-size: 12px; color: var(--secondary-text-color); }
.metric.big .value { font-size: 40px; }
.periods { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
.period { border: 1px solid var(--divider-color); border-radius: 10px; padding: 12px; display: grid; gap: 4px; }
.period .title { font-size: 12px; color: var(--secondary-text-color); }
.period .main { font-size: 20px; font-variant-numeric: tabular-nums; }
.period .sub { font-size: 12px; color: var(--secondary-text-color); }
.chart { width: 100%; height: 120px; display: block; }
.chart.workout { height: 140px; }
.bars rect { fill: var(--primary-color); }
.workout .speed { fill: none; stroke: var(--primary-color); stroke-width: 2; vector-effect: non-scaling-stroke; }
.workout .incline { fill: var(--secondary-text-color); opacity: 0.15; }
.axis, .legend { display: flex; justify-content: space-between; font-size: 12px; color: var(--secondary-text-color); gap: 8px; align-items: center; }
.legend { justify-content: flex-start; }
.key { display: inline-block; width: 12px; height: 3px; background: var(--primary-color); }
.key.incline { height: 10px; background: var(--secondary-text-color); opacity: 0.3; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--divider-color); font-size: 14px; }
th { font-weight: 500; color: var(--secondary-text-color); font-size: 12px; }
tr.workout-row { cursor: pointer; }
tr.workout-row:hover, tr.workout-row.open { background: var(--secondary-background-color); }
td.detail { background: var(--secondary-background-color); }
.muted { color: var(--secondary-text-color); }
.picker { display: flex; gap: 8px; flex-wrap: wrap; }
.picker button { font: inherit; padding: 6px 12px; border-radius: 16px; border: 1px solid var(--divider-color); background: none; color: inherit; cursor: pointer; }
.picker button.selected { background: var(--primary-color); color: var(--text-primary-color); border-color: var(--primary-color); }
.error { color: var(--error-color); }
@media (max-width: 600px) { .hide-narrow { display: none; } }
`;

export class TreadmillMgmtPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._overview = null;
    this._selected = null;
    this._open = null; // workout id shown in detail
    this._details = {}; // workout id -> session with samples
    this._error = null;
    this._shell = false;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) this._menu.hass = hass;
    if (first) this._load();
    this._render();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) this._menu.narrow = narrow;
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    this._timer = setInterval(() => {
      if (this._current()?.active) this._render();
    }, 1000);
    this._refresh = setInterval(() => {
      if (this._current()?.active || this._current()?.receiving) this._load();
    }, 15000);
    this._subscribe();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    clearInterval(this._refresh);
    if (this._unsubscribe) {
      this._unsubscribe.then((unsub) => unsub()).catch(() => {});
      this._unsubscribe = null;
    }
  }

  _subscribe() {
    const connection = this._hass?.connection;
    if (!connection || this._unsubscribe) return;
    this._unsubscribe = connection.subscribeEvents(() => this._load(), "treadmill_mgmt_workout_finished");
  }

  async _load() {
    if (!this._hass) return;
    this._subscribe();
    try {
      this._overview = await this._hass.callWS({ type: "treadmill_mgmt/overview" });
      this._error = null;
      const ids = this._overview.treadmills.map((t) => t.entry_id);
      if (!ids.includes(this._selected)) this._selected = ids[0] ?? null;
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._render();
  }

  async _toggleWorkout(id) {
    this._open = this._open === id ? null : id;
    this._render();
    if (this._open && !this._details[id]) {
      try {
        this._details[id] = await this._hass.callWS({
          type: "treadmill_mgmt/session",
          entry_id: this._selected,
          session_id: id,
        });
      } catch (err) {
        this._details[id] = { error: err?.message || String(err) };
      }
      this._render();
    }
  }

  _current() {
    return this._overview?.treadmills?.find((t) => t.entry_id === this._selected) ?? null;
  }

  _ensureShell() {
    if (this._shell) return;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="toolbar"><span id="menu"></span><span>Treadmill</span></div>
      <main id="main"></main>`;
    const holder = this.shadowRoot.getElementById("menu");
    if (holder && typeof document !== "undefined" && document.createElement) {
      this._menu = document.createElement("ha-menu-button");
      this._menu.hass = this._hass;
      this._menu.narrow = this._narrow;
      holder.appendChild(this._menu);
    }
    this.shadowRoot.addEventListener("click", (event) => this._onClick(event));
    this._shell = true;
  }

  _onClick(event) {
    const target = event.composedPath ? event.composedPath().find((el) => el?.dataset?.action) : event.target;
    if (!target?.dataset) return;
    const { action, id } = target.dataset;
    if (action === "treadmill") {
      this._selected = id;
      this._open = null;
      this._render();
    } else if (action === "workout") {
      this._toggleWorkout(id);
    }
  }

  _render() {
    if (!this._hass) return;
    this._ensureShell();
    const main = this.shadowRoot.getElementById("main");
    if (main) main.innerHTML = this.renderBody();
  }

  /** The panel's content (separate from the shell, so tests can check it). */
  renderBody() {
    const u = units(this._hass);
    if (this._error) {
      return `<div class="card"><p class="error">Couldn't load treadmill data: ${esc(this._error)}</p></div>`;
    }
    if (!this._overview) return `<div class="card"><p class="muted">Loading…</p></div>`;
    const treadmills = this._overview.treadmills || [];
    if (!treadmills.length) {
      return `<div class="card"><p>No treadmill is set up. Add one under Settings → Devices &amp; services → Treadmill Mgmt.</p></div>`;
    }
    const t = this._current() || treadmills[0];
    const picker =
      treadmills.length > 1
        ? `<div class="picker">${treadmills
            .map(
              (x) =>
                `<button data-action="treadmill" data-id="${esc(x.entry_id)}" class="${x.entry_id === t.entry_id ? "selected" : ""}">${esc(x.name)}</button>`,
            )
            .join("")}</div>`
        : "";
    return picker + this._live(t, u) + this._totals(t, u) + this._daily(t, u) + this._recent(t, u);
  }

  _live(t, u) {
    const e = t.entities || {};
    const receiving = this._hass.states?.[e.receiving]?.state === "on" || (!e.receiving && t.receiving);
    const speed = speedKph(this._hass, e.speed);
    const incline = numberState(this._hass, e.incline);
    const heart = numberState(this._hass, e.heart_rate);
    const active = t.active;
    const workout = active
      ? `<div class="metric"><div class="value">${duration((Date.now() - Date.parse(active.start)) / 1000)}</div><div class="label">Workout time</div></div>
         <div class="metric"><div class="value">${u.distance(active.distance_km)}</div><div class="label">Workout distance</div></div>`
      : "";
    const body = receiving
      ? `<div class="metrics">
          <div class="metric big"><div class="value">${u.speed(speed)}</div><div class="label">Speed</div></div>
          <div class="metric"><div class="value">${incline == null ? "–" : `${incline.toFixed(1)} %`}</div><div class="label">Incline</div></div>
          <div class="metric"><div class="value">${heart == null ? "–" : `${Math.round(heart)} bpm`}</div><div class="label">Heart rate</div></div>
          ${workout}
        </div>`
      : `<p class="muted">The treadmill is off, or TreadLink Console isn't running on it.</p>`;
    return `<div class="card">
        <h2>${esc(t.name)} <span class="status ${receiving ? "on" : ""}">${receiving ? (active ? "Workout in progress" : "On") : "Off"}</span></h2>
        ${body}
      </div>`;
  }

  _totals(t, u) {
    const cells = PERIODS.map(({ id, label }) => {
      const x = t.totals?.[id] || { workouts: 0, distance_km: 0, duration_s: 0, elevation_gain_m: 0 };
      const count = Number(x.workouts) || 0;
      return `<div class="period">
          <div class="title">${label}</div>
          <div class="main">${u.distance(x.distance_km, 1)}</div>
          <div class="sub">${count} workout${count === 1 ? "" : "s"} · ${duration(x.duration_s)} · ${u.climb(x.elevation_gain_m)} climb</div>
        </div>`;
    }).join("");
    return `<div class="card"><h2>Totals</h2><div class="periods">${cells}</div></div>`;
  }

  _daily(t, u) {
    const total = (t.daily || []).reduce((sum, d) => sum + d.distance_km, 0);
    return `<div class="card"><h2>Last 4 weeks <span class="muted">${u.distance(total, 1)}</span></h2>${dailyChart(t.daily, u)}</div>`;
  }

  _recent(t, u) {
    const recent = t.recent || [];
    if (!recent.length) {
      return `<div class="card"><h2>Workouts</h2><p class="muted">No workouts yet. A workout starts when the belt moves and ends two minutes after it stops.</p></div>`;
    }
    const rows = recent
      .map((s) => {
        const open = this._open === s.id;
        const when = new Date(s.start);
        const row = `<tr class="workout-row ${open ? "open" : ""}" data-action="workout" data-id="${esc(s.id)}">
            <td data-action="workout" data-id="${esc(s.id)}">${esc(when.toLocaleDateString())} ${esc(when.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }))}</td>
            <td data-action="workout" data-id="${esc(s.id)}">${duration(s.duration_s)}</td>
            <td data-action="workout" data-id="${esc(s.id)}">${u.distance(s.distance_km)}</td>
            <td class="hide-narrow" data-action="workout" data-id="${esc(s.id)}">${u.speed(s.avg_speed_kph)}</td>
            <td class="hide-narrow" data-action="workout" data-id="${esc(s.id)}">${u.climb(s.elevation_gain_m)}</td>
          </tr>`;
        if (!open) return row;
        const detail = this._details[s.id];
        const content = !detail
          ? `<p class="muted">Loading…</p>`
          : detail.error
            ? `<p class="error">${esc(detail.error)}</p>`
            : sessionChart(detail.samples, u) +
              `<div class="muted">Top speed ${u.speed(s.max_speed_kph)} · average ${u.speed(s.avg_speed_kph)}</div>`;
        return row + `<tr><td class="detail" colspan="5">${content}</td></tr>`;
      })
      .join("");
    return `<div class="card"><h2>Workouts</h2>
        <table>
          <thead><tr><th>Started</th><th>Time</th><th>Distance</th><th class="hide-narrow">Average</th><th class="hide-narrow">Climb</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("treadmill-mgmt-panel")) {
  customElements.define("treadmill-mgmt-panel", TreadmillMgmtPanel);
}
