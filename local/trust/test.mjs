import assert from 'node:assert/strict'
import { once } from 'node:events'
import {
  copyFileSync, linkSync, mkdirSync, readFileSync, readdirSync, renameSync,
  symlinkSync, unlinkSync, writeFileSync,
} from 'node:fs'
import { join } from 'node:path'
import { launch, pack, prepare, verify } from './bundle.mjs'

const [root, revision] = process.argv.slice(2)
// Explicit modes inside this isolated test root must survive the caller’s mask.
process.umask(0)
const pin = JSON.parse(readFileSync(new URL('local-pins.json', import.meta.url)))[
  process.platform + '-' + process.arch
]
assert(pin, 'No local test pin for this target')
assert.equal(revision, pin.revision)
const fake = { ...pin, manifestSha256: '2758ac953329b4e6c1b3e8a024c2e1979f1bf8e3c9d4af56a383f307b22fd7c5' }
const worker = join(root, 'a/worker')
const native = join(root, 'a/native')
const fixture = join(root, 'a/fixture')
for (const dir of ['a', 'b']) {
  const base = join(root, dir)
  for (const [name, library, expected] of [
    ['native', 'libmd_driver.dylib', pin], ['fixture', 'fake.dylib', fake],
  ]) {
    const bundle = join(base, name)
    assert.deepEqual(pack(bundle, join(base, 'worker'), join(base, library), revision), expected)
    verify(bundle, expected)
  }
}
const rejects = (fn, reason) => assert.throws(fn, reason)
rejects(() => pack(native, worker, join(root, 'a/fake.dylib'), revision), /EEXIST/)
rejects(() => pack(join(root, 'bad'), worker, worker, revision), /role/)
rejects(() => verify(fixture, pin), /Unpinned/)
rejects(() => verify(native, { ...pin, arch: 'x64' }), /Foreign/)
rejects(() => verify(native, { ...pin, platform: 'linux' }), /Foreign/)
rejects(() => verify(native, { ...pin, revision: '0'.repeat(40) }), /mismatch/)
const old = join(root, 'old')
pack(old, worker, join(root, 'a/libmd_driver.dylib'), '1'.repeat(40))
rejects(() => launch(old, pin, root), /Unpinned/)

const alias = join(root, 'alias')
symlinkSync(join(root, 'a'), alias)
rejects(() => verify(join(alias, 'native'), pin), /Noncanonical/)
const scratch = join(root, 'staging')
mkdirSync(scratch, { mode: 0o700 })
const extra = join(native, 'other.dylib')
copyFileSync(worker, extra)
rejects(() => verify(native, pin), /contents/)
unlinkSync(extra)

for (const file of ['manifest.json', 'worker', 'adapter.dylib']) {
  const path = join(native, file)
  const saved = join(root, 'saved')
  renameSync(path, saved)
  const data = readFileSync(saved)
  function refuse(create, reason) {
    create()
    rejects(() => launch(native, pin, scratch), reason)
    assert.deepEqual(readdirSync(scratch), [])
    unlinkSync(path)
  }
  refuse(() => symlinkSync(saved, path), /Noncanonical/)
  refuse(() => linkSync(saved, path), /Unsafe file/)
  refuse(() => writeFileSync(path, data, { mode: 0o722 }), /Unsafe file/)
  if (file === 'worker') refuse(() => writeFileSync(path, data, { mode: 0o600 }), /Unsafe file/)
  if (file === 'adapter.dylib')
    refuse(() => copyFileSync(join(fixture, file), path), /mismatch/)
  data[data.length - 1] ^= 1
  refuse(() => writeFileSync(path, data, { mode: 0o700 }), /Unpinned|mismatch/)
  renameSync(saved, path)
}
const readable = join(root, 'readable')
mkdirSync(readable, { mode: 0o755 })
rejects(() => launch(native, pin, readable), /Unsafe directory/)
verify(native, pin)
console.log('Rebuild, platform, rollback, tamper, substitution, permissions and link checks passed')

function words(...values) {
  const bytes = Buffer.alloc(4 * values.length)
  values.forEach((value, i) => bytes.writeUInt32LE(value, 4 * i))
  return bytes
}

function string(text) {
  const bytes = Buffer.from(text + '\0')
  return Buffer.concat([words(bytes.length), bytes])
}

const generation = 9007199254740993n
const textStep = Buffer.concat([
  words(6, 1000, 1, 1, 1, 0x200000, 7, 0, 0, 0, 0, 0, 0), string('test'),
  string('label'), string('op'), string('0'), string('label'), string('op'), string('7'),
])

async function smoke(startChild, fakeOnly) {
  const start = performance.now()
  const child = startChild()
  const closed = once(child, 'close')
  const watchdog = setTimeout(() => child.kill('SIGKILL'), 5000)
  try {
    const errors = []
    child.stderr.on('data', data => errors.push(data))
    // Native CLOSE without a binding exercises symbol resolution without desktop access.
    child.stdin.write(fakeOnly
      ? Buffer.concat([words(32, 1, 1, 1000, 0, 42, 0, 8), Buffer.from('Fixture\0')])
      : words(12, 1, 7, 1000, 0))
    let reply = Buffer.alloc(0)
    let id = 1
    for await (const chunk of child.stdout) {
      reply = Buffer.concat([reply, chunk])
      if (reply.length < 36) continue
      assert.equal(reply.length, 36)
      assert.equal(reply.readUInt32LE(), id)
      assert.equal(reply.readInt32LE(4), fakeOnly ? 1 : -1)
      assert.equal(reply.readUInt32LE(12), id - 1)
      assert.equal(reply.readBigUInt64LE(16), fakeOnly ? generation + BigInt(id - 1) : 0n)
      if (fakeOnly && id === 1) {
        id++
        reply = Buffer.alloc(0)
        child.stdin.write(Buffer.concat([words(textStep.length, id), textStep]))
      } else {
        child.stdin.end()
      }
    }
    assert.equal(reply.length, 36)
    assert.deepEqual(await closed, [0, null])
    assert.equal(Buffer.concat(errors).length, 0)
    return performance.now() - start
  } finally {
    clearTimeout(watchdog)
    if (child.exitCode === null && child.signalCode === null) child.kill('SIGKILL')
  }
}

function report(label, values) {
  values.sort((a, b) => a - b)
  const stats = [0.5, 0.95, 1].map(q => values[Math.ceil(values.length * q) - 1].toFixed(3))
  console.log(label, values.length, 'samples, ms p50/p95/max', ...stats)
}
const durations = []
for (let i = 0; i < 200; i++) {
  const t = performance.now()
  verify(native, pin)
  durations.push(performance.now() - t)
}
report('native verification', durations)
await smoke(() => launch(native, pin, scratch), false)
console.log('Native worker loaded adapter and refused unbound CLOSE')
const session = prepare(fixture, fake, scratch)
const fresh = []
const reused = []
try {
  renameSync(fixture, fixture + '.hidden')
  console.log('Fixture first staged launch ms', (await smoke(session.launch, true)).toFixed(3))
  renameSync(fixture + '.hidden', fixture)
  for (let i = 0; i < 30; i++) {
    fresh.push(await smoke(() => launch(fixture, fake, scratch), true))
    reused.push(await smoke(session.launch, true))
  }
  report('Verified fixture fresh', fresh)
  report('Verified fixture staged', reused)
  const [stage] = readdirSync(scratch)
  const adapter = join(scratch, stage, 'adapter.dylib')
  unlinkSync(adapter)
  copyFileSync(join(native, 'adapter.dylib'), adapter)
  rejects(session.launch, /mismatch/)
} finally {
  session.dispose()
}
rejects(session.launch, /unavailable/)
assert.deepEqual(readdirSync(scratch), [])
console.log('Staged substitution rejected and cleanup passed')
