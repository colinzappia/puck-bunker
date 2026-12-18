/* Puck Bunker — "Have Your Say".
   Shows the scouts' reports on a player next to a box where fans write their own game report,
   then lets them download it as a branded graphic or PDF, or send it to the Bunker.
   Fan text is NEVER shown on the website. It only goes into the fan's own download, or into an email to the Bunker.

   Mount point (written by the report / player page templates):
     <div id="hys" data-player="Name" data-meta="F · Team" data-slug="player-slug" data-video="https://..."></div>
     <script type="application/json" id="hys-data">[{"scout":"Colin","grade":"A-","excerpt":"..."}]</script>
*/
(function () {
  var mount = document.getElementById('hys');
  if (!mount) return;
  var data = [];
  try { data = JSON.parse((document.getElementById('hys-data') || {}).textContent || '[]'); } catch (e) { data = []; }
  var P = {
    name: mount.getAttribute('data-player') || 'Prospect',
    meta: mount.getAttribute('data-meta') || '',
    slug: mount.getAttribute('data-slug') || '',
    video: mount.getAttribute('data-video') || ''
  };
  var MAXLEN = 900, loadedAt = Date.now();
  var GRADES = ['', 'A+', 'A', 'A-', 'B+', 'B', 'B-', 'C+', 'C', 'C-', 'D'];
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  var css = document.createElement('style');
  css.textContent =
    '.hys{margin:40px 0 10px;border:1px solid #AA8753;background:#121314;padding:22px 20px 24px}' +
    '.hys h2{font-family:"Big Shoulders Stencil Display",sans-serif;text-transform:uppercase;font-size:clamp(28px,5vw,40px);line-height:1;color:#F2F2EF}' +
    '.hys h2 span{color:#DEAE6A}' +
    '.hys .hys-sub{color:#9A9C9F;font-size:14px;margin:8px 0 18px}' +
    '.hys .hys-sub a{color:#DEAE6A}' +
    '.hys-cols{display:grid;grid-template-columns:1fr 1fr;gap:16px}' +
    '@media(max-width:760px){.hys-cols{grid-template-columns:1fr}}' +
    '.hys-col{background:#17181A;border:1px solid #33363A;padding:16px}' +
    '.hys-col.fan{border-color:#DEAE6A}' +
    '.hys-lab{font-family:"JetBrains Mono",monospace;font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:#DEAE6A;margin-bottom:12px}' +
    '.hys-scout{margin-bottom:14px;padding-bottom:14px;border-bottom:1px solid #28292C}.hys-scout:last-child{border:0;margin:0;padding:0}' +
    '.hys-by{font-family:"JetBrains Mono",monospace;font-size:11px;letter-spacing:.08em;color:#CFD1D4;text-transform:uppercase;margin-bottom:6px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}' +
    '.hys-g{background:#DEAE6A;color:#1c1608;font-weight:800;padding:0 7px}' +
    '.hys-ex{color:#B2B4B7;font-size:14px;line-height:1.55;white-space:pre-wrap}' +
    '.hys-f{margin-bottom:10px}.hys-f label{display:block;font-family:"JetBrains Mono",monospace;font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:#8B8D90;margin-bottom:4px}' +
    '.hys-f input,.hys-f select,.hys-f textarea{width:100%;background:#0B0C0D;border:1px solid #33363A;color:#F2F2EF;padding:9px 10px;font:inherit;font-size:14px;border-radius:2px}' +
    '.hys-f input:focus,.hys-f select:focus,.hys-f textarea:focus{outline:none;border-color:#DEAE6A}' +
    '.hys-f textarea{min-height:190px;resize:vertical;line-height:1.5}' +
    '.hys-2{display:grid;grid-template-columns:1fr 110px;gap:8px}' +
    '.hys-cnt{font-family:"JetBrains Mono",monospace;font-size:11px;color:#8B8D90;text-align:right;margin-top:3px}' +
    '.hys-row{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}' +
    '.hys-b{background:#1D1F21;border:1px solid #33363A;color:#F2F2EF;padding:10px 14px;font:inherit;font-size:14px;font-weight:600;cursor:pointer;border-radius:2px}' +
    '.hys-b:hover{border-color:#DEAE6A;color:#DEAE6A}.hys-b.p{background:#DEAE6A;border-color:#DEAE6A;color:#1c1608}.hys-b.p:hover{background:#ecc080;color:#1c1608}.hys-b:disabled{opacity:.5;cursor:wait}' +
    '.hys-note{font-size:12px;color:#8B8D90;margin-top:10px;line-height:1.5}' +
    '.hys-msg{margin-top:10px;font-size:13px;min-height:18px}.hys-msg.ok{color:#7FB08A}.hys-msg.bad{color:#C1684A}' +
    '.hys-hp{position:absolute;left:-9999px;width:1px;height:1px;opacity:0}' +
    '.hys-prev{margin-top:14px;display:none}.hys-prev img{width:100%;max-width:420px;border:1px solid #33363A;display:block}';
  document.head.appendChild(css);

  var scoutsHtml = data.length ? data.map(function (s) {
    return '<div class="hys-scout"><div class="hys-by"><span>Scouted by ' + esc(s.scout || 'the Bunker') + '</span>' + (s.grade ? '<span class="hys-g">' + esc(s.grade) + '</span>' : '') + '</div><div class="hys-ex">' + esc(s.excerpt || '') + '</div></div>';
  }).join('') : '<div class="hys-ex">No scouting notes filed yet.</div>';

  mount.innerHTML =
    '<div class="hys">' +
    '<h2>Have <span>your say</span></h2>' +
    '<div class="hys-sub">Watch the game video' + (P.video ? ' (<a href="' + esc(P.video) + '" target="_blank" rel="noopener">here</a>)' : '') + ', then write your own report on ' + esc(P.name) + '. Download it with ours next to it and post it anywhere.</div>' +
    '<div class="hys-cols">' +
      '<div class="hys-col"><div class="hys-lab">What the Bunker says</div>' + scoutsHtml + '</div>' +
      '<div class="hys-col fan"><div class="hys-lab">What the fans say</div>' +
        '<div class="hys-2"><div class="hys-f"><label for="hysH">Your name / handle</label><input id="hysH" maxlength="40" placeholder="@yourhandle"></div>' +
        '<div class="hys-f"><label for="hysG">Your grade</label><select id="hysG">' + GRADES.map(function (g) { return '<option value="' + g + '">' + (g || '—') + '</option>'; }).join('') + '</select></div></div>' +
        '<div class="hys-f"><label for="hysT">Your game report</label><textarea id="hysT" maxlength="' + MAXLEN + '" placeholder="What did you see? What does he do well? What worries you?"></textarea><div class="hys-cnt"><span id="hysN">0</span> / ' + MAXLEN + '</div></div>' +
      '</div>' +
    '</div>' +
    '<div class="hys-row"><button class="hys-b p" id="hysPng">Download graphic</button><button class="hys-b" id="hysPdf">Download PDF</button><button class="hys-b" id="hysShare" style="display:none">Share…</button><button class="hys-b" id="hysCap">Copy caption + link</button></div>' +
    '<div class="hys-prev" id="hysPrev"><img id="hysImg" alt="Your report graphic"></div>' +
    '<div class="hys-note">Your report stays on your device and in your download. It is <b>not</b> posted on Puck Bunker.</div>' +
    '<div style="margin-top:18px;padding-top:16px;border-top:1px solid #28292C">' +
      '<div class="hys-lab" style="margin-bottom:8px">Want the Bunker to read it?</div>' +
      '<div class="hys-f"><label for="hysE">Your email (optional, so we can reply)</label><input id="hysE" type="email" maxlength="120" placeholder="you@example.com"></div>' +
      '<input class="hys-hp" id="hysW" tabindex="-1" autocomplete="off" aria-hidden="true">' +
      '<button class="hys-b" id="hysSend">Send my report to the Bunker</button>' +
      '<div class="hys-note">This emails your report to the Bunker team. We will not publish it without asking you first.</div>' +
    '</div>' +
    '<div class="hys-msg" id="hysMsg" role="status"></div>' +
    '</div>';

  var $ = function (id) { return document.getElementById(id); };
  $('hysT').addEventListener('input', function () { $('hysN').textContent = $('hysT').value.length; });
  function say(t, cls) { var m = $('hysMsg'); m.textContent = t; m.className = 'hys-msg ' + (cls || ''); }
  function fan() { return { handle: $('hysH').value.trim().slice(0, 40), grade: $('hysG').value, text: $('hysT').value.trim().slice(0, MAXLEN) }; }

  /* ---------- graphic ---------- */
  var W = 1080, H = 1350;
  function wrap(ctx, text, maxW) {
    var out = [];
    String(text).split(/\n/).forEach(function (para) {
      if (!para.trim()) { out.push(''); return; }
      var line = '';
      para.split(/\s+/).forEach(function (w) {
        // break very long unbroken strings
        while (ctx.measureText(w).width > maxW) { var k = w.length - 1; while (k > 1 && ctx.measureText(w.slice(0, k)).width > maxW) k--; if (line) { out.push(line); line = ''; } out.push(w.slice(0, k)); w = w.slice(k); }
        var t = line ? line + ' ' + w : w;
        if (ctx.measureText(t).width > maxW && line) { out.push(line); line = w; } else line = t;
      });
      if (line) out.push(line);
    });
    return out;
  }
  function fitBlocks(ctx, blocks, maxW, maxH, font, sizes) {
    // blocks: [{head, text}] -> pick the largest size where everything fits
    for (var i = 0; i < sizes.length; i++) {
      var sz = sizes[i], lh = Math.round(sz * 1.38), total = 0, laid = [];
      ctx.font = '500 ' + sz + 'px ' + font;
      blocks.forEach(function (b) { var lines = wrap(ctx, b.text, maxW); laid.push({ head: b.head, tag: b.tag, lines: lines }); total += (b.head ? 44 : 0) + lines.length * lh + 26; });
      if (total <= maxH || i === sizes.length - 1) return { size: sz, lh: lh, laid: laid, total: total, fits: total <= maxH };
    }
  }
  function loadLogo() { return new Promise(function (res) { var im = new Image(); im.onload = function () { res(im); }; im.onerror = function () { res(null); }; im.src = '/puck-bunker-logo.png'; }); }
  async function makeCanvas() {
    try { await Promise.all([document.fonts.load('800 60px "Big Shoulders Stencil Display"'), document.fonts.load('500 24px Archivo'), document.fonts.load('700 20px "JetBrains Mono"')]); } catch (e) {}
    var f = fan(), logo = await loadLogo();
    var cv = document.createElement('canvas'); cv.width = W; cv.height = H; var x = cv.getContext('2d');
    var STENCIL = '"Big Shoulders Stencil Display", Impact, sans-serif', BODY = 'Archivo, Arial, sans-serif', MONO = '"JetBrains Mono", monospace';
    x.fillStyle = '#0B0C0D'; x.fillRect(0, 0, W, H);
    var g = x.createRadialGradient(W * .8, 0, 10, W * .8, 0, 700); g.addColorStop(0, 'rgba(222,174,106,.14)'); g.addColorStop(1, 'rgba(222,174,106,0)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    x.strokeStyle = '#AA8753'; x.lineWidth = 3; x.strokeRect(24, 24, W - 48, H - 48);
    // header
    if (logo) x.drawImage(logo, 60, 56, 130, 130);
    x.textBaseline = 'alphabetic'; x.fillStyle = '#DEAE6A'; x.font = '700 22px ' + MONO; x.fillText('PUCK BUNKER  ·  HAVE YOUR SAY', 214, 96);
    x.fillStyle = '#F2F2EF'; x.font = '800 84px ' + STENCIL; var nm = P.name.toUpperCase(); var sz = 84; while (x.measureText(nm).width > W - 280 && sz > 40) { sz -= 4; x.font = '800 ' + sz + 'px ' + STENCIL; }
    x.fillText(nm, 214, 96 + 16 + sz * 0.82);
    if (P.meta) { x.fillStyle = '#DEAE6A'; x.font = '700 24px ' + MONO; x.fillText(P.meta.toUpperCase().slice(0, 60), 214, 96 + 16 + sz * 0.82 + 40); }
    x.fillStyle = '#DEAE6A'; x.fillRect(60, 226, W - 120, 4);
    // columns
    var colTop = 262, colH = H - colTop - 150, lx = 60, rx = 560, cw = 460;
    x.fillStyle = '#17181A'; x.fillRect(lx - 12, colTop - 8, cw + 24, colH + 16); x.fillRect(rx - 12, colTop - 8, cw + 24, colH + 16);
    x.strokeStyle = '#DEAE6A'; x.lineWidth = 2; x.strokeRect(rx - 12, colTop - 8, cw + 24, colH + 16);
    x.fillStyle = '#DEAE6A'; x.font = '700 22px ' + MONO; x.fillText('WHAT THE BUNKER SAYS', lx, colTop + 22); x.fillText('WHAT THE FANS SAY', rx, colTop + 22);
    var bodyTop = colTop + 58, bodyH = colH - 70;
    var lb = (data.length ? data : [{ scout: 'the Bunker', excerpt: 'No scouting notes filed yet.' }]).map(function (s) { return { head: 'SCOUTED BY ' + String(s.scout || 'the Bunker').toUpperCase() + (s.grade ? '  ·  ' + s.grade : ''), text: s.excerpt || '' }; });
    var L = fitBlocks(x, lb, cw, bodyH, BODY, [26, 24, 22, 20, 18, 16]);
    var yy = bodyTop;
    L.laid.forEach(function (b) {
      x.fillStyle = '#DEAE6A'; x.font = '700 19px ' + MONO; x.fillText(b.head, lx, yy + 18); yy += 44;
      x.fillStyle = '#D6D7D9'; x.font = '500 ' + L.size + 'px ' + BODY; b.lines.forEach(function (ln) { x.fillText(ln, lx, yy + L.size); yy += L.lh; }); yy += 26;
    });
    var fanText = f.text || 'Write your game report on the page…';
    var fhead = (f.handle ? f.handle.toUpperCase() : 'A FAN') + (f.grade ? '  ·  ' + f.grade : '');
    var R = fitBlocks(x, [{ head: fhead, text: fanText }], cw, bodyH, BODY, [32, 30, 28, 26, 24, 22, 20, 18, 16]);
    yy = bodyTop;
    R.laid.forEach(function (b) {
      x.fillStyle = '#DEAE6A'; x.font = '700 19px ' + MONO; x.fillText(b.head.slice(0, 44), rx, yy + 18); yy += 44;
      x.fillStyle = f.text ? '#F2F2EF' : '#6f7276'; x.font = '500 ' + R.size + 'px ' + BODY; b.lines.forEach(function (ln) { x.fillText(ln, rx, yy + R.size); yy += R.lh; });
    });
    // footer
    x.fillStyle = '#DEAE6A'; x.fillRect(60, H - 128, W - 120, 3);
    x.fillStyle = '#F2F2EF'; x.font = '800 44px ' + STENCIL; x.fillText('PUCKBUNKER.COM', 60, H - 70);
    x.fillStyle = '#9A9C9F'; x.font = '500 22px ' + BODY; x.fillText('Write your own report on ' + P.name + ' at puckbunker.com' + (P.slug ? '/player/' + P.slug : ''), 60, H - 36);
    if (logo) x.drawImage(logo, W - 60 - 84, H - 128 + 14, 84, 84);
    return cv;
  }
  function download(blob, name) { var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000); }
  var fname = function (ext) { return 'puck-bunker-' + (P.slug || 'report') + '-have-your-say.' + ext; };

  // minimal one-page PDF holding the graphic as a JPEG
  function pdfFromJpeg(jpeg, wPx, hPx) {
    var pw = 540, ph = Math.round(540 * hPx / wPx), enc = new TextEncoder(), parts = [], offs = [], len = 0;
    function add(b) { if (typeof b === 'string') b = enc.encode(b); parts.push(b); len += b.length; }
    function obj(n, body) { offs[n] = len; add(n + ' 0 obj\n'); add(body); add('\nendobj\n'); }
    add('%PDF-1.4\n');
    obj(1, '<< /Type /Catalog /Pages 2 0 R >>');
    obj(2, '<< /Type /Pages /Kids [3 0 R] /Count 1 >>');
    obj(3, '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ' + pw + ' ' + ph + '] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>');
    offs[4] = len; add('4 0 obj\n<< /Type /XObject /Subtype /Image /Width ' + wPx + ' /Height ' + hPx + ' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ' + jpeg.length + ' >>\nstream\n'); add(jpeg); add('\nendstream\nendobj\n');
    var content = 'q ' + pw + ' 0 0 ' + ph + ' 0 0 cm /Im0 Do Q';
    obj(5, '<< /Length ' + content.length + ' >>\nstream\n' + content + '\nendstream');
    var xref = len; add('xref\n0 6\n0000000000 65535 f \n');
    for (var i = 1; i <= 5; i++) add(('0000000000' + offs[i]).slice(-10) + ' 00000 n \n');
    add('trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n' + xref + '\n%%EOF');
    return new Blob(parts, { type: 'application/pdf' });
  }
  function needText() { if (!fan().text) { say('Write a few words first.', 'bad'); return true; } return false; }
  $('hysPng').onclick = async function () {
    if (needText()) return; say('Making your graphic…');
    try { var cv = await makeCanvas(); $('hysImg').src = cv.toDataURL('image/png'); $('hysPrev').style.display = 'block'; cv.toBlob(function (b) { download(b, fname('png')); say('Saved. Post it anywhere and tag @puckbunker.', 'ok'); }, 'image/png'); } catch (e) { say('Could not make the graphic: ' + e.message, 'bad'); }
  };
  $('hysPdf').onclick = async function () {
    if (needText()) return; say('Making your PDF…');
    try {
      var cv = await makeCanvas(); $('hysImg').src = cv.toDataURL('image/png'); $('hysPrev').style.display = 'block';
      var url = cv.toDataURL('image/jpeg', 0.92), bin = atob(url.split(',')[1]), u8 = new Uint8Array(bin.length); for (var i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      download(pdfFromJpeg(u8, W, H), fname('pdf')); say('Saved.', 'ok');
    } catch (e) { say('Could not make the PDF: ' + e.message, 'bad'); }
  };

  /* ---------- caption + share (so the logo, site and link travel with the post) ---------- */
  function pageUrl() { return 'https://www.puckbunker.com' + (P.slug ? '/player/' + P.slug : ''); }
  function caption() {
    var f = fan();
    return 'My game report on ' + P.name + (f.grade ? ' (' + f.grade + ')' : '') + '. Write yours and see what the Bunker scouts think: ' + pageUrl() + '\n\n#NHLDraft #2027NHLDraft #PuckBunker';
  }
  $('hysCap').onclick = async function () {
    try { await navigator.clipboard.writeText(caption()); say('Caption copied. Paste it with your graphic.', 'ok'); }
    catch (e) { window.prompt('Copy this caption:', caption()); }
  };
  if (navigator.share && navigator.canShare) {
    $('hysShare').style.display = '';
    $('hysShare').onclick = async function () {
      if (needText()) return; say('Getting your graphic ready…');
      try {
        var cv = await makeCanvas(), blob = await new Promise(function (r) { cv.toBlob(r, 'image/png'); });
        var file = new File([blob], fname('png'), { type: 'image/png' });
        var data = { title: P.name + ' — my game report', text: caption(), files: [file] };
        if (!navigator.canShare(data)) data = { title: data.title, text: caption(), url: pageUrl() };
        await navigator.share(data); say('', '');
      } catch (e) { if (e && e.name !== 'AbortError') say('Could not open sharing. Use Download instead.', 'bad'); else say('', ''); }
    };
  }

  /* ---------- send to the Bunker ---------- */
  $('hysSend').onclick = async function () {
    var f = fan(); if (f.text.length < 20) { say('Write a little more first (at least a couple of sentences).', 'bad'); return; }
    var email = $('hysE').value.trim(); if (email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { say('That email address does not look right.', 'bad'); return; }
    var btn = $('hysSend'); btn.disabled = true; say('Sending…');
    try {
      var r = await fetch('/api/have-your-say', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player: P.name, slug: P.slug, handle: f.handle, grade: f.grade, text: f.text, email: email, website: $('hysW').value, elapsed: Date.now() - loadedAt, page: location.pathname }) });
      var j = await r.json().catch(function () { return {}; });
      if (!r.ok) throw new Error(j.error || 'Something went wrong.');
      say('Sent to the Bunker. Thanks for weighing in!', 'ok'); btn.textContent = 'Sent ✓';
    } catch (e) { say(e.message, 'bad'); btn.disabled = false; }
  };
})();
