/* ============================================================
   PUCK BUNKER — "Join" pop-up and sign-up strip
   ------------------------------------------------------------
   Loaded on every page except the home page (which has its own
   sign-up box):
     1. The gold "Join" button in the top bar (and "Join the Bunker"
        in the phone menu) opens a small sign-up pop-up instead of
        sending people back to the home page.
     2. A sign-up strip is added to the bottom of the page, above
        the footer (or at the end of the content on report, article
        and player pages).
   Both use the same email form and the same list as the home page
   (see subscribe.js). Visitors who have already signed up on this
   browser don't see the strip again.
   ============================================================ */
(function () {
  "use strict";
  if (window.__pbJoin) return;
  window.__pbJoin = true;

  var isHome = location.pathname === "/" || location.pathname === "/index.html";
  if (isHome) return; // the home page has its own sign-up box

  var subscribed = false;
  try { subscribed = localStorage.getItem("pb_subscribed") === "1"; } catch (e) {}

  var CSS = [
    ".pbj-form{position:relative;}",
    ".pbj-row{display:flex;gap:10px;}",
    ".pbj-form input[type=email]{flex:1;min-width:0;background:#0B0C0D;border:1px solid #33363A;color:#F2F2EF;padding:14px 16px;font:400 15px 'Archivo',system-ui,sans-serif;border-radius:2px;outline:none;}",
    ".pbj-form input[type=email]:focus{border-color:#DEAE6A;}",
    ".pbj-form input[type=email]::placeholder{color:#6f7175;}",
    ".pbj-form button[type=submit]{background:#DEAE6A;color:#1C1608;border:0;padding:14px 22px;font:700 13px 'Archivo',system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;cursor:pointer;white-space:nowrap;border-radius:2px;transition:background .15s;}",
    ".pbj-form button[type=submit]:hover{background:#F3CA84;}",
    ".pbj-form button[type=submit]:disabled{opacity:.6;cursor:default;}",
    ".pbj-form .pb-sub-msg{min-height:18px;margin:10px 0 0;font:400 12.5px 'Archivo',system-ui,sans-serif;color:#6f7175;}",
    ".pbj-form .pb-sub-msg.ok{color:#DEAE6A;}",
    ".pbj-form .pb-sub-msg.err{color:#C1684A;}",
    ".pbj-eyebrow{font:500 12px 'JetBrains Mono',monospace;letter-spacing:.18em;text-transform:uppercase;color:#DEAE6A;}",
    /* strip */
    ".pbj-strip{border-top:1px solid #AA8753;border-bottom:1px solid #33363A;background:linear-gradient(180deg,#17181A,#121314);padding:44px 0;position:relative;z-index:2;}",
    ".pbj-strip .pbj-in{max-width:1160px;margin:0 auto;padding:0 28px;display:flex;align-items:center;justify-content:space-between;gap:40px;}",
    ".pbj-strip h2{font:900 34px/0.98 'Big Shoulders Stencil Display','Archivo',sans-serif;text-transform:uppercase;margin:10px 0 8px;color:#F2F2EF;letter-spacing:.01em;}",
    ".pbj-strip p.pbj-copy{color:#9A9C9F;font:400 15px/1.5 'Archivo',system-ui,sans-serif;max-width:480px;margin:0;}",
    ".pbj-strip .pbj-form{width:480px;max-width:100%;flex-shrink:0;}",
    ".pbj-strip.pbj-card{margin:44px 0 0;border:1px solid #AA8753;padding:30px 0;}",
    ".pbj-strip.pbj-card .pbj-in{padding:0 26px;flex-direction:column;align-items:stretch;gap:22px;}",
    ".pbj-strip.pbj-card .pbj-form{width:100%;}",
    ".pbj-strip.pbj-card h2{font-size:30px;}",
    "@media (max-width:860px){.pbj-strip .pbj-in{flex-direction:column;align-items:stretch;gap:22px;}.pbj-strip .pbj-form{width:100%;}.pbj-strip h2{font-size:30px;}}",
    "@media (max-width:520px){.pbj-row{flex-direction:column;}.pbj-strip{padding:34px 0;}.pbj-strip .pbj-in{padding:0 20px;}}",
    /* pop-up */
    ".pbj-ov{position:fixed;inset:0;z-index:1001;display:none;align-items:center;justify-content:center;padding:20px;background:rgba(5,6,7,.78);}",
    ".pbj-ov.open{display:flex;}",
    ".pbj-modal{position:relative;width:460px;max-width:100%;max-height:100%;overflow-y:auto;background:#17181A;border:1px solid #AA8753;border-top:2px solid #DEAE6A;padding:34px 32px 26px;box-shadow:0 30px 80px rgba(0,0,0,.7),0 0 40px -18px rgba(222,174,106,.4);}",
    ".pbj-modal h2{font:900 38px/0.95 'Big Shoulders Stencil Display','Archivo',sans-serif;text-transform:uppercase;margin:12px 0 12px;color:#F2F2EF;letter-spacing:.01em;}",
    ".pbj-modal p.pbj-copy{color:#9A9C9F;font:400 15px/1.55 'Archivo',system-ui,sans-serif;margin:0 0 20px;}",
    ".pbj-modal .pbj-row{flex-direction:column;}",
    ".pbj-x{position:absolute;top:8px;right:10px;width:36px;height:36px;background:none;border:0;color:#9A9C9F;font-size:26px;line-height:1;cursor:pointer;}",
    ".pbj-x:hover{color:#DEAE6A;}"
  ].join("\n");

  function make(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }

  function formHTML(source) {
    return '<form class="pb-subscribe pbj-form" data-source="' + source + '" novalidate>' +
      '<div class="pbj-row">' +
      '<input type="email" placeholder="you@email.com" autocomplete="email" aria-label="Email address" required>' +
      '<input type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:1px;height:1px;opacity:0;">' +
      '<button type="submit">Get the updates</button>' +
      '</div><p class="pb-sub-msg" role="status">No spam. Unsubscribe any time.</p></form>';
  }

  // The report, article and player pages don't load the database code, so load it the first time
  // someone touches a sign-up box. subscribe.js waits for this before it submits.
  var dbPromise = null;
  window.pbLoadDB = function () {
    if (typeof puckBunkerDB !== "undefined") return Promise.resolve();
    if (dbPromise) return dbPromise;
    function add(src) {
      return new Promise(function (res, rej) {
        var s = document.createElement("script");
        s.src = src; s.onload = res; s.onerror = function () { rej(new Error("load " + src)); };
        document.head.appendChild(s);
      });
    }
    dbPromise = (window.supabase ? Promise.resolve() : add("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"))
      .then(function () { return add("/supabase-client.js"); })
      .catch(function (e) { dbPromise = null; throw e; });
    return dbPromise;
  };

  var overlay, strip, lastFocus;

  function injectCSS() {
    var st = document.createElement("style"); st.id = "pbj-style"; st.textContent = CSS; document.head.appendChild(st);
  }

  function pageSource() {
    var p = location.pathname.replace(/^\/+|\/+$/g, "").replace(/\.html$/, "").split("/")[0] || "page";
    return p.slice(0, 30);
  }

  function addStrip() {
    if (subscribed || document.getElementById("pbj-strip")) return;
    var footer = document.querySelector("footer");
    var wrap = !footer && document.querySelector(".wrap");
    strip = make("section", "pbj-strip" + (wrap ? " pbj-card" : ""));
    strip.id = "pbj-strip";
    strip.setAttribute("aria-label", "Join the email list");
    strip.innerHTML = '<div class="pbj-in"><div><div class="pbj-eyebrow">Stay in the loop</div><h2>Never miss a report.</h2>' +
      '<p class="pbj-copy">New reports and breakdowns as they drop, plus the monthly board update, straight to your inbox.</p></div>' +
      formHTML("strip-" + pageSource()) + "</div>";
    if (footer) footer.parentNode.insertBefore(strip, footer);
    else if (wrap) wrap.appendChild(strip);
    else document.body.appendChild(strip);
  }

  function addModal() {
    overlay = make("div", "pbj-ov");
    overlay.setAttribute("role", "dialog"); overlay.setAttribute("aria-modal", "true"); overlay.setAttribute("aria-label", "Join the Bunker");
    overlay.innerHTML = '<div class="pbj-modal"><button type="button" class="pbj-x" aria-label="Close">&times;</button>' +
      '<div class="pbj-eyebrow">Enlist</div><h2>Join the Bunker.</h2>' +
      '<p class="pbj-copy">New reports and breakdowns as they drop, plus the monthly board update, straight to your inbox. No noise, no clickbait grades.</p>' +
      formHTML("popup") + "</div>";
    document.body.appendChild(overlay);
    overlay.addEventListener("mousedown", function (e) { if (e.target === overlay) closeModal(); });
    overlay.querySelector(".pbj-x").addEventListener("click", closeModal);
  }

  function openModal() {
    lastFocus = document.activeElement;
    // close the phone menu if it is open
    var mp = document.getElementById("mobilePanel"), mt = document.getElementById("menuToggle");
    if (mp) mp.classList.remove("open");
    if (mt) { mt.classList.remove("open"); mt.setAttribute("aria-expanded", "false"); }
    overlay.classList.add("open");
    document.documentElement.style.overflow = "hidden";
    var input = overlay.querySelector('input[type="email"]');
    setTimeout(function () { input.focus(); }, 30);
    window.pbLoadDB().catch(function () {});
  }
  function closeModal() {
    overlay.classList.remove("open");
    document.documentElement.style.overflow = "";
    if (lastFocus && lastFocus.focus) { try { lastFocus.focus(); } catch (e) {} }
  }

  function wireTriggers() {
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("a[href]");
      if (!a) return;
      var h = a.getAttribute("href");
      if (h === "#join" || h === "index.html#join" || h === "/index.html#join" || h === "/#join") {
        e.preventDefault();
        openModal();
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && overlay && overlay.classList.contains("open")) closeModal();
    });
    // start loading the database as soon as someone touches any sign-up box
    document.addEventListener("focusin", function (e) {
      if (e.target.closest && e.target.closest(".pbj-form")) window.pbLoadDB().catch(function () {});
    });
  }

  // After a successful sign-up: remember it, thank them, and tidy up.
  document.addEventListener("pb:subscribed", function () {
    try { localStorage.setItem("pb_subscribed", "1"); } catch (e) {}
    subscribed = true;
    if (overlay && overlay.classList.contains("open")) setTimeout(closeModal, 3200);
  });

  function init() {
    injectCSS();
    addStrip();
    addModal();
    wireTriggers();
    // subscribe.js wires every form on the page when it loads, so load it after the forms exist
    if (!window.pbSubscribeWired) {
      var s = document.createElement("script");
      s.src = "/subscribe.js"; document.head.appendChild(s);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
