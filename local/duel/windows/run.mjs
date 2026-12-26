// Started only by the private-desktop launcher. One outstanding request per pipe.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { appendFileSync, openSync, statSync } from "node:fs";
import { resolve } from "node:path";
import { createInterface } from "node:readline";
import { release } from "node:os";

assert(/^PrivateBench\d+$/.test(process.env.BENCH_DESKTOP));
assert(!process.env.BENCH_POPUP);
const batch = Number(process.env.BATCH);
assert([2, 3].includes(batch));
const log = openSync("batch" + batch + ".jsonl", "wx");
const record = obj => appendFileSync(log, JSON.stringify(obj) + "\n");
const sizes = {};
for (const f of ["cpp.exe", "zig.exe", "md_driver.dll", "bench.exe"])
  sizes[f] = statSync(f).size;
record({ batch, sizes, os: release(), node: process.version });

const cat = (...parts) => Buffer.concat(parts);
function words(...values) {
  const b = Buffer.alloc(values.length * 4);
  values.forEach((v, i) => b.writeUInt32LE(v, i * 4));
  return b;
}
function str(value) {
  if (value == null) return words(0);
  const b = Buffer.from(value + "\0");
  return cat(words(b.length), b);
}
const entry = v => cat(str("textbox"), str("Entry"), str(v));
function step(generation, press, from, to) {
  const g = Buffer.alloc(8);
  g.writeBigUInt64LE(generation);
  const selector = press ? cat(str("button"), str("Add"), str(null)) : entry(to);
  return cat(words(1), g, words(press ? 1 : 2, 0, 0, 0, 0), selector, entry(from), entry(to));
}

const now = () => process.hrtime.bigint();
const ms = start => Number(now() - start) / 1e6;
function child(exe, ...args) {
  return spawn(resolve(exe), args, { windowsHide: true, stdio: ["pipe", "pipe", "ignore"] });
}
function lines(p) {
  const it = createInterface({ input: p.stdout })[Symbol.asyncIterator]();
  return async () => {
    const { done, value } = await it.next();
    assert(!done);
    return value;
  };
}

let phase;
async function sample(pair, lang, order) {
  phase = "fixture";
  const app = child("bench.exe", "fixture");
  const hwnd = await lines(app)();
  assert(/^[1-9]\d*$/.test(hwnd));
  const audit = child("bench.exe", String(app.pid), hwnd);
  const line = lines(audit);
  assert.equal(await line(), "ready");
  async function ask(cmd) {
    audit.stdin.write(cmd + "\n");
    return JSON.parse(await line());
  }
  let text = "seed", clicks = 0;
  const check = async () => assert.deepEqual(await ask("audit"), [text, clicks]);
  await check();
  let failure;
  phase = "launch";
  const start = now();
  const worker = child(lang + ".exe");
  const output = worker.stdout[Symbol.asyncIterator]();
  let bytes = Buffer.alloc(0), id = 0;
  async function read(n) {
    while (bytes.length < n) {
      const chunk = await output.next();
      assert(!chunk.done, "worker EOF");
      bytes = cat(bytes, chunk.value);
    }
    const result = bytes.subarray(0, n);
    bytes = bytes.subarray(n);
    return result;
  }
  async function call(op, payload, expected = 1, verified = 0) {
    const body = cat(words(op, 3000, id ? 1 : 0), payload);
    worker.stdin.write(cat(words(body.length, ++id), body));
    const h = await read(36);
    assert.equal(h.readUInt32LE(), id);
    const receipt = [h.readInt32LE(4), h.readInt32LE(8), h.readUInt32LE(12)];
    assert.deepEqual(receipt, [expected, 0, verified]);
    const length = h.readUInt32LE(24);
    assert(op === 3 ? length > 0 && length <= 65536 : length === 0);
    return { gen: h.readBigUInt64LE(16), data: await read(length) };
  }
  async function tree() {
    const { gen, data } = await call(3, words(65536));
    const nodes = JSON.parse(data.toString());
    const match = (role, name) => nodes.filter(n => n.role === role && n.name === name);
    assert.equal(match("button", "Add").length, 1);
    const edits = match("textbox", "Entry");
    assert.equal(edits.length, 1);
    assert.equal(edits[0].value, text);
    assert(gen > 0n);
    return gen;
  }
  await call(1, cat(words(app.pid, 0), str("UIA sample")));
  const open = ms(start);
  phase = "first";
  await tree();
  const launch = ms(start);
  const usage = () => ask("usage " + worker.pid);
  const idle = await usage();
  const readMs = [], edit = [], press = [];
  phase = "warm";
  for (let i = 0; i < 6; i++) {
    const t = now();
    await tree();
    readMs.push(ms(t));
  }
  const afterRead = await usage();
  actions: for (let i = 0; i < 3; i++) {
    for (const button of [false, true]) {
      phase = button ? "press" : "edit";
      const to = button ? "clicked" : "value" + i;
      const t = now();
      const g = await tree();
      try {
        await call(6, step(g, button, text, to), 1, 1);
      } catch (e) {
        // A complete negative receipt ends this fixture's action series.
        // No more sends even when the native audit sees the expected effect.
        if (!Array.isArray(e.actual) || e.actual.length !== 3 || e.actual[0] >= 0) throw e;
        failure = { phase, i, receipt: e.actual, audit: await ask("audit") };
        break actions;
      }
      text = to;
      if (button) clicks++;
      await check();
      (button ? press : edit).push(ms(t));
    }
  }
  const end = await usage();
  if (!failure) {
    phase = "generation";
    const g = await tree();
    await call(6, step(g + 1n, false, text, "forbidden"), -3);
    await check();
    phase = "already met";
    await call(6, step(await tree(), true, text, text), -1);
    await check();
  }
  phase = "close";
  await call(7, Buffer.alloc(0));
  async function finish(p, msg) {
    const exited = once(p, "exit");
    p.stdin.end(msg);
    assert.deepEqual(await exited, [0, null]);
  }
  await finish(worker);
  if (failure) failure.final = await ask("audit");
  else await check();
  const closed = once(app, "exit");
  await finish(audit, "quit\n");
  assert.deepEqual(await closed, [0, null]);
  record({ pair, lang, order, open, launch, readMs, edit, press, idle, afterRead, end,
           checks: failure ? [] : [-3, -1], clicks, failure });
}

process.env.MD_ADAPTER = resolve("md_driver.dll");
for (let pair = 0; pair < 14; pair++) {
  const order = (pair + batch) % 2 ? ["cpp", "zig"] : ["zig", "cpp"];
  for (const [index, lang] of order.entries()) {
    try {
      await sample(pair, lang, index);
    } catch (e) {
      record({ pair, lang, phase, error: e.code ?? "failed", actual: e.actual, expected: e.expected });
      process.exit(1);
    }
  }
}
