// Keep existing links to the original CLI sections working.
function routeCliSection() {
  if (['#install', '#demo', '#agent-docs'].includes(location.hash)) {
    location.replace('/cli/' + location.hash);
  }
}
window.addEventListener('hashchange', routeCliSection);
routeCliSection();

const layers = document.querySelectorAll('.stack-layer');
for (const layer of layers) {
  const summary = layer.querySelector('summary');
  summary.addEventListener('pointermove', event => {
    if (event.pointerType === 'mouse' && !layer.open) layer.open = true;
  });
  // A click after hover keeps the selected layer available for reading.
  summary.addEventListener('click', event => {
    if (event.pointerType === 'mouse' && layer.open) event.preventDefault();
  });
}

document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  const active = document.querySelector('.stack-layer[open]');
  if (active) {
    active.open = false;
    active.querySelector('summary').focus({ preventScroll: true });
  }
});
