// Offline contract check for openai 7.82.1. Pass the extracted package directory.
// No OpenAI client, OS input, screen capture or user account is involved.
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import test from 'node:test'

const require = createRequire(import.meta.url)
const root = resolve(process.argv[2])
const pkg = require(resolve(root, 'package.json'))
assert.equal(pkg.name, 'openai')
assert.equal(pkg.version, '7.82.1')
const { ComputerToolset } = require(resolve(root, 'helpers/computer.js'))

function fixture() {
  const log = []
  const driver = {}
  for (const method of ['move', 'click', 'double_click', 'drag', 'keypress', 'scroll', 'type', 'wait']) {
    driver[method] = () => { log.push(method) }
  }
  driver.screenshot = () => {
    log.push('capture')
    return { type: 'computer_screenshot', file_id: 'file-synthetic' }
  }
  const call = {
    id: 'item', call_id: 'synthetic', type: 'computer_call', status: 'completed',
    actions: [{ type: 'move', x: 2, y: 3 }, { type: 'click', x: 2, y: 3, button: 'left' }]
  }
  return { log, driver, call }
}

test('run refuses streaming before a request', async () => {
  const { driver, log } = fixture()
  const client = { responses: { create() { log.push('request') } } }
  await assert.rejects(new ComputerToolset(driver).run(client, {
    model: 'fixture', input: 'synthetic', stream: true, store: false
  }), /non-streaming/)
  assert.deepEqual(log, [])
})

test('execute orders approvals and effects and returns a correlated observation', async () => {
  const { driver, log, call } = fixture()
  const output = await new ComputerToolset(driver).execute(call, {
    beforeAction(action) { log.push('check ' + action.type); return true }
  })
  assert.deepEqual(log, ['check move', 'move', 'check click', 'click', 'check screenshot', 'capture'])
  assert.equal(output.type, 'computer_call_output')
  assert.equal(output.call_id, call.call_id)
  assert.equal(output.output.file_id, 'file-synthetic')
})

test('incomplete item is inert', async () => {
  const { driver, log, call } = fixture()
  call.status = 'in_progress'
  await assert.rejects(new ComputerToolset(driver).execute(call), /completed call/)
  assert.deepEqual(log, [])
})

test('pending safety check requires approval', async () => {
  const { driver, log, call } = fixture()
  call.pending_safety_checks = [{ id: 'check', code: 'synthetic', message: 'review' }]
  await assert.rejects(new ComputerToolset(driver).execute(call), /approv/i)
  assert.deepEqual(log, [])
})

test('changed target can veto the second action without undoing the first', async () => {
  const { driver, log, call } = fixture()
  await assert.rejects(new ComputerToolset(driver).execute(call, {
    beforeAction: action => action.type !== 'click'
  }))
  assert.deepEqual(log, ['move'])
})

test('abort in the first dispatch prevents later actions', async () => {
  const { driver, log, call } = fixture()
  const controller = new AbortController()
  driver.move = () => { log.push('move'); controller.abort() }
  await assert.rejects(new ComputerToolset(driver).execute(call, { signal: controller.signal }),
    { name: 'AbortError' })
  assert.deepEqual(log, ['move'])
})

test('failed observation after dispatch causes no automatic replay', async () => {
  const { driver, log, call } = fixture()
  driver.screenshot = () => { log.push('capture'); throw new Error('fixture loss') }
  await assert.rejects(new ComputerToolset(driver).execute(call))
  assert.deepEqual(log, ['move', 'click', 'capture'])
})
