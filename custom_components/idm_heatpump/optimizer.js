// Admin-only data is loaded through the authenticated Home Assistant client.
class IdmSmartOptimizer extends HTMLElement {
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
</style><header><ha-menu-button></ha-menu-button> iDM Predictive Advisor</header><main></main>`;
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
    function explain(r) {
      const v = r.readings || {};
      switch (r.reason) {
        case "battery":
          return v.soc < 30
            ? tr(
                `Der Akku liegt mit ${number(v.soc, " %")} unter der Schwelle von 30 %. Das spricht gegen zusätzliches Aufheizen mit PV-Strom.`,
                `At ${number(v.soc, "%")}, the battery is below 30%. The optimizer would skip an extra hot water cycle.`,
              )
            : tr(
                `Der Akku liefert gerade ${number(v.battery, " W")}. Zusätzliches Aufheizen könnte ihn weiter entladen.`,
                `The battery is supplying ${number(v.battery, " W")}. Additional heating could drain it further.`,
              );
        case "limit":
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
              "Für eine Empfehlung fehlen aktuelle Werte für ",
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
            `Der Verdichter läuft erst ${number(v.runtime, " min")}. Die Auswertung wartet mindestens 10 Minuten ab.`,
            `The compressor has run for ${number(v.runtime, " min")}. The analysis waits at least 10 minutes.`,
          );
        case "window":
          return tr(
            "Für zusätzliches Warmwasser müssten PV-Erzeugung und Einspeisung jeweils mindestens 1.000 W erreichen.",
            "An extra hot water cycle requires at least 1,000 W of both PV output and grid export.",
          );
        case "surplus":
          return r.dhw
            ? tr(
                `Du speist ${number(v.export, " W")} ein. Dem Warmwasser fehlen noch ${number(v.dhw_gap, " °C")} zum Soll. Jetzt könnte sich Aufheizen lohnen.`,
                `You are exporting ${number(v.export, " W")}. Hot water is ${number(v.dhw_gap, " °C")} below target. Heating could make sense now.`,
              )
            : tr(
                "PV-Überschuss ist vorhanden. Das Warmwasser liegt aber weniger als 2 °C unter dem Soll oder bereits darüber.",
                "There is surplus solar power. Hot water is within 2 °C of target or above it.",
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
        : ["limit", "fault", "missing", "unavailable"].includes(r.reason)
          ? tr("Empfehlung pausiert", "Advice paused")
          : tr("Kein Warmwasser-Boost", "No extra hot water now");
    if (!systems.length)
      put(
        main,
        "p",
        tr("Keine aktive Beobachtung.", "No active observations."),
      );
    for (const { title, rows, entry_id, advisor } of systems) {
      const intro = put(main, "div", "", "row intro");
      put(intro, "b", title);
      const r = rows.at(-1);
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
      put(hero, "span", tr("Nur Beobachtung", "Observation only"), "tag");
      const old = stale(r) || r.imported;
      put(
        hero,
        "h1",
        old
          ? tr("Aktuelle Messung fehlt", "Waiting for fresh data")
          : titleFor(r),
      );
      put(
        hero,
        "p",
        old
          ? tr(
              "Die letzte Einschätzung ist nicht mehr aktuell. Der Advisor wartet auf neue Messwerte.",
              "The last assessment is out of date. Waiting for new readings.",
            )
          : explain(r),
      );
      put(
        hero,
        "small",
        tr(
          "0 Eingriffe · Die Wärmepumpe regelt wie bisher. Der Advisor ändert keine Sollwerte.",
          "0 actions · Your heat pump operates as before. The optimizer never changes targets.",
        ),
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
        for (const tip of advisor.tips || []) {
          const t = tip[de ? "de" : "en"];
          put(outlook, "h3", t.title);
          if (t.why) put(outlook, "p", t.why);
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
              r.price != null ? number(r.price, " €/kWh") : "",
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
          if (r.solar == null || r.price == null)
            put(
              outlook,
              "p",
              tr("Ohne vollständige Daten für ", "No complete data for ") +
                [
                  r.solar == null ? tr("PV-Prognose", "solar forecast") : "",
                  r.price == null ? tr("Strompreis", "tariff") : "",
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
            `${n} Mal genug PV für zusätzliches Warmwasser · 0 Eingriffe`,
            `${n} solar hot water opportunities · 0 actions`,
          ),
        );
        const render = () => {
          if (detail.childElementCount > 1 || !detail.open) return;
          for (const row of items) {
            const box = put(detail, "article");
            put(box, "b", stamp(row) + " · " + number(row.watts, " W"));
            put(box, "p", explain(row));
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
