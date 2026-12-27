// Works without this file too, except the AI box and the timers.
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e };

// names while you type: arrows and Enter work too
$$('[data-suggest]').forEach(input => {
  const box = make('div', '', 'suggest'); box.hidden = true; input.after(box); let last = 0, at = -1;
  const close = () => { box.hidden = true; box.replaceChildren(); at = -1 };
  const choose = name => { input.value = [...input.value.split(/[,\n]/).slice(0, -1).map(s => s.trim()), name].join(', '); close(); input.focus() };
  input.addEventListener('input', async () => {
    const word = input.value.split(/[,\n]/).pop().trim(), n = ++last; if (word.length < 2) return close();
    let got; try { got = await (await fetch('/suggest?q=' + encodeURIComponent(word))).json() } catch { return close() }
    if (n !== last) return; at = -1; box.hidden = !got.length;
    box.replaceChildren(...got.map(x => { const b = make('button'); b.type = 'button'; b.tabIndex = -1;
      if (x.picture) { const i = make('img'); i.src = x.picture; i.alt = ''; b.append(i) }
      b.append(make('span', x.name), make('small', x.dutch)); b.onclick = () => choose(x.name); return b }));
  });
  // a pasted list gets room; Enter still sends
  if (input.rows) input.addEventListener('input', () => { input.style.height = 'auto'; input.style.height = input.scrollHeight + 2 + 'px' });
  input.addEventListener('keydown', e => { const all = $$('button', box);
    if (input.rows && e.key === 'Enter' && at < 0 && !e.shiftKey && !e.isComposing) { e.preventDefault(); input.form.requestSubmit(); return }
    if (box.hidden) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); at = (at + (e.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length; all.forEach((b, i) => b.classList.toggle('at', i === at)) }
    else if (e.key === 'Enter' && at >= 0) { e.preventDefault(); all[at].click() } else if (e.key === 'Escape') close() });
  document.addEventListener('click', e => { if (!box.contains(e.target) && e.target !== input) close() });
});

// tap an item
$$('[data-open]').forEach(b => b.addEventListener('click', () => $('#' + b.dataset.open).showModal()));
$$('dialog').forEach(d => d.addEventListener('click', e => { if (e.target === d || e.target.closest('[data-close]')) d.close() }));

// another place in the kitchen, softly and without a new page. A change you make then brings you back to that place
const calm = matchMedia('(prefers-reduced-motion: reduce)');
$$('[data-in]').forEach(a => a.addEventListener('click', e => { if (e.metaKey || e.ctrlKey || e.shiftKey) return; e.preventDefault(); const to = a.dataset.in;
  const go = () => { $$('[data-in]').forEach(b => b === a ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
    $$('[data-place]').forEach(p => p.hidden = to ? p.dataset.place !== to : !$('.food', p)); $$('[data-stay]').forEach(i => i.value = a.getAttribute('href')); history.replaceState(null, '', a.href) };
  document.startViewTransition && !calm.matches ? document.startViewTransition(go).ready.catch(() => {}) : go() }));

// the line about what just happened is for once: not again when you go back
if (/[?&](said|undo|again)=/.test(location.search)) { const u = new URL(location); ['said', 'undo', 'again'].forEach(x => u.searchParams.delete(x)); history.replaceState(null, '', u) }

// what this browser remembers. Private windows may refuse: then it works, but forgets
const recall = (k, other) => { try { return JSON.parse(localStorage.getItem(k)) ?? other } catch { return other } }, store = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch {} };

// timers keep their END time, so a locked screen or another page does not stop them
let ringing;
const beep = () => { try { const a = ringing ||= new AudioContext(); [0, .35, .7].forEach(t => { const o = a.createOscillator(), g = a.createGain(); o.frequency.value = 880; g.gain.value = .15; o.connect(g).connect(a.destination); o.start(a.currentTime + t); o.stop(a.currentTime + t + .2) }) } catch {} };
// They stand in the bar on top, so they never cover the page. On the page of the dish itself only the step is named
const shelf = make('div', '', 'timers'); $('.bar-top')?.append(shelf); let shown = '';
const left = end => { const s = Math.max(0, Math.round((end - Date.now()) / 1000)); return s ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : 'Time is up' };
const here = $('h1')?.textContent || '';
function tick() { const all = recall('timers', []).filter(t => Date.now() - t.end < 30 * 60000);   // a bell nobody answered goes away after half an hour

  document.body.classList.toggle('has-timers', all.length > 0);
  const now = all.map(t => t.id + t.end).join();   // the same timers: only the numbers change, so a tap is never lost
  if (now !== shown) { shown = now; shelf.replaceChildren(...all.map(t => { const box = make('div'), a = make('a'), x = make('button', '×'); a.href = t.page; x.setAttribute('aria-label', 'Stop this timer');
    const own = t.page.split(/[?#]/)[0] === location.pathname; a.append(make('b'), make('span', own && t.step ? t.step : [t.step, t.name].filter(Boolean).join(' · ')));
    x.onclick = () => { store('timers', recall('timers', []).filter(o => o.id !== t.id)); tick() }; box.append(a, x); return box })) }
  all.forEach((t, i) => { const box = shelf.children[i], over = t.end <= Date.now(); $('b', box).textContent = left(t.end); box.classList.toggle('done', over);
    if (over && !t.rung) { t.rung = true; store('timers', all); beep() } }) }
$$('[data-timer]').forEach((b, n) => b.addEventListener('click', () => { ringing ||= new AudioContext(); const id = location.pathname + '#' + n, all = recall('timers', []).filter(t => t.id !== id);
  store('timers', [...all, {id, step: b.dataset.step ? 'Step ' + b.dataset.step : '', name: here, page: location.pathname + location.search + (b.dataset.step ? '#step-' + b.dataset.step : ''), end: Date.now() + b.dataset.timer * 60000}]); tick() }));
tick(); setInterval(tick, 1000);

// steps you ticked stay ticked for half a day
$$('[data-remember]').forEach(list => { const k = 'steps ' + location.pathname, was = recall(k, {}), done = new Set(Date.now() - (was.at || 0) < 432e5 ? was.done : []);
  $$('li', list).forEach((l, i) => { const box = $('input', l), show = () => { l.classList.toggle('past', done.has(i)); if (box) box.checked = done.has(i) }; show();
    l.addEventListener('click', e => { if (e.target.closest('button,a,aside')) return; if (!e.target.closest('label') || e.target === box) { done.has(i) ? done.delete(i) : done.add(i); store(k, {at: Date.now(), done: [...done]}); setTimeout(show) } }) }) });
// choosing in a filter is enough, without pressing Find
$$('.filters select').forEach(s => s.addEventListener('change', () => s.form.submit()));
$$('.steps:not([data-remember]) li').forEach(l => l.addEventListener('click', e => { if (!e.target.closest('button,a')) l.classList.toggle('past') }));
if ($('[data-awake]') && 'wakeLock' in navigator) { const hold = () => { if (document.visibilityState === 'visible') navigator.wakeLock.request('screen').then(() => $('#awake')?.removeAttribute('hidden')).catch(() => {}) }; hold(); document.addEventListener('visibilitychange', hold) }

// the AI
const form = $('#ask'); if (form) form.addEventListener('submit', async e => { e.preventDefault(); const out = $('#answer'), b = $('button', form); b.disabled = true; out.hidden = false; out.replaceChildren(make('p', 'Looking in your kitchen and the recipes. This can take a minute.', 'soft'));
  try { const r = await fetch('/ask', {method: 'POST', body: new URLSearchParams(new FormData(form))}), d = await r.json();
    if (d.off) out.replaceChildren(make('p', d.off, 'soft')); else { out.replaceChildren(make('span', 'AI', 'tag ai'), make('p', d.answer));
      if (d.idea) { const a = make('a', '', 'card idea'); a.href = '/idea/' + d.idea.id; a.append(make('b', d.idea.title), make('span', d.idea.why)); out.append(a) }
      if (d.cards.length) { out.append(make('p', 'Real recipes it looked at', 'soft')); const list = make('div', '', 'chips'); d.cards.forEach(c => { const a = make('a', c.title, 'chip'); a.href = '/recipe/' + c.id; list.append(a) }); out.append(list) }
      if (d.removed) out.append(make('p', `${d.removed} time or temperature had no source, so the app took it out.`, 'soft')) } }
  catch { out.replaceChildren(make('p', 'That did not work. Try again.', 'soft')) } b.disabled = false });
