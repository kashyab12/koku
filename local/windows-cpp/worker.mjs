// Exercise the release pipe and independently check fixture effects.
import assert from "node:assert/strict";
import { once } from "node:events";
import { resolve } from "node:path";
import { createInterface } from "node:readline";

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
function lines(p) {
  const it = createInterface({ input: p.stdout })[Symbol.asyncIterator]();
  return async () => {
    const { done, value } = await it.next();
    assert(!done);
    return value;
  };
}

export async function exercise(child, log) {
  const folder = process.env.VARIANT;
  assert(["legacy", "modern"].includes(folder));
  process.env.MD_ADAPTER = resolve(folder, "md_driver.dll");
  const bench = "./" + folder + "/bench.exe";
  const app = child(bench, ["fixture"]);
  const hwnd = await lines(app)();
  assert(/^[1-9]\d*$/.test(hwnd));
  const audit = child(bench, [String(app.pid), hwnd]);
  const line = lines(audit);
  assert.equal(await line(), "ready");
  async function ask(cmd) {
    audit.stdin.write(cmd + "\n");
    return JSON.parse(await line());
  }
  let text = "seed", clicks = 0;
  const check = async () => assert.deepEqual(await ask("audit"), [text, clicks]);
  await check();
  const start = now();
  const worker = child("./worker.exe", []);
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
  await tree();
  const launch = ms(start);
  const usage = () => ask("usage " + worker.pid);
  const idle = await usage();
  const edit = [], press = [];
  for (let i = 0; i < 6; i++) {
    for (const button of [false, true]) {
      const to = button ? "clicked" : "value" + i;
      const t = now();
      const g = await tree();
      // A failed receipt aborts the entire run, including all remaining sends.
      await call(6, step(g, button, text, to), 1, 1);
      text = to;
      if (button) clicks++;
      await check();
      (button ? press : edit).push(ms(t));
    }
  }
  const end = await usage();
  await call(6, step((await tree()) + 1n, false, text, "forbidden"), -3);
  await check();
  await call(6, step(await tree(), true, text, text), -1);
  await check();
  await call(7, Buffer.alloc(0));
  const exited = once(worker, "exit");
  worker.stdin.end();
  assert.deepEqual(await exited, [0, null]);
  await check();
  log(JSON.stringify({ launch, edit, press, idle, end, clicks }));
}
