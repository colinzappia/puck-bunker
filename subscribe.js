// Puck Bunker email sign-up. Any <form class="pb-subscribe" data-source="home"> on a page
// that loads supabase-client.js and this file will work. It adds the address to the
// puckbunker_subscribers table (see supabase-migration-subscribers.sql).
(function () {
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
      if (typeof puckBunkerDB === 'undefined') { say('Sign-up is unavailable right now. Try again soon.', false); return; }
      btn.disabled = true; say('Adding you…', true);
      try {
        var res = await puckBunkerDB.from('puckbunker_subscribers')
          .insert({ email: email, source: form.getAttribute('data-source') || 'site' });
        var err = res && res.error;
        if (err && err.code !== '23505') throw err; // 23505 = already on the list, which is fine
        say(err ? "You're already on the list." : "You're in. Watch your inbox.", true);
        input.value = '';
        try { if (window.gtag) gtag('event', 'sign_up', { method: 'email' }); } catch (x) {}
      } catch (x) {
        console.error('Puck Bunker: subscribe failed', x);
        say('Something went wrong. Try again in a minute.', false);
      }
      btn.disabled = false;
    });
  }
  document.querySelectorAll('form.pb-subscribe').forEach(wire);
})();
