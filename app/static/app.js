// Works without this file too, except the AI box and the timers.
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e };

// names while you type: arrows and Enter work too
$$('[data-suggest]').forEach(input => {
  const box = make('div', '', 'suggest'); box.hidden = true; input.after(box); let last = 0, at = -1;
  const close = () => { box.hidden = true; box.replaceChildren(); at = -1 };
  const choose = name => { input.value = [...input.value.split(',').slice(0, -1).map(s => s.trim()), name].join(', '); close(); input.focus() };
  input.addEventListener('input', async () => {
    const word = input.value.split(',').pop().trim(), n = ++last; if (word.length < 2) return close();
    let got; try { got = await (await fetch('/suggest?q=' + encodeURIComponent(word))).json() } catch { return close() }
    if (n !== last) return; at = -1; box.hidden = !got.length;
    box.replaceChildren(...got.map(x => { const b = make('button'); b.type = 'button'; b.tabIndex = -1;
      if (x.picture) { const i = make('img'); i.src = x.picture; i.alt = ''; b.append(i) }
      b.append(make('span', x.name), make('small', x.dutch)); b.onclick = () => choose(x.name); return b }));
  });
  input.addEventListener('keydown', e => { const all = $$('button', box); if (box.hidden) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length; all.forEach((b, i) => b.classList.toggle('at', i === at)) }
    else if (e.key === 'Enter' && at >= 0) { e.preventDefault(); all[at].click() } else if (e.key === 'Escape') close() });
  document.addEventListener('click', e => { if (!box.contains(e.target) && e.target !== input) close() });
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
if ($('[data-awake]') && 'wakeLock' in navigator) { const hold = () => { if (document.visibilityState === 'visible') navigator.wakeLock.request('screen').catch(() => {}) }; hold(); document.addEventListener('visibilitychange', hold) }

// the AI
const form = $('#ask'); if (form) form.addEventListener('submit', async e => { e.preventDefault(); const out = $('#answer'), b = $('button', form); b.disabled = true; out.hidden = false; out.replaceChildren(make('p', 'Looking in your kitchen and the recipes. This can take a minute.', 'soft'));
  try { const r = await fetch('/ask', {method: 'POST', body: new URLSearchParams(new FormData(form))}), d = await r.json();
    if (d.off) out.replaceChildren(make('p', d.off, 'soft')); else { out.replaceChildren(make('span', 'AI', 'tag ai'), make('p', d.answer));
      if (d.idea) { const a = make('a', '', 'card idea'); a.href = '/idea/' + d.idea.id; a.append(make('b', d.idea.title), make('span', d.idea.why)); out.append(a) }
      if (d.cards.length) { out.append(make('p', 'Real recipes it looked at', 'soft')); const list = make('div', '', 'chips'); d.cards.forEach(c => { const a = make('a', c.title, 'chip'); a.href = '/recipe/' + c.id; list.append(a) }); out.append(list) }
      if (d.removed) out.append(make('p', `${d.removed} time or temperature had no source, so the app took it out.`, 'soft')) } }
  catch { out.replaceChildren(make('p', 'That did not work. Try again.', 'soft')) } b.disabled = false });
