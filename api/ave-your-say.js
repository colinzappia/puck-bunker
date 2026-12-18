// Vercel Serverless Function: "Send my report to the Bunker" (the Have Your Say section).
//
// A fan writes a short game report on a player and presses the button. This emails it to the
// Bunker inbox through Resend. Nothing is stored and nothing is ever shown on the website.
//
// Env vars (Vercel -> Project -> Settings -> Environment Variables):
//   RESEND_API_KEY   (required)  your Resend API key
//   HYS_TO           (optional)  who receives the reports, comma-separated. Default: puckbunker@gmail.com
//   HYS_FROM         (optional)  the "from" address. Default: Puck Bunker <onboarding@resend.dev>
//                                (Resend's test sender; it can only deliver to the email you signed up to Resend with.
//                                 To use your own address, verify puckbunker.com in Resend and set this.)
//
// Spam protection (cheap, no sign-ups): a hidden trap field, a minimum time on the page, length limits,
// and a per-visitor limit of a few sends per hour (best effort).
//
// URL: https://www.puckbunker.com/api/have-your-say   (POST only)

const MAX_TEXT = 900;
const RATE_MAX = 4, RATE_WINDOW_MS = 60 * 60 * 1000;
const hits = new Map(); // ip -> [timestamps]; resets when the function instance recycles

function send(res, status, obj) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(obj));
}
const clean = (s, n) => String(s == null ? "" : s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "").trim().slice(0, n);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

module.exports = async (req, res) => {
  if (req.method !== "POST") return send(res, 405, { error: "POST only." });
  try {
    const key = process.env.RESEND_API_KEY;
    if (!key) return send(res, 503, { error: "Sending is not switched on yet. Please try again later." });

    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});

    // trap field: real people never fill it. Pretend success so bots don't learn anything.
    if (body.website) return send(res, 200, { ok: true });
    if (Number(body.elapsed) < 4000) return send(res, 429, { error: "That was quick! Take a moment to write your report, then try again." });

    const text = clean(body.text, MAX_TEXT);
    if (text.length < 20) return send(res, 400, { error: "Please write a little more first." });
    const player = clean(body.player, 80) || "(unknown player)";
    const handle = clean(body.handle, 40) || "(no name given)";
    const grade = clean(body.grade, 3);
    const email = clean(body.email, 120);
    const emailOk = /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) ? email : "";
    const page = clean(body.page, 200);

    const ip = String((req.headers && (req.headers["x-forwarded-for"] || req.headers["x-real-ip"])) || "unknown").split(",")[0].trim();
    const now = Date.now();
    const recent = (hits.get(ip) || []).filter((t) => now - t < RATE_WINDOW_MS);
    if (recent.length >= RATE_MAX) return send(res, 429, { error: "You've sent a few already. Please try again later." });
    recent.push(now); hits.set(ip, recent);
    if (hits.size > 5000) hits.clear();

    const to = (process.env.HYS_TO || "puckbunker@gmail.com").split(",").map((s) => s.trim()).filter(Boolean);
    const from = process.env.HYS_FROM || "Puck Bunker <onboarding@resend.dev>";
    const subject = `Have Your Say: ${player} — ${handle}${grade ? " (" + grade + ")" : ""}`.replace(/\s+/g, " ");
    const plain =
      `New "Have Your Say" report\n\nPlayer: ${player}\nFrom: ${handle}\nGrade: ${grade || "(none)"}\nReply-to email: ${emailOk || "(not given)"}\nPage: ${page ? "https://www.puckbunker.com" + page : "(unknown)"}\n\n---\n${text}\n---\n\n` +
      `Not published anywhere. Ask the fan before using it.`;
    const html =
      `<div style="font-family:Arial,sans-serif;max-width:620px"><h2 style="margin:0 0 8px">Have Your Say: ${esc(player)}</h2>` +
      `<p style="margin:0 0 4px"><b>From:</b> ${esc(handle)}</p><p style="margin:0 0 4px"><b>Grade:</b> ${esc(grade || "(none)")}</p>` +
      `<p style="margin:0 0 4px"><b>Reply-to email:</b> ${esc(emailOk || "(not given)")}</p>` +
      (page ? `<p style="margin:0 0 12px"><b>Page:</b> <a href="https://www.puckbunker.com${esc(page)}">https://www.puckbunker.com${esc(page)}</a></p>` : "") +
      `<blockquote style="margin:0;padding:12px 14px;border-left:4px solid #DEAE6A;background:#f6f4ef;white-space:pre-wrap">${esc(text)}</blockquote>` +
      `<p style="color:#777;font-size:12px">Not published anywhere. Ask the fan before using it.</p></div>`;

    const payload = { from, to, subject, text: plain, html };
    if (emailOk) payload.reply_to = emailOk;
    const r = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!r.ok) {
      const t = (await r.text()).slice(0, 300);
      console.error("Resend failed:", r.status, t);
      return send(res, 502, { error: "We couldn't send that right now. Download your report and try again later." });
    }
    return send(res, 200, { ok: true });
  } catch (e) {
    console.error("have-your-say failed:", e);
    return send(res, 500, { error: "Something went wrong. Please try again." });
  }
};
