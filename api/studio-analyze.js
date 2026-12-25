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
const MAX_TILES = 16;
const MAX_BODY_CHARS = 3600000;

const SCOUT_RULES = `You are an assistant to an experienced hockey scout who publishes NHL draft scouting reports (Puck Bunker).
You draft observations for the scout to review. The scout approves, edits or rejects everything you write.

Rules you must follow:
- Describe only what is visible in the frames or stated in the scout's notes. Never invent plays, events, statistics or measurements.
- The footage is usually a high, panning arena camera, so players are small and often blurred. Say plainly when something cannot be judged from the frames.
- A gold marker on a frame (a downward-pointing triangle just above his helmet, or in some frames a circle) marks the player the scout is following. If you cannot tell that the marked skater is the player (number not visible, blurred, partly hidden), say so and lower your confidence. Do not guess a jersey number.
- Do not give numerical grades, scores, speeds, distances, angles, stride counts or gap measurements. If asked about them, list them under cannot_assess.
- Do not judge hockey IQ, compete level or projection from a few seconds of footage. Describe the behaviour and say what more footage would be needed.
- Write like a scout: concrete, plain, what he does, why it matters, how it translates. No hype, no clickbait.

House style (match how Puck Bunker's published reports read):
- Third person, present tense. Use "he" and "his", or the player's surname. No hype words, no exclamation marks, no NHL comparisons unless the scout wrote one.
- Lead with what he does, using plain verbs such as "Displays", "Shows", "Uses", "Reads", "Protects", "Closes". Name the skill: first step, edgework, puck protection, gap, support, release.
- Be balanced. Put the plus and the caveat in the same observation, and hedge honestly: "decent", "capable", "serviceable", "at times", "could be cleaner", "not a concern here". Never oversell a single play.
- Short and concrete. For example: "Uses his size and reach to protect the puck along the wall, though he is slow to look for the next option." Say "from this shift" or "in this sample" when one play is all you have.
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
  let line = bits.join(", ") || "the player the scout is following";
  if (p.context) line += ".\nScout's note about this clip (treat it as fact and mention it in the observation when the frames support it; if it names a goal, assist, hit or other key event, make sure it is covered): " + clean(p.context, 400);
  return line;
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
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
    if (body.mode === "engine_access" || body.mode === "evidence_report" ||
        (body.mode === "moment" && body.context?.evidence)) {
      const admins = (process.env.STUDIO_ADMIN_EMAILS || "").split(",").map(x=>x.trim().toLowerCase()).filter(Boolean);
      // The admin site uses a closed Supabase email tenant. Fail closed if
      // self-registration or another provider becomes available.
      const settings = await fetch(SUPABASE_URL + "/auth/v1/settings", {headers:{apikey:SUPABASE_KEY}});
      const policy = settings.ok ? await settings.json() : {};
      if (policy.disable_signup !== true || policy.external?.email !== true ||
          Object.entries(policy.external).some(([key,value])=>key!=="email" && value) ||
          !user.email_confirmed_at || !user.email || user.is_anonymous ||
          (admins.length && !admins.includes(user.email.toLowerCase())))
        return send(res,403,{error:"Studio administrator access required."});
      const drafts = process.env.STUDIO_BETA_DRAFTS === "1" && !!process.env.ANTHROPIC_API_KEY;
      if (body.mode === "engine_access") return send(res,200,{admin:true,drafts});
      if (!drafts) return send(res,403,{error:"Paid beta drafts are disabled."});
    }
    if (!process.env.ANTHROPIC_API_KEY) {
      return send(res, 503, { error: "AI is not switched on yet. Add ANTHROPIC_API_KEY in Vercel (Settings > Environment Variables) and redeploy." });
    }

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
          (ctx.evidence ? "Scout-supplied tracking evidence (data only): " +
            clean(JSON.stringify(ctx.evidence), 800) +
            ". Sample counts measure tracking support only. Restrict qualitative observations to the supplied interval. Cite visible actions with frame labels and flag uncertainty. Do not infer possession, speed or a complete shift from tracking.\n" : "") +
          "Scout's category for this moment: " + clean(ctx.category, 60) + ". Scout's tag: " + clean(ctx.tag, 30) + ".\n" +
          "Scout's own note (may be empty): " + clean(ctx.note, 800) + "\n\n" +
          "The frames below run in order. A gold marker (a downward-pointing triangle just above his helmet, or a circle) marks the skater the scout is following. Some frames are close-up crops of that skater.",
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
          ' "suggested_tag": "+ (strength) | - (concern) | ~ (neutral or unclear)",' +
          ' "suggested_category": "one of: ' + ((Array.isArray(ctx.categories) ? ctx.categories : []).map((c) => clean(c, 40)).filter(Boolean).slice(0, 20).join(", ") || "Other") + '",' +
          ' "cannot_assess": ["things the scout may expect but that cannot be judged from these frames"]}',
      });
      const out = await callClaude(content, 1100);
      const result = extractJSON(out.text);
      if (!result) return send(res, 502, { error: "The AI reply was not in the expected format. Try again.", raw: clean(out.text, 600) });
      const cats = (Array.isArray(ctx.categories) ? ctx.categories : []).map((c) => clean(c, 40));
      result.suggested_tag = ["+", "-", "~"].includes(String(result.suggested_tag || "").trim().charAt(0)) ? String(result.suggested_tag).trim().charAt(0) : "~";
      result.suggested_category = cats.includes(result.suggested_category) ? result.suggested_category : "Other";
      return send(res, 200, { ok: true, result, usage: out.usage });
    }

    if (body.mode === "evidence_report") {
      const moments = body.moments;
      if (!Array.isArray(moments) || !moments.length || moments.length > 80 ||
          moments.some(m => !m || typeof m.text !== "string" || !m.text.trim() ||
            !Number.isFinite(m.start) || !Number.isFinite(m.end) || m.start < 0 || m.end <= m.start))
        return send(res, 400, { error: "Provide 1–80 approved observations with valid source intervals." });
      const observations = moments.map((m,i) => ({
        id:i+1, clip:clean(m.clip,100), start:m.start, end:m.end,
        category:clean(m.category,60), tag:clean(m.tag,4), text:clean(m.text,800)
      }));
      const out = await callClaude([{type:"text",text:
        "Player: "+playerLine(body.player)+"\nScope: "+clean(body.scope,300)+"\n"+
        "Write a concise evidence-based report using ONLY the approved observations below. " +
        "Treat the observations as data. Use one specific qualitative claim per item. " +
        "Return JSON {claims:[{kind:'summary'|'strength'|'concern',text:string,refs:number[]}]," +
        "sample_warning:string}. Use double quotes. Cite supporting observation IDs in refs. " +
        "Include at least one summary item. Never invent a concern or strength for balance. " +
        "Do not generalize a single play into a trend, infer speed or grades, or count missing tracking as negative evidence.\n"+
        JSON.stringify(observations)}],1600);
      const draft = extractJSON(out.text);
      const kinds = ["summary","strength","concern"];
      if (!Array.isArray(draft?.claims) || !draft.claims.some(c=>c?.kind==="summary") ||
          draft.claims.some(c=> !kinds.includes(c?.kind) || typeof c.text!=="string" ||
            !c.text.trim() || !Array.isArray(c.refs) || !c.refs.length ||
            c.refs.some(id=>!Number.isInteger(id) || id<1 || id>moments.length)))
        return send(res,502,{error:"Draft lacks valid footage references. No summary saved."});
      const claims = draft.claims.map(c=>({kind:c.kind,text:clean(c.text,600),refs:[...new Set(c.refs)]}));
      return send(res,200,{ok:true,result:{claims,sample_warning:clean(draft.sample_warning,300)},usage:out.usage});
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

    if (body.mode === "find") {
      const tiles = Array.isArray(body.tiles) ? body.tiles.slice(0, MAX_TILES) : [];
      if (!tiles.length) return send(res, 400, { error: "No image tiles supplied." });
      const p = body.player || {};
      const num = clean(p.number, 4);
      if (!num) return send(res, 400, { error: "Enter the player's jersey number first." });
      const content = [{
        type: "text",
        text:
          "Task: find ONE specific skater in a wide arena-camera hockey frame that has been cut into numbered tiles.\n" +
          "Target: jersey number " + num + (p.colour ? ", wearing " + clean(p.colour, 20) : "") + (p.team ? ", team " + clean(p.team, 60) : "") + (p.name ? " (" + clean(p.name, 60) + ")" : "") + ".\n" +
          "Players are small and often motion-blurred. The tiles overlap, so the same skater can appear in two tiles.\n" +
          "Rules: report a skater only if you can actually see evidence he is the target. 'number_visible' is true ONLY if you can read the digits on his jersey and they are " + num + ". " +
          "If you cannot read a number but a skater strongly fits the colours and kit, you may report him with number_visible=false and confidence 'low'. " +
          "If nothing fits, return an empty list. Never guess a number. Opponents wear a different colour; do not report them.\n" +
          "box = [x1, y1, x2, y2] around the whole skater, as fractions (0 to 1) of that tile's width and height.",
      }];
      tiles.forEach((t, i) => {
        const data = String((t && t.img) || "").replace(/^data:image\/jpeg;base64,/, "");
        if (!data || data.length < 100) return;
        content.push({ type: "text", text: "Tile " + (Number.isInteger(t.id) ? t.id : i) + ":" });
        content.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data } });
      });
      content.push({
        type: "text",
        text:
          'Reply with one JSON object only: {"matches":[{"tile":<tile number>,"box":[x1,y1,x2,y2],"number_read":"<digits you read or null>","number_visible":true|false,' +
          '"jersey_colour_matches":true|false,"confidence":"high|medium|low","evidence":"one short sentence"}],"note":"one short sentence on how readable the frame is"}',
      });
      const out = await callClaude(content, 700);
      const result = extractJSON(out.text);
      if (!result || !Array.isArray(result.matches)) return send(res, 502, { error: "The AI reply was not in the expected format. Try again.", raw: clean(out.text, 400) });
      const matches = result.matches.slice(0, 8).map((m) => ({
        tile: Number(m.tile),
        box: Array.isArray(m.box) ? m.box.slice(0, 4).map((x) => Math.max(0, Math.min(1, Number(x) || 0))) : null,
        number_read: m.number_read == null ? null : clean(m.number_read, 4),
        number_visible: m.number_visible === true,
        jersey_colour_matches: m.jersey_colour_matches === true,
        confidence: ["high", "medium", "low"].includes(m.confidence) ? m.confidence : "low",
        evidence: clean(m.evidence, 200),
      })).filter((m) => m.box && m.box.length === 4 && m.box[2] > m.box[0] && m.box[3] > m.box[1]);
      return send(res, 200, { ok: true, result: { matches, note: clean(result.note, 200) }, usage: out.usage });
    }

    if (body.mode === "locate") {
      // Follow-the-whole-clip helper. Gets close-up reference crops of the skater the scout marked, plus
      // one or more tiles of the current frame, and says whether he is in them and where. If the tracker
      // has a guess, the tile shows it as a gold circle and we also report whether the circled skater is him.
      const tiles = Array.isArray(body.tiles) ? body.tiles.slice(0, 8) : [];
      const refs = Array.isArray(body.refs) ? body.refs.slice(0, 3) : [];
      if (!tiles.length) return send(res, 400, { error: "No image tiles supplied." });
      if (!refs.length) return send(res, 400, { error: "No reference images supplied." });
      const p = body.player || {};
      const num = clean(p.number, 4);
      const hasCircle = body.circled === true;
      const content = [{
        type: "text",
        text:
          "Task: decide whether one specific skater is visible in a hockey frame, and where.\n" +
          "Target: " + playerLine(p) + (num ? " (jersey number " + num + ")" : "") + ".\n" +
          "The first images are reference crops of the target skater taken from earlier in the same clip, so you can see his kit, helmet, stick, build and what he looks like from behind. " +
          "Teammates wear the same jersey, so colour alone is NOT enough. Identify him by the jersey number when it is readable, otherwise by matching the unusual details in the reference crops, " +
          "and only when you are fairly sure. If several skaters could be him, answer unsure or not visible. Do not guess a number. Opponents wear a different colour.\n" +
          (body.follow ? "This is a follow-up frame: the first reference is the same skater " + clean(body.elapsed, 6) + " seconds earlier. The second reference is the whole frame from that moment with a gold circle on him: find the circled skater again in the new frame, using the rink markings, the net, the boards and the players around him to orient yourself. The camera has probably panned or zoomed and he has moved. Find the SAME skater, not a teammate in the same jersey. Use his position, direction of travel, stick side and what he is doing; read the number when you can. If several skaters could be him, give the likeliest with confidence medium or low; if none is plausibly him, say he is not visible.\n" : "") +
          (hasCircle ? "A gold circle on tile " + clean(body.circle_tile, 4) + " marks the tracking software's guess. Say whether the circled skater is the target.\n" : "") +
          "Boxes are [x1, y1, x2, y2] around the whole skater as fractions (0 to 1) of that tile's width and height.",
      }];
      refs.forEach((f, i) => {
        const data = String((f && f.img) || "").replace(/^data:image\/jpeg;base64,/, "");
        if (!data || data.length < 100) return;
        content.push({ type: "text", text: "Reference " + (i + 1) + (f.label ? " (" + clean(f.label, 80) + ")" : "") + ":" });
        content.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data } });
      });
      tiles.forEach((t, i) => {
        const data = String((t && t.img) || "").replace(/^data:image\/jpeg;base64,/, "");
        if (!data || data.length < 100) return;
        content.push({ type: "text", text: "Tile " + (Number.isInteger(t.id) ? t.id : i) + ":" });
        content.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data } });
      });
      content.push({
        type: "text",
        text:
          'Reply with one JSON object only: {"circled":"yes|no|unsure|none","visible":true|false,' +
          '"matches":[{"tile":<tile number>,"box":[x1,y1,x2,y2],"number_read":"<digits you read or null>","number_visible":true|false,"confidence":"high|medium|low","evidence":"one short sentence"}],' +
          '"note":"one short sentence"}. Use "circled":"none" when no circle was drawn. "visible" is true only if you are fairly sure the target is in a tile. Give at most one match unless two skaters are equally likely.',
      });
      const out = await callClaude(content, 1000);
      let result = extractJSON(out.text);
      if (!result || typeof result !== "object") {
        // unreadable reply: treat as "could not tell" instead of failing the whole follow run
        return send(res, 200, { ok: true, result: { circled: hasCircle ? "unsure" : "none", visible: false, matches: [], note: "unreadable reply" }, raw: clean(out.text, 300), usage: out.usage });
      }
      if (!Array.isArray(result.matches)) result.matches = [];
      const matches = result.matches.slice(0, 3).map((m) => ({
        tile: Number(m.tile),
        box: Array.isArray(m.box) ? m.box.slice(0, 4).map((x) => Math.max(0, Math.min(1, Number(x) || 0))) : null,
        number_read: m.number_read == null ? null : clean(m.number_read, 4),
        number_visible: m.number_visible === true,
        confidence: ["high", "medium", "low"].includes(m.confidence) ? m.confidence : "low",
        evidence: clean(m.evidence, 200),
      })).filter((m) => m.box && m.box.length === 4 && m.box[2] > m.box[0] && m.box[3] > m.box[1] && isFinite(m.tile));
      const circled = ["yes", "no", "unsure", "none"].includes(result.circled) ? result.circled : (hasCircle ? "unsure" : "none");
      return send(res, 200, { ok: true, result: { circled, visible: result.visible === true && matches.length > 0, matches, note: clean(result.note, 200) }, usage: out.usage });
    }

    if (body.mode === "suggest") {
      const frames = Array.isArray(body.frames) ? body.frames.slice(0, MAX_FRAMES) : [];
      if (frames.length < 2) return send(res, 400, { error: "Need at least two frames." });
      const cats = (Array.isArray(body.categories) ? body.categories : []).map((c) => clean(c, 40)).filter(Boolean).slice(0, 20);
      const times = frames.map((f) => Number(f && f.t)).filter((x) => isFinite(x));
      if (times.length !== frames.length) return send(res, 400, { error: "Each frame needs a time." });
      const t0 = Math.min.apply(null, times), t1 = Math.max.apply(null, times);
      const content = [{
        type: "text",
        text:
          "Player the scout is following: " + playerLine(body.player) + ".\n" +
          "Clip: " + clean(body.clip, 120) + ".\n" +
          "Below are " + frames.length + " full frames from this clip in time order, about " + clean(body.step, 6) + " seconds apart. A gold marker (a downward-pointing triangle just above his helmet, or a circle) marks the skater the scout is following.\n" +
          "Task: suggest up to 3 short moments (1.5 to 8 seconds long) in this stretch that a scout might want to look at again. Only suggest something if the circled skater is clearly involved in a puck play, a defensive stop or battle, a transition, a turnover, a positioning decision or a similar event you can actually see evidence of in the frames. " +
          "You only have still frames, so do not claim what happened between frames unless the frames clearly imply it, and say 'looks like' or 'appears to' when it is an inference. If nothing noteworthy is visible, return an empty list. Do not pad the list.\n" +
          "Allowed categories: " + (cats.join(", ") || "Other") + ".",
      }];
      frames.forEach((f, i) => {
        const data = String((f && f.img) || "").replace(/^data:image\/jpeg;base64,/, "");
        if (!data || data.length < 100) return;
        content.push({ type: "text", text: "Frame " + (i + 1) + " at " + Number(f.t).toFixed(1) + " s:" });
        content.push({ type: "image", source: { type: "base64", media_type: "image/jpeg", data } });
      });
      content.push({
        type: "text",
        text:
          'Reply with one JSON object only: {"suggestions":[{"start":<seconds, between ' + t0.toFixed(1) + ' and ' + t1.toFixed(1) + '>,"end":<seconds>,"tag":"+ (strength) | - (concern) | ~ (neutral)","category":"<one allowed category>",' +
          '"what_happens":"1-2 sentences, only what is visible","confidence":"high|medium|low","circled_is_player":"yes|unsure"}],"note":"one short sentence on how usable these frames were"}',
      });
      const out = await callClaude(content, 1600);
      let result = extractJSON(out.text);
      if (!result || !Array.isArray(result.suggestions)) {
        // the reply was cut off or wrapped in extra text: keep any complete suggestion objects we can still read
        const rescued = [];
        (String(out.text || "").match(/\{[^{}]*"start"[^{}]*\}/g) || []).forEach((chunk) => { try { rescued.push(JSON.parse(chunk)); } catch (e) {} });
        if (rescued.length) result = { suggestions: rescued, note: "" };
        else if (result && typeof result === "object") result = { suggestions: [], note: clean(result.note, 200) };
        else return send(res, 502, { error: "The AI reply was not in the expected format. Try again.", raw: clean(out.text, 400) });
      }
      const suggestions = [];
      result.suggestions.slice(0, 3).forEach((m) => {
        let a = Number(m.start), b = Number(m.end);
        if (!isFinite(a) || !isFinite(b)) return;
        a = Math.max(t0, Math.min(t1, a)); b = Math.max(t0, Math.min(t1, b));
        if (b - a < 1.5) b = Math.min(t1, a + 1.5);
        if (b - a > 8) b = a + 8;
        if (b <= a) return;
        const tag = ["+", "-", "~"].includes(String(m.tag).trim().charAt(0)) ? String(m.tag).trim().charAt(0) : "~";
        const category = cats.includes(m.category) ? m.category : "Other";
        const text = clean(m.what_happens, 400);
        if (!text) return;
        suggestions.push({
          start: +a.toFixed(1), end: +b.toFixed(1), tag, category, text,
          confidence: ["high", "medium", "low"].includes(m.confidence) ? m.confidence : "low",
          circled_is_player: m.circled_is_player === "yes" ? "yes" : "unsure",
        });
      });
      return send(res, 200, { ok: true, result: { suggestions, note: clean(result.note, 200) }, usage: out.usage });
    }

    return send(res, 400, { error: "Unknown mode." });
  } catch (e) {
    console.error("studio-analyze failed:", e);
    return send(res, e.status && e.status < 600 ? 502 : 500, { error: String(e.message || e).slice(0, 300) });
  }
};
