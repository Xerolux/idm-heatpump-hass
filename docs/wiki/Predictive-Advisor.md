# Predictive Advisor

## Advisor 2.0 in the local admin panel

Choose sources in **Devices & services → IDM Heatpump → Configure →
Advisor & AI → Smart Energy Optimizer**. The panel shows reporting age and
reasons for missing values. Suggestions use entity names and units. Confirm
meter direction and scope before selecting a suggestion in options. House
load includes EV charging and excludes the heat pump and battery. A zero
without confirmation for more than 15 minutes cannot clear a boost.

The first card suggests next steps even while the compressor is idle. The
live hot water message applies only to extra heating. If circuits disagree,
check reference sensors and heat distribution first. The comfort floor is
the active heating target minus tolerance. Full coverage means the period
was observed. Hours below the floor are shown separately. Per-circuit
observations start with Advisor 2.0 and exclude gaps over 20 minutes.

Local HA daily statistics cover the last 1, 7, 30 or 365 completed calendar
days. Missing days stay missing. The performance factor uses only days with
both energy counters. The review compares up to seven days on each side
of a curve observation, excluding the transition day. Initial observations
also start a period. Weather and usage affect results, so the comparison
cannot establish savings. Live guidance and the local 14-day log remain
available without Recorder. No fleet or cloud reporting is added.

The Predictive Advisor is a strictly **read-only** analysis and
recommendation layer for your heat pump. It observes the measured data,
learns how your plant behaves and turns that into explainable
recommendations — it never changes anything on the heat pump by itself.

In explicit Eco mode the advisor compares room temperature with the Eco target.
A missing Eco target leaves the deviation unknown. Existing samples are unchanged.

The advisor compares room temperatures against their targets — in deviation
observations, the comfort reading and the explanations — only for circuits
that currently heat. A circuit that is switched off, cools manually, has an
unknown mode or is currently cooling on its time program is excluded.

> The Navigator controller remains the leading regulator at all times. The
> advisor advises; every change to the plant is your explicit action on the
> regular control entities.

The advisor is part of the [Smart Energy and Comfort](Smart-Energy-and-Comfort)
profile. It works entirely locally; no data leaves your Home Assistant.

## Screenshots

Open **iDM Predictive Advisor** in the Home Assistant sidebar after enabling [Observe or Simulate](Configuration#idm-predictive-advisor). Both modes are read-only. The captures use **example data** from the 0.42.0 interface. Select an image for full resolution.

<div class="advisor-shots advisor-lead">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-overview.png"><img src="../images/advisor-en-overview.png" alt="Predictive Advisor · Simulate on desktop" width="900" loading="lazy"></a><figcaption><strong>Simulate on desktop</strong> A 1.6 kW load for 15 minutes would use 0.4 kWh. The advisor sends no command.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-mobile.png"><img src="../images/advisor-en-mobile.png" alt="Predictive Advisor · Observe on mobile" width="320" loading="lazy"></a><figcaption><strong>Observe on mobile</strong> The phone shows current readings and the reason for the suggestion.</figcaption></figure>
</div>

<details>
<summary>Daily plan, solar power and comfort</summary>

<div class="advisor-shots">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-plan.png"><img src="../images/advisor-en-plan.png" alt="Predictive Advisor · 24-hour plan and current readings" width="900" loading="lazy"></a><figcaption><strong>24-hour plan and current readings</strong> The suggested hot water window starts at 11:15. The water is 4 °C below target. No start is scheduled.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-energy.png"><img src="../images/advisor-en-energy.png" alt="Predictive Advisor · Battery reserve and room comfort" width="900" loading="lazy"></a><figcaption><strong>Battery reserve and room comfort</strong> Compare spare solar power and overnight demand. The estimated 4.5 hours of comfort depend on the observed cooling rate.</figcaption></figure>
</div>

</details>

<details>
<summary>Seven-day outlook and accuracy</summary>

<div class="advisor-shots">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-forecast.png"><img src="../images/advisor-en-forecast.png" alt="Predictive Advisor · Outlook for one, three or seven days" width="900" loading="lazy"></a><figcaption><strong>Outlook for one, three or seven days</strong> The bars show heat demand. The separate electricity estimate excludes hot water and the heater.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-accuracy.png"><img src="../images/advisor-en-accuracy.png" alt="Predictive Advisor · Forecast versus actual use" width="900" loading="lazy"></a><figcaption><strong>Forecast versus actual use</strong> Read each row from left to right. On 15 March the forecast was 11 kWh, actual use was 11.3 kWh and the difference was +0.3 kWh.</figcaption></figure>
</div>

</details>

<details>
<summary>Grid signals and weekly report</summary>

<div class="advisor-shots">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-grid.png"><img src="../images/advisor-en-grid.png" alt="Predictive Advisor · SG Ready and EEBUS events" width="900" loading="lazy"></a><figcaption><strong>SG Ready and EEBUS events</strong> Two SG Ready transitions appear separately from the 4,200 W bridge limit and its release. The advisor only records these events.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-en-week.png"><img src="../images/advisor-en-week.png" alt="Predictive Advisor · Seven-day report" width="900" loading="lazy"></a><figcaption><strong>Seven-day report</strong> The example shows 35 starts and 14 virtual windows. The euro amount is an estimate. It does not measure savings.</figcaption></figure>
</div>

</details>

## Enable, disable and what it needs

- **Configure → Advice & AI** lets you enable predictive advice. It is on by default in the Smart profile.
- **Turning it off** removes every `advisor_*` entity after a reload; the
  collected statistics are kept and return when you re-enable it.
- **No AI required.** Everything is deterministic statistics — baselines,
  regressions and window searches — computed locally on your Home
  Assistant. It does not use, need or offer any cloud or LLM. The
  *Experimental AI plant adviser* is a completely separate feature; the
  predictive advisor works without it.
- **Optional inputs**: a weather entity (already used by the weather advice),
  a PV forecast sensor and a dynamic electricity price sensor. Every one of
  them is optional — missing inputs simply disable the affected
  recommendation, nothing is invented.

After installing an update you will find a one-time notice in
**Settings → Repairs** ("What's new since 0.20.1") summarizing what was
added — dismiss it there once you have seen it. It appears **exactly once
per installed update**: never on a fresh installation, never again on
restarts or reloads, and only again when the next update is installed.


### Room temperature without a wired sensor

Circuits that have no room sensor wired to the Navigator report
uninitialized memory on the `hc_x_room_temp` register (observed as
-327.33 on a Navigator 2.0, [#504](https://github.com/Xerolux/idm-heatpump-hass/issues/504)). The advisor
ignores such values. If the integration options enable the predictive
advisor, the options walk offers one **read-only** Home Assistant
temperature sensor per heating circuit as the advisor's room temperature
source. Nothing is written to the heat pump; the sensor value feeds the
advisor's models, data quality and capability detection under the same
plausibility range (0-50 °C) as the register. A configured source that
is unavailable counts as an unavailable sample - it never falls back to
the garbage register value.

## Entities

### Shared evidence and optimization review

The Predictive Advisor, measurement reports and local Assist share one numerical
history and the same period comparisons. The history collects while either the
Predictive Advisor or experimental AI adviser is enabled; it needs no model or
cloud provider. It retains up to 28 days, capped independently at 4 MiB by removing
the oldest details. Collection stops on disable/reload; stored data is retained.
There is no Recorder backfill, and existing AI report history remains separate.

- **Advisor changes** (`advisor_changes`) counts changed comparison metrics;
  attributes explain energy, COP, compressor starts, DHW operating-time share,
  room deviation, weather context and missing evidence. Unknown means a suitable
  comparison is unavailable; zero means no marked change in comparable windows.
  Starts, DHW time share and room deviation have separate time coverage and do
  not need energy counters. Each comparison requires at least 90% coverage in
  both windows and at most two percentage points of difference for that metric.
- **Advisor optimization review** (`advisor_optimization_review`) records observed
  heating-curve readback changes and evaluates the latest stable change. This
  cannot establish who made a change or whether it was manual. It never writes.
- Recommendation attributes include localized observations, supporting reasons,
  current/suggested values, confidence interpretation, missing evidence and a
  first check. Confidence is not a probability that the plant has a defect.
- Since 0.27.0-b1 the recommendation **titles are localized too**: the sensor
  attributes and local Assist render them in German or English following the
  Home Assistant language, with German decimal commas. The `title` field itself
  stays the documented English data field — events, stored records and
  diagnostics remain language-independent, and recommendations persisted before
  the update keep working and render their stored title.
- Regenerate the plant dashboard to add the available **Advisor** view and
  explanation cards. Existing dashboards are not modified automatically.

Review needs 72 hours before the change and 72 hours after a six-hour settling
period. Both windows need at least 80% observed energy-counter coverage. Only
pure heating intervals are compared within two-degree outdoor-temperature bins:
at least six matched hours and 60% matching of the larger heating history are
required. Changed room targets, missing comfort readings or overlapping changes
leave the result open. A COP difference of at least 5% is reported as an observed
change; worsening absolute room deviation by more than 0.3 K or increasing starts
by more than both 0.2 per hour and 20% prevents a simple improvement verdict.
These are conservative descriptive thresholds, not statistical significance or
proof of cause. Other influences such as occupancy and solar gains remain unknown.

Assist examples: **What changed?**, **Why is consumption higher?**, **How is
cycling developing?**, **What data is missing?**, **Did it help?**. The last
question reviews the latest recorded heating-curve change; it does not change
settings or acknowledge a recommendation as applied.

Since 0.33.0 the agent also answers two local questions in German and English:
**PV** questions (keywords like *pv*, *solar*, *surplus*) summarize what the
plant knows about photovoltaic surplus, and **learning** questions (*learning*,
*learned*, *baseline*) report the local statistical learning progress — days,
hours, bins and learned operating modes — without calling any model.

Mapped room sensors are converted from Fahrenheit or Kelvin to Celsius before
quality checks and model fitting; a missing unit retains the Celsius assumption.
Unavailable or mismatched mapped sources do not fall back to register values.
Failed coordinator updates break learning intervals instead of repeating cached
measurements. Only exact heating or hot-water modes feed dedicated COP domains.

Operating explanations prioritize explicit controller demand over temperature
inferences. A cool DHW tank alone does not override reported heating operation,
and a tank already above target is described accordingly.

The 24-hour heat-demand estimate requires 24 distinct consecutive forecast hours;
short or gapped forecasts do not produce a full-day estimate. Warm hours cannot
cancel heating demand in cold hours. PV period energy is split at hour boundaries
and duplicate timestamps are counted once. PV recommendations describe forecast
generation, not confirmed surplus after household consumption.
Hot-water and expensive-tariff windows require consecutive full forecast hours
that have not started when the forecast is evaluated.
Tariff intervals use their explicit start and end, weighted by duration. Missing
or overlapping intervals are omitted, including in the optimizer and bridge.
Legacy start-only feeds infer a minute grid from their timestamps (on-hour-only
feeds are hourly); mixed or irregular resolutions need explicit interval ends.
Use the actual retail import price in EUR/kWh or ct/kWh, not a bare grid charge
or wholesale EUR/MWh quote.

The local Assist agent uses these corrected operation explanations. It accepts
subzero outdoor temperatures, identifies instantaneous COP explicitly, and
does not claim a fault-free plant when alarm readings are missing. Failed
updates produce an unavailable-state explanation instead of cached live values.

All entities appear under the Smart profile and become meaningful as the
advisor collects data. Sensors that depend on not-yet-learned models stay
unavailable instead of guessing.

| Entity | Meaning |
|---|---|
| `sensor.<device>_advisor_status` | Observation stage: **Collecting data** (day 1), **Early hints** (days 1–7), **Recommending** (from day 7), **Established** (from day 30). Attributes show detected plant capabilities, data quality and the current confidence |
| `sensor.<device>_advisor_recommendations` | Number of active recommendations; each one is published with its full explanation (reasons, values, confidence) as an attribute |
| `sensor.<device>_advisor_confidence` | Framework confidence in percent with its level |
| `sensor.<device>_advisor_operation_reason` | Why the heat pump runs right now (PV surplus, hot water, a requesting heating circuit, controller demand reason), with the numbers behind it |
| `binary_sensor.<device>_advisor_anomaly_detected` | On while an anomaly recommendation is active |
| `sensor.<device>_advisor_health_score` | Plant health 0–100 from documented components (hydraulics, compressor, hot water, efficiency); each component exists only with baseline data |
| `sensor.<device>_advisor_expected_cop` / `advisor_efficiency_score` | COP the learned outdoor/flow map expects at the current operating point, and how the observed 7-day **heating** COP compares (the observed hot-water COP of the same window is published as an attribute; mixed or defrost intervals stay out of both per-mode values) |
| `sensor.<device>_advisor_building_heat_loss` | Building heat loss in W/K from the thermal-power regression |
| `sensor.<device>_advisor_building_thermal_inertia` | Effective heat capacity (kWh/K) from observed cooldown episodes |
| `sensor.<device>_advisor_optimal_flow_temp` | Flow temperature the learned curve produced at the current outdoor temperature while rooms held their setpoint |
| `sensor.<device>_advisor_hc_X_curve_recommendation` | Heating-curve recommendation per circuit — at most one documented 0.02 step at a time, only after 7 baseline days of room-temperature deviation |
| `sensor.<device>_advisor_dhw_recommendation` | Best hot-water charging window from the PV forecast (preferred) or the cheapest heat cost (price ÷ expected COP — the observed 7-day hot-water COP when available). Window times are shown in your Home Assistant time zone; the stored timestamps stay UTC |
| `sensor.<device>_advisor_predicted_heat_demand` | Predicted thermal demand for the next 24 hours (heat loss × forecast temperature difference) |
| `sensor.<device>_advisor_next_24h` | The joined plan: expected PV, expensive hours, and a conflict warning when the hot-water window overlaps them |
| `binary_sensor.<device>_advisor_optimization_available` | On while at least one unhandled recommendation is active |

### Heating curve observation period

The first reading and each detected change start a new observation period for
that circuit and withdraw its previous tip immediately. The advisor waits at
least 168 hours and needs room temperature and normal heating setpoint readings
under the current setting on seven past local calendar days. Today counts
after midnight. Missing readings can extend the wait. Restarts preserve progress.

The 24-hour plan shows the observed setting, start time, number of days with
readings and earliest review time. Upgrading to this logic starts the count
once because older room deviations cannot reliably be attributed to a curve.
Other learned data stays intact. A review only produces advice if the deviation
warrants it.

### Where the external inputs come from

- **Weather**: the existing *Weather entity* option (hourly forecast via
  `weather.get_forecasts`; its current-conditions temperature also feeds the
  outdoor-sensor-offset observation). Version 0.48.0-b3
  converts forecasts from the selected entity's declared Celsius or Fahrenheit
  unit once before calculating both horizons. Missing, unsupported or changing
  units omit weather predictions; price and PV advice can still work.
- **PV forecast**: optional sensor in the options
  (*Predictive advisor PV forecast sensor (optional)*). The field may be
  left empty — the advisor works fully without it; the sensor is only the
  basis for the PV-based hot-water window recommendations. PVForecast-style
  `detailed_forecast` attributes and Solcast-style `forecast` lists are
  understood, and a sensor of the core **Forecast.Solar** integration is
  read through its `get_forecast` service (hourly `wh_period`) — its own
  sensors carry no hourly attributes.
- **Electricity price**: the existing *Dynamic electricity price sensor*
  option; future hourly prices are read from common attribute shapes
  (`today`/`tomorrow`/`data`/`prices` lists).

Missing or unparsable inputs leave the affected recommendation out — the
advisor never falls back to invented numbers.

### Events

A recommendation you **dismiss** mutes its topic for 30 days (v0.46.0): the
advisor does not re-issue it as new in that window, even when the producer
runs daily. An acknowledged recommendation is not muted. Nothing here writes
to the heat pump.

Every new, changed or acknowledged recommendation fires an
`idm_advisor_recommendation` event you can use in automations:

```yaml
event_type: idm_advisor_recommendation
data:
  action: new          # new | updated | status
  id: heating_curve_a_20261007
  category: heating_curve
  severity: info
  confidence: 0.91
  confidence_level: very_high
  current_value: 0.35
  recommended_value: 0.32
  reasons:
    - room_temperature_above_target
    - flow_temperature_above_estimated_requirement
```

Three further events (since v0.47.0) let an automation
listen for findings and score drops without filtering the recommendation
event:

| Event | Fires when | Payload |
|-------|------------|---------|
| `idm_advisor_anomaly` | An anomaly recommendation is issued or changes | the recommendation event's fields (`action: new` or `updated`, `id`, `severity`, `confidence_level`, `reasons`) |
| `idm_advisor_health_warning` | The health score falls below 60 (`active: true`), and again once it has recovered to 70 or more (`active: false`) | `score`, `threshold`, `rearm_at`, `components` |
| `idm_advisor_efficiency_warning` | The efficiency score falls below 60, and again once it has recovered to 70 or more | `score`, `expected_cop`, `observed_cop`, `deviation_percent` |

The three are also offered as **device triggers** of the entry's main device (types
`advisor_anomaly`, `advisor_health`, `advisor_efficiency`); every payload carries the
main device's `device_id`. A score hovering between 60 and 70 does not fire again: a warning starts once
below 60 and ends only at 70 or more. A score without data fires nothing.
Every payload carries `write_actions: false`.

```yaml
trigger:
  - platform: event
    event_type: idm_advisor_anomaly
action:
  - service: notify.persistent_notification
    data:
      message: "{{ trigger.event.data.id }} — {{ trigger.event.data.reasons | join(', ') }}"
```

### Condensation risk during cooling (0.47.0)

The advisor uses temperature and relative humidity from **the same zone-module
room** to calculate its dew point (Magnus formula). It compares the highest
valid observed room dew point with a cooling circuit's measured water flow
temperature, and separately with its cooling-flow target. If either is less
than 1 K above the dew point, it can raise
`anomaly_condensation_risk_<circuit>_<date>` with the stable snooze reason
`cooling_surface_below_dew_point`. A target-only finding is prospective; a
measured-water finding distinguishes below, at or within the buffer above the
dew point. No room-to-circuit association is inferred: this is a conservative
plant-wide potential risk, not a zone diagnosis. Unpaired, invalid or missing
room readings (including the global external humidity input alone) provide no
reliable estimate. No warning does not certify safe cooling. Warnings are
withdrawn when the condition clears, including across day boundaries.
Neither coolant temperature nor a target measures the floor/surface or
condensate; this is advisory only, no automatic protection or controller
write. No physical cooling plant has yet validated this estimate.

### Outdoor sensor plausibility and cold-day capacity limit

The coverage and unit corrections below are included from `0.48.0-b2`.

Two further observational anomaly findings run in the same producer loop as
the condensation risk and fire through the same
`idm_advisor_recommendation` / `idm_advisor_anomaly` events, with stable
snooze reasons and per-day ids. Both store their daily aggregates in the
advisor's persistent analytics (35 days, restart-safe) and evaluate only
completed local days. Earlier beta's unmatched outdoor aggregates cannot
establish paired or hourly coverage and are learned again; the remaining
advisor history is retained. Version 0.48.0-b3 binds paired history to
its weather entity; Beta 2 pairs without an entity reference relearn once.
Switching providers clears just this comparison, never the cold-day or model history.

**Outdoor sensor offset** (`outdoor_sensor_offset_vs_weather`). With a
weather entity configured, every poll compares the controller's own outdoor
temperature with the entity's current-conditions temperature. Celsius and
Fahrenheit are normalized to Celsius. Missing units, unavailable conditions,
implausible values and weather state reports older than two hours are skipped.
Only matching readings from one snapshot count, at most one pair per UTC
hour. Per completed local day, the advisor compares the paired means
(plant − weather); the finding uses the **median** of the daily differences
over the last 30 completed calendar days. A day qualifies with at least
12 distinct paired hours; at least **14 qualified days** and a median of
**3.0 K** or more are required, positive meaning the plant sensor reads
warmer. Confidence is capped at 0.5: the weather entity is not a reference
sensor, and its own location and reporting bias are unknown — the evidence
names the weather entity and says so. Without a configured weather entity
the finding is never produced.

**Capacity limit** (`room_setpoint_unmet_on_cold_days`). Per heating circuit
and only while that circuit heats toward its setpoint (off, standby and
cooling circuits contribute nothing), the advisor counts how often the room
sits at least 1 K below that setpoint. A **cold day** is a completed local
day whose mean outdoor temperature is at most 0.0 °C. At least 12 distinct
hours of plausible outdoor observations are needed; otherwise the day's mean
is unknown. A cold day is
**undersupplied** when at least 60 % of its samples — at least 24 samples
are needed for the day to qualify — sat below the setpoint. The finding
needs at least **3 cold days** in the last **14 completed local calendar days** and at least
min(2, half the cold days) undersupplied ones — half rounds up, so two —
for the same circuit. The evidence names the cold days, the undersupplied
days, the mean shortfall and the coldest day's mean. Confidence is capped
at 0.7.

Both findings state their limits explicitly: these controllers expose no
max-flow or capacity register the advisor could read, and the weather source
may itself be off (sun exposure, siting, provider model). The cause can
equally be hydraulics, insulation, weather or an elevated setpoint. They are
observations, not diagnoses, and nothing is written to the heat pump.

### How confidence works

Each recommendation carries a confidence value with four levels — low,
medium, high, very high — instead of pseudo-exact percentages. The score is
a documented formula: 60 % observation coverage (complete after 14 days)
plus 40 % share of usable samples. Bad data (unavailable, implausible or
frozen sensors) lowers the confidence instead of producing recommendations.

### Data quality

Before anything is analyzed, every input is classified sample by sample:
unavailable, implausible (outside the documented range), frozen (a nonzero
power or flow reading that has not moved for three hours) or usable.
Recommendations are never built on bad data.

### Building-model learning

Heat loss and optimal flow temperature learn only during exclusive space
heating (`hp_operating_mode == 1`) with an actively heating circuit. An explicit
circuit active mode must be heating; if it is absent, a positive circuit flow
setpoint is required. DHW, cooling, defrost, mixed or unknown modes and inactive
circuits cannot feed these regressions. Heat loss uses a room temperature from
an active heating circuit. General operating metrics and COP learning continue
independently.

After upgrading from the earlier learning logic, the heat-loss and flow-curve
regressions and their derived thermal-capacity estimate restart once: old
aggregates cannot distinguish space heating from DHW. Those sensors remain
unavailable until enough new heating samples exist. Other analytics, including
daily baselines, COP data and cooldown observations, are preserved.

### Heating limit, design heat load, oversize factor and the COP curve

Three further read-only read-outs come from the same learned analytics, and
the learned COP map itself becomes readable:

- **Advisor Heating Limit** — from the heat fit
  `thermal power = a + b · (indoor − outdoor)`: the outdoor temperature at
  which the fitted demand reaches zero for a 20 °C indoor reference. A fit
  that never crosses zero in its learned range or extrapolates a limit
  outside −10..30 °C stays unpublished.
- **Advisor Design Heat Load** — the fitted heat demand at the configured
  design outdoor temperature (`advisor_design_outdoor_temp`, default −12 °C
  per the local heating-load standard; indoor reference 20 °C). Its
  attributes name the design point, the indoor reference and the learned
  heat loss.
- **Advisor Oversize Factor** — offered only when a rated heating capacity is
  configured (`advisor_rated_power_kw`, in kW of heating capacity, not
  electrical draw; 0 keeps it off): the rated capacity divided by the design
  heat load. The rated capacity is the numerator, so the factor reads as
  "times the design demand": well above 1 is a plant with more capacity than
  the design point asks for (oversized); below 1 the heat pump could not cover
  the design point alone. It compares one learned model against a nameplate
  figure and is a read-out, not a sizing recommendation.
- The **Expected COP** sensor's attributes now carry the full learned
  `cop_curve`: one heat-weighted COP per 2 K outdoor bin with the observed
  hours behind it. Bins with too little evidence stay out, and the attribute
  is excluded from the recorder so the curve's churn does not build state
  history.

### Why the four building sensors can be unavailable

The Advisor status and confidence describe overall observation coverage and
input quality. Each building sensor has its own requirements.

| Sensor | What it needs |
| --- | --- |
| Building Heat Loss | An active heating circuit with a valid room temperature, a valid outdoor temperature and measured thermal output above 0.5 kW during space heating. The fitted output must rise as the indoor–outdoor temperature difference grows. |
| Optimal Flow Temperature | An active heating circuit with measured flow temperature, outdoor temperature and room temperature within 0.6 °C of the normal heating room setpoint during space heating. The fitted flow temperature must fall as the outdoor temperature rises. A current outdoor temperature is also required to evaluate the curve. |
| Thermal Inertia | At least three qualifying cooldown observations and a plausible heat-capacity estimate based on the learned heat loss. A qualifying observation needs at least three hours after compressor operation, a room-temperature drop of at least 0.2 °C and an indoor–outdoor difference of at least 1 °C. |
| 24h Heat Demand | A learned heat-loss value and 24 consecutive hourly temperature forecasts starting in the current or next hour. Select a Home Assistant weather entity with hourly forecasts in the Advisor options. The calculation uses the measured room temperature when available and 21 °C otherwise. |

Each of the two fits needs at least 60 qualifying samples, 12 weighted hours
of observations and variation in its input temperatures. The weighted hours
count eligible observations, so learning can take considerably longer than
12 hours on the calendar. If a circuit lacks a usable room reading, see
[Room temperature without a wired sensor](#room-temperature-without-a-wired-sensor)
for the external room sensor option.

In Home Assistant, open **Developer Tools → States** and inspect the attributes
of **Building Heat Loss** or **Thermal Inertia** once either sensor has a
value. They expose `heat_fit_samples`, `flow_curve_samples` and
`cooldown_episodes`. For missing or rejected inputs, download the IDM config
entry diagnostics from **Settings → Devices & Services → IDM Heatpump** and
look at `predictive_advisor.data_quality`. A growing sample count shows that
the model receives observations. It can take longer to see a value if the
observations cover too narrow a temperature range or the fit is implausible.

## What the advisor will never do

- Change setpoints, heating curves, modes, schedules or power limits
- Activate PV boost or priority charging on its own
- Write registers, coils or web settings
- "Apply" a recommendation without your explicit confirmation

Accepting a recommendation in a future UI records only that you consider it
sensible. Applying a value remains a separate, confirmed user action, with
the previous value journalled so it can be restored.

## Local hourly forecast

For each circuit the panel learns mean temperature drift over at least 24 separate hourly windows with the same target, curve, initial running state and similar outdoor temperature (±3 °C). It checks the newest third and only shows a prediction if mean absolute error improves on unchanged temperature. Imports, gaps over 20 minutes, unknown curves and unknown or cooling operating modes are excluded. There are no control commands.

After an observed curve change the panel compares the share of time below the comfort floor over the 24 hours on each side. Each period needs 20 observed hours with a stable curve and unchanged target and floor; an additional curve change invalidates the comparison. Weather and use can affect the outcome.
