// Offline reference for local test packages. Host policy owns the pin and scratch root.
import { createHash } from 'node:crypto'
import { spawn } from 'node:child_process'
import {
  closeSync, constants, fstatSync, lstatSync, mkdirSync, mkdtempSync, openSync,
  readSync, readdirSync, realpathSync, rmSync, writeFileSync,
} from 'node:fs'
import { dirname, join, resolve } from 'node:path'

const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const limit = 64 * 1024 * 1024

function requireSafe(ok, reason) {
  if (!ok) throw new Error(reason)
}

function target(platform, arch) {
  requireSafe(['darwin', 'linux', 'win32'].includes(platform) &&
    ['arm64', 'x64'].includes(arch), 'Unsupported target')
  return {
    worker: platform === 'win32' ? 'worker.exe' : 'worker',
    adapter: 'adapter.' + { darwin: 'dylib', linux: 'so', win32: 'dll' }[platform],
  }
}

// Refuse accidental cross-build labels and swapping the library with the worker.
// Only thin, little-endian 64-bit images are supported.
function checkImage(bytes, platform, arch, library) {
  const arm = arch === 'arm64'
  let valid = false
  if (platform === 'darwin') {
    valid = bytes.readUInt32LE() === 0xfeedfacf &&
      bytes.readUInt32LE(4) === (arm ? 0x100000c : 0x1000007) &&
      bytes.readUInt32LE(12) === (library ? 6 : 2)
  } else if (platform === 'linux') {
    const type = bytes.readUInt16LE(16)
    // PIE executables and shared objects both use ET_DYN.
    valid = bytes.subarray(0, 6).toString('hex') === '7f454c460201' &&
      bytes.readUInt16LE(18) === (arm ? 183 : 62) &&
      (type === 3 || (!library && type === 2))
  } else {
    const pe = bytes.readUInt32LE(60)
    valid = bytes.readUInt16LE() === 0x5a4d && bytes.readUInt32LE(pe) === 0x4550 &&
      bytes.readUInt16LE(pe + 4) === (arm ? 0xaa64 : 0x8664) &&
      Boolean(bytes.readUInt16LE(pe + 22) & 0x2000) === library
  }
  requireSafe(valid, 'Wrong binary target or role')
}

function directory(path) {
  requireSafe(process.platform !== 'win32', 'Windows staging needs a verified private ACL')
  requireSafe(resolve(path) === path && realpathSync.native(path) === path, 'Noncanonical path')
  for (let p = path; ; p = dirname(p)) {
    const s = lstatSync(p)
    requireSafe(s.isDirectory() && (s.uid === process.getuid() || s.uid === 0) &&
      (p === path ? s.uid === process.getuid() && !(s.mode & 0o077) :
        !(s.mode & 0o022) || (s.mode & 0o1000)), 'Unsafe directory')
    if (dirname(p) === p) break
  }
}

function read(path, max, executable) {
  requireSafe(realpathSync.native(path) === path, 'Noncanonical file')
  const before = lstatSync(path)
  requireSafe(before.isFile(), 'Expected regular file')
  const fd = openSync(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const s = fstatSync(fd)
    requireSafe(s.dev === before.dev && s.ino === before.ino && s.isFile() && s.nlink === 1 &&
      s.uid === process.getuid() && !(s.mode & 0o7022) && (!executable || (s.mode & 0o100)),
      'Unsafe file')
    requireSafe(s.size > 0 && s.size <= max, 'Invalid size')
    const data = Buffer.alloc(s.size)
    let offset = 0
    while (offset < s.size) {
      const n = readSync(fd, data, offset, s.size - offset, null)
      requireSafe(n, 'Truncated file')
      offset += n
    }
    requireSafe(fstatSync(fd).size === offset, 'Changed size')
    return data
  } finally {
    closeSync(fd)
  }
}

function describe(platform, arch, revision, worker, adapter) {
  requireSafe(typeof revision === 'string' && /^[0-9a-f]{40}$/.test(revision), 'Invalid revision')
  const names = target(platform, arch)
  checkImage(worker, platform, arch, false)
  checkImage(adapter, platform, arch, true)
  const file = (name, data) => ({ name, size: data.length, sha256: digest(data) })
  return Buffer.from(JSON.stringify({
    schema: 1, platform, arch, revision,
    worker: file(names.worker, worker), adapter: file(names.adapter, adapter),
  }) + '\n')
}

function writePackage(out, names, worker, adapter, manifest) {
  writeFileSync(join(out, 'manifest.json'), manifest, { flag: 'wx', mode: 0o400 })
  writeFileSync(join(out, names.worker), worker, { flag: 'wx', mode: 0o500 })
  writeFileSync(join(out, names.adapter), adapter, { flag: 'wx', mode: 0o400 })
}

// Run on a trusted POSIX build host. Never derive a launch pin from a download.
export function pack(out, workerPath, adapterPath, revision,
                     platform = process.platform, arch = process.arch) {
  directory(dirname(out))
  const worker = read(workerPath, limit, false)
  const adapter = read(adapterPath, limit, false)
  const manifest = describe(platform, arch, revision, worker, adapter)
  mkdirSync(out, { mode: 0o700 })
  try {
    writePackage(out, target(platform, arch), worker, adapter, manifest)
  } catch (error) {
    rmSync(out, { recursive: true, force: true })
    throw error
  }
  return { platform, arch, revision, manifestSha256: digest(manifest) }
}

function verifiedBytes(bundle, pin) {
  const { platform, arch, revision, manifestSha256 } = pin
  requireSafe(platform === process.platform && arch === process.arch, 'Foreign pin')
  directory(bundle)
  const names = target(platform, arch)
  const entries = readdirSync(bundle)
  requireSafe(entries.length === 3 &&
    [names.worker, names.adapter, 'manifest.json'].every(name => entries.includes(name)),
    'Unexpected contents')
  const manifest = read(join(bundle, 'manifest.json'), 4096, false)
  requireSafe(digest(manifest) === manifestSha256, 'Unpinned manifest')
  const worker = read(join(bundle, names.worker), limit, true)
  const adapter = read(join(bundle, names.adapter), limit, false)
  requireSafe(manifest.equals(describe(platform, arch, revision, worker, adapter)),
    'Package mismatch')
  return { names, worker, adapter, manifest }
}

export function verify(bundle, pin) {
  verifiedBytes(bundle, pin)
}

// Keep the directory private for the entire session. No cross-session cache.
export function prepare(bundle, trustedPin, scratch) {
  const pin = Object.freeze({ ...trustedPin })
  const { names, worker, adapter, manifest } = verifiedBytes(bundle, pin)
  directory(scratch)
  const cwd = mkdtempSync(join(scratch, 'cu-'))
  const cleanup = () => rmSync(cwd, { recursive: true, force: true })
  try {
    writePackage(cwd, names, worker, adapter, manifest)
  } catch (error) {
    cleanup()
    throw error
  }
  let state = 'ready'
  return {
    launch() {
      requireSafe(state === 'ready', 'Session unavailable')
      verify(cwd, pin)
      const child = spawn(join(cwd, names.worker), [], {
        cwd, stdio: 'pipe', env: { MD_ADAPTER: join(cwd, names.adapter) },
      })
      state = 'running'
      child.once('close', () => { state = 'ready' })
      return child
    },
    dispose() {
      requireSafe(state === 'ready', 'Session unavailable')
      state = 'disposed'
      cleanup()
    },
  }
}

export function launch(bundle, pin, scratch) {
  const session = prepare(bundle, pin, scratch)
  try {
    const child = session.launch()
    child.once('close', session.dispose)
    return child
  } catch (error) {
    session.dispose()
    throw error
  }
}
