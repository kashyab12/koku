// Run only through run.sh. No host, real daemon, or browser endpoint.
import assert from 'node:assert/strict'
import { createServer } from 'node:net'
import { createInterface } from 'node:readline'
import { execFile, execFileSync } from 'node:child_process'
import { once } from 'node:events'
import { tmpdir } from 'node:os'
import { realpathSync } from 'node:fs'
import { resolve } from 'node:path'

assert.equal(realpathSync(tmpdir()), resolve('home'))
const trial = Number(process.argv[2])
const marks = []
const now = () => +performance.now().toFixed(3)
const mark = name => marks.push([name, now()])
const data = {trial, marks, rssKiB: {}}
const rss = pid => Number(execFileSync('/bin/ps', ['-o','rss=', '-p', String(pid)]))
const socket = tmpdir() + '/fixture.sock'
const server = createServer(c => {
  c.on('error', () => c.destroy())
  createInterface({input:c}).on('line', line => {
    const {method,name,args} = JSON.parse(line)
    mark(method === 'call' ? name + (name === 'list_windows' && args.pid === 7 ? '.task' : '.warm') : method)
    const tools = ['check_permissions','list_windows','get_window_state'].map(name => ({
      name, description:name, read_only:true,
      input_schema:{type:'object',properties:{session:{type:'string'},pid:{type:'integer'}}}
    }))
    let result
    if (method === 'metadata') result = {driver_version:'0.28.2+fixture',contract_version:'0.8.0',snapshot_scope:'transport'}
    if (method === 'list') result = {tools,tool_observation_owner:'daemon'}
    if (method === 'session_begin') result = {session_begin:true}
    if (method === 'call') {
      const structuredContent = {
        check_permissions:{screen_recording:true},
        list_windows:{windows:[{pid:7,window_id:70,title:'Fixture',app_name:'Fixture',is_on_screen:true,bounds:{x:0,y:0,width:400,height:300}}]},
        get_window_state:{app_name:'Fixture'}
      }[name]
      assert.ok(structuredContent)
      result = {content:[{type:'text',text:'done'}],structuredContent}
    }
    assert.ok(result)
    c.write(JSON.stringify({ok:true,result})+'\n')
  })
})
server.listen(socket)
await once(server,'listening')
mark('imports')
const {ControlWorkers,startDesktopControlSession} = await import('./packages/control-runtime/dist/session-launch.js')
mark('brokerImport')
const {DriverBroker} = await import('./packages/control-runtime/dist/host.js')
mark('pool')
const workers = new ControlWorkers({
  cleanup:{scope:'owned',root:tmpdir()},
  onSpawn: child => {
    mark('spawn')
    child.on('message', ({kind}) => mark(kind))
  }
})
await workers.build
mark('built')
const broker = new DriverBroker({socket:async()=>socket, own:()=>[7]})
const sessions = []
async function launch(taskId) {
  mark(taskId+'.launch')
  const session = await startDesktopControlSession({taskId,journal:tmpdir()+'/'+taskId+'.jsonl'}, {
    workers, native:async()=>{
      mark('grant')
      const endpoint = await broker.grant(taskId)
      mark('granted')
      return endpoint
    }
  })
  sessions.push(session)
  mark(taskId+'.listening')
  return session
}
const code = 'await control.windows(7)'
async function direct(session,label,source=code) {
  mark(label)
  const result = await session.request({method:'js',code:source},AbortSignal.timeout(10000))
  mark(label+'.end')
  assert.ok(!result.isError)
  assert.ok(JSON.stringify(result.content).includes(source === code ? 'Fixture' : '314159'))
  data[label+'Bytes'] = Buffer.byteLength(JSON.stringify(result.content))
}
async function cli(session,label) {
  mark(label)
  const reply = await new Promise((resolve,reject)=>{
    const child = execFile(session.launch.command,['exec','--source-file','-'],{timeout:15000},
      (error,stdout)=>error ? reject(new Error('CLI failed')) : resolve(stdout))
    child.stdin.end('return '+code)
  })
  mark(label+'.end')
  assert.match(reply,/Fixture/)
}
async function mcp(session,label) {
  mark(label)
  const {createControlMcpServer} = await import('./packages/control-runtime/dist/control-mcp.js')
  const {InMemoryTransport} = await import('@modelcontextprotocol/sdk/inMemory.js')
  mark(label+'.imported')
  const [client,transport] = InMemoryTransport.createLinkedPair()
  const adapter = createControlMcpServer(async (...args)=>{
    mark(label+'.request')
    const reply = await session.request(...args)
    mark(label+'.reply')
    return reply
  })
  await adapter.connect(transport)
  const result = await new Promise((resolve,reject)=>{
    client.onmessage = msg => resolve(msg.result)
    client.send({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'js',arguments:{code}}}).catch(reject)
  })
  mark(label+'.end')
  await adapter.close()
  assert.ok(result && !result.isError && JSON.stringify(result.content).includes('Fixture'))
}
try {
  const first = await launch('a')
  await direct(first,'first')
  data.rssKiB.active = rss(first.pid)
  await direct(first,'repeat')
  const second = await launch('b')
  await workers.spareLoaded()
  mark('spareLoaded')
  const spare = workers.sparePid
  assert.ok(spare)
  data.rssKiB.spare = rss(spare)
  await direct(second,'fromSpare')
  assert.equal(second.pid,spare)
  await direct(second,'secondRepeat')
  await first.close()
  await second.close()
  const third = await launch('c')
  assert.equal(workers.sparePid,undefined)
  await direct(third,'pure','314159')
  await direct(third,'pureRepeat','314159')
  await direct(third,'afterPure')
  await direct(third,'afterPureRepeat')
  mark('reset')
  assert.ok(!(await third.request({method:'js-reset'},AbortSignal.timeout(10000))).isError)
  mark('reset.end')
  await direct(third,'resetCell','314159')
  assert.equal(data.resetCellBytes,data.pureBytes)
  await third.close()
  const fourth = await launch('d')
  mark('sdk')
  await import('@modelcontextprotocol/sdk/server/mcp.js')
  await import('@modelcontextprotocol/sdk/inMemory.js')
  mark('sdk.end')
  await mcp(fourth,'adapter')
  await mcp(fourth,'adapterRepeat')
  await fourth.close()
  const fifth = await launch('e')
  await cli(fifth,'cli')
  await cli(fifth,'cliRepeat')
  await fifth.close()
  const sixth = await launch('f')
  for (const label of ['typed','typedRepeat']) {
    mark(label)
    const reply = await sixth.request({method:'call',command:{action:'targets',kind:'windows',pid:7}},AbortSignal.timeout(10000))
    mark(label+'.end')
    assert.ok(JSON.stringify(reply).includes('Fixture'))
  }
  data.rssKiB.typed = rss(sixth.pid)
  await direct(sixth,'jsAfterTyped')
  assert.equal(marks.filter(([name])=>name==='spawn').length,6)
  assert.equal(marks.filter(([name])=>name==='session_begin').length,8)
  assert.equal(marks.filter(([name])=>name==='get_window_state.warm').length,1)
  assert.equal(marks.filter(([name])=>name==='metadata').length,1)
  assert.equal(marks.filter(([name])=>name==='list_windows.task').length,13)
} finally {
  for (const session of sessions) await session.close()
  await workers.close()
  await broker.close()
  server.close()
}
console.log(JSON.stringify(data))
