// Run with node --test tests/advisor_panel.test.cjs
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const context = { HTMLElement: class {}, customElements: { get: () => true } };
vm.runInNewContext(
  fs.readFileSync(
    path.resolve(__dirname, "../custom_components/idm_heatpump/optimizer.js"),
    "utf8",
  ),
  context,
);

test("individual comfort hours exclude outages, imports and missing targets", () => {
  const rows = [0, 900, 3600, 4500, 5400].map((observed) => ({
    observed,
    circuits: { a: { cold: true }, d: { cold: false } },
  }));
  rows[3].imported = true;
  assert.equal(context.comfortHours(rows, "a", 450, 5400).cold, 0.125);
  assert.equal(context.comfortHours(rows, "d", 0, 5400).cold, 0);
  assert.equal(context.comfortHours(rows, "b", 0, 5400).hours, 0);
});

test("compare paired totals only and never extrapolate gaps or impossible readings", () => {
  const row = (start, change) => ({
    start,
    end: start + 1,
    change,
    mean: change,
  });
  const data = context.summarizeDays(
    {
      power: [row(0, 30), row(1, 10), row(2, 20), row(3, 60)],
      heat: [row(1, 40), row(2, 50), row(3, 100)],
      a: [row(0, 20), row(1, -327), row(2, 22)],
    },
    0,
    3,
  );
  assert.equal(data.cop, 3);
  assert.equal(data.power, 60);
  assert.equal(data.rooms.a.mean, 21);
  assert.equal(context.summarizeDays({}, 0, 365).cop, null);
});

test("suggestions filter by domain, unit and availability", () => {
  const sensor = (id, unit, state) => ({
    entity_id: id,
    state,
    attributes: { unit_of_measurement: unit },
  });
  const candidates = context.sourceCandidates(
    [
      sensor("sensor.wind_speed", "m/s", "0"),
      sensor("sensor.wind_speed_2", "mph", "10"),
      sensor("sensor.wind_speed_3", "m/s", "unavailable"),
      sensor("number.wind_speed", "m/s", "3"),
    ],
    "wind",
  );
  assert.equal(candidates.join(","), "sensor.wind_speed");
});
