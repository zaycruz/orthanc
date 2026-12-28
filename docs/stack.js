/* Interactive controller for The Foundry Agent Stack preview (orthanc.sh)
 * Zero cookies, zero trackers, zero external requests.
 */
(function () {
  "use strict";

  var LAYERS = ["l3", "l2", "l1", "l0", "flywheel"];
  var DEFAULT_LAYER = "l3";

  var layerButtons = Array.prototype.slice.call(document.querySelectorAll("[data-select-layer]"));
  var plateGroups = Array.prototype.slice.call(document.querySelectorAll("[data-plate]"));
  var inspectorPanels = Array.prototype.slice.call(document.querySelectorAll("[data-inspector]"));
  var detailPanels = Array.prototype.slice.call(document.querySelectorAll("[data-detail]"));
  var matrixCols = Array.prototype.slice.call(document.querySelectorAll("[data-matrix]"));
  var envelopeBox = document.getElementById("envelope-box");
  var boundaryBox = document.getElementById("boundary-box");

  function validLayer(id) {
    return LAYERS.indexOf(id) !== -1;
  }

  function selectLayer(id, opts) {
    if (!validLayer(id)) id = DEFAULT_LAYER;
    opts = opts || {};

    layerButtons.forEach(function (btn) {
      var active = btn.getAttribute("data-select-layer") === id;
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });

    plateGroups.forEach(function (g) {
      var active = g.getAttribute("data-plate") === id;
      g.classList.toggle("is-selected", active);
      g.setAttribute("aria-pressed", active ? "true" : "false");
    });

    inspectorPanels.forEach(function (p) {
      p.hidden = p.getAttribute("data-inspector") !== id;
    });

    detailPanels.forEach(function (p) {
      p.hidden = p.getAttribute("data-detail") !== id;
    });

    matrixCols.forEach(function (col) {
      col.classList.toggle("is-selected", col.getAttribute("data-matrix") === id);
    });

    if (envelopeBox) envelopeBox.classList.toggle("is-active", id === "l1");
    if (boundaryBox) boundaryBox.classList.toggle("is-active", id === "l0");

    if (opts.updateHash) {
      try {
        history.replaceState(null, "", "#" + id);
      } catch (_e) {
        location.hash = id;
      }
    }

    if (opts.scrollToDetail) {
      var target = document.getElementById("detail-anchor");
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  layerButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var id = btn.getAttribute("data-select-layer");
      var scroll = btn.hasAttribute("data-scroll-detail");
      selectLayer(id, { updateHash: true, scrollToDetail: scroll });
    });
  });

  plateGroups.forEach(function (g) {
    g.addEventListener("click", function () {
      selectLayer(g.getAttribute("data-plate"), { updateHash: true });
    });
    g.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        selectLayer(g.getAttribute("data-plate"), { updateHash: true });
      } else if (ev.key === "ArrowDown" || ev.key === "ArrowRight") {
        ev.preventDefault();
        var i = LAYERS.indexOf(g.getAttribute("data-plate"));
        var next = LAYERS[(i + 1) % LAYERS.length];
        selectLayer(next, { updateHash: true });
        var el = document.querySelector('[data-plate="' + next + '"]');
        if (el) el.focus();
      } else if (ev.key === "ArrowUp" || ev.key === "ArrowLeft") {
        ev.preventDefault();
        var j = LAYERS.indexOf(g.getAttribute("data-plate"));
        var prev = LAYERS[(j - 1 + LAYERS.length) % LAYERS.length];
        selectLayer(prev, { updateHash: true });
        var prevEl = document.querySelector('[data-plate="' + prev + '"]');
        if (prevEl) prevEl.focus();
      }
    });
  });

  // L1 Contract JSON tabs
  var cTabs = Array.prototype.slice.call(document.querySelectorAll("[data-contract-tab]"));
  var cPanes = Array.prototype.slice.call(document.querySelectorAll("[data-contract-pane]"));
  cTabs.forEach(function (tab) {
    tab.addEventListener("click", function () {
      var key = tab.getAttribute("data-contract-tab");
      cTabs.forEach(function (t) {
        t.setAttribute("aria-selected", t === tab ? "true" : "false");
      });
      cPanes.forEach(function (p) {
        p.hidden = p.getAttribute("data-contract-pane") !== key;
      });
    });
  });

  // Copy buttons
  Array.prototype.slice.call(document.querySelectorAll("[data-copy-target]")).forEach(function (btn) {
    btn.addEventListener("click", function () {
      var sel = btn.getAttribute("data-copy-target");
      var el = document.querySelector(sel);
      if (!el) return;
      var text = el.textContent.trim();
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          flashCopied(btn);
        }).catch(function () {
          fallbackCopy(text, btn);
        });
      } else {
        fallbackCopy(text, btn);
      }
    });
  });

  function fallbackCopy(text, btn) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (_e) {}
    document.body.removeChild(ta);
    flashCopied(btn);
  }

  function flashCopied(btn) {
    var orig = btn.getAttribute("data-label") || btn.textContent;
    btn.setAttribute("data-label", orig);
    btn.textContent = "Copied";
    window.setTimeout(function () { btn.textContent = orig; }, 1600);
  }

  // Waitlist dialog
  var dialog = document.getElementById("ea-dialog");
  var openBtns = Array.prototype.slice.call(document.querySelectorAll("[data-open-waitlist]"));
  var closeBtn = document.querySelector("[data-close-waitlist]");
  var form = document.getElementById("ea-form");
  var statusEl = document.getElementById("ea-status");
  var copyReqBtn = document.getElementById("ea-copy-request");
  var lastPayload = "";

  openBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (!dialog) return;
      if (statusEl) statusEl.hidden = true;
      if (copyReqBtn) copyReqBtn.hidden = true;
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
    });
  });

  if (closeBtn && dialog) {
    closeBtn.addEventListener("click", function () {
      if (typeof dialog.close === "function") dialog.close();
      else dialog.removeAttribute("open");
    });
  }

  if (dialog) {
    dialog.addEventListener("click", function (ev) {
      if (ev.target === dialog) {
        if (typeof dialog.close === "function") dialog.close();
        else dialog.removeAttribute("open");
      }
    });
  }

  if (form) {
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var email = (form.elements.email.value || "").trim();
      var company = (form.elements.company.value || "").trim();
      var note = (form.elements.note.value || "").trim();
      if (!email || email.indexOf("@") === -1) {
        statusEl.className = "ea-status err";
        statusEl.textContent = "Enter a valid work email address.";
        statusEl.hidden = false;
        return;
      }
      lastPayload = JSON.stringify({
        product: "Foundry Agent Stack (Early Access)",
        email: email,
        organization: company || "unspecified",
        note: note || "",
        source: "preview/foundry-agent-stack"
      }, null, 2);
      statusEl.className = "ea-status";
      statusEl.textContent = "Recorded locally. Copy the request below to send it directly to the Early Access cohort (no third-party trackers or cookies are active on this preview).";
      statusEl.hidden = false;
      if (copyReqBtn) copyReqBtn.hidden = false;
    });
  }

  if (copyReqBtn) {
    copyReqBtn.addEventListener("click", function () {
      if (!lastPayload) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(lastPayload).then(function () {
          flashCopied(copyReqBtn);
        }).catch(function () {
          fallbackCopy(lastPayload, copyReqBtn);
        });
      } else {
        fallbackCopy(lastPayload, copyReqBtn);
      }
    });
  }

  // Initial selection from URL hash
  var initial = (location.hash || "").replace(/^#/, "").toLowerCase();
  selectLayer(validLayer(initial) ? initial : DEFAULT_LAYER);

  window.addEventListener("hashchange", function () {
    var h = (location.hash || "").replace(/^#/, "").toLowerCase();
    if (validLayer(h)) selectLayer(h);
  });
})();
