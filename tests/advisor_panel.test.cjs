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

test("hourly drift has a chronological holdout and cannot use imports or outages", () => {
  const rows = Array.from({ length: 97 }, (_, i) => ({
    observed: 900 * i,
    running: true,
    outdoor: 3,
    mode: 1,
    circuits: { a: { room: 18 + i / 40, target: 21, curve: 0.3 } },
  }));
  const model = () => context.roomModel(rows, "a", rows.at(-1));
  assert.equal(model().tests, 8);
  assert.ok(Math.abs(model().forecast - 20.5) < 0.001);
  rows[2].imported = true;
  assert.equal(model().count, 23);
  rows.splice(2, 1);
  assert.equal(model().count, 23);
  for (const x of rows) x.circuits.a.room = 20;
  rows.unshift({ ...rows[0], observed: -900 }, { ...rows[0], observed: -1800 });
  assert.equal(
    context.roomModel(
      Array.from({ length: 97 }, (_, i) => ({ ...rows[0], observed: i * 900 })),
      "a",
      rows.at(-1),
    ).forecast,
    null,
  );
});

test("only matched full-day comfort changes are reported", () => {
  const rows = Array.from({ length: 193 }, (_, i) => ({
    observed: 900 * i,
    circuits: {
      a: { cold: i < 96, curve: i < 96 ? 0.3 : 0.32, target: 21, floor: 20.5 },
    },
  }));
  const outcome = () => context.curveOutcome(rows, "a", 172800);
  assert.equal(outcome().before, 100);
  assert.equal(outcome().after, 0);
  rows[10].circuits.a.target = 20;
  assert.equal(outcome(), null);
  rows[10].circuits.a.target = 21;
  rows.splice(5, 24);
  assert.equal(outcome(), null);
});

test("room learning uses actual operating mode, not learned cooling rate", () => {
  const rows = Array.from({ length: 97 }, (_, i) => ({
    observed: i * 900,
    running: true,
    outdoor: 3,
    mode: 1,
    cooling: 0.2,
    circuits: { a: { room: 18 + i / 40, target: 21, curve: 0.3 } },
  }));
  const model = () => context.roomModel(rows, "a", rows.at(-1));
  assert.equal(model().count, 24);
  assert.ok(Math.abs(model().forecast - 20.5) < 0.001);
  for (const mode of [2, 3, undefined, -1]) {
    for (const row of rows) {
      row.mode = mode;
      row.cooling = null;
    }
    assert.equal(model().count, 0);
  }
  for (const row of rows) {
    row.mode = 1;
    row.circuits.a.curve = null;
  }
  assert.equal(model().count, 0);
});

test("curve comparison requires one stable curve on each side of the change", () => {
  const rows = Array.from({ length: 193 }, (_, i) => ({
    observed: 900 * i,
    circuits: {
      a: {
        cold: i < 96,
        curve: i < 48 ? 0.25 : i < 96 ? 0.3 : 0.32,
        target: 21,
        floor: 20.5,
      },
    },
  }));
  assert.equal(context.curveOutcome(rows, "a", 172800), null);
  for (const row of rows.slice(0, 48)) row.circuits.a.curve = 0.3;
  assert.equal(context.curveOutcome(rows, "a", 172800).before, 100);
});
