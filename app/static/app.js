// Works without this file too, except the AI box and the timers.
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e };

// names while you type
$$('[data-suggest]').forEach(input => {
  const box = make('div', '', 'suggest'); input.after(box); let last = 0;
  input.addEventListener('input', async () => {
    const word = input.value.split(',').pop().trim(), n = ++last; if (word.length < 2) return box.replaceChildren();
    const got = await (await fetch('/suggest?q=' + encodeURIComponent(word))).json(); if (n !== last) return;
    box.replaceChildren(...got.map(x => { const b = make('button', x.name); b.type = 'button'; b.append(make('small', x.dutch));
      b.onclick = () => { input.value = [...input.value.split(',').slice(0, -1).map(s => s.trim()), x.name].join(', '); box.replaceChildren(); input.focus() }; return b }));
  });
});

// tap an item
$$('[data-open]').forEach(b => b.addEventListener('click', () => $('#' + b.dataset.open).showModal()));
$$('dialog').forEach(d => d.addEventListener('click', e => { if (e.target === d || e.target.closest('[data-close]')) d.close() }));

// timers: they keep the end time, so a locked screen does not make them late
let ringing;
const beep = () => { try { const a = ringing ||= new AudioContext(); [0, .35, .7].forEach(t => { const o = a.createOscillator(), g = a.createGain(); o.frequency.value = 880; g.gain.value = .15; o.connect(g).connect(a.destination); o.start(a.currentTime + t); o.stop(a.currentTime + t + .2) }) } catch {} };
$$('[data-timer]').forEach(b => { let end = 0, id; const text = b.textContent;
  const stop = () => { clearInterval(id); end = 0; b.textContent = text; b.classList.remove('on', 'done') };
  b.addEventListener('click', () => { if (end) return stop(); ringing ||= new AudioContext(); end = Date.now() + b.dataset.timer * 60000; b.classList.add('on');
    const tick = () => { const s = Math.round((end - Date.now()) / 1000); if (s <= 0) { clearInterval(id); b.textContent = 'Time is up'; b.classList.add('done'); beep() } else b.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` }; tick(); id = setInterval(tick, 500) }) });
$$('.steps li').forEach(l => l.addEventListener('click', e => { if (!e.target.closest('button,a')) l.classList.toggle('past') }));
const awake = $('[data-awake]'); if (awake && 'wakeLock' in navigator) { const hold = () => navigator.wakeLock.request('screen').catch(() => {}); awake.addEventListener('toggle', () => awake.open && hold()) }

// the AI
const form = $('#ask'); if (form) form.addEventListener('submit', async e => { e.preventDefault(); const out = $('#answer'), b = $('button', form); b.disabled = true; out.hidden = false; out.replaceChildren(make('p', 'Looking in your kitchen and the recipes. This can take a minute.', 'soft'));
  try { const r = await fetch('/ask', {method: 'POST', body: new URLSearchParams(new FormData(form))}), d = await r.json();
    if (d.off) out.replaceChildren(make('p', d.off, 'soft')); else { out.replaceChildren(make('span', 'AI', 'tag ai'), make('p', d.answer));
      if (d.idea) { const a = make('a', '', 'card idea'); a.href = '/idea/' + d.idea.id; a.append(make('b', d.idea.title), make('span', d.idea.why)); out.append(a) }
      if (d.cards.length) { out.append(make('p', 'Real recipes it looked at', 'soft')); const list = make('div', '', 'chips'); d.cards.forEach(c => { const a = make('a', c.title, 'chip'); a.href = '/recipe/' + c.id; list.append(a) }); out.append(list) }
      if (d.removed) out.append(make('p', `${d.removed} time or temperature had no source, so the app took it out.`, 'soft')) } }
  catch { out.replaceChildren(make('p', 'That did not work. Try again.', 'soft')) } b.disabled = false });
