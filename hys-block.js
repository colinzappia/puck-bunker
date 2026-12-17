// Builds the "Have Your Say" section markup for the report page and the player page.
// The browser side lives in /haveyoursay.js.

function esc(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}

// First few sentences of a scout's notes, cut cleanly (a fan graphic only has room for a taste).
function excerpt(notes, max) {
  const t = String(notes || "").replace(/\r/g, "").split("\n").map(s => s.trim()).filter(Boolean).join("\n");
  if (t.length <= max) return t;
  let cut = t.slice(0, max);
  const lastStop = Math.max(cut.lastIndexOf(". "), cut.lastIndexOf("! "), cut.lastIndexOf("? "), cut.lastIndexOf(".\n"));
  cut = lastStop > max * 0.5 ? cut.slice(0, lastStop + 1) : cut.replace(/\s+\S*$/, "") + "…";
  return cut;
}

// reports: every published report on one player (needs reporter_name, overall_grade, notes, created_at)
function renderHys(reports, name, slug) {
  if (!reports || !reports.length) return "";
  const sorted = reports.slice().sort((a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0));
  const seen = new Set(), scouts = [];
  for (const r of sorted) {                      // newest report per scout
    const who = (r.reporter_name || "the Bunker").trim();
    if (seen.has(who.toLowerCase())) continue;
    seen.add(who.toLowerCase());
    scouts.push({ scout: who, grade: r.overall_grade || "", excerpt: excerpt(r.notes, 420) });
  }
  scouts.sort((a, b) => a.scout.localeCompare(b.scout));
  const first = sorted[0] || {};
  const meta = [first.position, first.team].filter(Boolean).join(" · ");
  const video = (sorted.find(r => r.video_url) || {}).video_url || "";
  // JSON in a script tag: neutralise anything that could close the tag
  const json = JSON.stringify(scouts).replace(/</g, "\\u003c").replace(/\u2028|\u2029/g, "");
  return `
    <div id="hys" data-player="${esc(name)}" data-meta="${esc(meta)}" data-slug="${esc(slug)}" data-video="${esc(video)}"></div>
    <script type="application/json" id="hys-data">${json}</script>
    <script src="/haveyoursay.js" defer></script>`;
}

module.exports = { renderHys, excerpt };
