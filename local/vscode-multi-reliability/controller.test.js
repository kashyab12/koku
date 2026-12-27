// Fake the extension boundary only. No OS sockets, files or real VS Code.
const {test} = require('node:test')
const assert = require('node:assert/strict')
const {EventEmitter} = require('node:events')
const vm = require('node:vm')
const hash = b => require('crypto').createHash('sha256').update(b).digest('hex')
const source = require('fs').readFileSync('./controller.js','utf8')

for (const kind of ['active','window','selection','tabs','groups','close','document']) {
  test('controller stops after '+kind+' between issue and edit two',async () => {
    const home = '/tmp/tmp.fixture', session = 'test'
    const target = 'A/coast-archive.log', sibling = 'B/coast-archive.log'
    const ticket = {op:'read-on-refusal',session,target,sibling,id:'9'.repeat(32)}
    const files = new Map([['/work/disposable',true]])
    const fs = {
      writeFileSync:(p,b)=>files.set(p,b),
      renameSync:(a,b)=>{ files.set(b,files.get(a)); files.delete(a) },
      appendFileSync:(p,b)=>files.set(p,(files.get(p)||'')+b),
      existsSync:p=>files.has(p),readFileSync:p=>files.get(p)
    }
    const paths = [target,sibling].map(p=>home+'/'+p)
    const live = ['\n'.repeat(12000)+'first'+'\n'.repeat(17000)+'next','B']
    paths.forEach((p,i)=>files.set(p,Buffer.from(live[i])))
    const events = [], calls=[], handlers={}
    const on = k => cb=>{handlers[k]=cb}
    const tabs = [{isDirty:false},{isDirty:false}]
    const docs = paths.map((fileName,i)=>({fileName,uri:fileName,version:1,getText:()=>live[i],
        positionAt:n=>n,isDirty:false}))
    function change(i,dirty,count) {
      docs[i].isDirty=tabs[i].isDirty=dirty
      if (count) { docs[i].version++; events.push(['change',i]) }
      handlers.document?.({document:docs[i],contentChanges:Array(count)})
    }
    docs[0].save = () => {
      calls.push('save')
      files.set(paths[0],Buffer.from(live[0]))
      events.push(['save',0])
      change(0,false,0)
      return true
    }
    const editor = {visibleRanges:[[0,20]],edit:fn=>{
      calls.push('edit')
      fn({insert:({line},s)=>{
        const rows = live[0].split('\n')
        rows[line]=s+rows[line]
        live[0]=rows.join('\n')
        change(0,true,1)
      }})
      return true
    }}
    const observer = {pin(){},snapshot:()=>({
      selection:[0],ranges:editor.visibleRanges,focused:true,editor:true,group:true,events,
      tabs:tabs.map((t,i)=>[true,!i,t.isDirty]),
      live:docs.map((d,i)=>[[true,d.version,d.isDirty,hash(live[i])]])
    })}
    const vscode = {
      Uri:{file:p=>p},Position:class {constructor(line){this.line=line}},
      WorkspaceEdit:class {insert(uri,pos,s){this.s=s}},
      workspace:{openTextDocument:p=>docs[paths.indexOf(p)],
        applyEdit:e=>{live[1]+=e.s;change(1,true,1);return true},
        onDidCloseTextDocument:on('close'),onDidChangeTextDocument:on('document')},
      window:{showTextDocument:()=>editor,state:{focused:true},
        onDidChangeActiveTextEditor:on('active'),onDidChangeWindowState:on('window'),
        onDidChangeTextEditorSelection:on('selection'),
        tabGroups:{activeTabGroup:{tabs,activeTab:tabs[0]},onDidChangeTabs:on('tabs'),
          onDidChangeTabGroups:on('groups')}}
    }
    let step=0, frame
    const replies=[]
    const net = {createServer(){
      const server = new EventEmitter()
      server.close=()=>{}
      server.listen=(path,ready)=>{
        ready()
        const socket = new EventEmitter()
        socket.end=s=>{replies.push(s);socket.emit('close')}
        server.emit('connection',socket)
        if (step===3) {
          if (kind==='document') change(0,false,0)
          else handlers[kind]()
        }
        socket.emit('data',frame)
      }
      return server
    }}
    function next() {
      step++
      if (step>3) throw Error('replay')
      const line = [null,12000,null,29000][step]
      const text = line?'[checked '+line+'] ':''
      const rows = live[0].split('\n')
      if (line) rows[line]=text+rows[line]
      frame = JSON.stringify({session,target,sibling,tab:'pinned-A',id:String(step).repeat(32),
        version:docs[0].version,peerVersion:2,dirty:docs[0].isDirty,op:line?'edit':'save',line,text,
        before:hash(live[0]),peer:hash(live[1]),after:hash(rows.join('\n')),
        disk:hash(files.get(paths[0])),peerDisk:hash(files.get(paths[1]))})
      files.set(home+'/grant'+step,frame)
    }
    const api={}
    const modules = {fs,vscode,net,'./observer':()=>observer,'./permit':require('./permit'),
      './readback':require('./readback')}
    vm.runInNewContext(source,{exports:api,require:name=>modules[name],Buffer,performance,
      setTimeout:cb=>{next();cb()},process:{platform:'linux',arch:'arm64',
        env:{HOME:home,PROFILE:'disconnect',SESSION:session,READBACK:JSON.stringify(ticket)}}})
    await api.activate()
    assert.equal(files.get(home+'/failure'),undefined)
    assert.deepEqual(calls,['edit','save'])
    assert.equal(step,3)
    assert.deepEqual(replies,['acknowledged ','acknowledged ','refused '].map((s,i)=>s+String(i+1).repeat(32)+'\n'))
    const stop = JSON.parse(files.get(home+'/stop'))
    assert.equal(stop.id,ticket.id)
    const [grant,event,end] = stop.timeline.slice(-3)
    assert.equal(grant.kind,'issued')
    assert.equal(event.kind,'invalidate')
    assert.deepEqual(event.detail,kind==='document'?['document',0,2,false,0]:kind)
    assert.equal(end.kind,'refused')
    assert.equal(end.detail,'epoch')
    assert.equal(end.epoch,grant.start+1)
    assert.equal(end.id,grant.id)
    const a = '\n'.repeat(12000)+'[checked 12000] first'+'\n'.repeat(17000)+'next'
    for (const [i,b] of [a,'Bunsaved sibling\n',a,'B'].entries())
      assert.deepEqual(files.get(home+'/stop'+i),Buffer.from(b))
  })
}
