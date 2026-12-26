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
.tabs{display:flex;gap:4px;padding:4px;background:var(--primary-background-color,#eef4f7);border-radius:13px;margin:12px 0}
.tabs button{cursor:pointer;flex:1;font:inherit;color:inherit;background:transparent;border:0;border-radius:10px;padding:9px 3px}
.tabs button[aria-pressed=true]{background:#086961;color:white;font-weight:600}
.events,.daily{margin-top:12px}.events{padding:10px 12px}.daily{padding:12px 0 0;border-top:1px solid var(--stroke)}
.strip{background:var(--stroke);border-radius:5px;margin:9px 0;height:7px}.strip div{background:#16a18f;border-radius:5px;height:7px}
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
          ? tr("Empfehlung pausiert", "Advice paused")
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
          "Aktualisierung jede Minute · Protokoll alle 15 Minuten. Der Advisor ändert keine Sollwerte.",
          "Refreshes every minute · Logged every 15 minutes. The advisor never changes targets.",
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
        line(balance, l, number(v[k], u));
      for (const [k, l, u] of [
        ["surplus", tr("Freier Überschuss", "Net surplus"), " W"],
        ["night", tr("Nachtbedarf 0–6 Uhr", "Night demand 00–06"), " kWh"],
        ["reserve", tr("Akku-Reserve", "Battery reserve"), " %"],
        ["store", tr("Zur Reserve fehlen", "Reserve shortfall"), " kWh"],
        ["future", tr("Überschuss nächste 24 h", "Next 24 h surplus"), " kWh"],
      ])
        line(balance, l, number(r.energy?.[k], u));
      line(
        balance,
        tr("Bezug / Einspeisung", "Import / export"),
        number(r.price) +
          " / " +
          number(settings.feed_known ? settings.feed : null, " €/kWh"),
      );
      put(
        balance,
        "small",
        tr(
          "Hauslast und Auto sind bereits in der Einspeisung berücksichtigt. Die Vorschau braucht ein vollständiges Lastprofil und 24 PV-Stunden.",
          "Export already reflects house and car loads. Outlook requires a complete load profile and 24 solar hours.",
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
        tr("Raum / Normalsoll", "Room / normal target"),
        number(r.indoor, " °C") + " / " + number(r.target, " °C"),
      );
      line(
        model,
        tr("Geschätzter Spielraum", "Estimated margin"),
        number(r.energy?.margin, " h"),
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
        line(model, l + " · " + (m?.n || 0), number(m?.rate, " °C/h"));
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
        for (const [id, phase] of Object.entries(advisor.curve_observations || {})) {
          const circuit = id.toUpperCase();
          const start = fmt(phase.started * 1000);
          const earliest = fmt(phase.earliest * 1000);
          const curve = number(phase.curve);
          put(outlook, "h3", tr(
            `Heizkurve HK ${circuit} · Beobachtungsphase`,
            `Heating curve HC ${circuit} · Observation period`,
          ));
          put(outlook, "p", tr(
            `Wir beobachten die Einstellung ${curve} seit dem ${start}.`,
            `Monitoring the setting ${curve} since ${start}.`,
          ));
          line(outlook, tr("Tage mit Messwerten", "Days with readings"),
            `${phase.days} / ${phase.required}`);
          put(outlook, "small", phase.earliest * 1000 > Date.now()
            ? tr(`Nächste Bewertung frühestens am ${earliest} Uhr.`, `Next review no earlier than ${earliest}.`)
            : tr("Für die Bewertung fehlen noch Tage mit Raumtemperatur und Sollwert.",
                "Waiting for more days with room temperature and setpoint readings."));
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
                  ? " · " + number(data.coverage[key], "%")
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
