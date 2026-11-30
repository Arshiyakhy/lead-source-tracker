// Runs the browser tracking logic (static/tracker.js) against the golden set.
// Prints one json line per case so run_golden.py can compare it.
const path = require("path");
const fs = require("fs");
const T = require(path.join(__dirname, "..", "static", "tracker.js"));
const golden = JSON.parse(fs.readFileSync(path.join(__dirname, "golden_set.json"), "utf8"));

const out = golden.touch_cases.map((c) => {
  const current = T.detectSource(c.search, c.referrer, c.own_host);
  return { id: c.id, got: T.nextTouches(c.existing_first, c.existing_last, current) };
});
console.log(JSON.stringify(out));
