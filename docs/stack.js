(() => {
  const stage = document.querySelector('.stack-stage');
  const layers = [...stage.querySelectorAll('details')];
  const desktop = matchMedia('(min-width: 901px)');
  let pinned = null;

  function show(selected) {
    for (const layer of layers) layer.open = layer === selected;
  }

  stage.classList.add('enhanced');
  for (const layer of layers) {
    const summary = layer.querySelector('summary');
    summary.addEventListener('pointermove', event => {
      if (event.pointerType === 'mouse' && desktop.matches && !pinned && !layer.open) show(layer);
    });
    summary.addEventListener('click', event => {
      event.preventDefault();
      pinned = pinned === layer ? null : layer;
      show(pinned);
      if (pinned && !desktop.matches) layer.scrollIntoView({ block: 'nearest' });
    });
  }
  stage.addEventListener('pointerleave', () => {
    if (!stage.contains(document.activeElement)) show(pinned);
  });
  stage.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    stage.querySelector('details[open] summary')?.focus({ preventScroll: true });
    pinned = null;
    show(null);
  });
  document.addEventListener('pointerdown', event => {
    if (!stage.contains(event.target)) {
      pinned = null;
      show(null);
    }
  });
})();
