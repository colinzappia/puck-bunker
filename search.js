/* ============================================================
   PUCK BUNKER — site search
   ------------------------------------------------------------
   Adds a magnifier button to the top bar of every page. It opens
   a search panel that suggests results as you type, across:
     - prospects (the board + anyone with a scouting report)
     - scouting reports (by title, team, league or scout)
     - articles
     - episodes (YouTube)
     - tracked players (the Prospect Tracker list)
     - pages on the site
   Shortcuts: press "/" or Ctrl/Cmd+K to open, Esc to close,
   arrow keys + Enter to pick a result.

   Nothing to edit here when you publish a new report, article or
   episode: they show up in search by themselves. To add or rename
   a page that should be searchable, edit the PAGES list below.

   The data is loaded the first time someone opens the search (not on
   every page view) and remembered for 20 minutes in the browser, so
   it adds almost nothing to Supabase usage.
   ============================================================ */
(function () {
  "use strict";
  if (window.__pbSearch) return;
  window.__pbSearch = true;

  var SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
  var SUPABASE_KEY = "sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
  var CACHE_KEY = "pb_search_v1";
  var CACHE_MS = 20 * 60 * 1000;
  var BOARD_SIZE = 32; // the public board shows the top 32

  // Pages people can jump to. "words" are extra things people might type.
  var PAGES = [
    { t: "Rankings: the Puck Bunker board", u: "index.html#board", words: "draft board top 32 prospects list 2027 nhl draft" },
    { t: "Episodes", u: "episodes.html", words: "podcast youtube videos watch shows" },
    { t: "Scouting Reports", u: "scouting-reports.html", words: "reports grades prospect breakdowns" },
    { t: "Articles", u: "articles.html", words: "writing long form read" },
    { t: "World Juniors", u: "world-juniors.html", words: "wjc world junior championship schedule scores standings edmonton red deer" },
    { t: "Analytics", u: "analytics.html", words: "stats numbers charts" },
    { t: "Bunker Data", u: "bunker-data.html", words: "data stats numbers" },
    { t: "Prospect Tracker", u: "prospect-tracker.html", words: "points goals assists weekly season stats ohl whl qmjhl" },
    { t: "Compare Prospects", u: "compare.html", words: "head to head versus vs side by side" },
    { t: "Rankings Compare", u: "rankings-compare.html", words: "button mckeen cosentino bukala pronman elite prospects other rankings" },
    { t: "Build Your Board", u: "build-your-board.html", words: "my own rankings make share image" },
    { t: "Beat the Scouts", u: "predict.html", words: "predict game picks" },
    { t: "Join the email list", u: "index.html#join", words: "subscribe newsletter updates sign up email" }
  ];

  var GROUPS = [
    { id: "prospect", label: "Prospects", max: 5 },
    { id: "report", label: "Scouting reports", max: 3 },
    { id: "article", label: "Articles", max: 3 },
    { id: "episode", label: "Episodes", max: 3 },
    { id: "tracker", label: "On the Prospect Tracker", max: 3 },
    { id: "page", label: "Pages", max: 4 }
  ];

  // ---------- text helpers ----------
  function norm(s) {
    return String(s == null ? "" : s).toLowerCase()
      .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .replace(/['\u2019]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim();
  }
  function slugOf(name) { return norm(name).replace(/ /g, "-"); }
  function tokensOf(q) { var n = norm(q); return n ? n.split(" ") : []; }

  // Returns a score (0 = no match). Every word typed must be found.
  // matchedOnlyName is set when the name alone satisfied the search.
  function scoreItem(item, tokens) {
    var total = 0, nameHits = 0;
    var name = " " + item.nameN, hay = " " + item.hayN;
    for (var i = 0; i < tokens.length; i++) {
      var tk = tokens[i];
      var inName = name.indexOf(" " + tk);
      var inHay = hay.indexOf(" " + tk);
      if (inName >= 0) { total += inName === 0 ? 34 : 30; nameHits++; }
      else if (tk.length >= 3 && name.indexOf(tk) >= 0) { total += 14; nameHits++; }
      else if (inHay >= 0) { total += 10; }
      else if (tk.length >= 3 && hay.indexOf(tk) >= 0) { total += 4; }
      else return null;
    }
    return { score: total, nameOnly: nameHits === tokens.length };
  }

  function highlight(parent, text, tokens) {
    // Wrap the typed words in <mark>, comparing without accents/case.
    var plain = String(text || "");
    if (!tokens.length) { parent.appendChild(document.createTextNode(plain)); return; }
    var folded = plain.toLowerCase().normalize("NFD");
    // Build a map from folded index back to original index (accents add combining marks).
    var map = [], f = "";
    for (var i = 0; i < plain.length; i++) {
      var piece = plain.charAt(i).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
      for (var j = 0; j < piece.length; j++) { f += piece.charAt(j); map.push(i); }
    }
    var marks = new Array(plain.length + 1);
    tokens.forEach(function (tk) {
      var from = 0, at;
      while ((at = f.indexOf(tk, from)) >= 0) {
        // only highlight at the start of a word, to match how we search
        if (at === 0 || /[^a-z0-9]/.test(f.charAt(at - 1))) {
          for (var k = at; k < at + tk.length; k++) marks[map[k]] = true;
        }
        from = at + tk.length;
      }
    });
    var run = "", on = false;
    function flush() {
      if (!run) return;
      if (on) { var m = document.createElement("mark"); m.textContent = run; parent.appendChild(m); }
      else parent.appendChild(document.createTextNode(run));
      run = "";
    }
    for (var p = 0; p < plain.length; p++) {
      var isOn = !!marks[p];
      if (isOn !== on) { flush(); on = isOn; }
      run += plain.charAt(p);
    }
    flush();
  }

  // ---------- data ----------
  var store = { reports: [], articles: [], board: [], episodes: [], tracker: [] };
  var loaded = false, loading = false;
  var items = []; // everything searchable, rebuilt after each load

  function getJSON(url, headers) {
    return fetch(url, { headers: headers || {} }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
  }
  function sb(path) {
    return getJSON(SUPABASE_URL + "/rest/v1/" + path, { apikey: SUPABASE_KEY, Authorization: "Bearer " + SUPABASE_KEY });
  }

  function readCache() {
    try {
      var c = JSON.parse(sessionStorage.getItem(CACHE_KEY) || "null");
      if (c && c.t && Date.now() - c.t < CACHE_MS) return c.d;
    } catch (e) {}
    return null;
  }
  function writeCache() {
    try { sessionStorage.setItem(CACHE_KEY, JSON.stringify({ t: Date.now(), d: store })); } catch (e) {}
  }

  function loadData(done) {
    if (loaded || loading) return;
    var c = readCache();
    if (c) { store = c; loaded = true; build(); if (done) done(); return; }
    loading = true;
    var pending = 5;
    function one(key, promise, pick) {
      promise.then(function (d) { store[key] = pick ? pick(d) : d; })
        .catch(function () { /* a missing source just means fewer results */ })
        .then(function () {
          build(); if (done) done();
          if (--pending === 0) { loading = false; loaded = true; writeCache(); if (done) done(); }
        });
    }
    one("reports", sb("puckbunker_reports?status=eq.published&select=id,slug,name,position,team,league,title,overall_grade,reporter_name&order=created_at.desc&limit=500"));
    one("articles", sb("puckbunker_articles?status=eq.published&select=slug,title,dek,tags,author_name&order=published_at.desc&limit=200"));
    one("board", sb("puckbunker_draft_board?select=rank,name,position,grade,report_id&rank=lte." + BOARD_SIZE + "&order=rank.asc"));
    one("episodes", getJSON("/api/episodes?limit=50"), function (d) { return (d && d.videos) || []; });
    one("tracker", Promise.all([getJSON("/tracker/players.json"), getJSON("/tracker/players_europe.json")]), function (arr) {
      var out = [];
      arr.forEach(function (f) { (f.players || []).forEach(function (p) { out.push({ name: p.name, team: p.team, league: p.league, pos: p.pos }); }); });
      return out;
    });
  }

  function build() {
    var list = [];
    // Prospects: merge the board and the reports by player.
    var byPlayer = {};
    function slot(name) {
      var s = slugOf(name);
      if (!s) return null;
      return byPlayer[s] || (byPlayer[s] = { slug: s, name: name, pos: "", team: "", league: "", rank: null, grade: "", reports: [] });
    }
    // The board sometimes lists a player as "Last, First". Match each board row to its linked
    // report when it has one, otherwise flip "Last, First" so it merges with the reports.
    var repById = {};
    (store.reports || []).forEach(function (r) { repById[r.id] = r; });
    function flip(n) {
      var m = String(n || "").split(",");
      return m.length === 2 && m[0].trim() && m[1].trim() ? m[1].trim() + " " + m[0].trim() : String(n || "");
    }
    (store.board || []).forEach(function (b) {
      var linked = b.report_id && repById[b.report_id];
      var p = slot(linked && linked.name ? linked.name : flip(b.name)); if (!p) return;
      p.rank = b.rank; p.pos = p.pos || b.position || ""; p.grade = p.grade || b.grade || "";
    });
    (store.reports || []).forEach(function (r) {
      var p = slot(r.name); if (!p) return;
      p.reports.push(r);
      p.pos = p.pos || r.position || "";
      if (!p.team) p.team = r.team || "";
      if (!p.league) p.league = r.league || "";
      if (!p.grade) p.grade = r.overall_grade || "";
    });
    Object.keys(byPlayer).forEach(function (k) {
      var p = byPlayer[k];
      var bits = [];
      if (p.rank) bits.push("#" + p.rank + " on the board");
      var where = [p.pos, p.team].filter(Boolean).join(" · ");
      if (where) bits.push(where);
      if (p.reports.length) bits.push(p.reports.length + (p.reports.length > 1 ? " reports" : " report"));
      var url;
      if (p.reports.length > 1) url = "/player/" + p.slug;
      else if (p.reports.length === 1) url = p.reports[0].slug ? "/report/" + p.reports[0].slug : "/api/report/" + p.reports[0].id;
      else url = "index.html#board";
      list.push({
        type: "prospect", name: p.name, sub: bits.join(" · "), url: url, badge: p.grade || "",
        nameN: norm(p.name), hayN: norm(p.name + " " + p.team + " " + p.league + " " + p.pos),
        order: p.rank || 999
      });
    });
    // Reports: searchable by title, team, league and scout (name matches are covered by Prospects).
    (store.reports || []).forEach(function (r) {
      var title = (r.title && r.title.trim()) || "";
      list.push({
        type: "report", name: (r.name || "Prospect") + (title ? ": " + title : " scouting report"),
        sub: [r.position, r.team, r.league, r.reporter_name ? "scouted by " + r.reporter_name : ""].filter(Boolean).join(" · "),
        url: r.slug ? "/report/" + r.slug : "/api/report/" + r.id, badge: r.overall_grade || "",
        nameN: norm((r.name || "") + " " + title), hayN: norm((r.name || "") + " " + title + " " + (r.team || "") + " " + (r.league || "") + " " + (r.reporter_name || "")),
        nameOnlyN: norm(r.name || ""), order: 0
      });
    });
    (store.articles || []).forEach(function (a) {
      var tags = Array.isArray(a.tags) ? a.tags.join(" ") : (a.tags || "");
      list.push({
        type: "article", name: a.title || "Article", sub: [a.author_name, a.dek].filter(Boolean).join(" · "),
        url: "/article/" + encodeURIComponent(a.slug),
        nameN: norm(a.title), hayN: norm((a.title || "") + " " + (a.dek || "") + " " + tags + " " + (a.author_name || "")), order: 0
      });
    });
    (store.episodes || []).forEach(function (v, i) {
      var d = v.publishedAt ? new Date(v.publishedAt) : null;
      var when = d && !isNaN(d) ? d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "";
      list.push({
        type: "episode", name: v.title || "Episode", sub: when, url: "https://www.youtube.com/watch?v=" + encodeURIComponent(v.id), external: true,
        nameN: norm(v.title), hayN: norm((v.title || "") + " " + (v.description || "").slice(0, 400)), order: i
      });
    });
    var seen = {};
    Object.keys(byPlayer).forEach(function (k) { seen[k] = true; });
    (store.tracker || []).forEach(function (p) {
      p = { name: flip(p.name), team: p.team, league: p.league, pos: p.pos };
      var s = slugOf(p.name);
      if (!s || seen[s]) return;
      seen[s] = true;
      list.push({
        type: "tracker", name: p.name, sub: [p.pos, p.team, p.league].filter(Boolean).join(" · "), url: "prospect-tracker.html",
        nameN: norm(p.name), hayN: norm(p.name + " " + (p.team || "") + " " + (p.league || "")), order: 0
      });
    });
    PAGES.forEach(function (p) {
      list.push({ type: "page", name: p.t, sub: "", url: p.u, nameN: norm(p.t), hayN: norm(p.t + " " + p.words), order: 0 });
    });
    items = list;
  }

  // ---------- searching ----------
  function search(q) {
    var tokens = tokensOf(q);
    var out = {};
    GROUPS.forEach(function (g) { out[g.id] = []; });
    if (!tokens.length) {
      items.forEach(function (it) { if (it.type === "page") out.page.push(it); });
      out.page = out.page.slice(0, 6);
      return { tokens: tokens, groups: out };
    }
    items.forEach(function (it) {
      var m = scoreItem(it, tokens);
      if (!m) return;
      if (it.type === "report") {
        // skip reports that matched only on the player's name: the Prospects row already covers them
        var nameOnly = tokens.every(function (tk) { return (" " + it.nameOnlyN).indexOf(" " + tk) >= 0 || (tk.length >= 3 && it.nameOnlyN.indexOf(tk) >= 0); });
        if (nameOnly) return;
      }
      out[it.type].push({ it: it, s: m.score });
    });
    GROUPS.forEach(function (g) {
      var arr = out[g.id];
      if (!arr.length) return;
      if (g.id === "page" || arr[0].it) {
        arr.sort(function (a, b) { return b.s - a.s || a.it.order - b.it.order || a.it.name.localeCompare(b.it.name); });
        out[g.id] = arr.slice(0, g.max).map(function (x) { return x.it; });
      }
    });
    return { tokens: tokens, groups: out };
  }

  // ---------- UI ----------
  var CSS = [
    ".pbs-btn{display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;flex-shrink:0;background:none;border:1px solid var(--steel,#2c2e31);color:#F2F2EF;cursor:pointer;padding:0;transition:border-color .15s,color .15s;}",
    ".pbs-btn:hover,.pbs-btn:focus-visible{border-color:#DEAE6A;color:#DEAE6A;outline:none;}",
    ".pbs-btn svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;}",
    "@media (min-width:921px) and (max-width:1160px){.pbs-btn{width:36px;height:36px;}}",
    "@media (max-width:520px){nav .btn.btn-primary{display:none !important;}}",
    ".pbs-root{position:fixed;inset:0;z-index:1000;display:none;}",
    ".pbs-root.open{display:block;}",
    ".pbs-back{position:absolute;inset:0;background:rgba(5,6,7,.78);}",
    ".pbs-panel{position:relative;max-width:720px;margin:0 auto;background:#17181A;border:1px solid #3a3c40;border-top:2px solid #DEAE6A;box-shadow:0 24px 60px rgba(0,0,0,.6);max-height:min(78vh,640px);display:flex;flex-direction:column;top:72px;font-family:'Archivo',system-ui,sans-serif;}",
    ".pbs-bar{display:flex;align-items:center;gap:12px;padding:14px 16px;border-bottom:1px solid #2c2e31;}",
    ".pbs-bar svg{width:18px;height:18px;flex-shrink:0;fill:none;stroke:#DEAE6A;stroke-width:2;stroke-linecap:round;}",
    ".pbs-input{flex:1;min-width:0;background:none;border:0;outline:0;color:#F2F2EF;font:500 17px 'Archivo',system-ui,sans-serif;padding:6px 0;}",
    ".pbs-input::placeholder{color:#9A9C9F;}",
    ".pbs-input::-webkit-search-cancel-button,.pbs-input::-webkit-search-decoration{-webkit-appearance:none;appearance:none;display:none;}",
    ".pbs-esc{font:600 10.5px 'JetBrains Mono',monospace;letter-spacing:.08em;color:#9A9C9F;border:1px solid #3a3c40;background:none;padding:5px 8px;cursor:pointer;}",
    ".pbs-esc:hover{color:#DEAE6A;border-color:#DEAE6A;}",
    ".pbs-list{overflow-y:auto;padding:6px 0 10px;overscroll-behavior:contain;}",
    ".pbs-group{font:600 10.5px 'JetBrains Mono',monospace;letter-spacing:.12em;text-transform:uppercase;color:#AA8753;padding:12px 18px 6px;}",
    ".pbs-item{display:flex;align-items:center;gap:12px;padding:9px 18px;color:#F2F2EF;text-decoration:none;border-left:2px solid transparent;cursor:pointer;}",
    ".pbs-item.active,.pbs-item:hover{background:rgba(222,174,106,.08);border-left-color:#DEAE6A;}",
    ".pbs-txt{flex:1;min-width:0;}",
    ".pbs-name{font-size:15px;font-weight:600;line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}",
    ".pbs-sub{font:400 11.5px 'JetBrains Mono',monospace;color:#9A9C9F;margin-top:2px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}",
    ".pbs-name mark,.pbs-sub mark{background:none;color:#DEAE6A;}",
    ".pbs-badge{font:700 11px 'JetBrains Mono',monospace;color:#0B0C0D;background:#DEAE6A;padding:3px 7px;flex-shrink:0;}",
    ".pbs-ext{font:600 10px 'JetBrains Mono',monospace;color:#9A9C9F;flex-shrink:0;letter-spacing:.06em;}",
    ".pbs-note{padding:18px;color:#9A9C9F;font-size:14px;line-height:1.5;}",
    ".pbs-foot{border-top:1px solid #2c2e31;padding:9px 18px;font:400 10.5px 'JetBrains Mono',monospace;color:#6f7175;letter-spacing:.04em;}",
    "@media (max-width:720px){.pbs-panel{top:0;max-height:100vh;height:100%;border-left:0;border-right:0;}.pbs-foot{display:none;}.pbs-input{font-size:16px;}}",
    "@media (hover:none){.pbs-foot{display:none;}}"
  ].join("\n");

  var root, input, list, active = -1, rows = [];

  function make(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function render() {
    var res = search(input.value);
    list.textContent = "";
    rows = [];
    var any = false;
    GROUPS.forEach(function (g) {
      var arr = res.groups[g.id];
      if (!arr.length) return;
      any = true;
      list.appendChild(make("div", "pbs-group", g.label));
      arr.forEach(function (it) {
        var a = make("a", "pbs-item");
        a.href = it.url; a.setAttribute("role", "option");
        a.id = "pbs-opt-" + rows.length;
        if (it.external) { a.target = "_blank"; a.rel = "noopener"; }
        var txt = make("div", "pbs-txt");
        var nm = make("div", "pbs-name"); highlight(nm, it.name, res.tokens);
        txt.appendChild(nm);
        if (it.sub) { var sb2 = make("div", "pbs-sub"); highlight(sb2, it.sub, res.tokens); txt.appendChild(sb2); }
        a.appendChild(txt);
        if (it.badge) a.appendChild(make("span", "pbs-badge", it.badge));
        if (it.external) a.appendChild(make("span", "pbs-ext", "YOUTUBE ↗"));
        a.addEventListener("mousemove", function () { setActive(rows.indexOf(a), true); });
        list.appendChild(a);
        rows.push(a);
      });
    });
    if (!any) {
      var q = input.value.trim();
      if (loading || !loaded && !items.length) list.appendChild(make("div", "pbs-note", "Loading…"));
      else list.appendChild(make("div", "pbs-note", q ? "No matches for “" + q + "”. Try a last name, a team, or a topic." : "Start typing a prospect, report, article or episode."));
    } else if (loading && res.tokens.length) {
      list.appendChild(make("div", "pbs-note", "Still loading more results…"));
    }
    setActive(rows.length && res.tokens.length ? 0 : -1, false);
  }

  function setActive(i, noScroll) {
    if (active >= 0 && rows[active]) rows[active].classList.remove("active");
    active = i;
    if (i >= 0 && rows[i]) {
      rows[i].classList.add("active");
      input.setAttribute("aria-activedescendant", rows[i].id);
      if (!noScroll) rows[i].scrollIntoView({ block: "nearest" });
    } else input.removeAttribute("aria-activedescendant");
  }

  function open() {
    if (!root) buildUI();
    root.classList.add("open");
    document.documentElement.style.overflow = "hidden";
    if (!items.length) build();
    loadData(function () { if (root.classList.contains("open")) render(); });
    render();
    setTimeout(function () { input.focus(); input.select(); }, 20);
  }
  function close() {
    if (!root) return;
    root.classList.remove("open");
    if (input) input.blur();
    document.documentElement.style.overflow = "";
  }

  function injectCSS() {
    if (document.getElementById("pbs-style")) return;
    var st = document.createElement("style"); st.id = "pbs-style"; st.textContent = CSS; document.head.appendChild(st);
  }

  function buildUI() {
    injectCSS();
    root = make("div", "pbs-root"); root.setAttribute("role", "dialog"); root.setAttribute("aria-label", "Search Puck Bunker");
    var back = make("div", "pbs-back"); back.addEventListener("click", close);
    var panel = make("div", "pbs-panel");
    var bar = make("div", "pbs-bar");
    bar.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>';
    input = make("input", "pbs-input");
    input.type = "search"; input.placeholder = "Search prospects, reports, articles, episodes…";
    input.setAttribute("autocomplete", "off"); input.setAttribute("autocapitalize", "off"); input.setAttribute("spellcheck", "false");
    input.setAttribute("role", "combobox"); input.setAttribute("aria-expanded", "true"); input.setAttribute("aria-label", "Search");
    var esc = make("button", "pbs-esc", "ESC"); esc.type = "button"; esc.addEventListener("click", close);
    bar.appendChild(input); bar.appendChild(esc);
    list = make("div", "pbs-list"); list.setAttribute("role", "listbox");
    var foot = make("div", "pbs-foot", "↑ ↓ to move · Enter to open · Esc to close");
    panel.appendChild(bar); panel.appendChild(list); panel.appendChild(foot);
    root.appendChild(back); root.appendChild(panel);
    document.body.appendChild(root);
    input.addEventListener("input", render);
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); if (rows.length) setActive((active + 1) % rows.length); }
      else if (e.key === "ArrowUp") { e.preventDefault(); if (rows.length) setActive((active - 1 + rows.length) % rows.length); }
      else if (e.key === "Enter") {
        var t = rows[active >= 0 ? active : 0];
        if (t) { e.preventDefault(); if (t.target === "_blank") window.open(t.href, "_blank", "noopener"); else window.location.href = t.getAttribute("href"); close(); }
      }
    });
  }

  function addButton() {
    var toggle = document.getElementById("menuToggle") || document.querySelector("nav .menu-toggle");
    var host = toggle ? toggle.parentNode : document.querySelector("nav");
    if (!host) return false;
    var b = document.createElement("button");
    b.type = "button"; b.className = "pbs-btn"; b.setAttribute("aria-label", "Search the site");
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>';
    b.addEventListener("click", open);
    b.addEventListener("mouseenter", function () { loadData(); }, { once: true });
    host.insertBefore(b, host.firstChild);
    injectCSS();
    return true;
  }

  document.addEventListener("keydown", function (e) {
    var open_ = root && root.classList.contains("open");
    if (e.key === "Escape" && open_) { close(); return; }
    var tag = (e.target && e.target.tagName) || "";
    var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(tag) || (e.target && e.target.isContentEditable);
    if (!open_ && ((e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k"))) {
      e.preventDefault(); open();
    }
  });

  function init() { addButton(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();

  // handy for testing
  window.__pbSearchOpen = open;
})();
