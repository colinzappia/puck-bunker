// Builds the "Prospect Card" at the top of every player page (/player/<name>).
//
// Everything on the card comes from data Puck Bunker already keeps:
//   - our reports (grade, scouting notes, video link)        -> puckbunker_reports (passed in)
//   - where our draft board has him                          -> puckbunker_draft_board
//   - where Bukala / Button / the other scouts have him      -> rankings-data.js
//   - season points (goals, assists)                         -> the Prospect Tracker data (same maths as that page)
//   - NHL Central Scouting rating                            -> tracker/players.json and players_europe.json
// Nothing is estimated or made up: if a piece of data is missing, that part of the card is simply left out.
// The "Download card" button is drawn in the browser by /prospectcard.js.

const vm = require("vm");

const SITE_URL = "https://www.puckbunker.com";
const SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
const SUPABASE_KEY = "sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
const HEADERS = { apikey: SUPABASE_KEY, Authorization: `Bearer ${SUPABASE_KEY}` };
const BOARD_SHOW = 32;           // the public board only shows the top 32
const TIMEOUT_MS = 3500;

function esc(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}

// ---- name matching: the same rules as the Rankings Compare page ----
const LAST_ALIAS = { pustovoi: "pustovoy", yermolov: "yermalov", shtyrkhunov: "shtyrkunov", scantlebury: "scantelbury" };
function norm(s) {
  return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
}
function stripBrackets(name) { return String(name || "").replace(/\([^)]*\)/g, " ").replace(/\[[^\]]*\]/g, " "); }
function keyOf(name) {
  const parts = norm(stripBrackets(name)).split(" ").filter((p) => p && p !== "jr" && p !== "sr");
  if (!parts.length) return "";
  let last = parts[parts.length - 1]; last = LAST_ALIAS[last] || last;
  return last + "|" + parts[0].charAt(0);
}
function altKey(name) {     // "Last, First" or "LAST First"
  const c = stripBrackets(name); let parts;
  if (c.indexOf(",") > -1) { const seg = c.split(","); parts = norm(seg[1] + " " + seg[0]).split(" "); }
  else { parts = norm(c).split(" "); if (parts.length > 1) parts = parts.slice(1).concat(parts[0]); }
  parts = parts.filter((p) => p && p !== "jr" && p !== "sr");
  if (!parts.length) return "";
  let last = parts[parts.length - 1]; last = LAST_ALIAS[last] || last;
  return last + "|" + parts[0].charAt(0);
}
// Two players can share a last name and first initial (Lenni and Luukas Kokkonen), so a key match is only
// accepted when the full first names agree too (equal, or one a short form of the other: Matt / Matthew).
function firstOf(name, alt) {
  const c = stripBrackets(name); let parts;
  if (alt) {
    if (c.indexOf(",") > -1) { const seg = c.split(","); parts = norm(seg[1] + " " + seg[0]).split(" "); }
    else { parts = norm(c).split(" "); if (parts.length > 1) parts = parts.slice(1).concat(parts[0]); }
  } else parts = norm(c).split(" ");
  parts = parts.filter((p) => p && p !== "jr" && p !== "sr");
  return parts[0] || "";
}
function firstsAgree(a, b) {
  if (!a || !b) return true;
  if (a === b) return true;
  if (a.length === 1 || b.length === 1) return a.charAt(0) === b.charAt(0);       // an initial on its own
  const s = a.length < b.length ? a : b, l = a.length < b.length ? b : a;
  return s.length >= 3 && l.indexOf(s) === 0;
}
function nameKey(s) { return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, " ").trim(); }

// ---- small fetch helpers that never throw: a missing piece just leaves that part of the card out ----
async function grab(url, asText, headers) {
  const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), TIMEOUT_MS);
  try {
    const r = await fetch(url, { headers: headers || {}, signal: ctl.signal });
    if (!r.ok) return null;
    return asText ? await r.text() : await r.json();
  } catch (e) { return null; } finally { clearTimeout(t); }
}
const rows = async (table, query) => { const j = await grab(`${SUPABASE_URL}/rest/v1/${table}?${query}`, false, HEADERS); return Array.isArray(j) ? j : []; };

// ---- where each scout has him ----
async function loadLadder(name) {
  const text = await grab(`${SITE_URL}/rankings-data.js`, true);
  if (!text) return [];
  let data;
  try { const sb = { window: {} }; vm.runInNewContext(text, sb, { timeout: 500 }); data = sb.window.PB_RANKINGS; } catch (e) { return []; }
  if (!data || !Array.isArray(data.sources)) return [];
  const want = keyOf(name), out = [];
  data.sources.forEach((s) => {
    const i = (s.ranks || []).findIndex((n) => (keyOf(n) === want && firstsAgree(firstOf(name), firstOf(n))) || (altKey(n) === want && firstsAgree(firstOf(name), firstOf(n, true))));
    if (i >= 0) out.push({ short: s.short || s.label || s.id, label: s.label || s.short || "", rank: i + 1, size: (s.ranks || []).length });
  });
  return out.sort((a, b) => a.rank - b.rank);
}

async function loadBoardRank(name) {
  const board = await rows("puckbunker_draft_board", "select=name,rank&order=rank.asc");
  const want = keyOf(name);
  for (let i = 0; i < board.length && i < BOARD_SHOW; i++) if ((keyOf(board[i].name) === want && firstsAgree(firstOf(name), firstOf(board[i].name))) || (altKey(board[i].name) === want && firstsAgree(firstOf(name), firstOf(board[i].name, true)))) return i + 1;
  return null;
}

// ---- season points: baseline spreadsheet + every tracked game since, plus the admin's corrections (same rules as the tracker page) ----
async function loadSeason(name) {
  const [data, corr, base] = await Promise.all([
    grab(`${SITE_URL}/tracker/data/points.json`, false),
    rows("puckbunker_tracker_adjustments", "select=*"),
    rows("puckbunker_tracker_baseline", "select=*"),
  ]);
  if (!data || !data.days) return null;
  const days = JSON.parse(JSON.stringify(data.days));
  const apart = (a, b) => Math.abs(Date.parse(a + "T12:00:00Z") - Date.parse(b + "T12:00:00Z")) / 86400000;
  corr.forEach((r) => {
    if (r.kind === "goalie") return;
    const day = r.game_date, who = nameKey(r.player);
    const D = days[day] = days[day] || { date: day, points: [] }; D.points = D.points || [];
    D.points = D.points.filter((p) => nameKey(p.player) !== who);
    if ((r.g || 0) + (r.a || 0) > 0) D.points.push({ date: day, player: r.player, team: r.team || "", league: r.league || "", g: r.g, a: r.a, confidence: "official" });
    if (r.clears_probable) Object.keys(days).forEach((k) => { if (apart(k, day) <= 3) days[k].points = (days[k].points || []).filter((p) => !(p.confidence === "probable" && nameKey(p.player) === who)); });
  });
  let through = "", start = null;
  base.forEach((r) => { const c = String(r.covers_through || "").slice(0, 10); if (c > through) through = c; if (nameKey(r.player) === nameKey(name)) start = r; });
  const games = [];
  let g = start ? (start.g || 0) : 0, a = start ? (start.a || 0) : 0, team = start ? start.team : "", league = start ? start.league : "", seen = !!start, last = through;
  Object.keys(days).sort().forEach((d) => {
    if (d <= through) return;
    if (d > last) last = d;
    (days[d].points || []).forEach((p) => {
      if (p.confidence === "probable" || nameKey(p.player) !== nameKey(name)) return;
      games.push({ d, opp: p.opponent || "", g: p.g || 0, a: p.a || 0 });
      g += p.g || 0; a += p.a || 0; team = p.team || team; league = p.league || league; seen = true;
    });
  });
  if (!seen) return null;
  // Is this player's league actually being tracked up to date? (NCAA / Europe feeds may lag behind the CHL / USHL.)
  // If the newest game we hold for his league is more than 10 days older than the newest game overall, the totals are stale: leave them off rather than show wrong numbers.
  let leagueLast = "";
  Object.keys(days).forEach((d) => { if (d > leagueLast && (days[d].points || []).some((p) => p.league === league)) leagueLast = d; });
  // A total entered by hand (the baseline row's "updated" date) counts as fresh too: that is how NCAA / Europe players are kept current.
  const handDate = start && start.updated_at ? String(start.updated_at).slice(0, 10) : "";
  const byHand = handDate > "2026-10-25" && handDate > leagueLast;       // a total typed in by hand after his last tracked game
  if (byHand) leagueLast = handDate;
  if (!leagueLast || apart(leagueLast, last) > 10) return null;
  return { g, a, p: g + a, through: byHand ? handDate : last, team, league, games: games.slice(-6).reverse() };
}

async function loadNcs(name) {
  const [a, b] = await Promise.all([grab(`${SITE_URL}/tracker/players.json`, false), grab(`${SITE_URL}/tracker/players_europe.json`, false)]);
  const want = nameKey(name);
  for (const f of [a, b]) for (const p of ((f && f.players) || [])) if (nameKey(p.name) === want && p.ncs) return String(p.ncs);
  return null;
}

// First sentences of the newest report's notes, cut cleanly.
function snapshot(notes, max) {
  const t = String(notes || "").replace(/\s+/g, " ").trim();
  if (t.length <= max) return t;
  const cut = t.slice(0, max), stop = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "));
  return stop > max * 0.5 ? cut.slice(0, stop + 1) : cut.replace(/\s+\S*$/, "") + "…";
}

// Strengths / watch list from the scouts' category scores (0-10), averaged over every report.
function profile(reports) {
  const sum = {}, n = {};
  (reports || []).forEach((r) => {
    const sc = r && r.scores && typeof r.scores === "object" ? r.scores : {};
    Object.keys(sc).forEach((k) => { const v = Number(sc[k]); if (isFinite(v) && v > 0) { sum[k] = (sum[k] || 0) + v; n[k] = (n[k] || 0) + 1; } });
  });
  const rows = Object.keys(sum).map((k) => ({ k, v: sum[k] / n[k] })).sort((a, b) => b.v - a.v || (a.k < b.k ? -1 : 1));
  if (rows.length < 4) return { strengths: [], watch: [] };
  const mean = rows.reduce((t, r) => t + r.v, 0) / rows.length;
  const strengths = rows.slice(0, 3).filter((r) => r.v >= 6).map((r) => r.k);
  const rest = rows.slice(3).reverse();   // lowest first
  const watch = rest.filter((r) => r.v <= mean - 0.75 && r.v < 7).slice(0, 2).map((r) => r.k);
  return { strengths, watch };
}

async function loadCardData(name, reports, consensus) {
  const latest = reports[0] || {};
  const isGoalie = /^g/i.test(String(latest.position || "").trim());
  const [ladder, board, season, ncs] = await Promise.all([loadLadder(name), loadBoardRank(name), isGoalie ? null : loadSeason(name), loadNcs(name)]);
  const letter = consensus && reports.length > 1 ? consensus.grade : (latest.overall_grade || "");
  return {
    name, slug: "", meta: [latest.position, latest.team, latest.league, latest.nation].filter(Boolean).join(" · "),
    grade: letter, gradeLabel: consensus && reports.length > 1 ? "Bunker consensus" : "Puck Bunker grade", reports: reports.length,
    board, ladder, season, ncs, profile: profile(reports), video: latest.video_url || "",
  };
}

const NCS_TEXT = { A: "1st-round projection", B: "2nd–3rd round", C: "4th–5th round", W: "6th–7th round", LV: "Limited viewing" };
const dateText = (iso) => { const d = new Date(iso + "T12:00:00Z"); return isNaN(d) ? "" : d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" }); };

// The facts the "Download card" picture is drawn from (read by /prospectcard.js), already HTML-escaped for an attribute.
function cardJson(c, slug) {
  const P = c.profile || { strengths: [], watch: [] };
  return esc(JSON.stringify({ name: c.name, slug, meta: c.meta, grade: c.grade, gradeLabel: c.gradeLabel, reports: c.reports, board: c.board, ladder: c.ladder.slice(0, 7), season: c.season, ncs: c.ncs, profile: P }));
}

function renderCard(c, slug) {
  if (!c) return "";
  c.slug = slug;
  const tiles = [];
  if (c.board) tiles.push(`<div class="pc-tile"><div class="pc-k">Puck Bunker board</div><div class="pc-v">#${c.board}</div><div class="pc-s">of our top ${BOARD_SHOW}</div></div>`);
  if (c.grade) tiles.push(`<div class="pc-tile"><div class="pc-k">${esc(c.gradeLabel)}</div><div class="pc-v">${esc(c.grade)}</div><div class="pc-s">${c.reports} report${c.reports === 1 ? "" : "s"}</div></div>`);
  if (c.season) tiles.push(`<div class="pc-tile"><div class="pc-k">Season points</div><div class="pc-v">${c.season.g}-${c.season.a}-${c.season.p}</div><div class="pc-s">G-A-P through ${esc(dateText(c.season.through))}</div></div>`);
  if (c.ncs) tiles.push(`<div class="pc-tile"><div class="pc-k">NHL Central Scouting</div><div class="pc-v">${esc(c.ncs)}</div><div class="pc-s">${esc(NCS_TEXT[c.ncs] || "preliminary rating")}</div></div>`);
  const ladder = c.ladder.length
    ? `<div class="pc-lad"><div class="pc-k">Where the scouts have him</div><div class="pc-pills">${c.ladder.map((l) => `<span class="pc-pill" title="${esc(l.label)}"><b>#${l.rank}</b> ${esc(l.short)}</span>`).join("")}</div>` +
      `<a class="pc-more" href="/rankings-compare.html">Compare every scout's list →</a></div>`
    : "";
  const recent = c.season && c.season.games && c.season.games.length
    ? `<div class="pc-lad"><div class="pc-k">Recent games</div><table style="width:100%;border-collapse:collapse;margin-top:6px;font-size:13px">${c.season.games.map((x) => `<tr style="border-top:1px solid var(--steel-soft)"><td style="padding:5px 0;color:var(--ice-dim);width:70px">${esc(dateText(x.d))}</td><td style="padding:5px 0">${esc(x.opp)}</td><td style="padding:5px 0;text-align:right;font-family:'JetBrains Mono',monospace">${x.g}G ${x.a}A</td></tr>`).join("")}</table><div class="pc-s" style="margin-top:4px">Games where he picked up a point.</div></div>`
    : "";
  const P = c.profile || { strengths: [], watch: [] };
  const prof = P.strengths.length || P.watch.length
    ? `<div class="pc-lad">` +
      (P.strengths.length ? `<div class="pc-k">Strengths</div><div class="pc-pills">${P.strengths.map((t) => `<span class="pc-pill pc-up">${esc(t)}</span>`).join("")}</div>` : "") +
      (P.watch.length ? `<div class="pc-k" style="margin-top:10px">Watch</div><div class="pc-pills">${P.watch.map((t) => `<span class="pc-pill pc-dn">${esc(t)}</span>`).join("")}</div>` : "") +
      `</div>`
    : "";
  const json = cardJson(c, slug);
  return `
    <section class="pc" id="prospect-card" data-card="${json}" aria-label="Prospect card">
      <style>
        .pc{ margin:22px 0 8px; border:1px solid var(--steel); background:var(--panel); border-top:3px solid var(--hazard); padding:18px 18px 16px; }
        .pc-head{ display:flex; justify-content:space-between; align-items:baseline; gap:10px; flex-wrap:wrap; }
        .pc-title{ font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.18em; text-transform:uppercase; color:var(--hazard); }
        .pc-tiles{ display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:10px; margin-top:12px; }
        .pc-tile{ background:var(--panel-2); border:1px solid var(--steel-soft); padding:10px 12px; }
        .pc-k{ font-family:'JetBrains Mono',monospace; font-size:10px; letter-spacing:.14em; text-transform:uppercase; color:var(--ice-dim); }
        .pc-v{ font-family:'Big Shoulders Stencil Display',sans-serif; font-weight:800; font-size:34px; line-height:1.1; color:var(--ice); margin-top:2px; }
        .pc-s{ font-size:11px; color:var(--ice-dim); }
        .pc-lad{ margin-top:14px; }
        .pc-pills{ display:flex; flex-wrap:wrap; gap:6px; margin-top:6px; }
        .pc-pill{ background:var(--panel-2); border:1px solid var(--steel); padding:3px 9px; font-size:13px; } .pc-pill b{ color:var(--hazard); font-family:'JetBrains Mono',monospace; }
        .pc-more{ display:inline-block; margin-top:8px; font-size:12px; }
        .pc-up{ border-color:var(--hazard-2); } .pc-dn{ color:var(--ice-dim); border-style:dashed; }
        .pc-snap{ margin-top:14px; font-size:14px; color:#D6D7D9; border-left:3px solid var(--hazard-2); padding-left:10px; }
        .pc-btns{ display:flex; gap:8px; flex-wrap:wrap; margin-top:14px; }
        .pc-btn{ background:var(--panel-2); border:1px solid var(--steel); color:var(--ice); padding:8px 13px; font:600 13px 'Archivo',sans-serif; cursor:pointer; text-decoration:none; display:inline-block; }
        .pc-btn:hover{ border-color:var(--hazard); color:var(--hazard); } .pc-btn.pri{ background:var(--hazard); color:#1c1608; border-color:var(--hazard); } .pc-btn.pri:hover{ background:#ecc080; color:#1c1608; }
        .pc-msg{ font-size:12px; color:var(--ice-dim); margin-top:8px; min-height:16px; }
      </style>
      <div class="pc-head"><span class="pc-title">Prospect card · 2027 NHL Draft</span></div>
      ${tiles.length ? `<div class="pc-tiles">${tiles.join("")}</div>` : ""}
      ${ladder}${recent}
      ${prof}
      <div class="pc-btns">
        <button class="pc-btn pri" id="pcPng" type="button">Download card</button>
        <button class="pc-btn" id="pcShare" type="button" style="display:none">Share</button>
        ${c.video ? `<a class="pc-btn" href="${esc(c.video)}" target="_blank" rel="noopener">Watch the video</a>` : ""}
      </div>
      <div class="pc-msg" id="pcMsg"></div>
      <script src="/prospectcard.js" defer></script>
    </section>`;
}

module.exports = { loadCardData, renderCard, cardJson, NCS_TEXT, keyOf, altKey, snapshot, firstOf, firstsAgree };
