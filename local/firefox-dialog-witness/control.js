// Only appended in the separate driver-free boot.
window.addEventListener('load', () => {
  const page = document.querySelector('[name=target]');
  const review = document.querySelector('dialog');
  const inner = review.cloneNode(true);
  review.append(inner);
  page.focus();
  document.querySelector('[name=guard]').focus();
  page.focus();
  review.showModal();
  inner.showModal();
  inner.close();
  review.close();
  const clone = page.cloneNode(true);
  page.replaceWith(clone);
  clone.focus();
  console.log('CONTROL_END');
});
