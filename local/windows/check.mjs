import { readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";

const historical = process.argv[2] === "--historical-popup-refusals";
assert.equal(process.argv.length, historical ? 3 : 2);
const header = "platform,task,run,pair,driver,status,total_us,prepare_us";
const output = [header];
for (const run of [1, 2, 3, 4]) {
  const popup = run === 4;
  const tasks = popup
    ? ["popup-read", "popup-edit", "popup-press"]
    : ["read", "edit", "press", "stale", "minimized"];
  const [fields, ...rows] = readFileSync(run + ".csv", "utf8")
    .trimEnd()
    .split(/\r?\n/);
  assert.equal(fields, header);
  let index = 0;
  for (const task of tasks) {
    const negative = task === "stale" || task === "minimized";
    for (let pair = 0; pair < (negative ? 4 : 20); pair++) {
      for (const driver of pair % 2 ? ["mako", "cua"] : ["cua", "mako"]) {
        const row = rows[index++];
        const [platform, name, id, n, who, status, total, lookup] =
          row.split(",");
        const expected =
          task === "stale"
            ? "stale"
            : task === "minimized"
              ? driver === "mako"
                ? "stale"
                : "refused"
              : historical && popup && !task.endsWith("read") && driver === "mako"
                ? "refused"
                : "ok";
        assert.deepEqual(
          [platform, name, +id, +n, who],
          ["windows", task, run, pair, driver],
          row,
        );
        if (status !== expected) {
          console.error("unexpected result", row);
          process.exitCode = 1;
        }
        assert(Number.isFinite(+total) && +total > 0);
        assert(
          task.endsWith("read")
            ? lookup === ""
            : +lookup > 0 && +lookup < +total,
        );
        output.push(row);
      }
    }
  }
  assert.equal(index, rows.length);
}
writeFileSync("samples.csv", output.join("\n") + "\n");
