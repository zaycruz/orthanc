const layers = [...document.querySelectorAll('.stack-layer')];
const panel = document.querySelector('.stack-panel');
const back = panel.querySelector('button');
const routes = new Map([
  ['/titan/', 0], ['/cli/#agent-docs', 1], ['/cli/', 2],
  ['/docs/', 2], ['/cli/#install', 2], ['/cli/#demo', 3],
]);

function closePanel(restoreFocus = true) {
  panel.querySelector('iframe')?.remove();
  panel.hidden = true;
  if (restoreFocus) {
    layers.find(layer => layer.open)?.querySelector('summary').focus({ preventScroll: true });
  }
}

function openPanel(route) {
  closePanel(false);
  const layer = layers[routes.get(route)];
  layer.open = true;
  panel.hidden = false;
  back.textContent = '← ' + layer.querySelector('h2').textContent;
  back.focus({ preventScroll: true });

  // Reuse the standalone pages, including their player and search behavior.
  // Removing the frame on close also stops playback and disposes its timers.
  const frame = document.createElement('iframe');
  frame.className = 'stack-frame';
  frame.title = layer.querySelector('.label').textContent + ' details';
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
    openPanel(route);
  } else if (route === '/') {
    event.preventDefault();
    closePanel(false);
    for (const layer of layers) layer.open = false;
  }
}

for (const layer of layers) {
  const summary = layer.querySelector('summary');
  summary.addEventListener('pointermove', event => {
    if (event.pointerType === 'mouse' && panel.hidden) layer.open = true;
  });
  summary.addEventListener('click', event => {
    // While reading or playing a demo, only a deliberate selection switches layers.
    if (!panel.hidden || event.pointerType === 'mouse') {
      event.preventDefault();
      closePanel(false);
      layer.open = true;
    }
  });
}

function escapePanel(event) {
  if (event.key !== 'Escape') return;
  if (!panel.hidden) closePanel();
  else for (const layer of layers) layer.open = false;
}

back.addEventListener('click', () => closePanel());
document.addEventListener('keydown', escapePanel);
document.addEventListener('click', followLink);

// Existing CLI bookmarks open their corresponding panel.
function openBookmark() {
  const route = '/cli/' + location.hash;
  if (location.hash && routes.has(route)) openPanel(route);
}
window.addEventListener('hashchange', openBookmark);
openBookmark();
