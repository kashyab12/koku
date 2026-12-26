import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { writeFileSync, appendFileSync, openSync } from "node:fs";
import assert from "node:assert/strict";
const log = (line) => appendFileSync("result.log", line + "\n");
const lines = (s) => createInterface({ input: s })[Symbol.asyncIterator]();
async function next(it) {
  const { done, value } = await it.next();
  assert(!done, "unexpected EOF");
  return value;
}
function child(file, args) {
  const p = spawn(file, args, {
    windowsHide: true,
    stdio: ["pipe", "pipe", openSync("stderr.log", "a")],
  });
  p.on("exit", (code) => log(file + " exit " + code));
  return p;
}
async function main() {
  const desk = process.env.BENCH_DESKTOP;
  assert(/^PrivateBench\d+$/.test(desk));
  const app = child(`./${process.env.VARIANT}/bench.exe`, ["fixture"]);
  const target = {
    pid: app.pid,
    window_id: Number(await next(lines(app.stdout))),
  };
  const md = child(`./${process.env.VARIANT}/bench.exe`, [String(app.pid), String(target.window_id)]);
  const out = lines(md.stdout);
  assert.equal(await next(out), "ready");
  const call = async (cmd) => {
    md.stdin.write(cmd + "\n");
    return JSON.parse(await next(out));
  };
  const nodes = await call("prepare");
  assert.equal(nodes.filter(n => n.role === "button" && n.name === "Add").length, 1);
  assert.deepEqual(await call("audit"), ["seed", 0]);
  // Require refusal by revalidation, before the final generation check.
  assert.equal(await call("press"), -1);
  assert.deepEqual(await call("audit"), ["seed", 0]);
  log(["", "disabled", "duplicate", "replacement"][process.env.RACE] + " refused");
}
writeFileSync("result.log", "");
main().then(
  () => {
    log("complete");
    process.exit(0);
  },
  (e) => {
    log(e.stack);
    process.exit(1);
  },
);
