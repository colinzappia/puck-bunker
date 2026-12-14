// Vercel Serverless Function: sends the automatic Puck Bunker emails through Buttondown.
//
// Runs once a day (see vercel.json), a little after scheduled reports go live. Each run:
//
//   1. NEW REPORTS / ARTICLES. If anything was published since the last run, it sends ONE
//      email listing it (at most 10 items; any extras go the next day).
//   2. BOARD UPDATE. If the draft board has changed, and has then stayed unchanged for a full
//      day (so a half-finished edit never goes out), and at least 14 days have passed since
//      the last board email, it sends the monthly board update: top 10, risers, fallers
//      and new names.
//
// SAFETY
//   * The very first run only memorises what's already on the site. It sends nothing.
//   * EMAIL_MODE decides what happens. "draft" (the default) creates the email in Buttondown
//     as a DRAFT for you to look over and send. "send" sends it to subscribers straight away.
//   * Anything the job has emailed about is recorded in puckbunker_email_log, so nothing
//     is ever sent twice.
//
// Env vars it uses (set in Vercel -> Project -> Settings -> Environment Variables):
//   BUTTONDOWN_API_KEY          (new)  your Buttondown API key
//   EMAIL_MODE                  (new, optional)  "draft" or "send"
//   SUPABASE_SERVICE_ROLE_KEY   (already set for scheduled publishing)
//   CRON_SECRET                 (already set by Vercel for cron jobs)
//
// URL: https://www.puckbunker.com/api/send-updates

const SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
const SITE = "https://www.puckbunker.com";
const BD_URL = "https://api.buttondown.com/v1/emails";
const MAX_ITEMS = 10;
const BOARD_MIN_DAYS = 14;

function json(res, code, obj) {
  res.statusCode = code;
  res.setHeader("Content-Type", "application/json");
  res.end(JSON.stringify(obj, null, 2));
}

// "Last, First" -> "First Last"
function tidyName(n) {
  n = String(n || "").replace(/\s+/g, " ").trim();
  if (n.indexOf(",") > -1) { const p = n.split(","); return (p[1] || "").trim() + " " + p[0].trim(); }
  return n;
}
function hash(arr) { return arr.join("|"); }
function torontoMonthYear(d) {
  return new Intl.DateTimeFormat("en-CA", { month: "long", year: "numeric", timeZone: "America/Toronto" }).format(d || new Date());
}

module.exports = async (req, res) => {
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  const bdKey = process.env.BUTTONDOWN_API_KEY;
  const mode = String(process.env.EMAIL_MODE || "draft").toLowerCase() === "send" ? "send" : "draft";
  if (!serviceKey) return json(res, 500, { error: "SUPABASE_SERVICE_ROLE_KEY is not configured." });
  if (!bdKey) return json(res, 500, { error: "BUTTONDOWN_API_KEY is not configured." });

  // Same protection as the scheduled-publishing function.
  const authHeader = req.headers && req.headers.authorization;
  const supplied = (req.query && req.query.secret) || "";
  const okCron = process.env.CRON_SECRET && authHeader === `Bearer ${process.env.CRON_SECRET}`;
  const okExternal = process.env.CRON_TRIGGER_SECRET && supplied === process.env.CRON_TRIGGER_SECRET;
  if (!okCron && !okExternal) return json(res, 401, { error: "Unauthorized." });

  const sbHeaders = { apikey: serviceKey, Authorization: `Bearer ${serviceKey}`, "Content-Type": "application/json" };
  const sb = async (path, opts) => {
    const r = await fetch(`${SUPABASE_URL}/rest/v1/${path}`, Object.assign({ headers: sbHeaders }, opts || {}));
    if (!r.ok) throw new Error(`Supabase ${r.status} on ${path.split("?")[0]}: ${(await r.text()).slice(0, 200)}`);
    const t = await r.text();
    return t ? JSON.parse(t) : null;
  };
  const logUpsert = (rows) => sb("puckbunker_email_log?on_conflict=kind,ref", {
    method: "POST", headers: Object.assign({}, sbHeaders, { Prefer: "resolution=merge-duplicates,return=minimal" }), body: JSON.stringify(rows),
  });

  async function sendEmail(subject, body) {
    const headers = { Authorization: `Token ${bdKey}`, "Content-Type": "application/json", "X-API-Version": "2026-04-01" };
    if (mode === "send") headers["X-Buttondown-Live-Dangerously"] = "true"; // Buttondown asks for this on the first send per key
    const r = await fetch(BD_URL, { method: "POST", headers, body: JSON.stringify({ subject, body, status: mode === "send" ? "about_to_send" : "draft" }) });
    if (!r.ok) throw new Error(`Buttondown ${r.status}: ${(await r.text()).slice(0, 300)}`);
    return r.json();
  }

  const result = { mode, content: "nothing new", board: "no change" };
  try {
    const log = await sb("puckbunker_email_log?select=kind,ref,payload,sent_at");
    const logged = (kind) => new Set(log.filter(x => x.kind === kind).map(x => x.ref));
    const entry = (kind, ref) => log.find(x => x.kind === kind && x.ref === ref);

    // ---------- 1. new reports and articles ----------
    const reports = await sb("puckbunker_reports?status=eq.published&select=*&order=created_at.asc");
    let articles = [];
    try { articles = await sb("puckbunker_articles?status=eq.published&select=*&order=created_at.asc"); } catch (e) { /* articles table may not exist */ }
    const doneR = logged("report"), doneA = logged("article");

    if (!entry("baseline", "content")) {
      // First ever run: remember everything already live, send nothing.
      const rows = reports.map(r => ({ kind: "report", ref: String(r.id) })).concat(articles.map(a => ({ kind: "article", ref: String(a.slug) })));
      rows.push({ kind: "baseline", ref: "content" });
      await logUpsert(rows);
      result.content = `first run: remembered ${reports.length} reports and ${articles.length} articles, sent nothing`;
    } else {
      const newR = reports.filter(r => !doneR.has(String(r.id)));
      const newA = articles.filter(a => a.slug && !doneA.has(String(a.slug)));
      const items = newR.map(r => ({ t: "report", r })).concat(newA.map(a => ({ t: "article", a }))).slice(0, MAX_ITEMS);
      if (items.length) {
        const lines = items.map(it => {
          if (it.t === "report") {
            const r = it.r;
            const meta = [r.position, r.team, r.overall_grade ? "Grade " + r.overall_grade : ""].filter(Boolean).join(" · ");
            const url = r.slug ? `${SITE}/report/${encodeURIComponent(r.slug)}` : `${SITE}/api/report/${encodeURIComponent(r.id)}`;
            return `- **[${r.name || "New report"}](${url})**${meta ? " — " + meta : ""}`;
          }
          const a = it.a;
          return `- **[${a.title || "New article"}](${SITE}/article/${encodeURIComponent(a.slug)})**${a.dek ? " — " + a.dek : ""}`;
        });
        const first = items[0];
        const subject = items.length === 1
          ? (first.t === "report" ? `New scouting report: ${first.r.name || "2027 NHL Draft"}` : `New on Puck Bunker: ${first.a.title || "article"}`)
          : `${items.length} new reports and articles on Puck Bunker`;
        const body = `Fresh from the bunker:\n\n${lines.join("\n")}\n\nSee everything at [puckbunker.com](${SITE}/scouting-reports.html).`;
        await sendEmail(subject, body);
        await logUpsert(items.map(it => it.t === "report" ? { kind: "report", ref: String(it.r.id), payload: { mode } } : { kind: "article", ref: String(it.a.slug), payload: { mode } }));
        result.content = `${mode === "send" ? "sent" : "drafted"} email about ${items.length} item(s)`;
      }
    }

    // ---------- 2. monthly board update ----------
    const board = await sb("puckbunker_draft_board?select=rank,name,position,grade&order=rank.asc&limit=32");
    const ranks = (board || []).map(b => tidyName(b.name));
    const cur = hash(ranks);
    const sent = entry("board_sent", "last");
    const seen = entry("board_seen", "current");

    if (!ranks.length) {
      result.board = "board is empty, skipped";
    } else if (!sent) {
      await logUpsert([{ kind: "board_sent", ref: "last", payload: { ranks, mode: "baseline" } }, { kind: "board_seen", ref: "current", payload: { hash: cur } }]);
      result.board = "first run: remembered the current board, sent nothing";
    } else if (hash(sent.payload.ranks || []) === cur) {
      result.board = "no change since the last board email";
      if (!seen || seen.payload.hash !== cur) await logUpsert([{ kind: "board_seen", ref: "current", payload: { hash: cur } }]);
    } else if (!seen || seen.payload.hash !== cur) {
      await logUpsert([{ kind: "board_seen", ref: "current", payload: { hash: cur } }]);
      result.board = "board changed; waiting one day to make sure editing is finished";
    } else {
      const days = (Date.now() - new Date(sent.sent_at).getTime()) / 864e5;
      if (days < BOARD_MIN_DAYS) {
        result.board = `board changed, but the last board email was only ${Math.floor(days)} days ago; waiting`;
      } else {
        const prev = sent.payload.ranks || [];
        const move = (name, i) => { const p = prev.indexOf(name); return p < 0 ? null : p - i; };
        const top = ranks.slice(0, 10).map((n, i) => {
          const m = move(n, i);
          const tag = m === null ? " 🆕" : m > 0 ? ` ▲${m}` : m < 0 ? ` ▼${-m}` : "";
          const g = board[i].grade ? ` (${board[i].grade})` : "";
          return `${i + 1}. **${n}**${board[i].position ? " " + board[i].position : ""}${g}${tag}`;
        });
        const risers = ranks.map((n, i) => ({ n, m: move(n, i) })).filter(x => x.m !== null && x.m >= 3).sort((a, b) => b.m - a.m).slice(0, 5);
        const fallers = ranks.map((n, i) => ({ n, m: move(n, i) })).filter(x => x.m !== null && x.m <= -3).sort((a, b) => a.m - b.m).slice(0, 5);
        const fresh = ranks.filter(n => prev.indexOf(n) < 0).slice(0, 8);
        let body = `The Puck Bunker 2027 NHL Draft board has been updated.\n\n## The top 10\n\n${top.join("\n")}\n`;
        if (risers.length) body += `\n## Biggest risers\n\n${risers.map(x => `- ${x.n} ▲${x.m}`).join("\n")}\n`;
        if (fallers.length) body += `\n## Biggest fallers\n\n${fallers.map(x => `- ${x.n} ▼${-x.m}`).join("\n")}\n`;
        if (fresh.length) body += `\n## New to the top 32\n\n${fresh.map(n => `- ${n}`).join("\n")}\n`;
        body += `\nSee the full top 32, with grades and scouting reports, at [puckbunker.com](${SITE}/). Compare us with the scouts on [Rankings Compare](${SITE}/rankings-compare.html), or [build your own board](${SITE}/build-your-board.html).`;
        await sendEmail(`Puck Bunker 2027 NHL Draft board: ${torontoMonthYear()}`, body);
        await logUpsert([{ kind: "board_sent", ref: "last", payload: { ranks, mode } }]);
        result.board = `${mode === "send" ? "sent" : "drafted"} the board update`;
      }
    }
    return json(res, 200, result);
  } catch (e) {
    console.error("send-updates failed:", e);
    return json(res, 500, Object.assign(result, { error: String(e.message || e) }));
  }
};
