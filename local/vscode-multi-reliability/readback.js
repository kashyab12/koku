// A separate single-use observation. No editor or dispatch function in scope.
module.exports = function authorize(ticket,session,paths,docs,snapshot,readFile) {
  const pair = [...docs]
  let spent = false
  return () => {
    if (spent || !ticket || ticket.session !== session || ticket.op !== 'read-on-refusal' ||
        !/^[a-f0-9]{32}$/.test(ticket.id) || pair.length !== 2 || paths.length !== 2 ||
        ticket.target !== 'A/coast-archive.log' || ticket.sibling !== 'B/coast-archive.log' ||
        pair.some((d,i) => d.isClosed || d.fileName !== paths[i] ||
          !paths[i].endsWith('/'+[ticket.target,ticket.sibling][i]))) throw Error('read scope')
    spent = true
    const state = snapshot()
    const bytes = [...pair.map(d => Buffer.from(d.getText())),...paths.map(p => readFile(p))]
    return {state,bytes,id:ticket.id}
  }
}
