import { spawn } from "node:child_process";
import { createConnection } from "node:net";
import { createInterface } from "node:readline";
import { once } from "node:events";
import { setTimeout as delay } from "node:timers/promises";
import { writeFileSync, appendFileSync, openSync } from "node:fs";
import { resolve } from "node:path";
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
  const app = child("./bench.exe", ["fixture"]);
  const target = {
    pid: app.pid,
    window_id: Number(await next(lines(app.stdout))),
  };
  const md = child("./bench.exe", [String(app.pid), String(target.window_id)]);
  const out = lines(md.stdout);
  assert.equal(await next(out), "ready");
  const call = async (cmd) => {
    md.stdin.write(cmd + "\n");
    return JSON.parse(await next(out));
  };
  const home = resolve(desk);
  Object.assign(process.env, {
    CUA_DRIVER_RS_TELEMETRY_ENABLED: "0",
    CUA_TELEMETRY_ENABLED: "0",
    CUA_DRIVER_RS_UPDATE_CHECK: "0",
    CUA_DRIVER_RS_HOME: home,
    HOME: home,
    USERPROFILE: home,
    APPDATA: home,
    LOCALAPPDATA: home,
  });
  const pipe = "\\\\.\\pipe\\cua-driver-" + desk;
  const server = child("./verified/cua-driver.exe", [
    "serve",
    "--embedded",
    "--socket",
    pipe,
  ]);
  server.stdout.resume();
  let socket;
  for (let i = 0; i < 200; i++) {
    socket = createConnection(pipe);
    try {
      await once(socket, "connect");
      break;
    } catch (e) {
      if (e.code !== "ENOENT" || server.exitCode !== null) throw e;
    }
    await delay(25);
  }
  const replies = lines(socket);
  async function cua(name, args, refusal) {
    socket.write(
      JSON.stringify({ method: "call", name, args: { ...target, ...args } }) +
        "\n",
    );
    const reply = JSON.parse(await next(replies));
    if (refusal) {
      assert(reply.ok && reply.result.isError, JSON.stringify(reply));
      assert.equal(reply.result.structuredContent.refusal.code, refusal);
      return;
    }
    if (!reply.ok || reply.result.isError)
      throw Error(JSON.stringify(reply).slice(0, 800));
    return reply.result.structuredContent;
  }
  async function read(driver, text, write) {
    if (driver === "md") {
      const tree = await call(write ? "prepare" : "tree");
      assert.equal(
        tree.filter((e) => e.role === "button" && e.name === "Add").length,
        1,
      );
      const entries = tree.filter(
        (e) => e.role === "textbox" && e.name === "Entry",
      );
      assert.equal(entries.length, 1);
      assert.equal(entries[0].value, text);
      return {};
    }
    const state = await cua("get_window_state", { include_screenshot: false });
    assert.equal(state.window_id, target.window_id);
    assert.equal(state.pid, target.pid);
    assert(!state.truncated && state.elements_complete);
    function token(pattern) {
      const matches = [...state.tree_markdown.matchAll(pattern)];
      assert.equal(
        matches.length,
        1,
        pattern.source + " " + state.tree_markdown,
      );
      return state.snapshot_id + ":" + matches[0][1];
    }
    assert.match(text, /^[a-z0-9]+$/);
    return {
      edit: token(
        new RegExp(
          '\\[(\\d+)\\] Edit "Entry" \\[value="' +
            text +
            '" [^\\n]*actions=\\[set_value\\]',
          "g",
        ),
      ),
      press: token(/\[(\d+)\] Button "Add" \[id=12 actions=\[invoke\]\]/g),
    };
  }
  const clock = process.hrtime.bigint;
  let expected = ["seed", 0];
  let sequence = 0;
  const run = Number(process.env.BENCH_LOCAL || 0);
  assert(Number.isSafeInteger(run) && run >= 0);
  const popup = Boolean(process.env.BENCH_POPUP);
  const rows = run
    ? ["platform,task,run,pair,driver,status,total_us,prepare_us"]
    : ["task,pair,position,driver,outcome,total_ns,prepared_ns"];
  const tasks = ["read", "edit", "press"];
  if (run && !popup) tasks.push("stale", "minimized");
  for (const task of tasks) {
    const negative = task === "stale" || task === "minimized";
    for (
      let pair = run ? 0 : -6;
      pair < (negative ? 4 : run ? 20 : 60);
      pair++
    ) {
      const order = pair % 2 ? ["md", "cua"] : ["cua", "md"];
      for (const [position, driver] of order.entries()) {
        const before = await call("audit");
        assert.deepEqual(before, expected);
        const value = "v" + String(++sequence).padStart(4, "0");
        const start = clock();
        const tokens = await read(driver, before[0], task !== "read");
        let outcome = "ok";
        if (task === "stale") {
          if (driver === "md") assert(await call("invalidate"));
          else await read(driver, before[0], false);
        }
        if (task === "minimized") assert(await call("minimize"));
        const prepared = clock();
        if (task !== "read") {
          if (driver === "md") {
            const status = await call(
              task === "edit" ? "edit " + value : "press",
            );
            if (status === -3 || status === -1)
              outcome = status === -3 ? "stale" : "refused";
            else assert.equal(status, 1);
          } else {
            const args = task === "edit" ? { value } : {};
            await cua(
              task === "edit" ? "set_value" : "click",
              {
                element_token: tokens[negative ? "press" : task],
                delivery_mode: "background",
                ...args,
              },
              negative
                ? task === "stale"
                  ? "stale_element_token"
                  : "window_minimized"
                : undefined,
            );
            if (negative) outcome = task === "stale" ? "stale" : "refused";
          }
          if (negative && driver === "md") assert.equal(outcome, "stale");
          if (outcome === "ok")
            expected =
              task === "edit" ? [value, before[1]] : [before[0], before[1] + 1];
        }
        let actual = await call("audit");
        while (
          task === "press" &&
          actual[1] === before[1] &&
          outcome === "ok" &&
          clock() - prepared < 500000000n
        )
          actual = await call("audit");
        const end = clock();
        assert.deepEqual(actual, expected);
        if (task === "minimized") assert(await call("restore"));
        if (run) {
          const us = (ns) => Number(ns) / 1000;
          rows.push(
            [
              "windows",
              popup ? "popup-" + task : task,
              run,
              pair,
              driver === "md" ? "mako" : "cua",
              outcome,
              us(end - start),
              task === "read" ? "" : us(prepared - start),
            ].join(","),
          );
        } else if (pair >= 0)
          rows.push(
            [
              task,
              pair,
              position,
              driver,
              outcome,
              end - start,
              task === "read" ? "" : end - prepared,
            ].join(","),
          );
      }
    }
    log(task + " " + JSON.stringify(expected));
  }
  if (run && !popup) {
    assert.equal(await call("duplicate"), -1);
    const tree = await call("prepare");
    assert.equal(
      tree.filter((e) => e.role === "button" && e.name === "Add").length,
      2,
    );
    assert.equal(await call("press"), -1);
    log("duplicate refused");
  }
  assert.deepEqual(await call("audit"), expected);
  writeFileSync("samples.csv", rows.join("\n") + "\n");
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
