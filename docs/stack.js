let pinned = false;
let hoverTimer;
const layers = [...document.querySelectorAll('.stack-layer')];
const panel = document.querySelector('.stack-panel');
const back = panel.querySelector('button');
const routes = new Map([
  ['/titan/', 0], ['/cli/#agent-docs', 1], ['/cli/', 2],
  ['/docs/', 2], ['/cli/#install', 2], ['/cli/#demo', 3],
  ['/cli/?demo=pipeline#demo', 3],
]);

const intro = document.querySelector('.stack-intro');
let returnTo;

function selectStep(step, focus = false) {
  clearTimeout(hoverTimer);
  pinned = step >= 0;
  for (const [index, layer] of layers.entries()) layer.open = index === step;
  const view = layers[step]?.querySelector('.stack-info') || intro;
  view.scrollTop = 0;
  if (focus) view.querySelector('h1, h2').focus({ preventScroll: true });
}

function closePanel(restoreFocus = true) {
  panel.querySelector('iframe')?.remove();
  panel.hidden = true;
  if (restoreFocus && returnTo) {
    selectStep(returnTo.step);
    returnTo.control.focus({ preventScroll: true });
  }
  returnTo = null;
}

function openPanel(route, opener) {
  // A nested link replaces the panel, but Back always restores the story.
  const step = routes.get(route);
  const origin = returnTo || {
    step: intro.contains(opener) ? -1 : step,
    control: opener || layers[step].querySelector('summary')
  };
  closePanel(false);
  returnTo = origin;
  selectStep(step);
  panel.hidden = false;
  const label = layers[step].querySelector('.label').textContent;
  back.textContent = '← ' + (origin.step < 0 ? 'The Foundry Agent Stack' :
    layers[origin.step].querySelector('summary span').textContent.split(' · ')[1]);
  back.focus({ preventScroll: true });

  // Reuse the standalone pages, including their player and search behavior.
  // Removing the frame on close also stops playback and disposes its timers.
  const frame = document.createElement('iframe');
  frame.className = 'stack-frame';
  frame.title = label + ' details';
  frame.style.visibility = 'hidden';
  frame.addEventListener('load', () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    const sheet = doc.createElement('link');
    sheet.rel = 'stylesheet';
    sheet.href = '/panel.css';
    const reveal = () => {
      // Size to the rendered document, not the viewport. This also handles
      // changing demo tabs, expanding transcripts, and late font loads.
      const content = doc.querySelector('main') || doc.body;
      const fit = () => {
        frame.style.height = Math.ceil(content.getBoundingClientRect().height) + 'px';
      };
      const observer = new frame.contentWindow.ResizeObserver(fit);
      observer.observe(content);
      frame.contentWindow.addEventListener('pagehide', () => observer.disconnect(), { once: true });
      fit();
      frame.contentWindow.scrollTo(0, 0);
      frame.style.visibility = 'visible';
    };
    sheet.onload = sheet.onerror = reveal;
    doc.head.append(sheet);
    doc.addEventListener('keydown', escapePanel);
    doc.addEventListener('click', followLink);
  });
  frame.src = route;
  panel.append(frame);
}

function followLink(event) {
  const link = event.target.closest('a[href]');
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  const route = link.getAttribute('href');
  if (routes.has(route)) {
    event.preventDefault();
    openPanel(route, link);
  } else if (route === '/') {
    event.preventDefault();
    closePanel(false);
    selectStep(-1, true);
  }
}

document.querySelectorAll('[data-step]').forEach(button => {
  button.addEventListener('click', () => selectStep(Number(button.dataset.step), true));
});

for (const [index, layer] of layers.entries()) {
  const summary = layer.querySelector('summary');
  summary.addEventListener('pointermove', e => {
    if (e.pointerType !== 'mouse' || !panel.hidden || pinned) return;
    clearTimeout(hoverTimer);
    hoverTimer = setTimeout(() => { layer.open = true; }, 140);
  });
  summary.addEventListener('pointerleave', () => clearTimeout(hoverTimer));
  summary.addEventListener('click', event => {
    event.preventDefault();
    clearTimeout(hoverTimer);
    const deselect = panel.hidden && layer.open && pinned;
    closePanel(false);
    selectStep(deselect ? -1 : index);
  });
}

function escapePanel(event) {
  if (event.key !== 'Escape') return;
  if (!panel.hidden) closePanel();
  else if (layers.some(layer => layer.open)) selectStep(-1, true);
}

back.addEventListener('click', () => closePanel());
document.addEventListener('keydown', escapePanel);
document.addEventListener('keydown', event => {
  if (!panel.hidden || event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
  const direction = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
  if (!direction) return;
  const step = layers.findIndex(layer => layer.open) + direction;
  if (step < -1 || step >= layers.length) return;
  event.preventDefault();
  selectStep(step, true);
});
document.addEventListener('click', followLink);

// Existing CLI bookmarks open their corresponding panel.
function openBookmark() {
  const route = '/cli/' + location.hash;
  if (location.hash && routes.has(route)) openPanel(route);
}
window.addEventListener('hashchange', openBookmark);
openBookmark();
