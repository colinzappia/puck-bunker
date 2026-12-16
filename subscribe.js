// Puck Bunker email sign-up. Any <form class="pb-subscribe" data-source="home"> on a page
// that loads supabase-client.js and this file will work. It adds the address to the
// puckbunker_subscribers table (see supabase-migration-subscribers.sql).
// ---- EMAIL SERVICE (Buttondown) ----
// After you create your free Buttondown account, put its username between the quotes below
// (it's the part after buttondown.com/ in your newsletter's address). Leave it empty to keep
// collecting addresses in Supabase only.
var BUTTONDOWN_USERNAME = "puckbunker";

(function () {
  // Buttondown's sign-up endpoint has to be used as a normal HTML form post, so we send it
  // through a hidden form and iframe. This also sends them the confirmation email.
  function sendToButtondown(email, source) {
    if (!BUTTONDOWN_USERNAME) return;
    try {
      var name = "pbBd" + Date.now();
      var frame = document.createElement("iframe");
      frame.name = name; frame.style.display = "none"; frame.setAttribute("aria-hidden", "true");
      var f = document.createElement("form");
      f.method = "post"; f.target = name; f.style.display = "none";
      f.action = "https://buttondown.com/api/emails/embed-subscribe/" + encodeURIComponent(BUTTONDOWN_USERNAME) + "?utm_source=puckbunker.com&utm_medium=" + encodeURIComponent(source || "site");
      [["email", email], ["embed", "1"]].forEach(function (p) { var i = document.createElement("input"); i.type = "hidden"; i.name = p[0]; i.value = p[1]; f.appendChild(i); });
      document.body.appendChild(frame); document.body.appendChild(f); f.submit();
      setTimeout(function () { f.remove(); frame.remove(); }, 15000);
    } catch (e) { console.error("Puck Bunker: Buttondown hand-off failed", e); }
  }
  function wire(form) {
    var input = form.querySelector('input[type="email"]');
    var trap = form.querySelector('input[name="website"]'); // hidden field; bots fill it, people don't
    var btn = form.querySelector('button');
    var msg = form.querySelector('.pb-sub-msg');
    function say(t, ok) { msg.textContent = t; msg.className = 'pb-sub-msg ' + (ok ? 'ok' : 'err'); }
    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      var email = (input.value || '').trim().toLowerCase();
      if (trap && trap.value) { say("You're in. Watch your inbox.", true); return; }
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { say('That email address doesn’t look right.', false); return; }
      btn.disabled = true; say('Adding you…', true);
      try {
        // pages that don't load the database code up front (reports, articles) load it on demand
        if (typeof puckBunkerDB === 'undefined' && window.pbLoadDB) { try { await window.pbLoadDB(); } catch (z) {} }
        if (typeof puckBunkerDB === 'undefined') { say('Sign-up is unavailable right now. Try again soon.', false); btn.disabled = false; return; }
        var res = await puckBunkerDB.from('puckbunker_subscribers')
          .insert({ email: email, source: form.getAttribute('data-source') || 'site' });
        var err = res && res.error;
        if (err && err.code !== '23505') throw err; // 23505 = already on the list, which is fine
        sendToButtondown(email, form.getAttribute('data-source'));
        var ok = BUTTONDOWN_USERNAME ? "Almost there. Check your inbox to confirm." : "You're in. Watch your inbox.";
        say(err ? "You're already on the list." : ok, true);
        input.value = '';
        try { localStorage.setItem('pb_subscribed', '1'); document.dispatchEvent(new Event('pb:subscribed')); } catch (x) {}
        try { if (window.gtag) gtag('event', 'sign_up', { method: 'email' }); } catch (x) {}
      } catch (x) {
        console.error('Puck Bunker: subscribe failed', x);
        say('Something went wrong. Try again in a minute.', false);
      }
      btn.disabled = false;
    });
  }
  document.querySelectorAll('form.pb-subscribe').forEach(wire);
  window.pbSubscribeWired = true;
})();
