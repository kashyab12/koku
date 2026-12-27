const v = require('vscode'), fs = require('fs')
const home = process.env.HOME
function publish(name,value) {
  fs.writeFileSync(home+'/pending',JSON.stringify(value))
  fs.renameSync(home+'/pending',home+'/'+name)
}
const tick = () => new Promise(resolve => setTimeout(resolve,100))
async function until(check) {
  const end = performance.now()+90000
  while (!check()) {
    if (performance.now() > end) throw Error('observation timeout')
    await tick()
  }
}
exports.activate = async function () {
  if (process.platform !== 'linux' || process.arch !== 'arm64' ||
      !fs.existsSync('/work/disposable') || !/^\/tmp\/tmp\.[a-zA-Z0-9]+$/.test(home)) return
  const profile = process.env.PROFILE
  const paths = ['A','B'].map(side => home+'/'+side+'/coast-archive.log')
  const w = v.window, s = v.workspace
  const observer = require('./observer')(v,paths)
  const docs = []
  const read = () => [...docs.map(d => Buffer.from(d.getText())),...paths.map(p => fs.readFileSync(p))]
  const trace = event => fs.appendFileSync(home+'/server',event+'\n')
  const present = name => fs.existsSync(home+'/'+name)
  async function receive(name) {
    await until(() => present(name))
    return JSON.parse(fs.readFileSync(home+'/'+name))
  }
  function sample(name) {
    const state = observer.snapshot()
    read().slice(0,2).forEach((bytes,i) => fs.writeFileSync(home+'/'+name+i,bytes))
    publish(name,state)
  }
  const timeline = []
  let capture
  try {
    for (const path of paths) docs.push(await s.openTextDocument(v.Uri.file(path)))
    const show = d => w.showTextDocument(d,{preview:false,preserveFocus:false})
    await show(docs[1])
    const editor = await show(docs[0])
    const fresh = process.env.REOPEN === 'yes'
    if (!fresh) {
      const seed = new v.WorkspaceEdit()
      seed.insert(docs[1].uri,docs[1].positionAt(docs[1].getText().length),'unsaved sibling\n')
      if (!await s.applyEdit(seed)) throw Error('seed')
    }
    await until(() => w.state.focused && w.tabGroups.activeTabGroup.tabs.length === 2 &&
      w.tabGroups.activeTabGroup.tabs.filter(t => t.isDirty).length === Number(!fresh) &&
      editor.visibleRanges.length > 0)
    observer.pin(docs,editor)
    if (fresh) return sample('reopened')
    const book = require('./permit')(process.env.SESSION,observer.snapshot,read,undefined,timeline)
    const inspect = require('./readback')(JSON.parse(process.env.READBACK),process.env.SESSION,
      paths,docs,observer.snapshot,fs.readFileSync)
    capture = () => {
      const {state,bytes,id} = inspect()
      bytes.forEach((b,i) => fs.writeFileSync(home+'/stop'+i,b))
      publish('stop',{state,id,timeline})
    }
    const event = kind => () => book.invalidate(kind)
    w.onDidChangeActiveTextEditor(event('active'))
    w.onDidChangeWindowState(event('window'))
    w.onDidChangeTextEditorSelection(event('selection'))
    w.tabGroups.onDidChangeTabs(event('tabs'))
    w.tabGroups.onDidChangeTabGroups(event('groups'))
    s.onDidCloseTextDocument(event('close'))
    s.onDidChangeTextDocument(e => {
      const i = docs.indexOf(e.document)
      if (i >= 0) book.invalidate(['document',i,e.document.version,e.document.isDirty,e.contentChanges.length])
    })
    sample('ready')
    let parked
    const count = {normal:6,stale:5,disconnect:4}[profile]
    for (let i=1;i<=count;i++) {
      if (profile === 'stale' && i === 4) {
        parked = book.issue(await receive('reserve'))
        trace('reserved')
      }
      const stale = profile === 'stale' && i === 5
      const use = stale ? parked : book.issue(await receive('grant'+i))
      const endpoint = home+'/step'+i
      const server = require('net').createServer()
      let called, closed
      await new Promise((resolve,reject) => {
        server.on('error',reject)
        server.once('connection',socket => {
          server.close()
          socket.on('error',reject)
          socket.on('close',() => { closed=true; trace('closed'+i) })
          socket.once('data',async bytes => {
            try {
              const state = await use(JSON.parse(bytes),g => {
                called = g.op
                const result = called === 'save' ? docs[0].save() :
                  editor.edit(e => e.insert(new v.Position(g.line,0),g.text))
                trace(called+i)
                return result
              })
              trace(state+i)
              if (state === 'refused') {
                try { capture() } catch { publish('stop',{error:'readback',timeline}) }
              }
              if (profile === 'disconnect' && i === 4) {
                await until(() => closed)
                trace('undeliverable')
              } else {
                socket.end(state+' '+JSON.parse(bytes).id+'\n')
                await until(() => closed)
              }
              resolve()
            } catch (e) { reject(e) }
          })
        })
        server.listen(endpoint,() => publish('listen'+i,true))
      })
      if (called) await until(() => docs[0].isDirty === (called === 'edit') &&
        w.tabGroups.activeTabGroup.activeTab?.isDirty === docs[0].isDirty &&
        observer.snapshot().events.at(-1)?.[0] === (called === 'save' ? 'save' : 'change'))
      publish('events'+i,timeline)
      sample('after'+i)
      if (timeline.at(-1)?.kind === 'refused' || present('stop')) return
    }
  } catch (e) {
    if (timeline.at(-1)?.kind === 'issue') {
      try { capture() } catch { publish('stop',{error:'readback',timeline}) }
    }
    publish('failure',{...observer.snapshot(),error:e.name,message:e.message})
  }
}
