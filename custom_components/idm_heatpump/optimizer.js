// Admin-only data is loaded through the authenticated Home Assistant client.
// Daily means cannot recover minutes below a changing target. Use actual pairs for duration.
function comfortHours(rows, id, start, end) {
  let hours = 0,
    cold = 0;
  for (let i = 1; i < rows.length; i++) {
    const a = rows[i - 1],
      b = rows[i];
    const span = Math.min(end, b.observed) - Math.max(start, a.observed);
    if (span <= 0 || b.observed - a.observed > 1200 || a.imported || b.imported)
      continue;
    const x = a.circuits?.[id],
      y = b.circuits?.[id];
    if (typeof x?.cold !== "boolean" || typeof y?.cold !== "boolean") continue;
    hours += span / 3600;
    if (x.cold) cold += span / 3600;
  }
  return { hours, cold };
}

// Fit a one-hour temperature drift on disjoint local windows. Hold out the newest third.
function roomModel(rows, id, live) {
  const c = live.circuits[id];
  const usable = (x) => {
    const v = x.circuits?.[id];
    return (
      !x.imported &&
      Number.isFinite(v?.room) &&
      v.room >= 5 &&
      v.room <= 35 &&
      Number.isFinite(v.target) &&
      v.target === c.target &&
      Number.isFinite(v.curve) &&
      v.curve === c.curve &&
      Number.isFinite(x.outdoor) &&
      Number.isFinite(live.outdoor) &&
      Math.abs(x.outdoor - live.outdoor) <= 3 &&
      // "cooling" is the learned temperature drift, not plant feedback.
      // Mode is the controller's bitmask (cooling = 2). Unknown is not
      // evidence of non-cooling, even with a heating circuit target.
      Number.isInteger(x.mode) &&
      x.mode >= 0 &&
      x.mode <= 15 &&
      (x.mode & 2) === 0 &&
      Number.isFinite(x.observed) &&
      x.observed <= live.observed
    );
  };
  const deltas = [];
  let first, previous;
  if (usable(live) && typeof live.running === "boolean") {
    for (const x of rows) {
      if (
        !usable(x) ||
        !previous ||
        x.observed <= previous.observed ||
        x.observed - previous.observed > 1200
      )
        first = undefined;
      previous = x;
      if (!usable(x)) continue;
      if (!first && x.running === live.running) first = x;
      if (!first) continue;
      const seconds = x.observed - first.observed;
      if (seconds < 3300) continue;
      const change = x.circuits[id].room - first.circuits[id].room;
      if (seconds <= 3900 && Math.abs(change) <= 2)
        deltas.push((change * 3600) / seconds);
      first = x.running === live.running ? x : undefined;
    }
  }
  const count = deltas.length;
  if (count < 24) return { count };
  const split = Math.floor((count * 2) / 3);
  const mean = (values) => values.reduce((a, b) => a + b, 0) / values.length;
  const drift = mean(deltas.slice(0, split));
  const test = deltas.slice(split);
  const error = mean(test.map((x) => Math.abs(x - drift)));
  const baseline = mean(test.map(Math.abs));
  const forecast = c.room + drift;
  return {
    count,
    error,
    baseline,
    tests: test.length,
    forecast:
      error < baseline && forecast >= 5 && forecast <= 35 ? forecast : null,
  };
}

// Only score an observed transition, never the first stored setting.
function curveOutcome(rows, id, now) {
  let pivot, previous, priorCurve, nextCurve;
  for (const x of rows) {
    if (x.observed > now) continue;
    const c = x.circuits?.[id];
    if (x.imported || !Number.isFinite(c?.curve)) {
      previous = undefined;
      continue;
    }
    if (previous && c.curve !== previous.circuits[id].curve) {
      const elapsed = x.observed - previous.observed;
      pivot = elapsed > 0 && elapsed <= 1200 ? x.observed : undefined;
      priorCurve = previous.circuits[id].curve;
      nextCurve = c.curve;
    }
    previous = x;
  }
  if (!pivot || now - pivot < 86400) return null;
  const sample = rows.filter(
    (x) => x.observed >= pivot - 86400 && x.observed <= pivot + 86400,
  );
  const start = sample[0]?.circuits?.[id];
  if (
    !Number.isFinite(start?.target) ||
    !Number.isFinite(start.floor) ||
    sample.some(
      (x) =>
        x.circuits?.[id]?.target !== start.target ||
        x.circuits[id].floor !== start.floor ||
        x.circuits[id].curve !== (x.observed < pivot ? priorCurve : nextCurve),
    )
  )
    return null;
  const before = comfortHours(sample, id, pivot - 86400, pivot);
  const after = comfortHours(sample, id, pivot, pivot + 86400);
  if (Math.min(before.hours, after.hours) < 20) return null;
  return {
    pivot,
    before: (100 * before.cold) / before.hours,
    after: (100 * after.cold) / after.hours,
  };
}

function summarizeDays(series, start, end) {
  const valid = (key, field, low, high) =>
    (series[key] || []).filter(
      (d) =>
        d.start >= start &&
        d.end <= end &&
        Number.isFinite(d[field]) &&
        d[field] >= low &&
        d[field] <= high,
    );
  const average = (days) =>
    days.length ? days.reduce((n, d) => n + d.mean, 0) / days.length : null;
  const power = valid("power", "change", 0, Infinity);
  const heat = new Map(
    valid("heat", "change", 0, Infinity).map((d) => [d.start, d.change]),
  );
  const paired = power.filter((d) => heat.has(d.start));
  const sum = (days) => days.reduce((n, d) => n + d.change, 0);
  const denominator = sum(paired);
  const rooms = {};
  for (const id of Object.keys(series).filter((k) => /^[a-z]$/.test(k))) {
    const days = valid(id, "mean", 5, 35);
    rooms[id] = { mean: average(days), count: days.length };
  }
  return {
    rooms,
    days: power.length,
    paired: paired.length,
    power: power.length ? sum(power) : null,
    cop:
      denominator > 0
        ? paired.reduce((n, d) => n + heat.get(d.start), 0) / denominator
        : null,
    outdoor: average(valid("outdoor", "mean", -80, 60)),
  };
}

function sourceCandidates(states, key) {
  const hints = {
    ev: /wallbox|openwb|evse|chargepoint|ladeleistung/,
    house: /hausverbrauch|house_consumption|home_consumption|hauslast/,
    sun: /irradiance|globalstrahlung|einstrahlung/,
    wind: /wind_speed|windgeschwindigkeit|windspeed/,
    pv: /pv_produktion|pv_power|solar_panel_production|solar_generation/,
    export: /einspeiseleistung|exported_power|grid_export/,
    battery: /batterieentladung|battery_discharge|battery_to_house/,
    soc: /battery_soc|batterie_soc|state_of_charge/,
    solar: /./,
  };
  if (!hints[key]) return [];
  const units = { wind: ["m/s", "km/h"], sun: ["W/m²", "W/m2"], soc: ["%"] };
  return Object.values(states || {})
    .filter((s) => {
      if (!s.entity_id.startsWith("sensor.") || !hints[key].test(s.entity_id))
        return false;
      if (key === "solar")
        return Object.keys(s.attributes.watts || {}).some(
          (t) => Date.parse(t) > Date.now(),
        );
      return (
        (units[key] || ["W", "kW"]).includes(
          s.attributes.unit_of_measurement,
        ) &&
        Number.isFinite(Number(s.state)) &&
        Number(s.state) >= 0
      );
    })
    .map((s) => s.entity_id)
    .sort()
    .slice(0, 3);
}

class IdmSmartOptimizer extends HTMLElement {
  async recorder(history) {
    const ids = [...new Set(Object.values(history))];
    if (!ids.length) return null;
    const key = JSON.stringify(history);
    this.cache ??= new Map();
    const last = this.cache.get(key);
    if (last && last.expires > Date.now()) return last.value;
    try {
      const result = await this.client.callWS({
        type: "recorder/statistics_during_period",
        start_time: new Date(Date.now() - 373 * 86400000).toISOString(),
        statistic_ids: ids,
        period: "day",
        types: ["change", "mean"],
        units: { temperature: "°C", energy: "kWh" },
      });
      const value = Object.fromEntries(
        Object.entries(history).map(([name, id]) => [name, result[id] || []]),
      );
      this.cache.set(key, { value, expires: Date.now() + 900000 });
      return value;
    } catch {
      return null;
    }
  }
  set hass(value) {
    this.client = value;
    if (this.menu) this.menu.hass = value;
    if (this.isConnected && !this.timer) this.start();
  }
  connectedCallback() {
    if (this.client && !this.timer) this.start();
  }
  disconnectedCallback() {
    clearInterval(this.timer);
    this.timer = null;
  }
  start() {
    this.timer = setInterval(() => this.load(), 60000);
    this.load();
  }
  async load() {
    const de = this.client.language.startsWith("de");
    const tr = (a, b) => (de ? a : b);
    const root = this.shadowRoot || this.attachShadow({ mode: "open" });
    let systems;
    try {
      systems = await this.client.callApi("GET", "idm_heatpump/optimizer");
    } catch {
      this.last = null;
      root.textContent = tr("Verlauf nicht erreichbar", "History unavailable");
      return;
    }
    await Promise.all(
      systems.map(async (s) => {
        s.series = await this.recorder(s.history || {});
      }),
    );
    if (!this.isConnected) return;
    const stale = (r) => !r || Date.now() / 1000 - r.observed > 1200;
    const key = JSON.stringify([
      systems,
      de,
      systems.map((s) => stale(s.rows.at(-1))),
    ]);
    if (this.last === key) return;
    const expanded = new Set(
      [...root.querySelectorAll("details[open]")].map((el) => el.dataset.id),
    );
    root.innerHTML = `<style>
:host{display:block;height:100%;overflow:auto;background:var(--primary-background-color,#f3f6f7);color:var(--primary-text-color,#173345);--muted:var(--secondary-text-color,#506473);--stroke:var(--divider-color,#d9e3e7);--accent:#129a89;font:15px/1.48 var(--paper-font-body1_-_font-family,Roboto,Arial,sans-serif);font-variant-numeric:tabular-nums}
*{box-sizing:border-box}header{display:flex;align-items:center;gap:12px;padding:8px 14px;min-height:56px;background:var(--app-header-background-color,#fff);color:var(--app-header-text-color,#153447);font-size:18px;font-weight:500}
main{max-width:1050px;margin:auto;padding:20px 18px 56px}
section{display:grid;grid-template-columns:1fr 1fr;gap:14px;min-width:0}
article,details{min-width:0;border:1px solid var(--stroke);border-radius:19px;background:var(--card-background-color,#fff);padding:19px;box-shadow:0 3px 9px #102f4605}
.row{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.wide,.hero,.metrics,details{grid-column:1/-1}
.hero{background:radial-gradient(ellipse at 98% 0%,#197974,transparent 58%),linear-gradient(115deg,#112c41,#0a474e);color:white;position:relative;overflow:hidden;padding:24px;border:0}
.hero p{color:#e2f5f4;max-width:620px;margin:9px 0 15px}
.tag{display:inline-flex;align-items:center;gap:7px;color:#b9fae6;font-size:12px;letter-spacing:1.3px;font-weight:650;text-transform:uppercase}
.tag:before{content:"";width:7px;height:7px;border-radius:50%;background:#79edc1;box-shadow:0 0 0 4px #72eec31c}
h1,h2,h3,p{margin:0}h1{font-size:clamp(23px,3vw,31px);line-height:1.15;letter-spacing:-.6px;margin-top:16px;max-width:70%}
h2{font-size:18px;line-height:1.3;letter-spacing:-.25px}
h3{font-size:15px;margin-top:10px}
p{margin-top:7px}small,.muted{color:var(--muted);font-size:13px}
.hero small{display:block;color:#ceeee9;border-top:1px solid #ffffff36;padding-top:12px}
.art{position:absolute;width:136px;top:15px;right:22px}
.intro{margin:7px 1px 14px}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.metrics article{padding:14px 16px}
.label{display:flex;gap:7px;align-items:center;color:var(--muted);font-size:14px}
.icon{display:inline-grid;place-items:center;flex:none;width:29px;height:29px;border-radius:10px;background:#dff5ef;color:#076959;--mdc-icon-size:18px}
.gold{background:#fff1cf;color:#955a00}.blue{background:#e4efff;color:#245ca2}
b.value{display:block;font-size:24px;line-height:1.3;margin-top:6px;letter-spacing:-.5px}
.heading{display:flex;align-items:center;gap:9px;margin-bottom:12px}
.line{display:flex;align-items:baseline;gap:8px;justify-content:space-between;border-top:1px solid var(--stroke);padding:9px 0}
.line b{text-align:right}
.chart{width:100%;height:100px;margin:15px 0 0;display:block}
meter{width:100%;height:12px;accent-color:var(--accent)}
summary{cursor:pointer;font-weight:600}summary small{display:block;font-weight:400;margin:4px 0 0 16px}
details article{background:none;border:0;border-top:1px solid var(--stroke);padding:14px 0 0;margin-top:14px;box-shadow:none;border-radius:0}
details article p{margin:4px 0}
@media(max-width:720px){main{padding:10px 13px 36px}header{font-size:16px;padding:6px 10px;gap:6px}section{grid-template-columns:1fr;gap:11px}.metrics{grid-template-columns:1fr 1fr;gap:9px}.art{width:85px;right:13px;top:18px}.hero{padding:18px}.hero p{margin-top:13px}.metrics article{padding:12px 13px}article,details{padding:16px}.label{font-size:13px}b.value{font-size:22px}.intro{margin-bottom:10px}}
.tabs{display:flex;gap:4px;padding:4px;background:var(--primary-background-color,#eef4f7);border-radius:13px;margin:12px 0}
.tabs button{cursor:pointer;flex:1;font:inherit;color:inherit;background:transparent;border:0;border-radius:10px;padding:9px 3px}
.tabs button[aria-pressed=true]{background:#086961;color:white;font-weight:600}
.events,.daily{margin-top:12px}.events{padding:10px 12px}.daily{padding:12px 0 0;border-top:1px solid var(--stroke)}
.strip{background:var(--stroke);border-radius:5px;margin:9px 0;height:7px}.strip div{background:#16a18f;border-radius:5px;height:7px}
.guide{border-left:4px solid var(--accent);padding:2px 0 2px 14px;margin:17px 0;overflow-wrap:anywhere}
.guide.attention{border-color:#e4a536}.guide h3{margin:0}.guide p{margin:4px 0}
.sources{overflow-wrap:anywhere}.sources a{display:inline-block;color:var(--primary-color,#147d73);margin:10px 0;font-weight:600}
.sources small{display:block}.sources .line{flex-wrap:wrap;margin-top:8px}
.hero p{max-width:min(73%,640px)}.hero h1{max-width:74%}
@media(max-width:480px){.hero .art{width:63px}.hero p{max-width:100%}.hero .tag{max-width:72%}.line>*{min-width:0;overflow-wrap:anywhere}.line b{flex-shrink:0;max-width:55%}}
</style><header><ha-menu-button></ha-menu-button> iDM Predictive Advisor 2.0</header><main></main>`;
    this.menu = root.querySelector("ha-menu-button");
    this.menu.hass = this.client;
    const main = root.querySelector("main");
    const put = (parent, tag, text = "", cls = "") => {
      const el = document.createElement(tag);
      el.className = cls;
      el.textContent = text;
      parent.append(el);
      return el;
    };
    const number = (v, u = "") =>
      v == null
        ? "—"
        : v.toLocaleString(de ? "de-DE" : "en-GB", {
            maximumFractionDigits: 2,
          }) + u;
    const fmt = (at, mode = "both") =>
      new Date(at).toLocaleString(de ? "de-DE" : "en-GB", {
        ...(mode !== "time" ? { day: "numeric", month: "short" } : {}),
        ...(mode !== "day" ? { hour: "2-digit", minute: "2-digit" } : {}),
        timeZone: this.client.config.time_zone,
      });
    const stamp = (r) => fmt(r.observed * 1000, "time");
    const icon = (el, name, tone = "") =>
      put(put(el, "span", "", "icon " + tone), "ha-icon").setAttribute(
        "icon",
        "mdi:" + name,
      );
    const heading = (el, name, text, tone) => {
      const box = put(el, "div", "", "heading");
      icon(box, name, tone);
      put(box, "h2", text);
    };
    const line = (el, label, value) => {
      const box = put(el, "div", "", "line");
      put(box, "span", label);
      put(box, "b", value);
    };
    const labels = de
      ? {
          pv: "PV-Erzeugung",
          battery: "Entladung",
          soc: "Akku",
          thor: "AC THOR",
          heater: "Heizstab",
          export: "Einspeisung",
          runtime: "Laufzeit",
          fault: "Störung",
          dhw_gap: "Abstand zum Warmwassersoll",
          dhw: "Warmwasser",
        }
      : {
          pv: "Solar output",
          battery: "Discharge",
          soc: "Battery",
          thor: "AC THOR",
          heater: "Heater",
          export: "Grid export",
          runtime: "Runtime",
          fault: "Fault",
          dhw_gap: "Hot water gap",
          dhw: "Hot water",
        };
    const messages = {
      comfort: tr(
        "Die Raumtemperatur oder der Wärmebedarf spricht gegen den Vorschlag.",
        "Room temperature or demand rules out this scenario.",
      ),
      stale: tr(
        "Last- oder Preisdaten fehlen oder sind veraltet.",
        "Missing or stale load or price data.",
      ),
      price: tr(
        "Teures Zeitfenster. Komfortreserve prüfen.",
        "Expensive period. Check comfort margin.",
      ),
      busy: tr(
        "Kein bestätigter Heizbetrieb des Verdichters.",
        "No confirmed compressor heating cycle.",
      ),
      defrost: tr("Abtauung läuft.", "Defrost in progress."),
      cooling: tr("Kühlbetrieb aktiv.", "Cooling active."),
      power: tr(
        "Zu wenig Überschuss für die Zusatzlast.",
        "Insufficient surplus for the extra load.",
      ),
      reserve: tr(
        "Akku entlädt oder Reserve fehlt.",
        "Battery discharging or reserve insufficient.",
      ),
      tariff: tr(
        "Einspeisen bringt mindestens so viel wie vermiedener Bezug.",
        "Export pays at least the import price.",
      ),
      pause: tr(
        "Höchstens ein virtuelles Lastfenster pro Stunde.",
        "At most one virtual load window per hour.",
      ),
      colder: tr(
        "Morgen mindestens 4 °C kälter als jetzt möglich.",
        "Tomorrow may be at least 4 °C colder than now.",
      ),
      cycling: tr(
        "Mindestens vier Starts in der letzten Stunde.",
        "Four or more starts in the last hour.",
      ),
      high_power: tr(
        "Über 25 % mehr Heizstrom bei ähnlicher Wärmemenge.",
        "Over 25% more electricity for similar heat.",
      ),
      heater: tr(
        "Bivalenter Heizstab in der letzten Stunde aktiv.",
        "Bivalent heater active in the past hour.",
      ),
      water: tr(
        "Günstiger Moment für Warmwasser.",
        "Possible hot water window.",
      ),
      surplus: tr(
        "PV-Überschuss deckt die simulierte Last.",
        "Solar surplus covers the virtual load.",
      ),
    };
    function explain(r) {
      if (
        ["stale", "comfort", "price", "defrost", "cooling", "busy"].includes(
          r.reason,
        )
      )
        return messages[r.reason];
      const limit = r.energy?.reserve ?? r.thresholds?.reserve ?? 30;
      const v = r.readings || {};
      switch (r.reason) {
        case "battery":
          return v.soc < limit
            ? tr(
                `Der Akku liegt mit ${number(v.soc, " %")} unter der Schwelle von ${number(limit)} %. Das spricht gegen zusätzliches Aufheizen mit PV-Strom.`,
                `At ${number(v.soc, "%")}, the battery is below ${number(limit)}%. The optimizer would skip an extra hot water cycle.`,
              )
            : tr(
                `Der Akku liefert gerade ${number(v.battery, " W")}. Zusätzliches Aufheizen könnte ihn weiter entladen.`,
                `The battery is supplying ${number(v.battery, " W")}. Additional heating could drain it further.`,
              );
        case "red":
          return tr(
            "Der Regler meldet SG Ready Rot. Der Advisor schlägt kein zusätzliches Aufheizen vor.",
            "The controller reports SG Ready Red. Additional heating suggestions are paused.",
          );
        case "unknown_grid":
          return tr(
            "Der aktuelle SG-Status fehlt. Ein PV-Überschuss allein reicht für die Empfehlung nicht aus.",
            "SG status is unavailable. PV surplus alone is insufficient for advice.",
          );
        case "conflict":
          return tr(
            "Das Warmwasserfenster überschneidet sich mit hohen Preisen. Prüfe den 24-Stunden-Plan.",
            "High prices overlap with the hot water window. Check the 24-hour plan.",
          );
        case "limit":
          if (r.limit_kw != null && r.limit_kw >= 0)
            return (
              tr("Die Wärmepumpe ist begrenzt auf ", "Heat pump limit is ") +
              number(r.limit_kw, " kW.") +
              tr(
                " Zusätzliche Warmwasserbereitung wird nicht empfohlen.",
                " Additional hot water heating is not suggested.",
              )
            );
          return tr(
            "Eine Leistungsgrenze oder EVU-Sperre ist aktiv oder die Freigabe ist unklar. Deshalb gibt es keine Empfehlung.",
            "A limit or utility lock is active or permission is unclear. Advice is paused.",
          );
        case "fault":
          return tr(
            "Die Anlage meldet eine Störung. Bitte prüfe die Meldung am Regler.",
            "The heat pump reports a fault. Check the controller.",
          );
        case "missing":
          return (
            tr(
              "Keine zuverlässigen Werte in den letzten 15 Minuten für ",
              "Advice needs recent readings for ",
            ) +
            (r.missing || []).map((k) => labels[k] || k).join(", ") +
            "."
          );
        case "heater":
          return (
            tr(
              "Es läuft bereits ein Heizgerät. ",
              "A heater is already running. ",
            ) +
            [
              v.heater ? labels.heater + " " + number(v.heater, " W") : "",
              v.thor ? "AC THOR " + number(v.thor, " W") : "",
            ]
              .filter(Boolean)
              .join(" · ")
          );
        case "runtime":
          return tr(
            `Der Verdichter läuft erst ${number(v.runtime, " min")}. Die Auswertung wartet mindestens ${number(r.thresholds?.min_run ?? 10)} Minuten ab.`,
            `The compressor has run for ${number(v.runtime, " min")}. The analysis waits at least ${number(r.thresholds?.min_run ?? 10)} minutes.`,
          );
        case "window":
          return tr(
            "Für zusätzliches Warmwasser müssten PV-Erzeugung und Einspeisung jeweils die eingestellte Schwelle erreichen.",
            "An extra hot water cycle requires the configured minimum for both PV output and grid export.",
          );
        case "surplus":
          return r.dhw
            ? tr(
                `Du speist ${number(v.export, " W")} ein. Dem Warmwasser fehlen noch ${number(v.dhw_gap, " °C")} zum Soll. Jetzt könnte sich Aufheizen lohnen.`,
                `You are exporting ${number(v.export, " W")}. Hot water is ${number(v.dhw_gap, " °C")} below target. Heating could make sense now.`,
              )
            : tr(
                "PV-Überschuss ist vorhanden. Das Warmwasser liegt aber weniger als der eingestellte Abstand unter dem Soll oder bereits darüber.",
                "There is surplus solar power. Hot water is within the configured gap or above it.",
              );
        case "legacy":
          return tr(
            "Frühere Messung vor dem Umzug. Sie bleibt im Verlauf und zählt nicht zum Lernen.",
            "Previous measurement retained for review and excluded from learning.",
          );
        default:
          return tr(
            "Die Prognose konnte nicht berechnet werden. Prüfe, ob die Wetterquelle stündliche Werte liefert.",
            "Forecast unavailable. Check that the weather source provides hourly data.",
          );
      }
    }
    const titleFor = (r) =>
      r.dhw
        ? tr("PV-Überschuss für Warmwasser", "Solar surplus for hot water")
        : [
              "red",
              "conflict",
              "unknown_grid",
              "limit",
              "fault",
              "missing",
              "unavailable",
            ].includes(r.reason)
          ? tr("Warmwasser-Boost zurückgestellt", "Hot water boost on hold")
          : tr("Kein Warmwasser-Boost", "No extra hot water now");
    if (!systems.length)
      put(
        main,
        "p",
        tr("Keine aktive Beobachtung.", "No active observations."),
      );
    for (const {
      title,
      rows,
      entry_id,
      advisor,
      grid: network,
      mode,
      settings = {},
      analysis = {},
      sources = {},
      epochs = {},
      fleet = { status: "off" },
      series,
      live,
      days,
    } of systems) {
      const intro = put(main, "div", "", "row intro");
      put(intro, "b", title);
      const r = live
        ? {
            ...(rows.at(-1)?.imported
              ? {}
              : {
                  window: rows.at(-1)?.window,
                  samples: rows.at(-1)?.samples,
                  temperature: rows.at(-1)?.temperature,
                  cloud: rows.at(-1)?.cloud,
                  solar: rows.at(-1)?.solar,
                  forecast_price: rows.at(-1)?.forecast_price,
                }),
            ...live,
            watts: live.watts,
          }
        : rows.at(-1);
      if (!r) {
        put(intro, "small", tr("Erste Messung steht aus", "Waiting for data"));
        continue;
      }
      put(intro, "small", tr("Stand ", "As of ") + fmt(r.observed * 1000));
      const layout = put(main, "section");
      const hero = put(layout, "article", "", "hero");
      hero.innerHTML = `<svg class="art" viewBox="0 0 122 90" aria-hidden="true" fill="none" stroke="#9ce5d8" stroke-linecap="round" stroke-linejoin="round" stroke-width="2">
<circle cx="92" cy="21" r="13" fill="#ffda87" stroke="none"/><path d="M92 1v3m17 17h5M107 7l-3 3M76 6l3 4m28 22 4 3" stroke="#ffda87"/>
<path d="M6 57 45 21l38 36H72v24H17V57Z" fill="#195459"/><path d="M45 21h26l37 36H83M101 57v24H72M9 81h105M30 81V60h14v21M39 44h12v10H39z"/>
<path d="M59 30h18l19 19H78zM68 30l19 19m-18-9h17"/><rect x="57" y="58" width="38" height="23" rx="4" fill="#133b4c"/><circle cx="70" cy="69.5" r="7"/><path d="M70 63v7l5 3m-5-3-5 3m18-8h6m-6 4h6"/>
</svg>`;
      put(
        hero,
        "span",
        mode === "simulate"
          ? tr("Simulation · Nur Vorschau", "Simulation · Preview only")
          : tr("Beobachten · Nur lesend", "Observe · Read only"),
        "tag",
      );
      const old = stale(r) || r.imported;
      const circuits = Object.entries(r.circuits || {});
      const cold = circuits.filter(([, c]) => c.cold);
      const warm = circuits.filter(
        ([, c]) => c.target != null && c.room > c.target + settings.comfort,
      );
      const blocked = ["fault", "limit", "red"].includes(r.reason);
      const nameOf = (id) => tr("HK ", "HC ") + id.toUpperCase();
      const names = (items) => items.map(([id]) => nameOf(id)).join(", ");
      const temp = (x) => number(x, " °C");
      const primary = old
        ? tr("Messung ausstehend", "Waiting for data")
        : blocked
          ? tr("Anlagenstatus prüfen", "Check plant status")
          : cold.length
            ? names(cold) + tr(" unter Komfortgrenze", " below comfort floor")
            : warm.length
              ? names(warm) + tr(" über Soll", " above target")
              : advisor?.tips?.[0]?.[de ? "de" : "en"]?.title ||
                tr("Dein nächster Schritt", "Your next step");
      put(hero, "h1", primary);
      const lead =
        old || blocked
          ? explain(r)
          : cold.length && warm.length
            ? tr(
                "Die Heizkreise weichen in unterschiedliche Richtungen ab. Prüfe zuerst die Wärmeverteilung, bevor du beide Heizkurven veränderst.",
                "Circuits differ in opposite directions. Check heat distribution before adjusting both curves.",
              )
            : cold.length
              ? tr(
                  "Prüfe Referenzraum und Ventile. Verschiebe die Raumheizung jetzt nicht für einen möglichen Stromvorteil.",
                  "Check the reference room and valves. Avoid deferring heating for potential savings.",
                )
              : warm.length
                ? tr(
                    "Prüfe Fremdwärme durch Sonne und interne Lasten, bevor du die Heizkurve senkst.",
                    "Check solar and internal heat gains before lowering the curve.",
                  )
                : tr(
                    "Vergleiche zuerst Raumkomfort und Tagesplan. Behalte passende Einstellungen bei.",
                    "Review comfort and the daily plan. Keep settings that are working.",
                  );
      put(
        hero,
        "p",
        old
          ? tr("Warte auf eine aktuelle Messung.", "Wait for a new sample.")
          : lead,
      );
      put(
        hero,
        "small",
        tr(
          "Nur lesend · Live jede Minute · Protokoll alle 15 Minuten",
          "Read only · Live every minute · Logged every 15 minutes",
        ),
      );
      const guide = put(layout, "article", "", "wide");
      heading(
        guide,
        "clipboard-check-outline",
        tr("Was du jetzt tun kannst", "What you can do now"),
      );
      const action = (title, why, effect, attention = false) => {
        const box = put(
          guide,
          "div",
          "",
          "guide" + (attention ? " attention" : ""),
        );
        put(box, "h3", title);
        put(box, "p", why);
        put(box, "small", effect);
      };
      if (!old) {
        for (const [id, c] of [...circuits].sort(
          (a, b) => Number(!!b[1].cold) - Number(!!a[1].cold),
        )) {
          const label = nameOf(id);
          const phase = advisor?.curve_observations?.[id];
          if (c.cold == null) {
            action(
              label,
              c.room == null
                ? tr(
                    "Raumtemperatur fehlt. Prüfe die Beraterquelle.",
                    "Check the missing room source.",
                  )
                : tr(
                    "Kein gültiges Heizsoll. Prüfe Betriebsart und Zeitprogramm.",
                    "No heating target. Check mode and schedule.",
                  ),
              tr(
                "Keine Komfortbewertung ohne Ist- und Sollwert.",
                "Both readings are required.",
              ),
            );
            continue;
          }
          const high = c.room > c.target + settings.comfort;
          const diff = number(Math.abs(c.room - c.target), " K");
          const title =
            label +
            " · " +
            temp(c.room) +
            tr(" bei Soll ", " vs target ") +
            temp(c.target);
          const evidence =
            tr("Untergrenze ", "Floor ") +
            temp(c.floor) +
            " · " +
            diff +
            (c.room < c.target
              ? tr(" unter Soll", " below target")
              : tr(" über Soll", " above target"));
          const recent = comfortHours(rows, id, r.observed - 86400, r.observed);
          const persistent =
            recent.hours >= 18 && recent.cold >= recent.hours * 0.8;
          const advice = c.cold
            ? (persistent
                ? tr(
                    "Seit mindestens 80 % der erfassten Zeit zu kühl. ",
                    "Too cold for at least 80% of recorded time. ",
                  )
                : "") +
              tr(
                "Prüfe zuerst Zeitprogramm und Raumfühler, dann die Ventile dieses Kreises. ",
                "Check this circuit’s schedule and sensor first, then its valves. ",
              ) +
              (circuits.some(([other, v]) => other !== id && v.cold === false)
                ? tr(
                    "Andere Kreise erreichen die Komfortgrenze. Lass die gemeinsame Einstellung unverändert. ",
                    "Other circuits reach the comfort floor. Keep the shared setting unchanged. ",
                  )
                : "") +
              (r.running
                ? tr(
                    "Vergleiche die Temperatur nach zwei Stunden erneut. ",
                    "Check the temperature again in two hours. ",
                  )
                : tr(
                    "Prüfe die Heizfreigabe. Vergleiche nach dem nächsten Heizlauf erneut. ",
                    "Check whether heating is enabled. Recheck after the next heating cycle. ",
                  )) +
              (persistent
                ? tr(
                    "Bleibt es trotz Heizbetrieb zu kalt, lass den Durchfluss prüfen.",
                    "If it stays cold despite heating, ask the installer to check flow.",
                  )
                : "")
            : high
              ? tr(
                  "Prüfe, ob Sonne oder andere Wärmequellen den Raum erwärmen. Eine Absenkung könnte ihn nachts auskühlen.",
                  "Check for sunlight or other heat sources. Lowering the curve could leave the room cold at night.",
                )
              : tr(
                  "Aktuell im Toleranzbereich. Einstellung beibehalten und den Tagesverlauf beobachten.",
                  "Within tolerance. Keep the setting and observe the daily pattern.",
                );
          action(
            title,
            evidence + ". " + advice,
            phase
              ? tr(
                  "Heizkurve vorerst unverändert lassen. Messtage ",
                  "Hold this curve. Days measured ",
                ) +
                  phase.days +
                  "/" +
                  phase.required +
                  (phase.earliest * 1000 > Date.now()
                    ? tr(" · Prüfung frühestens ", " · Review from ") +
                      fmt(phase.earliest * 1000)
                    : "")
              : tr(
                  "Prüfe den Verlauf vor einer Änderung.",
                  "Check the trend before making a change.",
                ),
            c.cold,
          );
        }
        const reserve = r.energy?.reserve ?? settings.reserve;
        if (r.readings?.soc != null && r.readings.soc < reserve)
          action(
            tr("Akkureserve schützen", "Protect battery reserve"),
            number(r.readings.soc, " %") +
              tr(" geladen · Reserve ", " charged · reserve ") +
              number(reserve, " %"),
            tr(
              "Verschiebe freiwillige Zusatzlasten, um Netzbezug zu vermeiden. Die normale Heizung hat Vorrang.",
              "Defer optional loads to limit imports. Normal heating takes priority.",
            ),
          );
        const w = advisor?.window;
        const windowValid =
          w &&
          Date.parse(w.start) + w.hours * 3600000 > Date.now() &&
          !blocked &&
          !advisor?.plan?.dhw_window_conflicts_with_expensive_hours;
        action(
          titleFor(r),
          explain(r),
          windowValid
            ? tr("Nächstes Planfenster ", "Planned window ") +
                fmt(w.start) +
                " – " +
                fmt(Date.parse(w.start) + w.hours * 3600000, "time") +
                (w.expected_pv_kwh != null
                  ? " · " +
                    number(w.expected_pv_kwh, " kWh") +
                    tr(
                      " PV erwartet. Prüfe dann den echten Überschuss.",
                      " PV expected. Check actual surplus then.",
                    )
                  : tr(" · Bedarf dann prüfen.", " · Recheck demand then."))
            : tr(
                "Reguläres Warmwasserprogramm beibehalten.",
                "Keep the normal hot water schedule.",
              ),
        );
        if (r.future_cold)
          action(
            tr("Kälterer Tag möglich", "Colder day possible"),
            tr(
              "Das morgige Tief liegt mindestens 4 °C unter der aktuellen Außentemperatur.",
              "Tomorrow’s low is at least 4 °C below current outdoor temperature.",
            ),
            tr(
              "Kontrolliere morgens die Raumwerte, bevor du Heizzeiten verkürzt.",
              "Check morning temperatures before shortening heating periods.",
            ),
          );
        for (const tip of advisor?.tips || []) {
          const t = tip[de ? "de" : "en"];
          if (t)
            action(
              t.title,
              t.why || "",
              tr(
                "Prüfe die Empfehlung am Regler.",
                "Verify the recommendation at the controller.",
              ),
            );
        }
      }
      const quality = put(layout, "details", "", "sources");
      quality.dataset.id = entry_id + "-sources";
      quality.open = expanded.has(quality.dataset.id);
      const faults = Object.entries(sources).filter(
        ([, value]) => !["configured", "ok", "unset"].includes(value.status),
      );
      const unset = Object.values(sources).filter(
        (s) => s.status === "unset",
      ).length;
      const count =
        faults.length +
        (r.missing || []).filter(
          (k) => sources[k === "dhw_gap" ? "dhw" : k]?.status === "unset",
        ).length;
      const qualityTitle =
        tr("Datenquellen", "Data sources") +
        " · " +
        count +
        tr(" prüfen · ", " to check · ") +
        unset +
        tr(" unbelegt", " unassigned");
      put(quality, "summary", qualityTitle);
      if (count)
        action(
          tr("Datenquellen prüfen", "Review sources"),
          qualityTitle,
          tr(
            "Öffne die Quellenliste unten. Nur betroffene Berechnungen warten auf Daten.",
            "Open the source list below. Only affected estimates wait for data.",
          ),
          true,
        );
      put(
        quality,
        "p",
        tr(
          "Berater & KI → Smart Energy Optimizer · Beobachtung. Prüfe die vorgeschlagene Entität und bestätige sie dort. Hauslast inklusive Auto, ohne Wärmepumpe und Akku.",
          "Advisor & AI → Smart Energy Optimizer. Check and confirm suggested entities there. House load includes EV but excludes heat pump and battery.",
        ),
      );
      put(
        quality,
        "a",
        tr("iDM-Einstellungen öffnen", "Open iDM settings"),
      ).href = "/config/integrations/integration/idm_heatpump";
      const fields = {
        ...labels,
        house: tr("Hauslast", "House load"),
        wind: tr("Wind", "Wind"),
        sun: tr("Einstrahlung", "Irradiance"),
        ev: "Wallbox",
        load: tr("Weitere Last", "Other load"),
        solar: tr("Separate PV-Prognose", "Separate PV forecast"),
        weather: tr("Wetter", "Weather"),
      };
      const statuses = {
        ok: tr("Verwendbar", "Usable"),
        configured: tr("Zugeordnet", "Assigned"),
        unset: tr("Nicht zugeordnet", "Not assigned"),
        offline: tr("Nicht verfügbar", "Unavailable"),
        old: tr("Zeitstempel prüfen", "Check timestamp"),
        invalid: tr("Einheit oder Wert prüfen", "Check unit or value"),
        zero: tr(
          "0 gemeldet, Aktualität offen",
          "Reported zero, freshness unknown",
        ),
        forecast: tr("Stundenwerte fehlen", "Missing hourly data"),
      };
      for (const [k, item] of Object.entries(sources)) {
        const optional = [
          "ev",
          "load",
          "wind",
          "sun",
          "house",
          "solar",
        ].includes(k);
        line(
          quality,
          fields[k] + (optional ? tr(" · optional", " · optional") : ""),
          statuses[item.status],
        );
        if (item.entity)
          put(
            quality,
            "small",
            item.entity +
              (item.age >= 0 ? " · " + Math.floor(item.age / 60) + " min" : ""),
          );
        if (["old", "zero"].includes(item.status))
          put(
            quality,
            "small",
            tr(
              "Nach 15 min ohne Bestätigung keine Freigabe. Prüfe die Aktualisierung am Messgerät.",
              "No clearance after 15 min without confirmation. Check meter updates.",
            ),
          );
        if (item.status === "invalid")
          put(
            quality,
            "small",
            {
              soc: "0–100 %",
              wind: "m/s · km/h",
              sun: "W/m²",
              runtime: "min",
              dhw: "°C",
              fault: "on / off",
            }[k] || "W / kW ≥ 0",
          );
        if (!["ok", "configured"].includes(item.status)) {
          for (const candidate of sourceCandidates(
            this.client.states,
            k,
          ).filter((id) => id !== item.entity))
            put(
              quality,
              "small",
              tr("Vorschlag · ", "Candidate · ") + candidate,
            );
        }
      }
      if (advisor?.plan?.expected_pv_kwh != null)
        put(
          quality,
          "p",
          tr(
            "Der 24-Stunden-Plan liefert bereits eine PV-Prognose. Keine zweite Quelle nötig.",
            "The 24-hour plan already provides a solar forecast. No second source required.",
          ),
        );
      if (!settings.capacity)
        put(
          quality,
          "p",
          tr(
            "Für die fehlende Reserve in kWh trage die nutzbare Akkukapazität ein.",
            "Enter usable battery capacity to calculate the shortfall in kWh.",
          ),
        );
      if (!settings.feed_known)
        put(
          quality,
          "p",
          tr(
            "Bestätige die Einspeisevergütung aus deinem Vertrag für den Kostenvergleich.",
            "Confirm your contracted export tariff for cost comparisons.",
          ),
        );
      const trend = put(layout, "article", "", "wide");
      heading(
        trend,
        "chart-timeline-variant",
        tr("Komfort & Effizienz im Verlauf", "Comfort & efficiency over time"),
      );
      const tabs = put(trend, "div", "", "tabs");
      const body = put(trend, "div");
      const localDate = new Intl.DateTimeFormat("sv-SE", {
        timeZone: this.client.config.time_zone,
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
      });
      // Calendar indices in the plant's time zone avoid 23/25-hour day errors.
      const dayIndex = (ms) => Date.parse(localDate.format(ms)) / 86400000;
      const today = dayIndex(Date.now());
      const calendar = Object.fromEntries(
        Object.entries(series || {}).map(([k, days]) => [
          k,
          days.map((d) => {
            const start = dayIndex(d.start);
            return { ...d, start, end: start + 1 };
          }),
        ]),
      );
      const renderTrend = (span) => {
        body.replaceChildren();
        for (const b of tabs.children)
          b.setAttribute(
            "aria-pressed",
            String(Number(b.dataset.span) === span),
          );
        const totals = summarizeDays(calendar, today - span, today);
        put(
          body,
          "small",
          tr(
            "Abgeschlossene Kalendertage aus HA. Fehlende Tage werden nicht hochgerechnet.",
            "Completed HA calendar days. Gaps are never extrapolated.",
          ),
        );
        if (!series)
          put(
            body,
            "p",
            tr(
              "Keine HA-Statistik erreichbar. Prüfe Recorder und Statistikfreigabe der Sensoren.",
              "No HA statistics. Check Recorder and sensor statistics.",
            ),
          );
        line(
          body,
          tr("Strom · Tage mit Daten ", "Power · days recorded ") +
            totals.days +
            "/" +
            span,
          number(totals.power, " kWh"),
        );
        line(
          body,
          tr(
            "Arbeitszahl · gemeinsame Tage ",
            "Performance factor · paired days ",
          ) + totals.paired,
          number(totals.cop),
        );
        line(body, tr("Außenmittel", "Outdoor mean"), temp(totals.outdoor));
        for (const [id, info] of Object.entries(totals.rooms)) {
          line(
            body,
            nameOf(id) +
              tr(" · Mittel aus ", " · mean of ") +
              info.count +
              (info.count === 1 ? tr(" Tag", " day") : tr(" Tagen", " days")),
            temp(info.mean),
          );
        }
        if (span <= 7) {
          const recent = span === 1 ? analysis.day : analysis.week;
          const coverage = recent?.coverage?.cold;
          put(
            body,
            "h3",
            tr("Unter Komfortgrenze · letzte ", "Below comfort floor · past ") +
              span * 24 +
              " h",
          );
          if (recent?.cold != null && coverage > 0) {
            line(
              body,
              tr("Referenzraum", "Reference room"),
              number(recent.cold, " h") +
                " · " +
                number(
                  Math.min(100, (10000 * recent.cold) / (24 * span * coverage)),
                  " %",
                ),
            );
            put(
              body,
              "small",
              tr(
                "Anteil an der erfassten Zeit. Datenabdeckung ",
                "Share of recorded time. Coverage ",
              ) + number(coverage, " %"),
            );
            if (coverage >= 75 && recent.cold > span * 12)
              put(
                body,
                "p",
                tr(
                  "Mehr als die Hälfte des Zeitraums zu kühl. Prüfe Zeitprogramm und Referenzfühler, bevor du den Sollwert erhöhst.",
                  "Too cold for over half this period. Check schedule and reference sensor before increasing the target.",
                ),
              );
          }
          for (const [id] of circuits) {
            const h = comfortHours(
              rows,
              id,
              r.observed - span * 86400,
              r.observed,
            );
            line(
              body,
              nameOf(id),
              h.hours
                ? number(h.cold, " h") +
                    tr(" von ", " of ") +
                    number(h.hours, " h")
                : tr("Sammelt Messpaare", "Collecting pairs"),
            );
          }
          put(
            body,
            "small",
            tr(
              "Einzelne Kreise ab Advisor 2.0. Nur Messpaare mit höchstens 20 Minuten Abstand zählen.",
              "Individual circuits since Advisor 2.0. Gaps above 20 minutes are excluded.",
            ),
          );
        } else
          put(
            body,
            "p",
            tr(
              "Tagesmittel zeigen das Temperaturniveau. Stunden unter wechselnden Sollwerten lassen sich daraus nicht ableiten.",
              "Daily means cannot establish hours below changing targets.",
            ),
          );
        if (totals.paired >= 3 && totals.cop != null) {
          const prev = summarizeDays(calendar, today - 2 * span, today - span);
          if (
            prev.cop > 0 &&
            prev.paired >= span * 0.8 &&
            totals.paired >= span * 0.8
          ) {
            const delta = 100 * (totals.cop / prev.cop - 1);
            line(
              body,
              tr(
                "Arbeitszahl zum Vorzeitraum",
                "Performance vs previous period",
              ),
              number(delta, " %"),
            );
            if (delta < -10)
              put(
                body,
                "p",
                tr(
                  "Prüfe Außentemperatur, Warmwasseranteil und Abtauungen im Vergleichszeitraum. Mehr Strom pro kWh Wärme kann wetterbedingt sein.",
                  "Compare weather, hot water share and defrosts. Increased electricity per unit of heat may reflect weather.",
                ),
              );
          }
        }
      };
      this.ranges ??= new Map();
      for (const [span, label] of [
        [1, tr("Tag", "Day")],
        [7, tr("Woche", "Week")],
        [30, tr("30 Tage", "30 days")],
        [365, tr("365 Tage", "365 days")],
      ]) {
        const button = put(tabs, "button", label);
        button.dataset.span = span;
        button.onclick = () => {
          this.ranges.set(entry_id, span);
          renderTrend(span);
        };
      }
      renderTrend(this.ranges.get(entry_id) || 7);
      const peers = put(layout, "article", "", "wide");
      heading(
        peers,
        "chart-bell-curve",
        tr("Vergleich mit ähnlichen Anlagen", "Peer comparison"),
      );
      if (fleet.status === "ready") {
        const own = fleet.own;
        put(
          peers,
          "p",
          tr("Deine Anlage / Median · ", "Your plant / median · ") +
            number(own.band) +
            tr(" bis unter ", " to below ") +
            temp(own.band + 5) +
            " · " +
            number(own.minutes / 60, " h") +
            " · " +
            fmt(fleet.at * 1000),
        );
        for (const [k, label, scale] of [
          ["cop", tr("Heiz-Arbeitszahl", "Heating performance factor"), 100],
          ["starts", tr("Starts je 24 h", "Starts per 24 h"), 10],
          ["defrost", tr("Abtauungen je 24 h", "Defrosts per 24 h"), 10],
        ]) {
          if (fleet.medians[k] != null)
            line(
              peers,
              label,
              number(own[k] / scale) + " / " + number(fleet.medians[k] / scale),
            );
        }
        const ratio = own.cop / fleet.medians.cop;
        if (ratio < 0.9)
          put(
            peers,
            "p",
            tr(
              "Deine Heiz-Arbeitszahl liegt mehr als 10 % unter dem Median. Vergleiche zuerst Vorlauf, Abtauungen und Wärmebedarf über mehrere Tage. Ändere die Heizkurve nur bei passendem Raumkomfort.",
              "Heating efficiency is over 10% below the median. Compare flow temperature, defrosts and heat demand over several days. Check comfort before adjusting the curve.",
            ),
          );
        if (
          fleet.medians.starts > 0 &&
          own.starts > 1.25 * fleet.medians.starts
        )
          put(
            peers,
            "p",
            tr(
              "Mehr als 25 % zusätzliche Starts. Prüfe Taktlängen und offene Heizflächen, bevor du Einstellungen änderst.",
              "Over 25% more starts. Check cycle lengths and open circuits before adjusting settings.",
            ),
          );
        put(
          peers,
          "small",
          tr(
            "Mindestens zehn andere gemeldete Anlagen pro Kennzahl, gleiches Modell, Navigator-Familie und Temperaturband. Letzte Meldung je Anlage in 30 Tagen. Gebäude und Nutzung können abweichen. Kein Effizienznachweis.",
            "At least ten other reported plants per metric, same model, Navigator family and temperature band. Latest report per plant in 30 days. Buildings and usage vary. This is an observational comparison.",
          ),
        );
      } else {
        put(
          peers,
          "p",
          {
            off: tr(
              "Ausgeschaltet. Freiwillige Teilnahme über Neu konfigurieren → Telemetrie. Die lokale Beratung funktioniert unabhängig davon.",
              "Off. Optional participation via Reconfigure → Telemetry. Local advice works independently.",
            ),
            setup: tr(
              "Prüfe Modell, Navigator und Optimizer-Modus.",
              "Check model, Navigator and optimizer mode.",
            ),
            waiting: tr(
              "Für den nächsten Tagesbericht werden vier beobachtete Stunden im selben 5-K-Bereich und mindestens 1 kWh Heizstrom nach Freigabe benötigt.",
              "The next daily report needs four observed hours in one 5 K band and at least 1 kWh heating electricity after consent.",
            ),
            collecting: tr(
              "Beitrag angenommen. Für den Median fehlen noch vergleichbare Anlagen. Mindestens zehn andere Kennungen sind erforderlich.",
              "Contribution accepted. A median needs at least ten other comparable plant IDs.",
            ),
            unavailable: tr(
              "Vergleich derzeit nicht erreichbar. Nächster Versuch mit dem nächsten geeigneten Tagesbericht.",
              "Comparison unavailable. The next eligible daily report will try again.",
            ),
          }[fleet.status],
        );
      }
      if (!old && circuits.length) {
        const learning = put(layout, "article");
        heading(
          learning,
          "chart-line",
          tr("Was dein Haus gelernt hat", "Local learning"),
        );
        put(
          learning,
          "p",
          tr(
            "Prognose für eine Stunde aus ähnlichen Außentemperaturen (±3 °C), gleichem Soll, gleicher Kurve und gleichem Startzustand. Die neuesten Messungen prüfen das Modell.",
            "One-hour forecast using similar outdoor temperatures (±3 °C), the same target, curve and initial running state. The latest observations test the model.",
          ),
        );
        for (const [id, c] of circuits) {
          const m = roomModel(rows, id, r);
          put(learning, "h3", nameOf(id));
          if (
            c.room == null ||
            c.target == null ||
            r.outdoor == null ||
            typeof r.running !== "boolean" ||
            r.cooling
          ) {
            put(
              learning,
              "p",
              tr(
                "Benötigt Raum-, Soll- und Außentemperatur sowie Betriebszustand außerhalb der Kühlung.",
                "Needs room, target and outdoor temperatures and operating status outside cooling.",
              ),
            );
            continue;
          }
          line(
            learning,
            tr("Passende Stunden", "Matching hours"),
            String(m.count),
          );
          if (m.count < 24)
            put(
              learning,
              "small",
              tr(
                "Für den ersten Test fehlen noch ",
                "Hours needed before testing: ",
              ) +
                (24 - m.count) +
                tr(" passende Stunden.", ""),
            );
          else {
            line(learning, tr("Teststunden", "Test hours"), String(m.tests));
            line(
              learning,
              tr(
                "Mittlerer Fehler · Modell / gleichbleibend",
                "Mean error · model / unchanged",
              ),
              m.error.toFixed(3) + " / " + m.baseline.toFixed(3) + " K",
            );
            if (m.forecast != null)
              line(
                learning,
                tr("In etwa einer Stunde", "In about one hour"),
                temp(m.forecast),
              );
            else
              put(
                learning,
                "small",
                tr(
                  "Noch kein verlässlicher Vorteil gegenüber einer gleichbleibenden Temperatur.",
                  "No reliable improvement over unchanged temperature yet.",
                ),
              );
          }
        }
      }
      const review = put(layout, "details");
      review.dataset.id = entry_id + "-review";
      review.open = expanded.has(review.dataset.id);
      put(
        review,
        "summary",
        tr(
          "Erfolgskontrolle nach Heizkurvenänderungen",
          "Review heating curve changes",
        ),
      );
      put(
        review,
        "p",
        tr(
          "Vergleich der Raumtemperatur vor und nach dem Beginn der aktuellen Einstellung. Auch die erste Beobachtung startet einen Zeitraum. Wetter, Sollwerte und Nutzung können das Ergebnis beeinflussen.",
          "Room temperatures before and after the current setting was first observed. Initial observation also starts a period. Weather, targets and use can affect the result.",
        ),
      );
      for (const [id] of circuits) {
        const outcome = curveOutcome(rows, id, r.observed);
        if (!outcome) {
          put(
            review,
            "small",
            nameOf(id) +
              tr(
                " · Für den Komfortvergleich fehlen ein einzelner beobachteter Kurvenwechsel oder je 20 von 24 Stunden davor und danach mit stabiler Kurve, gleichem Soll und gleicher Grenze.",
                " · Needs a single observed curve change and 20 of 24 hours on each side with a stable curve and the same target and floor.",
              ),
          );
          continue;
        }
        review.open = true;
        line(
          review,
          nameOf(id) + " · " + fmt(outcome.pivot * 1000),
          number(outcome.before, " %") + " → " + number(outcome.after, " %"),
        );
        put(
          review,
          "p",
          tr(
            "Zeit unter Komfortgrenze, 24 h vor und nach der Änderung. Wetter und Nutzung können mitwirken.",
            "Time below the comfort floor, 24 h before and after the change. Weather and use can affect results.",
          ),
        );
      }
      for (const [id, started] of Object.entries(epochs)) {
        const pivot = dayIndex(started * 1000);
        const length = Math.min(7, today - pivot - 1);
        put(review, "h3", nameOf(id) + " · " + fmt(started * 1000));
        if (length < 1) {
          put(
            review,
            "p",
            tr(
              "Warte auf den ersten vollständigen Folgetag.",
              "Waiting for a complete day.",
            ),
          );
          continue;
        }
        const before = summarizeDays(calendar, pivot - length, pivot);
        const after = summarizeDays(calendar, pivot + 1, pivot + 1 + length);
        const a = before.rooms[id],
          b = after.rooms[id];
        if (a?.count !== length || b?.count !== length) {
          put(
            review,
            "p",
            tr(
              "Tagesmittel vor oder nach der Einstellung fehlen.",
              "Missing daily readings before or after this setting.",
            ),
          );
          continue;
        }
        line(
          review,
          tr("Je ", "Each ") + length + tr(" Tage", " days"),
          temp(a.mean) + " → " + temp(b.mean),
        );
        line(
          review,
          tr("Außenmittel", "Outdoor mean"),
          temp(before.outdoor) + " → " + temp(after.outdoor),
        );
        put(
          review,
          "small",
          tr("Änderung im Raum ", "Room change ") +
            number(b.mean - a.mean, " K") +
            tr(
              " · Vergleiche mit deinem damaligen Komfortziel. Kein Nachweis einer Einsparung.",
              " · Compare with your target at the time. This does not prove savings.",
            ),
        );
      }
      if (!Object.keys(epochs).length)
        put(
          review,
          "p",
          tr("Noch keine Heizkurve erfasst.", "No heating curve recorded yet."),
        );
      const v = r.readings || {},
        grid = put(layout, "div", "", "metrics");
      for (const [name, label, val, unit, tone] of [
        [
          "heat-pump-outline",
          tr("Wärmepumpe", "Heat pump"),
          r.watts,
          " W",
          "blue",
        ],
        ["solar-power", labels.pv, v.pv, " W", "gold"],
        ["transmission-tower-export", labels.export, v.export, " W", ""],
        ["battery-medium", labels.soc, v.soc, " %", ""],
      ]) {
        const card = put(grid, "article"),
          labelRow = put(card, "div", "", "label");
        icon(labelRow, name, tone);
        put(labelRow, "span", label);
        put(card, "b", number(val, unit), "value");
      }
      const trialText = (row) => {
        const t = row.trial;
        const action = {
          wait: tr("Abwarten", "Wait"),
          water: tr("Warmwasser erwärmen", "Heat water"),
          heat: tr("Vorausheizen", "Preheat"),
          store: tr("Akku priorisieren", "Prioritise battery"),
          export: tr("Einspeisen", "Export"),
          defer: tr("Heizen verschieben", "Defer heating"),
        };
        return [
          action[t.action],
          messages[t.reason] || explain({ ...row, reason: t.reason }),
          ...(t.kwh
            ? [
                number(t.watts, " W") + " × 15 min",
                number(t.kwh, " kWh"),
                tr("Zusätzlicher Netzbezug ", "Extra grid demand ") +
                  number(t.grid_w, " W"),
                tr("Potenzial ", "Potential ") + number(t.eur, " €"),
              ]
            : []),
        ].join(" · ");
      };
      const last = rows.filter((x) => !x.imported).at(-1);
      if (mode === "simulate" || last?.insights?.length) {
        const preview = put(layout, "article", "", "wide");
        heading(
          preview,
          "flask-outline",
          mode === "simulate"
            ? tr("Was wäre jetzt sinnvoll?", "What if?")
            : tr("Hinweise zur letzten Messung", "Latest observations"),
        );
        if (mode === "simulate" && live?.trial)
          put(preview, "p", trialText(live));
        if (last?.insights?.length)
          put(
            preview,
            "p",
            stamp(last) +
              " · " +
              last.insights
                .map((k) => messages[k] || explain({ ...last, reason: k }))
                .join(" · "),
          );
        put(
          preview,
          "small",
          tr(
            "Frühes Experiment · Prognosen können falsch liegen. Keine Schaltbefehle.",
            "Early experiment · Forecasts can be wrong. No commands.",
          ),
        );
      }
      const balance = put(layout, "article");
      heading(
        balance,
        "home-battery-outline",
        tr("Wohin geht der Strom?", "Where does the power go?"),
      );
      for (const [k, l, u] of [
        ["house", tr("Haus inkl. Auto", "House incl. EV"), " W"],
        ["ev", "Wallbox", " W"],
        ["load", tr("Weitere Last", "Other load"), " W"],
        ["heater", tr("iDM-Heizstab", "iDM heater"), " W"],
        ["thor", "AC THOR", " W"],
      ])
        line(
          balance,
          l,
          v[k] == null
            ? statuses[sources[k]?.status] ||
                tr("Quelle prüfen", "Check source")
            : number(v[k], u),
        );
      const localHour = new Intl.DateTimeFormat("en-GB", {
        timeZone: this.client.config.time_zone,
        hour: "2-digit",
        hourCycle: "h23",
      });
      const buckets = Array(24).fill(0);
      for (const row of rows)
        if (!row.imported && Number.isFinite(row.readings?.house))
          buckets[Number(localHour.format(row.observed * 1000))]++;
      const nightCount = buckets.slice(0, 6).reduce((sum, n) => sum + n, 0);
      const completeHours = buckets.filter((n) => n >= 4).length;
      const unavailable = {
        night:
          Math.min(8, nightCount) + tr("/8 Nachtwerte", "/8 night readings"),
        future:
          completeHours < 24
            ? completeHours + tr("/24 Laststunden", "/24 load hours")
            : tr("24 PV-Stunden fehlen", "Need 24 solar hours"),
        store: settings.capacity
          ? tr("Ladestand prüfen", "Check charge")
          : tr("Kapazität fehlt", "Set capacity"),
        surplus: tr(
          "Einspeisung und Entladung prüfen",
          "Check export and discharge",
        ),
      };
      for (const [k, l, u] of [
        ["surplus", tr("Freier Überschuss", "Net surplus"), " W"],
        ["night", tr("Nachtbedarf 0–6 Uhr", "Night demand 00–06"), " kWh"],
        ["reserve", tr("Akku-Reserve", "Battery reserve"), " %"],
        ["store", tr("Zur Reserve fehlen", "Reserve shortfall"), " kWh"],
        ["future", tr("Überschuss nächste 24 h", "Next 24 h surplus"), " kWh"],
      ])
        line(
          balance,
          l,
          r.energy?.[k] == null ? unavailable[k] : number(r.energy[k], u),
        );
      line(
        balance,
        tr("Bezug / Einspeisung", "Import / export"),
        number(r.price) +
          " / " +
          (settings.feed_known
            ? number(settings.feed, " €/kWh")
            : tr("Tarif offen", "Tariff missing")),
      );
      put(
        balance,
        "small",
        tr(
          "Die Einspeisung enthält bereits Hauslast und Auto. Für die Vorschau braucht jede Stunde des Tages vier Messungen der Hauslast sowie eine PV-Prognose.",
          "Export already reflects house and car loads. Each hour needs four household readings and a solar forecast.",
        ),
      );
      const model = put(layout, "article");
      heading(
        model,
        "home-thermometer-outline",
        tr("Wie lange bleibt es warm?", "How long will it stay warm?"),
      );
      line(
        model,
        tr("Raum / aktives Heizsoll", "Room / active heating target"),
        number(r.indoor, " °C") + " / " + number(r.target, " °C"),
      );
      line(
        model,
        tr("Geschätzter Spielraum", "Estimated margin"),
        r.cold
          ? tr("Grenze unterschritten", "Already below floor")
          : number(r.energy?.margin, " h"),
      );
      for (const [k, l] of [
        ["cool", tr("Heizpause", "Idle")],
        ["lag", tr("Nachwärme bis 90 min", "Residual heat up to 90 min")],
        ["wind", tr("Wind ab 5 m/s", "Wind ≥5 m/s")],
        ["calm", tr("Wenig Wind", "Light wind")],
        ["sun", tr("Sonne ab 200 W/m²", "Sun ≥200 W/m²")],
        ["shade", tr("Wenig Sonne", "Low light")],
      ]) {
        const m = analysis.model?.[k];
        line(
          model,
          l,
          m?.rate == null
            ? (m?.n || 0) + tr("/8 Intervalle", "/8 intervals")
            : number(m.rate, " °C/h") + " · n=" + m.n,
        );
      }
      put(
        model,
        "small",
        tr(
          "Ab 8 Intervallen je Gruppe. Wind und Sonne sind auf 10 K Innen-Außen-Abstand umgerechnet. Schätzung ohne Komfortgarantie.",
          "Needs 8 intervals per group. Weather rates normalised to a 10 K indoor-outdoor difference. Comfort is not guaranteed.",
        ),
      );
      const outlook = put(layout, "article");
      if (advisor?.stage) {
        const w = advisor.window,
          plan = advisor.plan;
        heading(
          outlook,
          "calendar-clock",
          tr("Dein 24-Stunden-Plan", "Your 24-hour plan"),
          "gold",
        );
        if (w && Date.parse(w.start) + w.hours * 3600000 > Date.now()) {
          put(
            outlook,
            "small",
            tr("Vorschlag für Warmwasser", "Suggested hot water window"),
          );
          put(
            outlook,
            "b",
            fmt(w.start) +
              " – " +
              fmt(Date.parse(w.start) + w.hours * 3600000, "time") +
              tr(" Uhr", ""),
            "value",
          );
          put(
            outlook,
            "p",
            w.expected_pv_kwh != null
              ? tr(
                  `In diesem Zeitraum werden ${number(w.expected_pv_kwh, " kWh")} Solarstrom erwartet. Wie viel nach dem Hausverbrauch übrig bleibt, ist noch offen.`,
                  `Solar generation of ${number(w.expected_pv_kwh, " kWh")} is expected in this window. Household use will reduce the available surplus.`,
                )
              : tr(
                  "Der Advisor erwartet in diesem Zeitraum niedrige Wärmekosten.",
                  "The advisor expects low heating costs in this window.",
                ),
          );
        } else
          put(
            outlook,
            "p",
            tr(
              "Aktuell gibt es keinen Zeitvorschlag für Warmwasser.",
              "No hot water window is available right now.",
            ),
          );
        put(
          outlook,
          "p",
          tr(
            "Frühes Experiment. Der Vorschlag kann falsch liegen und startet die Anlage nicht.",
            "Early experiment. The suggestion can be wrong and never starts the heat pump.",
          ),
          "muted",
        );
        if (plan.dhw_window_conflicts_with_expensive_hours)
          put(
            outlook,
            "p",
            tr(
              "Achtung, dieser Zeitraum überschneidet sich mit hohen Strompreisen.",
              "This window overlaps with high electricity prices.",
            ),
          );
        if (
          plan.predicted_heat_demand_kwh != null ||
          plan.expected_pv_kwh != null
        ) {
          put(
            outlook,
            "h3",
            tr("Für die nächsten 24 Stunden", "Next 24 hours"),
          );
          line(
            outlook,
            tr("Wärmebedarf", "Heat demand"),
            number(plan.predicted_heat_demand_kwh, " kWh"),
          );
          line(
            outlook,
            tr("PV-Erzeugung", "Solar generation"),
            number(plan.expected_pv_kwh, " kWh"),
          );
          put(
            outlook,
            "small",
            tr(
              "Wärmebedarf ist die benötigte Wärme. Wie viel Strom die Pumpe dafür braucht, hängt von ihrer Effizienz ab.",
              "Heat demand is thermal energy. Electrical consumption depends on heat pump efficiency.",
            ),
          );
        }
        for (const [id, phase] of Object.entries(
          advisor.curve_observations || {},
        )) {
          const circuit = id.toUpperCase();
          const start = fmt(phase.started * 1000);
          const earliest = fmt(phase.earliest * 1000);
          const curve = number(phase.curve);
          put(
            outlook,
            "h3",
            tr(
              `Heizkurve HK ${circuit} · Beobachtungsphase`,
              `Heating curve HC ${circuit} · Observation period`,
            ),
          );
          put(
            outlook,
            "p",
            tr(
              `Wir beobachten die Einstellung ${curve} seit dem ${start}.`,
              `Monitoring the setting ${curve} since ${start}.`,
            ),
          );
          line(
            outlook,
            tr("Tage mit Messwerten", "Days with readings"),
            `${phase.days} / ${phase.required}`,
          );
          put(
            outlook,
            "small",
            phase.earliest * 1000 > Date.now()
              ? tr(
                  `Nächste Bewertung frühestens am ${earliest} Uhr.`,
                  `Next review no earlier than ${earliest}.`,
                )
              : tr(
                  "Für die Bewertung fehlen noch Tage mit Raumtemperatur und Sollwert.",
                  "Waiting for more days with room temperature and setpoint readings.",
                ),
          );
        }
      } else {
        heading(
          outlook,
          "weather-partly-cloudy",
          tr("Ausblick fürs Heizen", "Heating outlook"),
          "gold",
        );
        if (r.window) {
          put(outlook, "b", fmt(r.window) + tr(" Uhr", ""), "value");
          put(
            outlook,
            "small",
            [
              number(r.temperature, " °C"),
              number(r.cloud, tr(" % Wolken", "% cloud")),
              r.forecast_price != null
                ? number(r.forecast_price, " €/kWh")
                : "",
              r.solar != null ? number(r.solar, " W PV") : "",
            ]
              .filter(Boolean)
              .join("  ·  "),
          );
          put(
            outlook,
            "p",
            tr(
              `Von ${r.samples} Wetterstunden schnitt diese am besten ab. Wärme und ${r.solar == null ? "wenig Bewölkung" : "hohe PV-Leistung"} verbessern die Bewertung.`,
              `This hour ranked highest among ${r.samples} forecast hours. Warm weather and ${r.solar == null ? "low cloud cover" : "high solar output"} improve the score.`,
            ),
          );
          put(
            outlook,
            "p",
            tr(
              "Es ist kein Start geplant. Die Prognose ist experimentell und kann falsch liegen.",
              "No start is scheduled. This experimental forecast can be wrong.",
            ),
            "muted",
          );
          if (r.solar == null || r.forecast_price == null)
            put(
              outlook,
              "p",
              tr("Ohne vollständige Daten für ", "No complete data for ") +
                [
                  r.solar == null ? tr("PV-Prognose", "solar forecast") : "",
                  r.forecast_price == null ? tr("Strompreis", "tariff") : "",
                ]
                  .filter(Boolean)
                  .join(tr(" und ", " and ")) +
                ".",
              "muted",
            );
        } else
          put(
            outlook,
            "p",
            tr("Keine Wetterprognose verfügbar.", "No forecast available."),
          );
      }
      const detail = put(layout, "article");
      heading(
        detail,
        "water-thermometer-outline",
        tr("Was passiert gerade?", "Current readings"),
        "blue",
      );
      for (const k of ["runtime", "dhw_gap", "heater", "thor", "battery"])
        line(
          detail,
          labels[k],
          number(v[k], { runtime: " min", dhw_gap: " °C" }[k] || " W"),
        );
      line(
        detail,
        tr("Leistungsgrenze", "Power limit"),
        r.limit_kw === -1 ? tr("Keine", "None") : number(r.limit_kw, " kW"),
      );
      put(
        detail,
        "p",
        tr(
          "Ein positiver Temperaturabstand zeigt, wie viel bis zum Warmwassersoll fehlt. AC THOR und der iDM-Heizstab werden getrennt gemessen.",
          "A positive temperature gap shows how far hot water is below target. AC THOR and the iDM heater are measured separately.",
        ),
        "muted",
      );
      if (days?.length) {
        const outlookDays = put(layout, "article", "", "wide");
        heading(
          outlookDays,
          "calendar-range",
          tr("Ausblick ab morgen", "Outlook from tomorrow"),
          "blue",
        );
        const tabs = put(outlookDays, "div", "", "tabs");
        const report = put(outlookDays, "div");
        const choices = [1, 3, 7];
        this.horizons ??= new Map();
        const renderDays = (n) => {
          this.horizons.set(entry_id, n);
          report.replaceChildren();
          [...tabs.children].forEach((el, i) =>
            el.setAttribute("aria-pressed", String(choices[i] === n)),
          );
          const selected = days.slice(0, n);
          const valid = selected.filter((x) => x.heat != null);
          const total = valid.reduce((sum, x) => sum + x.heat, 0);
          const max = Math.max(1, ...valid.map((x) => x.heat));
          put(
            report,
            "h3",
            valid.length
              ? number(Math.round(total * 10) / 10, " kWh ") +
                  tr("Wärme", "heat")
              : tr("Wärmebedarf noch offen", "Heat demand unavailable"),
          );
          put(
            report,
            "small",
            tr(
              `Schätzung für ${valid.length} von ${n} Tagen mit Daten. Fehlende Tage sind nicht eingerechnet.`,
              `Estimate covers ${valid.length} of ${n} days. Missing days are excluded.`,
            ),
          );
          for (const row of selected) {
            const date = new Date(row.date + "T12:00:00Z").toLocaleDateString(
              de ? "de-DE" : "en-GB",
              {
                timeZone: "UTC",
                weekday: "short",
                day: "numeric",
                month: "short",
              },
            );
            const dayBox = put(report, "div", "", "daily");
            const top = put(dayBox, "div", "", "row");
            put(top, "b", date);
            put(
              top,
              "span",
              row.source
                ? number(row.low, "°") + " – " + number(row.high, " °C")
                : tr("Wetter fehlt", "Weather unavailable"),
            );
            if (!row.source) continue;
            if (row.heat != null) {
              const strip = put(dayBox, "div", "", "strip");
              put(strip, "div").style.width = (row.heat / max) * 100 + "%";
            }
            put(
              dayBox,
              "p",
              tr("Wärme ", "Heat ") +
                number(row.heat, " kWh") +
                " · " +
                tr("Heizstrom ", "Heating electricity ") +
                number(row.power, " kWh"),
            );
            put(
              dayBox,
              "small",
              "PV " +
                number(row.pv, " kWh") +
                " · " +
                (row.source === "daily"
                  ? tr("Tagesmittel aus Tief und Hoch", "Mean of high and low")
                  : tr("Stundenwerte", "Hourly data")),
            );
          }
          put(
            report,
            "p",
            tr(
              "Der Balken zeigt den Wärmebedarf. Heizstrom ist der geschätzte Strombedarf der Wärmepumpe ohne Warmwasser und Heizstab. Ein Strich bedeutet, dass Daten fehlen.",
              "Bars show heat demand. Heating electricity excludes hot water and auxiliary heaters. A dash means insufficient data.",
            ),
            "muted",
          );
          if (valid.length)
            put(
              report,
              "p",
              tr("Berechnet mit ", "Based on ") +
                number(valid[0].indoor, " °C ") +
                tr(
                  "Raumtemperatur und dem gelernten Wärmeverlust.",
                  "indoor temperature and learned heat loss.",
                ) +
                (valid[0].cop
                  ? tr(
                      " Für den Strombedarf wird durch die gemessene Leistungszahl geteilt (COP ",
                      " Electricity uses the observed heating COP (",
                    ) +
                    number(valid[0].cop) +
                    ")."
                  : ""),
              "muted",
            );
        };
        for (const n of choices) {
          const button = put(
            tabs,
            "button",
            n + tr(n === 1 ? " Tag" : " Tage", n === 1 ? " day" : " days"),
          );
          button.onclick = () => renderDays(n);
        }
        renderDays(this.horizons.get(entry_id) || 3);
      }
      if (network) {
        const card = put(layout, "article", "", "wide");
        heading(
          card,
          "transmission-tower",
          tr("Netzsignale und Eingriffe", "Grid signals and actions"),
        );
        put(
          card,
          "small",
          tr("Aufzeichnung seit ", "Recording since ") +
            fmt(network.since * 1000) +
            tr(" · bis zu 14 Tage", " · up to 14 days"),
        );
        const ev = network.events;
        const count = (k) => ev.filter((x) => x.kind === k).length;
        const colors = de
          ? {
              Red: "Rot",
              Yellow: "Gelb",
              Green: "Grün",
              Supergreen: "Supergrün",
            }
          : {};
        const color = (s) => colors[s] || s || tr("Unbekannt", "Unknown");
        const watts = (n) => (n == null ? tr("frei", "free") : number(n, " W"));
        const sg = count("sg"),
          limited = count("limit");
        put(card, "h3", "SG Ready · " + color(network.sg));
        line(
          card,
          tr("Beobachtete Wechsel", "Observed transitions"),
          String(sg),
        );
        put(
          card,
          "small",
          tr(
            "Die Farbe kommt vom Regler. Der erste Wert zählt nicht als Wechsel. Kurze Signale zwischen Abfragen können fehlen.",
            "The controller reports the colour. Initial values do not count as changes. Short signals between polls can be missed.",
          ),
        );
        put(
          card,
          "h3",
          "EEBUS · " +
            (network.control
              ? tr("Steuerzugang eingerichtet", "Control access configured")
              : tr("Keine Steuerfreigabe", "Control disabled")),
        );
        line(
          card,
          tr("Bestätigte Begrenzungen", "Confirmed limits"),
          String(limited),
        );
        line(
          card,
          tr("Bestätigte Freigaben", "Confirmed releases"),
          String(count("release")),
        );
        put(
          card,
          "small",
          tr(
            "Gezählt werden zurückgelesene Änderungen über die Bridge-Schnittstelle an Register 4108. Verlängerungen zählen nicht erneut. Die Grenze sagt nicht, wie viel Strom tatsächlich eingespart wurde.",
            "Counts verified register 4108 changes through the bridge interface. Renewals do not count again. A limit does not prove savings.",
          ),
        );
        const eventList = put(card, "details", "", "events");
        eventList.dataset.id = entry_id + "grid";
        put(
          eventList,
          "summary",
          tr("Zeitpunkte und Werte", "Times and values"),
        );
        eventList.ontoggle = () => {
          if (!eventList.open || eventList.childElementCount > 1) return;
          if (!ev.length)
            put(
              eventList,
              "p",
              tr("Noch keine Signale erfasst.", "No signals recorded yet."),
            );
          for (const x of ev.slice().reverse()) {
            const names = {
              baseline:
                "SG · " + tr("Erster Wert ", "Initial value ") + color(x.after),
              gap: "SG · " + tr("Datenlücke", "Data gap"),
              sg: "SG · " + color(x.before) + " → " + color(x.after),
              limit: tr("Begrenzt", "Limited"),
              release: tr("Freigegeben", "Released"),
              external: tr("Extern geändert", "Changed externally"),
            };
            const suffix = ["limit", "release", "external"].includes(x.kind)
              ? " · " + watts(x.before) + " → " + watts(x.after)
              : "";
            put(
              eventList,
              "p",
              fmt(x.at * 1000) + " · " + names[x.kind] + suffix,
            );
          }
        };
        eventList.open = expanded.has(eventList.dataset.id);
      }
      const reports = put(layout, "article", "", "wide");
      heading(
        reports,
        "chart-timeline-variant",
        tr("Was ist passiert?", "What happened?"),
      );
      const tabs42 = put(reports, "div", "", "tabs"),
        body42 = put(reports, "div");
      for (const [k, l] of [
        ["day", "24 h"],
        ["week", tr("7 Tage", "7 days")],
        ["fit", tr("Prognosecheck", "Accuracy")],
      ]) {
        const btn = put(tabs42, "button", l);
        btn.onclick = () => {
          for (const b of tabs42.children) {
            b.setAttribute("aria-pressed", String(b === btn));
            b.classList.toggle("active", b === btn);
          }
          body42.replaceChildren();
          const data = analysis[k] || {};
          if (k === "fit") {
            put(
              body42,
              "p",
              tr(
                "Vortagsprognose / Messwert / Abweichung. Ab 90 % Tagesabdeckung. Nach drei geeigneten Tagen korrigieren wir die Vorschau um maximal 20 %.",
                "Previous forecast / actual / error. Requires 90% daily coverage. After three eligible days the correction is capped at 20%.",
              ),
            );
            for (const [key, name] of [
              ["power", tr("Heizstrom", "Heating electricity")],
              ["heat", tr("Wärme", "Heat")],
            ])
              line(
                body42,
                name +
                  " · " +
                  (data[key]?.days || 0) +
                  tr(" Lerntage", " learning days"),
                "× " +
                  number(data[key]?.factor) +
                  " · Ø |Δ| " +
                  number(data[key]?.mae, " kWh"),
              );
            for (const day of [...(analysis.scores || [])].reverse()) {
              put(body42, "h3", day.date);
              if (Object.keys(day).length === 1)
                put(
                  body42,
                  "small",
                  tr(
                    "Noch kein vollständiger Vergleich.",
                    "Insufficient coverage.",
                  ),
                );
              for (const [field, label] of [
                ["power", tr("Strom", "Power")],
                ["heat", tr("Wärme", "Heat")],
                ["cop", "COP"],
                ["pv", "PV"],
              ]) {
                const v = day[field];
                if (v)
                  line(
                    body42,
                    label + (field === "cop" ? "" : " (kWh)"),
                    [v.forecast, v.actual, v.error]
                      .map((n) => number(n))
                      .join(" / "),
                  );
              }
            }
            const check = analysis.review;
            line(
              body42,
              tr(
                "Überschuss beim nächsten Messpunkt noch da",
                "Surplus still available at next sample",
              ),
              (check?.available || 0) + " / " + (check?.checked || 0),
            );
            put(
              body42,
              "small",
              tr(
                "14 Tage · Stichproben zeigen keine durchgängige Leistung oder erzielte Ersparnis.",
                "14 days · Samples cannot prove sustained power or savings.",
              ),
            );
            return;
          }
          put(
            body42,
            "p",
            tr(
              "Teilwerte bei Lücken. Prozent = erfasster Zeitanteil. Strich = keine Daten.",
              "Partial totals where data is missing. Percent = time covered. Dash = no data.",
            ),
          );
          for (const [key, label, unit] of [
            ["power", tr("Heizstrom", "Heating electricity"), " kWh"],
            ["heat", tr("Heizwärme", "Heat"), " kWh"],
            ["cop", "COP", ""],
            ["water", tr("Warmwasserstrom", "Hot water electricity"), " kWh"],
            ["total", tr("Gesamtstrom WP", "Total HP electricity"), " kWh"],
            ["starts", tr("Starts", "Starts"), ""],
            ["running", tr("Laufzeit", "Runtime"), " h"],
            ["defrost", tr("Abtauungen", "Defrost cycles"), ""],
            ["heater", tr("Heizstab", "Heater"), " kWh"],
            ["thor", "AC THOR", " kWh"],
            ["cold", tr("Unter Komfortgrenze", "Below comfort floor"), " h"],
            ["simulations", tr("Virtuelle Lastfenster", "Virtual windows"), ""],
            [
              "potential",
              tr("Rechnerisches Potenzial", "Estimated potential"),
              " €",
            ],
          ])
            line(
              body42,
              label +
                (data.coverage?.[key] != null
                  ? tr(" · Abdeckung ", " · coverage ") +
                    number(data.coverage[key], "%")
                  : ""),
              number(data[key], unit),
            );
          line(
            body42,
            tr(
              "SG-Wechsel / Limits / Freigaben",
              "SG changes / limits / releases",
            ),
            ["sg", "limit", "release"]
              .map((x) => number(data.events?.[x]))
              .join(" / "),
          );
          put(
            body42,
            "small",
            tr(
              "0 Eingriffe des Advisors. Potenzial setzt voraus, dass die simulierte Energie späteren Netzbezug zum heutigen Preis ersetzt. Keine gemessene Ersparnis.",
              "0 advisor actions. Potential assumes simulated energy replaces later imports at the current price. No measured savings.",
            ),
          );
        };
        if (k === "day") btn.click();
      }
      const chart = put(layout, "article", "", "wide");
      heading(
        chart,
        "chart-timeline-variant",
        tr("Stromaufnahme der Wärmepumpe", "Heat pump electrical input"),
      );
      const points = rows.filter(
        (x) => Number.isFinite(x.watts) && x.observed > r.observed - 86400,
      );
      if (points.length >= 2) {
        const start = points[0],
          end = points.at(-1),
          hi = Math.max(...points.map((x) => x.watts)),
          lo = Math.min(...points.map((x) => x.watts));
        put(
          chart,
          "small",
          tr("Messbereich ", "Measured range ") +
            number(lo, " W") +
            " – " +
            number(hi, " W") +
            tr(" · bis zu 24 Stunden", " · up to 24 hours"),
        );
        const svg = document.createElementNS(
          "http://www.w3.org/2000/svg",
          "svg",
        );
        svg.setAttribute("class", "chart");
        svg.setAttribute("viewBox", "0 0 640 100");
        svg.setAttribute("preserveAspectRatio", "none");
        const xy = points.map((x) => [
          5 +
            (630 * (x.observed - start.observed)) /
              (end.observed - start.observed),
          90 - (80 * (x.watts - lo)) / Math.max(1, hi - lo),
        ]);
        const path = xy
          .map(
            ([x, y], i) =>
              (i && points[i].observed - points[i - 1].observed < 1500
                ? "L"
                : "M") +
              x +
              "," +
              y,
          )
          .join(" ");
        svg.innerHTML =
          '<path d="M0 10H640M0 50H640M0 90H640" stroke="var(--stroke)" stroke-dasharray="4 5"/><path d="' +
          path +
          '" stroke="#16a18f" stroke-width="3" vector-effect="non-scaling-stroke" fill="none" stroke-linejoin="round"/>' +
          xy
            .map(
              ([x, y]) =>
                '<circle cx="' + x + '" cy="' + y + '" r="4" fill="#16a18f"/>',
            )
            .join("");
        chart.append(svg);
        const axis = put(chart, "div", "", "row");
        put(axis, "small", stamp(start));
        put(axis, "small", stamp(end));
      } else
        put(
          chart,
          "p",
          tr(
            "Die Kurve erscheint ab zwei Leistungsmessungen.",
            "The chart needs two power readings.",
          ),
        );
      put(
        chart,
        "p",
        tr(
          "Alle 15 Minuten wird ein Messwert gespeichert. Veränderungen können auch durch Heizpläne oder andere Automationen entstehen.",
          "Readings are saved every 15 minutes. Heating schedules and other automations can also cause changes.",
        ),
        "muted",
      );
      const history = put(layout, "div", "", "wide");
      put(history, "h2", tr("Rückblick", "History"));
      put(
        history,
        "p",
        tr(
          `${rows.length} Einträge aus bis zu 14 Tagen. Öffne einen Tag für die Gründe zu jeder Messung.`,
          `${rows.length} records over up to 14 days. Select a day to see each assessment.`,
        ),
        "muted",
      );
      const groups = new Map();
      for (const row of rows.slice().reverse()) {
        const date = fmt(row.observed * 1000, "day");
        if (!groups.has(date)) groups.set(date, []);
        groups.get(date).push(row);
      }
      for (const [date, items] of groups) {
        const detail = put(layout, "details");
        detail.dataset.id = entry_id + date;
        const summary = put(
          detail,
          "summary",
          date + " · " + items.length + tr(" Messungen", " readings"),
        );
        const n = items.filter((x) => x.dhw).length;
        put(
          summary,
          "small",
          tr(
            `${n} Mal genug PV für zusätzliches Warmwasser`,
            `${n} solar hot water opportunities`,
          ),
        );
        const render = () => {
          if (detail.childElementCount > 1 || !detail.open) return;
          for (const row of items) {
            const box = put(detail, "article");
            put(box, "b", stamp(row) + " · " + number(row.watts, " W"));
            put(box, "p", messages[row.reason] || explain(row));
            if (row.trial)
              put(
                box,
                "p",
                tr("Simuliert · ", "Simulated · ") + trialText(row),
              );
            const vals = Object.entries(row.readings || {}).map(
              ([k, val]) =>
                (labels[k] || k) +
                " " +
                (typeof val === "boolean"
                  ? val
                    ? tr("ja", "yes")
                    : tr("nein", "no")
                  : number(
                      val,
                      { soc: " %", runtime: " min", dhw_gap: " °C" }[k] || " W",
                    )),
            );
            if (row.advisor?.window)
              vals.push(
                tr("Vorschlag ab ", "Suggested from ") +
                  fmt(row.advisor.window.start),
              );
            if (row.window)
              vals.push(
                tr("Frühere Wetterprognose ", "Earlier weather estimate ") +
                  fmt(row.window),
              );
            put(box, "small", vals.join(" · "));
          }
        };
        detail.ontoggle = render;
        if (expanded.has(detail.dataset.id)) {
          detail.open = true;
          render();
        }
      }
    }
    this.last = key;
  }
}
if (!customElements.get("idm-smart-optimizer"))
  customElements.define("idm-smart-optimizer", IdmSmartOptimizer);
