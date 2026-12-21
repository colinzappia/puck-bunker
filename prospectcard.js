/* Puck Bunker — Prospect Card: draws the shareable card image in the browser.
   The card's facts are read from the #prospect-card section that the server built (data-card attribute),
   so the picture always matches what is on the page. Nothing is sent anywhere. */
(function () {
  var sec = document.getElementById('prospect-card');
  if (!sec) return;
  var D; try { D = JSON.parse(sec.getAttribute('data-card')); } catch (e) { return; }
  var $ = function (id) { return document.getElementById(id); };
  var msg = function (t) { var m = $('pcMsg'); if (m) m.textContent = t || ''; };
  var W = 1080, H = 1350, HAZ = '#DEAE6A', ICE = '#F2F2EF', DIM = '#9A9C9F', PANEL = '#17181A', STEEL = '#33363A';
  var STENCIL = '"Big Shoulders Stencil Display", Impact, sans-serif', BODY = 'Archivo, Arial, sans-serif', MONO = '"JetBrains Mono", monospace';
  var NCS = { A: '1st-round projection', B: '2nd–3rd round', C: '4th–5th round', W: '6th–7th round', LV: 'Limited viewing' };

  function shortDate(iso) { var d = new Date(iso + 'T12:00:00Z'); return isNaN(d) ? '' : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }); }
  function loadLogo() { return new Promise(function (res) { var im = new Image(); im.onload = function () { res(im); }; im.onerror = function () { res(null); }; im.src = '/puck-bunker-logo.png'; }); }
  function wrap(x, text, maxW, maxLines) {
    var words = String(text).split(/\s+/), lines = [], line = '';
    for (var i = 0; i < words.length; i++) {
      var t = line ? line + ' ' + words[i] : words[i];
      if (x.measureText(t).width > maxW && line) { lines.push(line); line = words[i]; } else line = t;
    }
    if (line) lines.push(line);
    if (maxLines && lines.length > maxLines) { lines = lines.slice(0, maxLines); lines[maxLines - 1] = lines[maxLines - 1].replace(/[\s.,;:]*$/, '') + '…'; }
    return lines;
  }
  function fitText(x, text, maxW, size, min, font) { while (size > min) { x.font = font(size); if (x.measureText(text).width <= maxW) break; size -= 2; } return size; }

  async function makeCanvas() {
    try { await Promise.all([document.fonts.load('800 60px "Big Shoulders Stencil Display"'), document.fonts.load('500 24px Archivo'), document.fonts.load('700 20px "JetBrains Mono"')]); } catch (e) {}
    var cv = document.createElement('canvas'); cv.width = W; cv.height = H; var x = cv.getContext('2d');
    x.fillStyle = '#0B0C0D'; x.fillRect(0, 0, W, H);
    var g = x.createRadialGradient(W / 2, 0, 50, W / 2, 0, 900); g.addColorStop(0, 'rgba(222,174,106,.14)'); g.addColorStop(1, 'rgba(222,174,106,0)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    x.fillStyle = HAZ; x.fillRect(0, 0, W, 10);
    x.strokeStyle = STEEL; x.lineWidth = 2; x.strokeRect(24, 34, W - 48, H - 68);

    var logo = await loadLogo(), L = 64, y = 70;
    if (logo) { var lh = 84, lw = lh * logo.width / logo.height; x.drawImage(logo, L, y, lw, lh); }
    x.textAlign = 'right'; x.fillStyle = HAZ; x.font = '700 22px ' + MONO; x.fillText('PROSPECT CARD', W - L, y + 36);
    x.fillStyle = DIM; x.font = '500 20px ' + MONO; x.fillText('2027 NHL DRAFT', W - L, y + 66); x.textAlign = 'left';

    y = 200;
    var name = String(D.name || '').toUpperCase(), ns = fitText(x, name, W - 2 * L, 120, 54, function (s) { return '800 ' + s + 'px ' + STENCIL; });
    x.fillStyle = ICE; x.font = '800 ' + ns + 'px ' + STENCIL; x.fillText(name, L, y + ns * 0.85); y += ns + 6;
    if (D.meta) { x.fillStyle = HAZ; x.font = '700 26px ' + MONO; var ml = wrap(x, D.meta.toUpperCase(), W - 2 * L, 1); x.fillText(ml[0], L, y + 26); y += 56; }
    x.fillStyle = STEEL; x.fillRect(L, y, W - 2 * L, 2); y += 30;

    // tiles
    var tiles = [];
    if (D.board) tiles.push(['PUCK BUNKER BOARD', '#' + D.board, 'of our top 32']);
    if (D.grade) tiles.push([String(D.gradeLabel || 'PUCK BUNKER GRADE').toUpperCase(), D.grade, (D.reports || 1) + ' report' + ((D.reports || 1) === 1 ? '' : 's')]);
    if (D.season) tiles.push(['SEASON POINTS', D.season.g + '-' + D.season.a + '-' + D.season.p, 'G-A-P' + (D.season.through ? ' · thru ' + shortDate(D.season.through) : '')]);
    if (D.ncs) tiles.push(['NHL CENTRAL SCOUTING', D.ncs, NCS[D.ncs] || 'preliminary rating']);
    tiles = tiles.slice(0, 4);
    if (tiles.length) {
      var gap = 16, tw = (W - 2 * L - gap * (tiles.length - 1)) / tiles.length, th = 190;
      tiles.forEach(function (t, i) {
        var tx = L + i * (tw + gap);
        x.fillStyle = PANEL; x.fillRect(tx, y, tw, th); x.strokeStyle = STEEL; x.lineWidth = 2; x.strokeRect(tx, y, tw, th);
        x.fillStyle = DIM; x.font = '600 15px ' + MONO; var kl = wrap(x, t[0], tw - 24, 2); kl.forEach(function (ln, j) { x.fillText(ln, tx + 14, y + 28 + j * 20); });
        var vs = fitText(x, t[1], tw - 28, 84, 36, function (s) { return '800 ' + s + 'px ' + STENCIL; });
        x.fillStyle = ICE; x.font = '800 ' + vs + 'px ' + STENCIL; x.fillText(t[1], tx + 14, y + 128);
        if (t[2]) { x.fillStyle = DIM; x.font = '500 16px ' + BODY; x.fillText(wrap(x, t[2], tw - 24, 1)[0], tx + 14, y + th - 16); }
      });
      y += th + 36;
    }

    // ladder
    if (D.ladder && D.ladder.length) {
      x.fillStyle = HAZ; x.font = '700 20px ' + MONO; x.fillText('WHERE THE SCOUTS HAVE HIM', L, y + 16); y += 40;
      var rowH = 46, barX = 420, barW = W - L - barX - 90;
      D.ladder.slice(0, 6).forEach(function (l) {
        x.fillStyle = ICE; x.font = '600 26px ' + BODY; x.fillText(wrap(x, l.short, barX - L - 24, 1)[0], L, y + 30);
        var size = l.size || 32, frac = Math.max(0.06, 1 - (l.rank - 1) / Math.max(size, 32));
        x.fillStyle = PANEL; x.fillRect(barX, y + 8, barW, 26); x.fillStyle = HAZ; x.fillRect(barX, y + 8, barW * frac, 26);
        x.fillStyle = ICE; x.font = '800 34px ' + STENCIL; x.textAlign = 'right'; x.fillText('#' + l.rank, W - L, y + 34); x.textAlign = 'left';
        y += rowH;
      });
      y += 22;
    }

    // strengths / watch
    var footY = H - 146, PR = D.profile || {}, pillRows = [['STRENGTHS', PR.strengths || [], HAZ], ['WATCH', PR.watch || [], DIM]];
    pillRows.forEach(function (row) {
      if (!row[1].length || y > footY - 110) return;
      x.fillStyle = row[2]; x.font = '700 20px ' + MONO; x.fillText(row[0], L, y + 16); y += 40;
      var px = L;
      row[1].forEach(function (t) {
        x.font = '600 28px ' + BODY; var tw2 = x.measureText(t).width + 36;
        if (px + tw2 > W - L) { px = L; y += 58; }
        x.fillStyle = PANEL; x.fillRect(px, y, tw2, 46); x.strokeStyle = row[2]; x.lineWidth = 2; if (row[0] === 'WATCH') x.setLineDash([6, 5]); x.strokeRect(px, y, tw2, 46); x.setLineDash([]);
        x.fillStyle = ICE; x.fillText(t, px + 18, y + 33); px += tw2 + 12;
      });
      y += 72;
    });

    // footer
    x.fillStyle = HAZ; x.fillRect(L, H - 128, W - 2 * L, 3);
    var url = 'puckbunker.com/player/' + D.slug, us = fitText(x, url, W - 2 * L, 30, 18, function (s2) { return '700 ' + s2 + 'px ' + MONO; });
    x.fillStyle = ICE; x.font = '700 ' + us + 'px ' + MONO; x.fillText(url, L, H - 82);
    x.fillStyle = DIM; x.font = '500 22px ' + BODY; x.fillText('@puckbunker  ·  full scouting reports on the site', L, H - 54);
    return cv;
  }

  function download(blob, name) { var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000); }
  var fname = 'puck-bunker-' + (D.slug || 'prospect') + '-card.png';
  function caption() {
    var bits = [D.name + (D.meta ? ' (' + D.meta + ')' : '')];
    if (D.grade) bits.push((D.gradeLabel || 'Puck Bunker grade') + ': ' + D.grade);
    if (D.board) bits.push('#' + D.board + ' on the Puck Bunker board');
    return bits.join(' · ') + '\nFull reports: https://www.puckbunker.com/player/' + D.slug + ' @puckbunker';
  }
  $('pcPng').onclick = async function () {
    msg('Making your card…');
    try { var cv = await makeCanvas(); cv.toBlob(function (b) { download(b, fname); msg('Saved. Post it anywhere and tag @puckbunker.'); }, 'image/png'); } catch (e) { msg('Could not make the card: ' + e.message); }
  };
  if (navigator.share && navigator.canShare) {
    $('pcShare').style.display = '';
    $('pcShare').onclick = async function () {
      msg('Preparing…');
      try {
        var cv = await makeCanvas(), blob = await new Promise(function (r) { cv.toBlob(r, 'image/png'); });
        var data = { files: [new File([blob], fname, { type: 'image/png' })], text: caption() };
        if (!navigator.canShare(data)) data = { title: D.name, text: caption(), url: 'https://www.puckbunker.com/player/' + D.slug };
        await navigator.share(data); msg('');
      } catch (e) { msg(e && e.name === 'AbortError' ? '' : 'Could not open sharing. Use Download card instead.'); }
    };
  }
  window.__pcMake = makeCanvas;     // for testing
})();
