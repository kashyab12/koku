import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { writeFileSync } from "node:fs";
import assert from "node:assert/strict";
assert(/^PrivateBench\d+$/.test(process.env.BENCH_DESKTOP));
function start(file, args) {
  const child = spawn(file, args, { windowsHide:true, stdio:["pipe","pipe","ignore"] });
  const reader = createInterface({ input:child.stdout })[Symbol.asyncIterator]();
  const request = async line => {
    if (line) child.stdin.write(line + "\n");
    const reply = await reader.next();
    assert(!reply.done);
    return line ? JSON.parse(reply.value) : reply.value;
  };
  return {pid:String(child.pid), request};
}
const app = start("action/test.exe", ["fixture"]);
const hwnd = await app.request();
const results = {};
let clicks = 0;
for (const variant of ["action","state"]) {
  const t = performance.now();
  const {request} = start(variant + "/test.exe", [app.pid, hwnd]);
  assert.equal(await request(), "ready");
  const launch = performance.now()-t;
  assert.deepEqual(await request("audit"), ["seed",0,0]);
  results[variant] = { launch, request, idle:await request("usage 0"), press:[] };
}
for (let i=0;i<30;i++) {
  for (const v of i%2 ? ["state","action"] : ["action","state"]) {
    const { request, press } = results[v];
    const t = performance.now();
    assert.equal(await request("refresh"), 1);
    assert.equal(await request("present"), 1);
    assert.equal(await request("press"), 1);
    assert.deepEqual(await request("audit"), ["seed",++clicks,0]);
    press.push(performance.now()-t);
  }
}
for (const row of Object.values(results)) row.end = await row.request("usage 0");
writeFileSync("direct.json",JSON.stringify({clicks,results}),{flag:"wx"});
process.exit(0);
