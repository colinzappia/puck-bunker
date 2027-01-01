// Pieces of the wide report / prospect-card layout that the player page (api/p/[player].js) uses.
// (The report page, api/r/[slug].js, has its own copy of the same pieces.)
// Everything here just builds HTML text on the server; nothing runs in the browser.

const { cardJson, NCS_TEXT } = require("./prospect-card.js");

const TZ = "America/Toronto";

function esc(str) {
  return String(str == null ? "" : str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}
function gradeClass(letter) {
  if (letter && letter.startsWith("A")) return "grade-A";
  if (letter && letter.startsWith("B")) return "grade-B";
  return "grade-C";
}
function filedShort(iso) {
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: TZ });
}
function filedLong(iso) {
  const d = new Date(iso);
  return isNaN(d) ? "" : d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: TZ });
}
function gameDay(iso) {            // "2026-12-28" (a date with no time) -> "Dec 28"
  const d = new Date(iso + "T12:00:00Z");
  return isNaN(d) ? "" : d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}
function firstWord(name) {
  return String(name || "").trim().split(/\s+/)[0] || "Bunker";
}

// The four tiles across the top: consensus (or the single grade), board rank, season points, Central Scouting.
function tilesHtml({ grade, label, sub }, card) {
  const t = [`<div class="tile gold"><div class="tile-k">${esc(label)}</div><div class="tile-v ${gradeClass(grade)}">${esc(grade)}</div>${sub ? `<div class="tile-s">${esc(sub)}</div>` : ""}</div>`];
  if (card && card.board) t.push(`<div class="tile"><div class="tile-k">Puck Bunker board</div><div class="tile-v">#${card.board}</div><div class="tile-s">of our top 32</div></div>`);
  if (card && card.season) t.push(`<div class="tile"><div class="tile-k">Season points</div><div class="tile-v">${card.season.g}-${card.season.a}-${card.season.p}</div><div class="tile-s">G-A-P through ${esc(gameDay(card.season.through))}</div></div>`);
  if (card && card.ncs) t.push(`<div class="tile"><div class="tile-k">NHL Central Scouting</div><div class="tile-v">${esc(card.ncs)}</div><div class="tile-s">${esc(NCS_TEXT[card.ncs] || "preliminary rating")}</div></div>`);
  return `<div class="tiles">${t.join("")}</div>`;
}

function ladderHtml(card) {
  if (!card || !card.ladder || !card.ladder.length) return "";
  return `<div class="ladder"><span class="ladder-k">Where the scouts have him</span>${card.ladder.map(l => `<span class="pill" title="${esc(l.label)}"><b>#${l.rank}</b> ${esc(l.short)}</span>`).join("")}<a href="/rankings-compare.html" class="ladder-more">Compare every list →</a></div>`;
}

function gamesHtml(card) {
  if (!card || !card.season || !card.season.games || !card.season.games.length) return "";
  return `<section class="card"><h2 class="card-h">Recent games</h2><table class="games">${card.season.games.map(x => `<tr><td>${esc(gameDay(x.d))}</td><td>${esc(x.opp)}</td><td class="gg">${x.g}G ${x.a}A</td></tr>`).join("")}</table><p class="mo-note">Games where he picked up a point.</p></section>`;
}

// "Download card" and "Share" (drawn in the browser by /prospectcard.js from the data on this element).
function cardButtons(card, slug) {
  if (!card) return "";
  return `<div id="prospect-card" data-card="${cardJson(card, slug)}" class="cardbtns">
        <button class="btn pri" id="pcPng" type="button">Download card</button>
        <button class="btn" id="pcShare" type="button" style="display:none">Share</button>
        <span class="pc-msg" id="pcMsg"></span>
      </div>
      <script src="/prospectcard.js" defer></script>`;
}

// The scout-vs-scout panel: one dot per scout, a white tick for the consensus, a dashed gap where two scouts are far apart.
function scoresPanel(cons, report) {
  if (!cons || !cons.rows.length) {
    const scores = (report && report.scores) || {};
    const rows = Object.keys(scores).map(cat => {
      const v = typeof scores[cat] === "number" ? scores[cat] : 0;
      return `<div class="mo-row"><span class="mo-lab">${esc(cat)}</span><div class="mo-trk"><i class="mo-bar" style="width:${Math.round(v * 10)}%"></i></div><b class="mo-num">${v.toFixed(1)}</b></div>`;
    }).join("");
    return `<section class="card"><h2 class="card-h">The M.O. · Category Scores</h2>${rows}</section>`;
  }
  const multi = cons.scouts.length > 1;
  const rows = cons.rows.map(r => {
    let marks = "";
    if (multi) {
      const present = r.byScout.filter(v => v !== null);
      if (r.split && present.length > 1) {
        const lo = Math.min(...present), hi = Math.max(...present);
        marks += `<i class="mo-gap" style="left:${lo * 10}%;width:${(hi - lo) * 10}%"></i>`;
      }
      marks += `<i class="mo-tick" style="left:${r.avg * 10}%" title="Consensus ${r.avg.toFixed(1)}"></i>`;
      r.byScout.forEach((v, i) => {
        if (v === null) return;
        const s = cons.scouts[i];
        marks += `<i class="mo-dot" style="left:${v * 10}%;background:${s.color}" title="${esc(s.name)}: ${v.toFixed(1)}"></i>`;
      });
    } else {
      marks = `<i class="mo-bar" style="width:${r.avg * 10}%"></i>`;
    }
    return `<div class="mo-row"><span class="mo-lab">${esc(r.category)}</span><div class="mo-trk">${marks}</div><b class="mo-num">${r.avg.toFixed(1)}</b></div>`;
  }).join("");
  const legend = multi
    ? `<div class="mo-legend">${cons.scouts.map(s => `<span><i class="lg-dot" style="background:${s.color}"></i>${esc(firstWord(s.name))}</span>`).join("")}<span><i class="lg-tick"></i>Consensus</span><span><i class="lg-gap"></i>1.5+ apart</span></div>`
    : "";
  const note = multi
    ? `<p class="mo-note">Each dot is one scout's average across their reports. The white tick is the consensus. A dashed line means two scouts are 1.5 or more points apart.</p>`
    : "";
  return `<section class="card">
      <h2 class="card-h">${multi ? "The M.O. · Scout vs. Scout" : "The M.O. · Category Scores"}</h2>
      ${legend}
      <div class="mo-row mo-head"><span>Category</span><span class="mo-scale"><span>0</span><span>5</span><span>10</span></span><span class="mo-num">Avg</span></div>
      ${rows}
      ${note}
    </section>`;
}

const css = `
  :root{
    --black:#0B0C0D; --panel:#17181A; --panel-2:#1D1F21; --steel:#33363A; --steel-soft:#28292C;
    --ice:#F2F2EF; --ice-dim:#9A9C9F; --hazard:#DEAE6A; --hazard-2:#AA8753;
    --cyan:#DCDDDD; --red:#C1684A;
  }
  *{margin:0;padding:0;box-sizing:border-box;}
  body{ background:var(--black); color:var(--ice); font-family:'Archivo',sans-serif; line-height:1.6; overflow-x:hidden; }
  a{ color:var(--hazard); text-decoration:none; }
  .stencil{ font-family:'Big Shoulders Stencil Display',sans-serif; text-transform:uppercase; }
  .wrap{ max-width:1400px; margin:0 auto; padding:28px 32px 72px; overflow-wrap:break-word; }
  .back-link{ font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:0.06em; color:var(--ice-dim); }
  .back-link:hover{ color:var(--hazard); }
  .head{ display:flex; flex-wrap:wrap; align-items:flex-end; justify-content:space-between; gap:18px; margin-top:12px; padding-bottom:16px; border-bottom:1px solid var(--steel); }
  h1{ font-size:clamp(34px,5vw,56px); line-height:0.98; overflow-wrap:break-word; }
  .prospect-meta{ font-family:'JetBrains Mono',monospace; font-size:13px; font-weight:700; letter-spacing:0.05em; text-transform:uppercase; color:var(--hazard); margin-top:8px; }
  .tiles{ display:flex; flex-wrap:wrap; gap:10px; }
  .tile{ background:var(--panel-2); border:1px solid var(--steel); padding:8px 14px; min-width:118px; }
  .tile.gold{ border-color:var(--hazard); }
  .tile-k{ font-family:'JetBrains Mono',monospace; font-size:10px; letter-spacing:.12em; text-transform:uppercase; color:var(--ice-dim); }
  .tile-v{ font-family:'Big Shoulders Stencil Display',sans-serif; font-weight:800; font-size:34px; line-height:1.1; }
  .tile.gold .tile-v{ color:var(--hazard); }
  .tile-s{ font-size:11px; color:var(--ice-dim); }
  .ladder{ display:flex; flex-wrap:wrap; align-items:center; gap:6px; padding:12px 0; border-bottom:1px solid var(--steel); font-size:13px; }
  .ladder-k{ font-family:'JetBrains Mono',monospace; font-size:10px; letter-spacing:.12em; text-transform:uppercase; color:var(--ice-dim); margin-right:4px; }
  .pill{ background:var(--panel-2); border:1px solid var(--steel); padding:3px 9px; }
  .pill b{ color:var(--hazard); font-family:'JetBrains Mono',monospace; }
  .ladder-more{ font-size:12px; margin-left:6px; }
  .cols{ display:grid; grid-template-columns:minmax(0,1.15fr) minmax(0,1fr); gap:22px; margin-top:20px; align-items:start; }
  @media (max-width:980px){ .cols{ grid-template-columns:minmax(0,1fr); } .wrap{ padding:22px 18px 60px; } }
  .tabs{ display:flex; gap:8px; margin-bottom:12px; overflow-x:auto; padding-bottom:4px; }
  .tab{ flex:0 0 auto; border:1px solid var(--steel); color:var(--ice-dim); font-family:'JetBrains Mono',monospace; font-size:13px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; padding:10px 16px; white-space:nowrap; }
  .tab:hover{ border-color:var(--hazard-2); color:var(--ice); }
  .tab.on{ border-color:var(--hazard); color:var(--hazard); background:rgba(222,174,106,0.1); }
  .js .pn{ display:none; } .js .pn.on{ display:block; }
  .pn + .pn{ margin-top:28px; } .js .pn + .pn{ margin-top:0; }
  .pn-open{ display:inline-block; margin-top:12px; font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; }
  .rp-top{ display:flex; flex-wrap:wrap; gap:16px; margin-bottom:16px; }
  .rp-thumb{ flex:0 0 260px; max-width:100%; aspect-ratio:16/9; overflow:hidden; border:1px solid var(--steel); }
  .rp-thumb img{ width:100%; height:100%; object-fit:cover; display:block; }
  .rp-info{ flex:1 1 220px; font-size:14px; color:var(--ice-dim); line-height:1.7; }
  .rp-info b{ color:var(--ice); font-weight:600; margin-right:4px; }
  .rp-title{ font-style:italic; margin-top:2px; }
  .watch{ display:inline-block; margin-top:8px; font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; border:1px solid var(--hazard-2); padding:7px 12px; }
  .watch:hover{ background:var(--panel-2); border-color:var(--hazard); }
  .card{ background:var(--panel); border:1px solid var(--steel); padding:18px 22px 20px; overflow-wrap:break-word; }
  .card + .card{ margin-top:14px; }
  .card-h{ font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:var(--hazard); margin-bottom:10px; }
  .notes p{ margin-bottom:12px; color:#D3D5D8; font-size:15px; line-height:1.65; white-space:pre-wrap; }
  .notes p:last-of-type{ margin-bottom:4px; }
  .js .notes:not(.open) p.extra{ display:none; }
  .more{ margin-top:6px; background:none; border:1px solid var(--hazard-2); color:var(--hazard); font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:700; letter-spacing:.06em; text-transform:uppercase; padding:9px 16px; cursor:pointer; }
  .more:hover{ border-color:var(--hazard); background:var(--panel-2); }
  .ov-cards{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; }
  .ov-card{ background:var(--panel); border:1px solid var(--steel); padding:14px 16px; }
  .ov-card.gold{ border-color:var(--hazard); }
  .ov-k{ font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.1em; text-transform:uppercase; color:var(--ice-dim); display:flex; align-items:center; gap:7px; }
  .ov-g{ font-family:'Big Shoulders Stencil Display',sans-serif; font-weight:800; font-size:52px; line-height:1.05; }
  .ov-s{ font-size:13px; color:var(--ice-dim); } .ov-s b{ color:var(--ice); }
  .verdict{ margin-top:12px; font-size:15px; color:#D3D5D8; }
  .gh{ display:flex; flex-wrap:wrap; align-items:center; gap:8px 12px; font-size:14px; }
  .gh b{ font-size:22px; margin-right:4px; } .gh small{ font-size:13px; color:var(--ice-dim); } .gh .arrow{ color:var(--ice-dim); }
  .lg-dot{ width:10px; height:10px; border-radius:50%; display:inline-block; }
  .lg-tick{ width:2px; height:14px; background:var(--ice); display:inline-block; }
  .lg-gap{ width:18px; height:0; border-top:2px dashed var(--red); display:inline-block; }
  .mo-legend{ display:flex; flex-wrap:wrap; gap:6px 16px; font-family:'JetBrains Mono',monospace; font-size:12px; color:var(--ice-dim); margin-bottom:8px; }
  .mo-legend span{ display:inline-flex; align-items:center; gap:6px; }
  .mo-row{ display:grid; grid-template-columns:176px minmax(0,1fr) 40px; gap:0 12px; align-items:center; min-height:32px; border-top:1px solid var(--steel-soft); }
  .mo-row.mo-head{ border-top:0; min-height:0; padding-bottom:4px; font-family:'JetBrains Mono',monospace; font-size:11px; color:#8E9093; text-transform:uppercase; }
  .mo-scale{ display:flex; justify-content:space-between; }
  .mo-lab{ font-size:13px; color:#D3D5D8; }
  .mo-num{ text-align:right; font-family:'JetBrains Mono',monospace; font-size:13px; font-weight:700; color:var(--ice); }
  .mo-trk{ position:relative; height:20px; }
  .mo-trk::before{ content:""; position:absolute; top:9px; left:0; right:0; height:2px; background:var(--steel); }
  .mo-dot{ position:absolute; top:4px; width:12px; height:12px; margin-left:-6px; border-radius:50%; }
  .mo-tick{ position:absolute; top:1px; width:2px; height:18px; margin-left:-1px; background:var(--ice); }
  .mo-gap{ position:absolute; top:9px; height:0; border-top:2px dashed var(--red); }
  .mo-bar{ position:absolute; top:7px; left:0; height:6px; background:linear-gradient(90deg,var(--hazard),var(--cyan)); }
  .mo-note{ margin-top:10px; font-size:12px; color:var(--ice-dim); line-height:1.5; }
  .games{ width:100%; border-collapse:collapse; font-size:13px; }
  .games td{ padding:5px 0; border-top:1px solid var(--steel-soft); } .games tr:first-child td{ border-top:0; }
  .games td:first-child{ color:var(--ice-dim); width:70px; } .games .gg{ text-align:right; font-family:'JetBrains Mono',monospace; }
  .strip{ display:flex; flex-wrap:wrap; align-items:center; gap:12px 24px; margin-top:22px; padding-top:14px; border-top:1px solid var(--steel); font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.04em; text-transform:uppercase; }
  .strip .grow{ margin-left:auto; }
  .cardbtns{ display:flex; flex-wrap:wrap; align-items:center; gap:8px; }
  .btn{ background:var(--panel-2); border:1px solid var(--steel); color:var(--ice); padding:9px 14px; font:600 13px 'Archivo',sans-serif; cursor:pointer; }
  .btn:hover{ border-color:var(--hazard); color:var(--hazard); }
  .btn.pri{ background:var(--hazard); color:#1c1608; border-color:var(--hazard); } .btn.pri:hover{ background:#ecc080; color:#1c1608; }
  .pc-msg{ font-family:'Archivo',sans-serif; text-transform:none; letter-spacing:0; font-size:12px; color:var(--ice-dim); }
  .grade-A{ color:var(--cyan); } .grade-B{ color:var(--ice); } .grade-C{ color:var(--hazard); }
  @media (max-width:520px){ .mo-row{ grid-template-columns:104px minmax(0,1fr) 34px; } .rp-thumb{ flex-basis:100%; } }
`;

module.exports = { css, esc, gradeClass, filedShort, filedLong, gameDay, firstWord, tilesHtml, ladderHtml, gamesHtml, cardButtons, scoresPanel };
