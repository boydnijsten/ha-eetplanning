// Test the real hass setters without browser layout or a Home Assistant connection.
const assert = require("node:assert/strict");
const [full, small] = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const cards = new Map();
global.window = {};
global.document = {visibilityState:"visible"};
global.HTMLElement = class { attachShadow() {} };
global.customElements = {get: name => cards.get(name), define: (name, type) => cards.set(name, type)};
require("../custom_components/eetplanning/eetplanning-card.js");

const entity = "sensor.eetplanning_vandaag";
const pending = [];
const connection = {};
function send(elements, revision, session = connection) {
  const attributes = revision ? {...small, revision, shopping_entity:"todo.custom"} : full;
  const hass = {
    connection:session,
    states:{[entity]:{attributes, state:"Test"}},
    callWS(request) {
      assert.equal(request.domain, "eetplanning");
      assert.equal(request.service, "get_view");
      assert.equal(request.return_response, true);
      return new Promise((resolve, reject) => {
        pending.push({resolve:()=>resolve({response:{...full, revision}}), reject});
      });
    }
  };
  for (const card of elements) card.hass = hass;
  if (revision) assert.equal(attributes.products, undefined);
}
const tick = () => new Promise(resolve => setImmediate(resolve));

async function check() {
  const elements = [...cards.values()].map(Type => {
    const card = new Type();
    card.render = () => {};
    card.setConfig({});
    return card;
  });
  assert.equal(elements.length, 5);
  send(elements, "1");
  send(elements, "1");
  assert.equal(pending.length, 1);
  pending[0].resolve();
  await tick();
  for (const card of elements) {
    assert.equal(card._state.attributes.recipe_catalog.length, 300);
    assert.equal(Object.keys(card._state.attributes.products).length, 500);
    if ("shoppingEntity" in card) assert.equal(card.shoppingEntity, "todo.custom");
  }
  send(elements, "1");
  assert.equal(pending.length, 1);
  send(elements, "2");
  assert.equal(pending.length, 2);
  assert.ok(elements.every(c => c._state.attributes.revision === "1"));
  send(elements, "3");
  assert.equal(pending.length, 3);
  pending[2].resolve();
  await tick();
  pending[1].resolve();
  await tick();
  assert.ok(elements.every(c => c._state.attributes.revision === "3"));

  // On failure preserve the old view, then retry once for the whole page.
  const timers = [];
  global.setTimeout = fn => timers.push(fn);
  const now = Date.now();
  Date.now = () => now;
  send(elements, "4");
  pending[3].reject(Error("offline"));
  await tick();
  assert.ok(elements.every(c => c._state.dashboardWarning && c._state.attributes.revision === "3"));
  Date.now = () => now + 11000;
  for (const card of elements) card.isConnected = true;
  timers.forEach(fn => fn());
  assert.equal(pending.length, 5);
  pending[4].resolve();
  await tick();
  assert.ok(elements.every(c => !c._state.dashboardWarning && c._state.attributes.revision === "4"));

  send(elements, "4", {});
  assert.equal(pending.length, 6);
  assert.ok(elements.every(c => c._state.dashboardPending));
  send(elements, null);
  pending[5].resolve();
  await tick();
  assert.ok(elements.every(c => c._state.attributes === full));
  assert.equal(pending.length, 6);
}
check().catch(error => { console.error(error); process.exitCode = 1; });
