// The page owns these references. Never expose them or feed the driver.
(() => {
  const doc = document, root = doc.documentElement;
  const page = doc.querySelector('[name=target]');
  const guard = doc.querySelector('[name=guard]');
  const review = doc.querySelector('dialog');
  const memo = review.querySelector('input');
  const ids = new Map([[page, 'page'], [guard, 'guard'], [review, 'review'], [memo, 'memo']]);
  let seq = 0;
  function id(node) {
    if (!node) return null;
    if (!ids.has(node)) ids.set(node, 'other' + ids.size);
    return ids.get(node);
  }
  function observe(e) {
    const current = doc.querySelector('[name=target]');
    const record = {
      seq: ++seq, seed: page.defaultValue.slice(1), event: e.type,
      key: e.key, trusted: e.isTrusted, source: id(e.target),
      document: window.document === doc && doc.documentElement === root &&
        [page, guard, review, memo].every(n => n.ownerDocument === doc),
      focused: doc.hasFocus(), active: id(doc.activeElement),
      same: current === page && page.isConnected,
      current: id(current), connected: page.isConnected, value: page.value,
      decoy: doc.querySelector('[name=guard]') === guard && guard.isConnected,
      guard: guard.value, review: doc.querySelector('dialog') === review &&
        review.isConnected && review.querySelector('input') === memo,
      memo: memo.value, open: review.open,
      modal: Array.from(doc.querySelectorAll('dialog:modal'), id)
    };
    console.log('FW1_' + btoa(JSON.stringify(record)));
  }
  for (const type of ['focusin', 'focusout', 'keydown', 'keyup', 'input',
                      'cancel', 'close', 'toggle', 'pagehide', 'pageshow'])
    window.addEventListener(type, observe, {capture: true, passive: true});
  new MutationObserver(() => observe({type: 'mutation'})).observe(root,
    {subtree: true, childList: true, attributes: true, attributeFilter: ['open']});
  observe({type: 'start'});
})();
