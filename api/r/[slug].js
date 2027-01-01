// Vercel Serverless Function — dynamic per-report page with real social
// preview tags (Open Graph / Twitter Card).
//
// WHY THIS EXISTS AS A SEPARATE SERVERLESS FUNCTION:
// Twitter, Discord, iMessage, Slack, etc. read <meta> tags by fetching the
// raw HTML — they do NOT run JavaScript. A normal page that fetches its
// content client-side (like the rest of this site) would show a blank or
// generic preview when shared, because the real title/description/image
// only exist after JS runs, which link-preview bots never do. This
// function fetches the report from Supabase on the SERVER and writes the
// real title/description/image directly into the HTML before it's ever
// sent to the browser, so link previews actually work.
//
// URL: https://www.puckbunker.com/api/report/<report-id>
// (Vercel automatically maps this file's path to that route — no extra
// config needed.)

const SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
const SUPABASE_KEY = "sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
const SITE_URL = "https://www.puckbunker.com";
const LOGO_URL = `${SITE_URL}/puck-bunker-logo.png`;

const { buildConsensus } = require("../../scout-consensus.js");
const pbBio = require("../../ncs-bio.js");
const { renderHys } = require("../../hys-block.js");
const { loadCardData, cardJson, NCS_TEXT } = require("../../prospect-card.js");

// Which layout report pages use. "wide" = the 2027 redesign (tabs, Prospect Card facts, scout vs. scout on one screen).
// "classic" = the original single-column page. Change this one word to switch everyone back.
// Any report link also takes ?layout=classic or ?layout=wide, to compare the two side by side.
const DEFAULT_LAYOUT = "wide";

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function gradeClass(letter) {
  if (letter && letter.startsWith("A")) return "grade-A";
  if (letter && letter.startsWith("B")) return "grade-B";
  return "grade-C";
}

// Same rule the rest of the site uses to decide two reports are the same player.
function playerSlug(name) {
  return String(name || "")
    .toLowerCase()
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

// Every published report on this player (just what the consensus needs),
// newest first. Returns [] on any failure, so the report page still renders
// even if this lookup has a problem.
async function fetchPlayerReports(name) {
  try {
    const res = await fetch(`${SUPABASE_URL}/rest/v1/puckbunker_reports?status=eq.published&select=*&order=created_at.desc`, {
      headers: { apikey: SUPABASE_KEY, Authorization: `Bearer ${SUPABASE_KEY}` },
    });
    if (!res.ok) return [];
    const rows = await res.json();
    const slug = playerSlug(name);
    return rows.filter(r => playerSlug(r.name) === slug);
  } catch (e) {
    return [];
  }
}

async function fetchReport(slug) {
  const url = `${SUPABASE_URL}/rest/v1/puckbunker_reports?slug=eq.${encodeURIComponent(slug)}&status=eq.published&select=*`;
  const res = await fetch(url, {
    headers: {
      apikey: SUPABASE_KEY,
      Authorization: `Bearer ${SUPABASE_KEY}`,
    },
  });
  if (!res.ok) return null;
  const rows = await res.json();
  return rows && rows.length ? rows[0] : null;
}

function renderNotFoundPage() {
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Report Not Found — Puck Bunker</title>
<meta name="robots" content="noindex">
<meta property="og:title" content="Report Not Found — Puck Bunker">
<meta property="og:description" content="This report doesn't exist or hasn't been published yet.">
<meta property="og:image" content="${LOGO_URL}">
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Stencil+Display:wght@700;800;900&family=Archivo:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  body{ background:#0B0C0D; color:#F2F2EF; font-family:'Archivo',sans-serif; min-height:100vh; display:flex; align-items:center; justify-content:center; text-align:center; margin:0; }
  h1{ font-family:'Big Shoulders Stencil Display',sans-serif; text-transform:uppercase; font-size:48px; }
  a{ color:#DEAE6A; }
</style>
</head>
<body>
  <div>
    <h1>File Not Found</h1>
    <p>This report doesn't exist, or hasn't been published yet.</p>
    <p><a href="/scouting-reports.html">← Back to Scouting Reports</a></p>
  </div>
</body>
</html>`;
}

function renderReportPage(report, reqHost, playerReports) {
  const playerCount = playerReports.length;
  const consensus = playerCount > 1 ? buildConsensus(playerReports) : null;
  const letter = report.overall_grade || "B";
  const gClass = gradeClass(letter);
  const pageTitle = `${report.name} — Grade ${letter} | Puck Bunker`;
  const firstLine = (report.notes || "").split("\n").filter(Boolean)[0] || `Full scouting breakdown of ${report.name}.`;
  const ogImage = report.thumbnail_url || LOGO_URL;
  const canonicalUrl = `${SITE_URL}/report/${report.slug}`;
  const scores = report.scores || {};
  const categories = Object.keys(scores); // dynamic — skater and goalie reports use different category sets

  const gaugesHtml = categories.map(cat => {
    const val = typeof scores[cat] === "number" ? scores[cat] : 0;
    const pct = Math.round((val / 10) * 100);
    return `
        <div class="gauge">
          <div class="gauge-label"><span>${escapeHtml(cat)}</span><b>${val.toFixed(1)}</b></div>
          <div class="gauge-track"><div class="gauge-fill" style="width:${pct}%;"></div></div>
        </div>`;
  }).join("");

  const videoHtml = report.video_url
    ? `<a href="${escapeHtml(report.video_url)}" target="_blank" rel="noopener" class="patreon-link">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>
        Watch on Patreon
      </a>`
    : "";

  const bylineHtml = report.reporter_name
    ? `<div class="byline" data-scout="${escapeHtml(report.reporter_name)}">SCOUTED BY ${escapeHtml(report.reporter_name.toUpperCase())}</div>`
    : "";

  const metaLine = [report.position, report.team, report.league, report.nation, pbBio.text(report.name)].filter(Boolean).map(escapeHtml).join(" · ");

  const notesHtml = escapeHtml(report.notes || "No notes filed for this report yet.")
    .split("\n").filter(Boolean).map(p => `<p>${p}</p>`).join("");

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>${escapeHtml(pageTitle)}</title>
<meta name="description" content="${escapeHtml(firstLine)}">
<link rel="canonical" href="${canonicalUrl}">

<meta property="og:type" content="article">
<meta property="og:site_name" content="Puck Bunker">
<meta property="og:title" content="${escapeHtml(pageTitle)}">
<meta property="og:description" content="${escapeHtml(firstLine)}">
<meta property="og:image" content="${ogImage}">
<meta property="og:url" content="${canonicalUrl}">

<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${escapeHtml(pageTitle)}">
<meta name="twitter:description" content="${escapeHtml(firstLine)}">
<meta name="twitter:image" content="${ogImage}">

<script type="application/ld+json">
${JSON.stringify({
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": pageTitle,
  "description": firstLine,
  "image": ogImage,
  "url": canonicalUrl,
  "datePublished": report.created_at || undefined,
  "dateModified": report.updated_at || report.created_at || undefined,
  "author": { "@type": "Organization", "name": "Puck Bunker" },
  "publisher": {
    "@type": "Organization",
    "name": "Puck Bunker",
    "logo": { "@type": "ImageObject", "url": LOGO_URL }
  },
  "about": {
    "@type": "Person",
    "name": report.name,
    ...(report.position ? { "jobTitle": report.position } : {}),
    ...(report.nation ? { "nationality": report.nation } : {})
  }
}).replace(/</g, "\\u003c")}
</script>

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Stencil+Display:wght@700;800;900&family=Archivo:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<style>
  :root{
    --black:#0B0C0D; --panel:#17181A; --panel-2:#1D1F21; --steel:#33363A; --steel-soft:#28292C;
    --ice:#F2F2EF; --ice-dim:#9A9C9F; --hazard:#DEAE6A; --hazard-2:#AA8753;
    --cyan:#DCDDDD; --cyan-dim:#8B8D90; --red:#C1684A;
  }
  *{margin:0;padding:0;box-sizing:border-box;}
  body{ background:var(--black); color:var(--ice); font-family:'Archivo',sans-serif; line-height:1.6; overflow-x:hidden; }
  .stencil{ font-family:'Big Shoulders Stencil Display',sans-serif; text-transform:uppercase; }
  .mono{ font-family:'JetBrains Mono',monospace; }
  a{ color:var(--hazard); text-decoration:none; }
  .wrap{ position:relative; z-index:1; max-width:820px; margin:0 auto; padding:48px 24px 80px; overflow-wrap:break-word; word-break:break-word; }
  .back-link{ font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:0.06em; color:var(--ice-dim); }
  .back-link:hover{ color:var(--hazard); }
  .hero-thumb{ aspect-ratio:16/9; overflow:hidden; margin-top:20px; border:1px solid var(--steel); }
  .hero-thumb img{ width:100%; height:100%; object-fit:cover; display:block; }
  .report-head{ margin:28px 0 8px; display:flex; align-items:center; gap:16px; flex-wrap:wrap; }
  .grade-pill{
    font-family:'JetBrains Mono',monospace; font-weight:700; font-size:15px;
    padding:6px 14px; border:1px solid currentColor;
  }
  .grade-A{ color:var(--cyan); } .grade-B{ color:var(--ice); } .grade-C{ color:var(--hazard); }
  h1{ font-size:clamp(32px,6vw,52px); line-height:0.95; overflow-wrap:break-word; word-break:break-word; }
  .subline{ color:var(--ice-dim); font-size:14px; margin-top:6px; }
  .prospect-meta{
    font-family:'JetBrains Mono',monospace; font-size:14px; font-weight:700;
    letter-spacing:0.05em; text-transform:uppercase; color:var(--hazard);
    margin-top:10px; overflow-wrap:break-word; word-break:break-word;
  }
  .byline{ font-family:'JetBrains Mono',monospace; font-size:12px; color:#CFD1D4; margin:18px 0; letter-spacing:0.06em; }
  .player-link{ display:inline-block; font-family:'JetBrains Mono',monospace; font-size:12px; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; color:var(--hazard); border:1px solid var(--hazard-2); padding:8px 14px; margin:0 0 6px; }
  .player-link:hover{ background:var(--panel-2); border-color:var(--hazard); }
  .consensus-link{ display:flex; align-items:center; gap:16px; flex-wrap:wrap; background:var(--panel); border:1px solid var(--hazard-2); padding:12px 16px; margin:4px 0 6px; color:var(--ice); transition:background .15s, border-color .15s; }
  .consensus-link:hover{ background:var(--panel-2); border-color:var(--hazard); }
  .cl-grade{ font-family:'Big Shoulders Stencil Display',sans-serif; font-size:40px; line-height:1; min-width:44px; }
  .cl-A{ color:var(--cyan); } .cl-B{ color:var(--ice); } .cl-C, .cl-D{ color:var(--hazard); }
  .cl-text{ display:flex; flex-direction:column; gap:2px; min-width:0; flex:1 1 180px; }
  .cl-label{ font-family:'JetBrains Mono',monospace; font-size:11px; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; color:var(--hazard); }
  .cl-sub{ font-family:'JetBrains Mono',monospace; font-size:12px; color:var(--ice-dim); }
  .cl-go{ font-family:'JetBrains Mono',monospace; font-size:11px; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; color:var(--hazard); white-space:nowrap; }
  .patreon-link{
    display:inline-flex; align-items:center; gap:10px;
    background:var(--panel); border:1px solid var(--hazard-2); color:var(--hazard);
    padding:14px 22px; margin:28px 0; font-family:'JetBrains Mono',monospace;
    font-size:13px; font-weight:700; letter-spacing:0.05em; text-transform:uppercase;
    transition:background .15s, border-color .15s;
  }
  .patreon-link:hover{ background:var(--panel-2); border-color:var(--hazard); }
  .panel{ background:var(--panel); border:1px solid var(--steel); padding:26px 24px; margin:28px 0; overflow-wrap:break-word; word-break:break-word; }
  .panel h2{ font-size:12px; letter-spacing:0.1em; text-transform:uppercase; color:var(--ice-dim); margin-bottom:20px; }
  .gauge{ margin-bottom:18px; }
  .gauge:last-child{ margin-bottom:0; }
  .gauge-label{ display:flex; justify-content:space-between; gap:12px; font-size:12px; text-transform:uppercase; letter-spacing:0.06em; color:var(--ice-dim); margin-bottom:7px; }
  .gauge-label span{ overflow-wrap:break-word; word-break:break-word; }
  .gauge-label b{ color:var(--ice); font-family:'JetBrains Mono',monospace; flex-shrink:0; }
  .gauge-track{ height:9px; background:var(--steel-soft); }
  .gauge-fill{ height:100%; background:linear-gradient(90deg,var(--hazard),var(--cyan)); }
  .notes p{ margin-bottom:14px; color:var(--ice-dim); overflow-wrap:break-word; word-break:break-word; white-space:pre-wrap; }
  .notes p:last-child{ margin-bottom:0; }
  @media (max-width:600px){ .wrap{ padding:32px 18px 60px; } }
  .crosshair{ position:absolute; top:40px; right:40px; width:100px; height:100px; opacity:0.7; z-index:2; pointer-events:none; }
  .crosshair circle{ transform-origin:center; }
  .crosshair svg{ width:100%; height:100%; }
  /* Rotating radar sweep behind the top-right target (matches the home page) */
  .radar-sweep{ position:absolute; top:-220px; right:-220px; width:640px; height:640px; border-radius:50%; pointer-events:none; opacity:0.55; z-index:0; }
  .radar-sweep::before{ content:""; position:absolute; inset:0; border-radius:50%; background:conic-gradient(from 0deg, rgba(220,221,221,0.35), transparent 28%, transparent 100%); animation:radar-sweep-spin 6s linear infinite; }
  .radar-sweep::after{ content:""; position:absolute; inset:0; border-radius:50%; background-image:repeating-radial-gradient(circle, transparent 0, transparent 79px, rgba(220,221,221,0.14) 80px); border:1px solid rgba(220,221,221,0.18); }
  @keyframes radar-sweep-spin{ to{ transform:rotate(360deg); } }
  @media (prefers-reduced-motion:reduce){ .radar-sweep::before{ animation:none; } }
  .crosshair circle{ animation:crosshair-pulse 2.4s ease-in-out infinite; }
  @keyframes crosshair-pulse{ 0%,100%{ opacity:0.4; } 50%{ opacity:0.95; } }
  @media (max-width:900px){ .crosshair{ display:none; } }
  @media (prefers-reduced-motion:reduce){ .crosshair circle{ animation:none; } }
</style>
<script src="/traffic.js"></script>
<script src="/badges.js" defer></script>
<script src="/join.js" defer></script>
</head>
<body>
  <div class="radar-sweep" aria-hidden="true"></div>
  <div class="crosshair" aria-hidden="true">
    <svg viewBox="0 0 120 120" fill="none" stroke="var(--cyan)" stroke-width="1.5">
      <circle cx="60" cy="60" r="50" opacity="0.5"/>
      <circle cx="60" cy="60" r="30" opacity="0.7"/>
      <line x1="60" y1="0" x2="60" y2="24" opacity="0.8"/>
      <line x1="60" y1="96" x2="60" y2="120" opacity="0.8"/>
      <line x1="0" y1="60" x2="24" y2="60" opacity="0.8"/>
      <line x1="96" y1="60" x2="120" y2="60" opacity="0.8"/>
    </svg>
  </div>
  <div class="wrap">
    <a href="/scouting-reports.html" class="back-link">← BACK TO SCOUTING REPORTS</a>

    ${report.thumbnail_url ? `<div class="hero-thumb"><img src="${escapeHtml(report.thumbnail_url)}" alt=""></div>` : ""}

    <div class="report-head" data-seen-live="${report.seen_live ? 'true' : 'false'}">
      <span class="grade-pill mono ${gClass}">GRADE ${escapeHtml(letter)}</span>
    </div>
    <h1 class="stencil">${escapeHtml(report.name || "Unnamed Prospect")}</h1>
    ${metaLine ? `<div class="prospect-meta">${metaLine}</div>` : ""}
    ${report.title && report.title.trim() ? `<div class="subline" style="font-style:italic;">${escapeHtml(report.title)}</div>` : ""}
    ${bylineHtml}
    ${consensus ? `<a class="consensus-link" href="/player/${playerSlug(report.name)}#consensus">
      <span class="cl-grade cl-${consensus.grade[0]}">${escapeHtml(consensus.grade)}</span>
      <span class="cl-text">
        <span class="cl-label">Bunker consensus · ${playerCount} reports</span>
        <span class="cl-sub">${consensus.overall.toFixed(1)} average · ${escapeHtml(consensus.scouts.map(s => `${s.name.split(" ")[0]} ${s.grade}`).join(" · "))}</span>
      </span>
      <span class="cl-go">${consensus.scouts.length > 1 ? "Prospect card · scout vs. scout" : `Prospect card · all ${playerCount} reports`} →</span>
    </a>` : playerCount > 1 ? `<a class="player-link" href="/player/${playerSlug(report.name)}">Prospect card · all ${playerCount} reports on ${escapeHtml(report.name)} →</a>` : `<a class="player-link" href="/player/${playerSlug(report.name)}">Prospect card: ${escapeHtml(report.name)} →</a>`}

    ${videoHtml}

    <div class="panel notes">
      <h2>Scouting Notes</h2>
      ${notesHtml}
    </div>

    <div class="panel">
      <h2>The M.O. — Category Scores</h2>
      ${gaugesHtml}
    </div>

    ${renderHys(playerReports && playerReports.length ? playerReports : [report], report.name, playerSlug(report.name))}
  </div>
</body>
</html>`;
}

// =====================================================================
//  WIDE LAYOUT (the 2027 redesign)
//  One page that holds everything: header with the player's key numbers,
//  a tab for every report, the scouting notes beside the scout-vs-scout
//  scores, and the Prospect Card facts. The original single-column page
//  is still right above (renderReportPage).
//
//  TO GO BACK TO THE OLD LAYOUT FOR EVERYONE: change DEFAULT_LAYOUT (near
//  the top of this file) from "wide" to "classic" and save.
//  TO COMPARE THE TWO: add ?layout=classic or ?layout=wide to any report link.
// =====================================================================
const TZ = "America/Toronto";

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

function wideScoresPanel(cons, report) {
  // No saved category scores at all: fall back to the report's own bars.
  if (!cons || !cons.rows.length) {
    const scores = report.scores || {};
    const rows = Object.keys(scores).map(cat => {
      const v = typeof scores[cat] === "number" ? scores[cat] : 0;
      return `<div class="mo-row"><span class="mo-lab">${escapeHtml(cat)}</span><div class="mo-trk"><i class="mo-bar" style="width:${Math.round(v * 10)}%"></i></div><b class="mo-num">${v.toFixed(1)}</b></div>`;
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
        marks += `<i class="mo-dot" style="left:${v * 10}%;background:${s.color}" title="${escapeHtml(s.name)}: ${v.toFixed(1)}"></i>`;
      });
    } else {
      marks = `<i class="mo-bar" style="width:${r.avg * 10}%"></i>`;
    }
    return `<div class="mo-row"><span class="mo-lab">${escapeHtml(r.category)}</span><div class="mo-trk">${marks}</div><b class="mo-num">${r.avg.toFixed(1)}</b></div>`;
  }).join("");
  const legend = multi
    ? `<div class="mo-legend">${cons.scouts.map(s => `<span><i class="lg-dot" style="background:${s.color}"></i>${escapeHtml(firstWord(s.name))}</span>`).join("")}<span><i class="lg-tick"></i>Consensus</span><span><i class="lg-gap"></i>${"1.5"}+ apart</span></div>`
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

function renderWidePage(report, playerReports, card) {
  // Every report on this player, newest first (the report in the address is always included).
  const list = (playerReports || []).slice();
  if (!list.some(r => r.slug === report.slug)) list.push(report);
  list.sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));
  const many = list.length > 1;
  const cons = buildConsensus(list);
  const slug = playerSlug(report.name);

  const letter = report.overall_grade || "B";
  const pageTitle = `${report.name} — Grade ${letter} | Puck Bunker`;
  const firstLine = (report.notes || "").split("\n").filter(Boolean)[0] || `Full scouting breakdown of ${report.name}.`;
  const ogImage = report.thumbnail_url || LOGO_URL;
  const canonicalUrl = `${SITE_URL}/report/${report.slug}`;
  const metaLine = [report.position, report.team, report.league, report.nation, pbBio.text(report.name)].filter(Boolean).map(escapeHtml).join(" · ");

  // ---- the four header tiles ----
  const tileGrade = many && cons ? cons.grade : letter;
  const tileSub = many && cons ? `${cons.overall.toFixed(1)} avg` : (typeof report.overall_score === "number" ? `${report.overall_score.toFixed(1)} avg` : "");
  const tiles = [`<div class="tile gold"><div class="tile-k">${many ? "Bunker consensus" : "Puck Bunker grade"}</div><div class="tile-v ${gradeClass(tileGrade)}">${escapeHtml(tileGrade)}</div>${tileSub ? `<div class="tile-s">${escapeHtml(tileSub)}</div>` : ""}</div>`];
  if (card && card.board) tiles.push(`<div class="tile"><div class="tile-k">Puck Bunker board</div><div class="tile-v">#${card.board}</div><div class="tile-s">of our top 32</div></div>`);
  if (card && card.season) tiles.push(`<div class="tile"><div class="tile-k">Season points</div><div class="tile-v">${card.season.g}-${card.season.a}-${card.season.p}</div><div class="tile-s">G-A-P through ${escapeHtml(gameDay(card.season.through))}</div></div>`);
  if (card && card.ncs) tiles.push(`<div class="tile"><div class="tile-k">NHL Central Scouting</div><div class="tile-v">${escapeHtml(card.ncs)}</div><div class="tile-s">${escapeHtml(NCS_TEXT[card.ncs] || "preliminary rating")}</div></div>`);

  const ladder = card && card.ladder && card.ladder.length
    ? `<div class="ladder"><span class="ladder-k">Where the scouts have him</span>${card.ladder.map(l => `<span class="pill" title="${escapeHtml(l.label)}"><b>#${l.rank}</b> ${escapeHtml(l.short)}</span>`).join("")}<a href="/rankings-compare.html" class="ladder-more">Compare every list →</a></div>`
    : "";

  // ---- report tabs + one panel per report ----
  const tabs = many
    ? `<nav class="tabs" aria-label="Reports on ${escapeHtml(report.name)}">${list.map(r => `<a class="tab${r.slug === report.slug ? " on" : ""}" href="/report/${escapeHtml(r.slug)}" data-slug="${escapeHtml(r.slug)}">${escapeHtml(firstWord(r.reporter_name))} · ${escapeHtml(filedShort(r.created_at))} · ${escapeHtml(r.overall_grade || "—")}</a>`).join("")}</nav>`
    : "";

  const panels = list.map(r => {
    const paras = String(r.notes || "").split("\n").map(s => s.trim()).filter(Boolean);
    const notes = paras.length
      ? paras.map((p, i) => `<p${i >= 2 ? ' class="extra"' : ""}>${escapeHtml(p)}</p>`).join("")
      : `<p>No notes filed for this report yet.</p>`;
    const more = paras.length > 2 ? `<button type="button" class="more" data-more>Read full notes ↓</button>` : "";
    const video = r.video_url
      ? `<a href="${escapeHtml(r.video_url)}" target="_blank" rel="noopener" class="watch">Watch on Patreon →</a>`
      : "";
    return `<article class="rp${r.slug === report.slug ? " on" : ""}" data-slug="${escapeHtml(r.slug)}">
        <div class="rp-top">
          ${r.thumbnail_url ? `<div class="rp-thumb"><img src="${escapeHtml(r.thumbnail_url)}" alt="" loading="lazy"></div>` : ""}
          <div class="rp-info">
            <div><b>Filed</b> ${escapeHtml(filedLong(r.created_at))}</div>
            ${r.reporter_name ? `<div><b>Scouted by</b> ${escapeHtml(r.reporter_name)}</div>` : ""}
            <div><b>Grade</b> ${escapeHtml(r.overall_grade || "—")}${r.seen_live ? " · seen live" : ""}</div>
            ${r.title && r.title.trim() ? `<div class="rp-title">${escapeHtml(r.title)}</div>` : ""}
            ${video}
          </div>
        </div>
        <section class="card notes">
          <h2 class="card-h">Scouting Notes</h2>
          ${notes}
          ${more}
        </section>
      </article>`;
  }).join("");

  const games = card && card.season && card.season.games && card.season.games.length
    ? `<section class="card"><h2 class="card-h">Recent games</h2><table class="games">${card.season.games.map(x => `<tr><td>${escapeHtml(gameDay(x.d))}</td><td>${escapeHtml(x.opp)}</td><td class="gg">${x.g}G ${x.a}A</td></tr>`).join("")}</table><p class="mo-note">Games where he picked up a point.</p></section>`
    : "";

  const cardBits = card
    ? `<div id="prospect-card" data-card="${cardJson(card, slug)}" class="cardbtns">
        <button class="btn pri" id="pcPng" type="button">Download card</button>
        <button class="btn" id="pcShare" type="button" style="display:none">Share</button>
        <span class="pc-msg" id="pcMsg"></span>
      </div>
      <script src="/prospectcard.js" defer></script>`
    : "";

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>${escapeHtml(pageTitle)}</title>
<meta name="description" content="${escapeHtml(firstLine)}">
<link rel="canonical" href="${canonicalUrl}">

<meta property="og:type" content="article">
<meta property="og:site_name" content="Puck Bunker">
<meta property="og:title" content="${escapeHtml(pageTitle)}">
<meta property="og:description" content="${escapeHtml(firstLine)}">
<meta property="og:image" content="${ogImage}">
<meta property="og:url" content="${canonicalUrl}">

<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${escapeHtml(pageTitle)}">
<meta name="twitter:description" content="${escapeHtml(firstLine)}">
<meta name="twitter:image" content="${ogImage}">

<script type="application/ld+json">
${JSON.stringify({
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": pageTitle,
  "description": firstLine,
  "image": ogImage,
  "url": canonicalUrl,
  "datePublished": report.created_at || undefined,
  "dateModified": report.updated_at || report.created_at || undefined,
  "author": { "@type": "Organization", "name": "Puck Bunker" },
  "publisher": {
    "@type": "Organization",
    "name": "Puck Bunker",
    "logo": { "@type": "ImageObject", "url": LOGO_URL }
  },
  "about": {
    "@type": "Person",
    "name": report.name,
    ...(report.position ? { "jobTitle": report.position } : {}),
    ...(report.nation ? { "nationality": report.nation } : {})
  }
}).replace(/</g, "\\u003c")}
</script>

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Stencil+Display:wght@700;800;900&family=Archivo:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<style>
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
  .rp{ display:none; } .rp.on{ display:block; }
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
  .mo-legend{ display:flex; flex-wrap:wrap; gap:6px 16px; font-family:'JetBrains Mono',monospace; font-size:12px; color:var(--ice-dim); margin-bottom:8px; }
  .mo-legend span{ display:inline-flex; align-items:center; gap:6px; }
  .lg-dot{ width:10px; height:10px; border-radius:50%; display:inline-block; }
  .lg-tick{ width:2px; height:14px; background:var(--ice); display:inline-block; }
  .lg-gap{ width:18px; height:0; border-top:2px dashed var(--red); display:inline-block; }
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
</style>
<script src="/traffic.js"></script>
<script src="/join.js" defer></script>
</head>
<body>
  <div class="wrap">
    <a href="/scouting-reports.html" class="back-link">← BACK TO SCOUTING REPORTS</a>

    <div class="head">
      <div>
        <h1 class="stencil">${escapeHtml(report.name || "Unnamed Prospect")}</h1>
        ${metaLine ? `<div class="prospect-meta">${metaLine}</div>` : ""}
      </div>
      <div class="tiles">${tiles.join("")}</div>
    </div>
    ${ladder}

    <div class="cols">
      <div class="left">
        ${tabs}
        ${panels}
      </div>
      <div class="right">
        ${wideScoresPanel(cons, report)}
        ${games}
      </div>
    </div>

    <div class="strip">
      ${cardBits}
      <a class="grow" href="/player/${slug}">${many ? "All reports on him →" : "Player page →"}</a>
    </div>

    ${renderHys(list, report.name, slug)}
  </div>
  <script>
  (function () {
    document.documentElement.className += " js";
    var tabs = [].slice.call(document.querySelectorAll(".tab"));
    var panels = [].slice.call(document.querySelectorAll(".rp"));
    function show(slug) {
      tabs.forEach(function (t) { t.classList.toggle("on", t.getAttribute("data-slug") === slug); });
      panels.forEach(function (p) {
        var on = p.getAttribute("data-slug") === slug;
        p.classList.toggle("on", on);
        if (!on) {
          var n = p.querySelector(".notes"), b = p.querySelector("[data-more]");
          if (n) n.classList.remove("open");
          if (b) b.textContent = "Read full notes \\u2193";
        }
      });
    }
    tabs.forEach(function (t) {
      t.addEventListener("click", function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
        e.preventDefault();
        show(t.getAttribute("data-slug"));
        try { history.replaceState(null, "", t.getAttribute("href")); } catch (x) {}
      });
    });
    [].slice.call(document.querySelectorAll("[data-more]")).forEach(function (b) {
      b.addEventListener("click", function () {
        var n = b.closest(".notes"), open = n.classList.toggle("open");
        b.textContent = open ? "Show less \\u2191" : "Read full notes \\u2193";
      });
    });
  })();
  </script>
</body>
</html>`;
}

module.exports = async (req, res) => {
  await pbBio.loadServer();
  const slug = req.query && req.query.slug;

  if (!slug) {
    res.statusCode = 400;
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.end(renderNotFoundPage());
    return;
  }

  try {
    const report = await fetchReport(slug);
    if (!report) {
      res.statusCode = 404;
      res.setHeader("Content-Type", "text/html; charset=utf-8");
      res.end(renderNotFoundPage());
      return;
    }
    res.statusCode = 200;
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.setHeader("Cache-Control", "public, s-maxage=300, stale-while-revalidate=600");
    const playerReports = await fetchPlayerReports(report.name);
    const wanted = req.query && req.query.layout;
    const layout = wanted === "classic" || wanted === "wide" ? wanted : DEFAULT_LAYOUT;
    let html = "";
    if (layout === "wide") {
      try {
        let card = null;
        try {
          const list = playerReports.length ? playerReports : [report];
          card = await loadCardData(report.name || "", list, list.length > 1 ? buildConsensus(list) : null);
        } catch (e) { card = null; }          // a missing piece just leaves that part of the header out
        html = renderWidePage(report, playerReports, card);
      } catch (e) {
        console.error("wide layout failed, using classic:", e);
        html = "";
      }
    }
    res.end(html || renderReportPage(report, req.headers.host, playerReports));
  } catch (err) {
    console.error("report page error:", err);
    res.statusCode = 500;
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.end(renderNotFoundPage());
  }
};
