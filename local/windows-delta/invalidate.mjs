import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { writeFileSync, readFileSync, openSync } from "node:fs";
import assert from "node:assert/strict";

assert(/^PrivateBench\d+$/.test(process.env.BENCH_DESKTOP));
const trace = openSync("checks.log", "wx");
function start(...args) {
  const child = spawn("./check.exe", args, {
    windowsHide: true,
    stdio: ["pipe", "pipe", trace],
  });
  const replies = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  async function request(command) {
    if (command) child.stdin.write(command + "\n");
    const { value, done } = await replies.next();
    assert(!done);
    return command ? JSON.parse(value) : value;
  }
  return { request, pid: String(child.pid) };
}

async function fixture() {
  const app = start("fixture");
  const hwnd = await app.request();
  assert(/^[1-9]\d*$/.test(hwnd));
  const { request } = start(app.pid, hwnd);
  assert.equal(await request(), "ready");
  return request;
}

const decoy = await fixture();
const target = await fixture();
const baseline = ["seed", 0];
assert.deepEqual(await decoy("audit"), baseline);
assert.deepEqual(await target("audit"), baseline);
await target("prepare");
assert.equal(await target("edit first"), 1);
assert.deepEqual(await target("audit"), ["first", 0]);
await target("prepare");
assert.equal(await target("invalidate"), true);
assert.equal(await target("edit stale"), -3);
assert.deepEqual(await target("audit"), ["first", 0]);
// Observe the new generation without refreshing the snapshot.
assert.equal(await target("refresh"), 1);
assert.equal(await target("edit second"), 1);
assert.deepEqual(await target("audit"), ["second", 0]);
assert.deepEqual(await decoy("audit"), baseline);
assert.deepEqual(readFileSync("checks.log", "utf8").trim().split(/\s+/), [
  "snapshot", "target", "resolve", "edit",
  "snapshot", "resolve", "resolve", "edit",
]);
writeFileSync("passed.log", "hit, stale refusal, cold lookup, unchanged decoy\n", { flag: "wx" });
process.exit(0);
