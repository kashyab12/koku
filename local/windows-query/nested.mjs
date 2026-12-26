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
  const app = child("./Nested.exe", []);
  const replies = lines(app.stdout);
  const target = {
    pid: app.pid,
    window_id: Number(await next(replies)),
  };
  const md = child(`./${process.env.VARIANT}/bench.exe`, [String(app.pid), String(target.window_id)]);
  const out = lines(md.stdout);
  assert.equal(await next(out), "ready");
  const call = async (cmd) => {
    md.stdin.write(cmd + "\n");
    return JSON.parse(await next(out));
  };
  const nodes = await call("prepare");
  const mode = process.env.NESTED;
  const names = nodes.filter(n => n.role === "button").map(n => n.name);
  assert.equal(names.filter(n => n === "Add").length, mode === "duplicate" ? 2 : 1);
  if (mode !== "self") assert(names.includes(mode === "modal" ? "Other" : "Add"));
  const audit = async () => {
    app.stdin.write("audit\n");
    assert.deepEqual(JSON.parse(await next(replies)), ["seed", 0]);
  };
  await audit();
  assert.equal(await call("present"), -1);
  assert.equal(await call("missing"), mode === "duplicate" ? 0 : -1);
  assert.equal(await call("press"), -1);
  await audit();
  log(mode + " refused");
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
