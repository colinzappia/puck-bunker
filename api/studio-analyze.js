// Vercel Serverless Function: the AI helper behind the Puck Bunker Scouting Studio (studio.html).
//
// The studio runs in the browser and keeps the game video on your own computer. When you press
// "Suggest observation" or "Draft summary" it sends this function a few still frames (or just your
// notes) and gets back a draft write-up that you then review, edit and approve.
//
// SECURITY
//  - Only a logged-in Puck Bunker user can call this (the same login as the admin page). The login
//    token is checked with Supabase before anything else happens, so strangers can't spend your
//    Anthropic credit.
//  - Your Anthropic API key lives only in Vercel (Settings -> Environment Variables ->
//    ANTHROPIC_API_KEY). It is never sent to the browser. Never paste it in chat.
//  - Optional: set STUDIO_ALLOWED_EMAILS (comma-separated) to limit it to specific logins.
//  - Optional: set STUDIO_MODEL to change the model (default below).
//
// URL: https://www.puckbunker.com/api/studio-analyze   (POST only)

const SUPABASE_URL = "https://bwexpvzstgkllkjaitzy.supabase.co";
const SUPABASE_KEY = "sb_publishable_AqjW7wYPhZ6OTpM1W-jVew_1L18nkZE";
const DEFAULT_MODEL = "claude-sonnet-5-5";
const MAX_FRAMES = 6;
const MAX_BODY_CHARS = 3600000;

const SCOUT_RULES = `You are an assistant to an experienced hockey scout who publishes NHL draft scouting reports (Puck Bunker).
You draft observations for the scout to review. The scout approves, edits or rejects everything you write.

Rules you must follow:
- Describe only what is visible in the frames or stated in the scout's notes. Never invent plays, events, statistics or measurements.
- The footage is usually a high, panning arena camera, so players are small and often blurred. Say plainly when something cannot be judged from the frames.
- A circle on a frame marks the player the scout is following. If you cannot tell that the circled skater is the player (number not visible, blurred, partly hidden), say so and lower your confidence. Do not guess a jersey number.
- Do not give numerical grades, scores, speeds, distances, angles, stride counts or gap measurements. If asked about them, list them under cannot_assess.
- Do not judge hockey IQ, compete level or projection from a few seconds of footage. Describe the behaviour and say what more footage would be needed.
- Write like a scout: concrete, plain, what he does, why it matters, how it translates. No hype, no clickbait.
- Reply with one JSON object only, no other text.`;

function send(res, status, obj) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(obj));
}

function extractJSON(text) {
  if (!text) return null;
  const start = text.indexOf("{");
  const end = text.lastIndexOf("}");
  if (start < 0 || end <= start) return null;
  try { return JSON.parse(text.slice(start, end + 1)); } catch (e) { return null; }
}

function clean(s, n) { return String(s == null ? "" : s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "").slice(0, n || 500); }

async function checkUser(req) {
  const h = (req.headers && (req.headers.authorization || req.headers.Authorization)) || "";
  const token = h.startsWith("Bearer ") ? h.slice(7).trim() : "";
  if (!token) return null;
  const r = await fetch(SUPABASE_URL + "/auth/v1/user", { headers: { apikey: SUPABASE_KEY, Authorization: "Bearer " + token } });
  if (!r.ok) return null;
  const u = await r.json();
  if (!u || !u.id) return null;
  const allow = (process.env.STUDIO_ALLOWED_EMAILS || "").split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);
  if (allow.length && !allow.includes(String(u.email || "").toLowerCase())) return null;
  return u;
}

function playerLine(p) {
  p = p || {};
  const bits = [];
  if (p.name) bits.push(clean(p.name, 80));
  if (p.number) bits.push("#" + clean(p.number, 4));
  if (p.team) bits.push(clean(p.team, 80));
  if (p.colour) bits.push("wearing " + clean(p.colour, 20));
  if (p.position) bits.push(clean(p.position, 30));
  return bits.join(", ") || "the player the scout is following";
}

async function callClaude(content, maxTokens) {
  const key = process.env.ANTHROPIC_API_KEY;
  const r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01" },
    body: JSON.stringify({
      model: process.env.STUDIO_MODEL || DEFAULT_MODEL,
      max_tokens: maxTokens,
      system: SCOUT_RULES,
      messages: [{ role: "user", content }],
    }),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = (data && data.error && data.error.message) || ("Anthropic API error " + r.status);
    const err = new Error(msg); err.status = r.status; throw err;
  }
  const text = (data.content || []).filter((b) => b.type === "text").map((b) => b.text).join("\n");
  return { text, usage: data.usage || null };
}

module.exports = async (req, res) => {
  if (req.method !== "POST") return send(res, 405, { error: "POST only." });
  try {
    const user = await checkUser(req);
    if (!user) return send(res, 401, { error: "Please log in again." });
    if (!process.env.ANTHROPIC_API_KEY) {
      return send(res, 503, { error: "AI is not switched on yet. Add ANTHROPIC_API_KEY in Vercel (Settings > Environment Variables) and redeploy." });
    }
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
    if (JSON.stringify(body).length > MAX_BODY_CHARS) return send(res, 413, { error: "Too much image data. Try fewer frames." });

    if (body.mode === "moment") {
      const frames = Array.isArray(body.frames) ? body.frames.slice(0, MAX_FRAMES) : [];
      if (!frames.length) return send(res, 400, { error: "No frames supplied." });
      const ctx = body.context || {};
      const content = [];
      content.push({
        type: "text",
        text:
          "Player the scout is following: " + playerLine(body.player) + ".\n" +
          "Clip: " + clean(ctx.clip, 120) + " (period time shown in the file name if present).\n" +
          "Moment: " + clean(ctx.start, 10) + "s to " + clean(ctx.end, 10) + "s in the clip.\n" +
          "Scout's category for this moment: " + clean(ctx.category, 60) + ". Scout's tag: " + clean(ctx.tag, 30) + ".\n" +
          "Scout's own note (may be empty): " + clean(ctx.note, 800) + "\n\n" +
          "The frames below run in order. A gold circle marks the skater the scout is following. Some frames are close-up crops of that skater.",
      });
      frames.forEach((f, i) => {
        const data = String(f && f.img || "").replace(/^data:image\/jpeg;base64,/, "");
        if (!data || data.length < 100) return;
        content.push({ type: "text", text: "Frame " + (i + 1) + (f.label ? " (" + clean(f.label, 60) + ")" : "") + ":" });
        content.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data } });
      });
      content.push({
        type: "text",
        text:
          "Write a draft observation as one JSON object with exactly these keys:\n" +
          '{"identity_check": "can you see the number / is the circled skater clearly the player? one sentence",' +
          ' "what_he_does": "2-3 sentences, only what is visible",' +
          ' "why_it_matters": "1-2 sentences",' +
          ' "translation": "1 sentence on how it may translate, or say it cannot be judged from this sample",' +
          ' "development_focus": "1 sentence, or empty string",' +
          ' "confidence": "high | medium | low (how well the footage supports this)",' +
          ' "cannot_assess": ["things the scout may expect but that cannot be judged from these frames"]}',
      });
      const out = await callClaude(content, 900);
      const result = extractJSON(out.text);
      if (!result) return send(res, 502, { error: "The AI reply was not in the expected format. Try again.", raw: clean(out.text, 600) });
      return send(res, 200, { ok: true, result, usage: out.usage });
    }

    if (body.mode === "report") {
      const moments = Array.isArray(body.moments) ? body.moments.slice(0, 80) : [];
      if (!moments.length) return send(res, 400, { error: "No approved moments to summarize." });
      const lines = moments.map((m, i) =>
        (i + 1) + ". [" + clean(m.tag, 12) + " | " + clean(m.category, 40) + " | clip " + clean(m.clip, 60) + " @ " + clean(m.at, 12) + "] " + clean(m.text, 700));
      const content = [{
        type: "text",
        text:
          "Player: " + playerLine(body.player) + ".\n" +
          "Footage scope: " + clean(body.scope, 300) + "\n\n" +
          "The scout has approved these observations (each is tied to a clip and time):\n" + lines.join("\n") + "\n\n" +
          "Using ONLY these observations, draft a summary as one JSON object with exactly these keys:\n" +
          '{"summary": "3-5 sentences, scout voice, only what the observations support",' +
          ' "strengths": ["short bullets, each tied to an observation number like (obs 2)"],' +
          ' "concerns": ["short bullets, each tied to an observation number"],' +
          ' "needs_more_footage": ["things that cannot be concluded from this sample"],' +
          ' "sample_warning": "one sentence about how small or limited this sample is"}',
      }];
      const out = await callClaude(content, 1200);
      const result = extractJSON(out.text);
      if (!result) return send(res, 502, { error: "The AI reply was not in the expected format. Try again.", raw: clean(out.text, 600) });
      return send(res, 200, { ok: true, result, usage: out.usage });
    }

    return send(res, 400, { error: "Unknown mode." });
  } catch (e) {
    console.error("studio-analyze failed:", e);
    return send(res, e.status && e.status < 600 ? 502 : 500, { error: String(e.message || e).slice(0, 300) });
  }
};
