// Feed a real service-generated configuration to the pinned companion bundle.
// A minimal custom-element host is enough for its actual setConfig and watch
// logic. This is not a Home Assistant frontend or a physical plant test.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const elements = new Map();
const customElements = { get: (name) => elements.get(name), define: (name, ctor) => elements.set(name, ctor) };
const window = { customElements };
const context = {
  window,
  customElements,
  HTMLElement: class { attachShadow() {} },
  console: { info() {} },
};
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), context, { timeout: 5000 });

const cases = JSON.parse(fs.readFileSync(0, "utf8"));
for (const { config, expected, dhw } of cases) {
  const Card = elements.get("heatpump-flow-card");
  assert.ok(Card, "Expected companion card not registered");
  const instance = new Card();
  instance.setConfig(config);
  for (const [field, entity] of Object.entries(expected)) {
    assert.equal(instance._config.heatpump[field]?.entity, entity, field);
  }
  assert.equal(instance._config.dhw?.top?.entity ?? null, dhw);
  const expectedEntities = Object.values(expected).concat(dhw ? [dhw] : []).sort();
  assert.ok(expectedEntities.length, "Empty test expectation");
  assert.deepEqual([...instance._watched.entities].sort(), expectedEntities);
  assert.equal(instance._config.circuits.length, 0, "No guessed circuit type or topology");
  for (const key of ["buffer", "pv", "solar", "wood_stove", "cooling_buffer"]) {
    assert.equal(instance._config[key], null, key + " must not be inferred");
  }
  assert.equal(instance._config.controls, false);
}
console.log("Flow Card consumer contract passed");
