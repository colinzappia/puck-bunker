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

// Inline pilot keeps videos out of the public site and permanent object storage.
// Only the site server knows the Runpod credential. Bind each job to its admin.
const {createHmac,timingSafeEqual} = require("node:crypto");
function serverlessReady() {
  return process.env.STUDIO_SERVERLESS === "1" &&
    /^[a-z0-9]{8,32}$/.test(process.env.RUNPOD_ENDPOINT_ID || "") && !!process.env.RUNPOD_API_KEY;
}
async function queueAction(body,user,res) {
  if (!serverlessReady()) return send(res,503,{error:"Processing paused."});
  const endpoint=process.env.RUNPOD_ENDPOINT_ID, key=process.env.RUNPOD_API_KEY;
  const sign=id=>createHmac("sha256",key).update(JSON.stringify([endpoint,user.id,id])).digest("hex");
  const start=body.mode==="queue_start";
  let path, payload;
  if(start) {
    const colour=body.colour===undefined?'white':body.colour;
    const black=colour==='black' && process.env.STUDIO_SERVERLESS_BLACK_GOLD==='1' && /^[0-9]{2}$/.test(body.number);
    if(colour!=='white' && !black && !(colour==='maroon' && process.env.STUDIO_SERVERLESS_MAROON==='1' && /^[0689]$/.test(body.number)))
      return send(res,400,{error:"Unsupported jersey colour or number."});
    if(!/^[0-9]{1,2}$/.test(body.number) || typeof body.number!=="string" ||
       typeof body.video!=="string" || body.video.length>4000000 || !/^[A-Za-z0-9+/]+={0,2}$/.test(body.video) ||
       Buffer.from(body.video.slice(0,16),"base64").toString("ascii",4,8)!=="ftyp")
      return send(res,400,{error:"Choose an MP4 under 3 MB and a supported jersey number."});
    path="run";
    payload=JSON.stringify({input:{colour,number:body.number,video:body.video,reel:body.reel===true},
      policy:{executionTimeout:180000,ttl:600000}});
  } else {
    if(typeof body.job!=="string" || !/^[a-zA-Z0-9_-]{8,120}\.[a-f0-9]{64}$/.test(body.job))
      return send(res,403,{error:"Unknown job."});
    const [id,mac]=body.job.split(".");
    if(!timingSafeEqual(Buffer.from(mac,"hex"),Buffer.from(sign(id),"hex")))
      return send(res,403,{error:"Unknown job."});
    path=(body.mode==="queue_status"?"status/":"cancel/")+id;
  }
  const response=await fetch("https://api.runpod.ai/v2/"+endpoint+"/"+path,{
    method:body.mode==="queue_status"?"GET":"POST",redirect:"error",
    headers:{Authorization:"Bearer "+key,"Content-Type":"application/json"},body:payload,
    signal:AbortSignal.timeout(25000)});
  if(!response.ok)return send(res,502,{error:"Worker request failed."});
  const r=await response.json();
  if(start){
    if(!/^[a-zA-Z0-9_-]{8,120}$/.test(r.id))return send(res,502,{error:"Invalid job."});
    return send(res,202,{job:r.id+"."+sign(r.id)});
  }
  const data={status:r.status};
  if(r.status==="COMPLETED"){
    if(!Array.isArray(r.output?.analysis?.points))return send(res,502,{error:"Missing analysis."});
    data.analysis=r.output.analysis;
    data.seconds=r.output.seconds;
    if(typeof r.output.reel==="string")data.reel=r.output.reel;
  }
  return send(res,200,data);
}

module.exports = async (req, res) => {
  if (req.method !== "POST") return send(res, 405, { error: "POST only." });
  try {
    const user = await checkUser(req);
    if (!user) return send(res, 401, { error: "Please log in again." });
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
    const queued=["queue_start","queue_status","queue_cancel"].includes(body.mode);
    if (queued || body.mode === "engine_access" || body.mode === "evidence_report" ||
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
      if (queued) return await queueAction(body,user,res);
      const drafts = process.env.STUDIO_BETA_DRAFTS === "1" && !!process.env.ANTHROPIC_API_KEY;
      // Existing review encrypted with the original video's Studio digest.
      if (body.mode === "engine_access") return send(res,200,{admin:true,drafts,serverless:serverlessReady(),
        blackGold:serverlessReady() && process.env.STUDIO_SERVERLESS_BLACK_GOLD==="1",
        maroon:serverlessReady() && process.env.STUDIO_SERVERLESS_MAROON==="1",
        dedicatedWorker:process.env.STUDIO_DEDICATED_WORKER === "1",
        archive:{bytes:849367349,number:"12",sealed:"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"}});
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
            ". Sample counts measure tracking support only. Restrict qualitative observations to the supplied interval. Cite visible actions with frame labels and flag uncertainty. Normalized coordinates describe screen positions. Camera motion affects them. Never infer possession, speed, gap distance or a complete shift from tracking. Leave uncertain stick or puck actions ungraded.\n" : "") +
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
