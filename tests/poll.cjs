// Offline smoke test of the browser's submission and polling flow.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const demo = require("../data/demo_response.json");
const elements = {};
const node = () => ({
  classList: {add(){}, remove(){}, toggle(){}},
  querySelector: node, querySelectorAll: () => [], scrollIntoView(){},
  addEventListener(){}, appendChild(){}, setAttribute(){}, replaceChildren(){},
});
const document = {
  getElementById: id => elements[id] ??= node(),
  querySelectorAll: () => [], createElement: node, addEventListener(){},
};
const responses = [
  ["/api/story", 200, {scene_count: 0, words: 0, scenes: []}],
  ["/api/simulate", 202, {job_id: "abc"}],
  ["/api/simulate/abc", 202, {}],
  ["/api/simulate/abc", 200, demo],
  ["/api/simulate", 429, {detail: "Busy"}],
];
const context = vm.createContext({
  document, URLSearchParams, location: {search: ""}, AbortSignal,
  setTimeout: fn => fn(), setInterval, clearInterval,
  fetch: async url => {
    const [path, status, data] = responses.shift();
    assert.equal(url, path);
    return {status, ok: status < 400, json: async () => data};
  },
});
vm.runInContext(fs.readFileSync(require.resolve("../static/app.js"), "utf8"), context);
setImmediate(async () => {
  elements.deviation.value = "What if the letter arrived?";
  await context.run();
  assert.equal(elements.resultTitle.textContent, demo.title);
  await context.run();
  assert.match(elements.error.textContent, /Busy/);
  assert.equal(elements.runBtn.disabled, false);
  assert.equal(elements.exampleBtn.disabled, false);
  assert.equal(responses.length, 0);
  console.log("Polling and busy-state recovery passed");
});
