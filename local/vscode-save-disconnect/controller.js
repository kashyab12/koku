const v = require('vscode'), fs = require('fs')
const home = process.env.HOME
function publish(name,value) {
  fs.writeFileSync(home+'/pending',JSON.stringify(value))
  fs.renameSync(home+'/pending',home+'/'+name)
}
const tick = () => new Promise(resolve => setTimeout(resolve,100))
async function until(check) {
  const end = performance.now()+30000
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
  const expected = ['A','B'].map(side => fs.readFileSync(home+'/expected'+side))
  const observer = require('./observer')(v,paths,expected)
  const snapshot = observer.snapshot
  const w = v.window, s = v.workspace
  let ticket
  try {
    const docs = []
    for (const path of paths) docs.push(await s.openTextDocument(v.Uri.file(path)))
    const show = d => w.showTextDocument(d,{preview:false,preserveFocus:false})
    await show(docs[1])
    const editor = await show(docs[0])
    const zero = new v.Position(0,0)
    if (!docs.every((d,i) => !d.isDirty && d.version === 1 &&
        Buffer.from(d.getText()).equals(expected[i].subarray(1))) ||
        !await editor.edit(e => e.insert(zero,'x'))) throw Error('seed A')
    const edit = new v.WorkspaceEdit()
    edit.insert(docs[1].uri,zero,'x')
    if (!await s.applyEdit(edit)) throw Error('seed B')
    await until(() => w.state.focused && w.tabGroups.activeTabGroup.tabs.length === 2 &&
      w.tabGroups.activeTabGroup.tabs.every(t => t.isDirty))
    observer.pin(docs,editor)
    ticket = require('./permit')(v,docs,paths.map(p => v.Uri.file(p).toString()),expected)
    publish('ready',snapshot())
    await until(() => fs.existsSync(home+'/decision'))
    if (!ticket.approve(fs.readFileSync(home+'/decision','utf8'))) throw Error('approval')
    const invalidate = ticket.revoke
    w.onDidChangeActiveTextEditor(invalidate)
    w.onDidChangeWindowState(e => { if (!e.focused) invalidate() })
    w.onDidChangeTextEditorSelection(invalidate)
    w.tabGroups.onDidChangeTabs(invalidate)
    w.tabGroups.onDidChangeTabGroups(invalidate)
    s.onDidCloseTextDocument(invalidate)
    s.onDidChangeTextDocument(e => { if (docs.includes(e.document)) invalidate() })
    if (!['control','disconnect','cancel'].includes(profile)) throw Error('profile')
    const trace = event => fs.appendFileSync(home+'/server',event+'\n')
    let accepted = 0
    const server = require('net').createServer()
    const done = new Promise((resolve,reject) => {
      server.on('error',reject)
      server.on('connection',socket => {
        trace('connected')
        if (++accepted !== 1) return reject(Error('duplicate'))
        server.close()
        socket.on('error',reject)
        socket.on('close',() => trace('closed'))
        socket.once('data',async bytes => {
          try {
            if (!bytes.equals(Buffer.from('save-A-v2\n'))) throw Error('frame')
            trace('request')
            const state = await ticket.commit(() => trace('invoked'))
            trace(state)
            if (state !== 'acknowledged') throw Error(state)
            // The relay gates delivery, never the editor's Save promise.
            await until(() => fs.existsSync(home+'/release'))
            if (socket.destroyed) trace('undeliverable')
            else {
              trace('sending')
              socket.end('ack-save-A-v2\n')
              await until(() => socket.destroyed)
            }
            await until(() => observer.saved() && !docs[0].isDirty &&
              w.tabGroups.activeTabGroup.activeTab?.isDirty === false)
            resolve()
          } catch (error) { reject(error) }
        })
      })
      server.listen(home+'/save',() => publish('before',{...snapshot(),...ticket.status()}))
    })
    if (profile === 'cancel') {
      await until(() => fs.existsSync(home+'/cancel'))
      ticket.revoke()
      server.close()
      trace('revoked')
    } else await done
    await until(() => fs.existsSync(home+'/inspect'))
    if (fs.readFileSync(home+'/inspect','utf8') !== 'read A and B twice') throw Error('inspection')
    publish('after',{...snapshot(),...ticket.status()})
    await until(() => fs.existsSync(home+'/resample'))
    publish('final',{...snapshot(),...ticket.status()})
  } catch (e) {
    ticket?.revoke()
    publish('failure',{...snapshot(),...ticket?.status(),error:e.name,message:e.message})
  }
}
