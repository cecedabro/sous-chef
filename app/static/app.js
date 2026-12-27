// Works without this file too, except the AI box and the timers.
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e };

// names while you type: arrows and Enter work too
$$('[data-suggest]').forEach(input => {
  const box = make('div', '', 'suggest'); box.hidden = true; input.after(box); let last = 0, at = -1;
  const close = () => { box.hidden = true; box.replaceChildren(); at = -1 };
  const choose = name => { input.value = [...input.value.split(/[,\n]/).slice(0, -1).map(s => s.trim()), name].join(', '); close(); input.focus(); input.dispatchEvent(new Event('change', {bubbles: true})) };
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
document.addEventListener('click', e => { const b = e.target.closest('[data-open]'); if (b) return $('#' + b.dataset.open).showModal();
  const d = e.target.closest('dialog'); if (d && (e.target === d || e.target.closest('[data-close]'))) d.close() });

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
$$('.steps:not([data-remember]) li').forEach(l => l.addEventListener('click', e => { if (!e.target.closest('button,a')) l.classList.toggle('past') }));
if ($('[data-awake]') && 'wakeLock' in navigator) { const hold = () => { if (document.visibilityState === 'visible') navigator.wakeLock.request('screen').then(() => $('#awake')?.removeAttribute('hidden')).catch(() => {}) }; hold(); document.addEventListener('visibilitychange', hold) }

// ---- the filter. Every change goes to the server, and only what is different in its answer changes on the page, so everything can move softly
const EASE = 'cubic-bezier(.2,.8,.2,1)', move = (e, frames, ms = 240) => calm.matches || !e.animate ? null : e.animate(frames, {duration: ms, easing: EASE});
const keyOf = n => n.nodeType !== 1 ? '#' + n.nodeType : [n.tagName, n.id, n.dataset.key, n.dataset.pane, n.dataset.section, n.name, ['checkbox', 'radio'].includes(n.type) ? n.value : '', n.className.split?.(' ')[0]].join();
const OURS = new Set(['open', 'data-open-now', 'aria-expanded', 'data-show']);   // what this file keeps itself
const ours = n => n.closest?.('#look') && n.matches('[data-pane], .names button');
const mine = n => n.nodeType === 1 && n.matches('.suggest, .timers');
function patch(old, now) {
  if (old.nodeType !== 1) { if (old.nodeValue !== now.nodeValue) old.nodeValue = now.nodeValue; return }
  if (old.matches('[data-leave]') || ours(old)) return;
  const busy = old === document.activeElement;
  for (const a of [...old.attributes]) if (!now.hasAttribute(a.name) && !OURS.has(a.name)) old.removeAttribute(a.name);
  for (const a of now.attributes) if (!OURS.has(a.name) && old.getAttribute(a.name) !== a.value && !(busy && ['value', 'style'].includes(a.name))) old.setAttribute(a.name, a.value);
  if (old.tagName === 'INPUT') { old.checked = now.checked; if (!busy && !['checkbox', 'radio'].includes(old.type) && old.value !== now.value) old.value = now.value }
  if (old.tagName === 'SELECT' && !busy) { patchAll(old, now); old.value = now.value; return }
  patchAll(old, now) }
// What is gone goes first, so the rest can stay where it is: an open window that is moved in the page would close
function patchAll(old, now) { const next = new Set([...now.childNodes].map(keyOf)), was = [...old.childNodes].filter(n => !mine(n) && (next.has(keyOf(n)) || n.remove())); let i = 0;
  for (const n of [...now.childNodes]) { const id = keyOf(n); let j = i; while (j < was.length && keyOf(was[j]) !== id) j++;
    if (j < was.length) { if (j !== i) { const same = was.splice(j, 1)[0]; old.insertBefore(same, was[i]); was.splice(i, 0, same) } patch(was[i], n); i++ }
    else { const at = was[i] || null; old.insertBefore(n, at); if (n.nodeType === 1 && !n.matches('.dish')) move(n, [{opacity: 0}, {opacity: 1}]) } }
  while (i < was.length) was[i++].remove() }
let turn = 0, wait;
const cards = () => new Map($$('.dish[data-key], .food[data-key]').map(e => [e.dataset.key, e.getBoundingClientRect()]));
async function visit(url, options) { const n = ++turn; clearTimeout(wait); $('main').setAttribute('aria-busy', 'true');
  try { const r = await fetch(url, options); if (n !== turn) return; if (!r.ok) throw 0; const page = new DOMParser().parseFromString(await r.text(), 'text/html'); if (n !== turn) return;
    const was = cards(); patch($('main'), page.querySelector('main')); settle(); const add = $('[name=add]'); if (add && String(url).includes('add=')) add.value = '';
    const here = $('#choose')?.dataset.here; if (here) history.replaceState(null, '', here);
    $$('.dish[data-key], .food[data-key]').forEach(e => { const a = was.get(e.dataset.key), b = e.getBoundingClientRect(); if (b.top > innerHeight + 200 || b.bottom < -200) return;
      if (!a) move(e, [{opacity: 0}, {opacity: 1}], 280); else if (a.left !== b.left || a.top !== b.top) move(e, [{transform: `translate(${a.left - b.left}px, ${a.top - b.top}px)`}, {transform: 'none'}], 340) }) }
  catch { if (n === turn) location.href = typeof url === 'string' && !options ? url : location.href } finally { if (n === turn) $('main').removeAttribute('aria-busy') } }

// a part of the filter: its choices come in sight, and the lit block slides to its name
function section(id, box) { const pane = $(`[data-pane="${id}"]`, box); if (!pane) return; const before = $('.names [aria-current]', box), at = {new: 'quick', map: 'cuisine'}[id] || id;
  $$('[data-pane]', box).forEach(p => p.hidden = p !== pane); $$('.names button', box).forEach(b => b.dataset.section === at ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
  $('.panes', box).scrollTop = 0; move(pane, [{opacity: 0}, {opacity: 1}], 260); const now = $('.names [aria-current]', box);
  if (before && now && before !== now && !calm.matches) { const a = before.getBoundingClientRect(), b = now.getBoundingClientRect();
    now.animate([{transform: `translateY(${a.top - b.top}px)`, height: a.height + 'px'}, {transform: 'none', height: b.height + 'px'}], {duration: 320, easing: EASE, pseudoElement: '::before'}) } }
// Europe is half on when only Greek is on. The browser knows no word for that in the page itself
const settle = () => $$('.branch input').forEach(i => { const inside = $$('input', i.closest('.branch').nextElementSibling?.matches('.fold') ? i.closest('.branch').nextElementSibling : make('i')); i.indeterminate = !i.checked && inside.some(x => x.checked) });

const chosen = $('#choose');
if (chosen) {
  const cab = $('#filter'), unfold = () => { cab.showModal(); cab.focus() }, openNow = () => cab.open ? $('[data-pane]:not([hidden])', cab)?.dataset.pane : '';
  const said = () => { const d = new FormData(chosen), q = new URLSearchParams(); const off = $$('[name=tool]').filter(t => !t.checked).map(t => t.value);
    for (const [k, v] of d) if (!k.startsWith('pick-') && k !== 'tool' && (v || k === 'diet' || k === 'meal')) q.append(k, v);
    off.forEach(t => q.append('lack', t)); if (openNow()) q.set('open', openNow()); return q };
  const send = (ms = 0) => { turn++; clearTimeout(wait); wait = setTimeout(() => visit('/cook?' + said()), ms) };
  const withOpen = href => { const u = new URL(href, location); if (cab.open && !u.searchParams.has('open')) u.searchParams.set('open', openNow()); return u.pathname + u.search };
  // the slider and the box beside it say the same
  const show = (slide, minutes) => { const steps = slide.dataset.steps.split(' ').map(Number), range = $('[type=range]', slide), word = $('[data-now]', slide), at = steps.findIndex(s => s >= minutes), pos = !minutes ? 0 : at < 0 ? steps.length : at + 1; slide.classList.toggle('set', !!minutes);
    if (range !== document.activeElement || +range.value !== pos) range.value = pos; range.setAttribute('style', `--share:${pos / steps.length * 100}%`); if (word) word.textContent = minutes ? word.dataset.text.replace('#', minutes) : word.dataset.any;
    $$('[data-set]', slide).forEach(b => +b.dataset.set === minutes ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current')) };
  chosen.addEventListener('input', e => { const slide = e.target.closest('.slide'); if (!slide) return; const box = $('.number input', slide);
    if (e.target.type === 'range') { box.value = slide.dataset.steps.split(' ')[e.target.value - 1] || ''; show(slide, +box.value); send(140) } else { show(slide, parseInt(box.value) || 0); send(350) } });
  chosen.addEventListener('change', e => { const t = e.target; if (t.closest('.slide') || t.name === 'q' || t.name?.startsWith('pick-')) return;
    if (t.name === 'cuisine') { const branch = t.closest('.branch'), fold = branch.nextElementSibling; if (fold?.matches('.fold')) $$('input', fold).forEach(i => i.checked = t.checked);
      if (!t.checked) for (let f = branch.closest('.fold'); f; f = f.parentElement.closest('.fold')) $('input', f.previousElementSibling).checked = false; settle() }
    send() });
  chosen.addEventListener('submit', e => { const b = e.submitter; e.preventDefault();
    if (b?.formAction && b.hasAttribute('formaction')) { const d = said(); for (const [k, v] of new FormData(chosen)) if (k.startsWith('pick-')) d.append(k, v); d.append(b.name, b.value); return visit(b.getAttribute('formaction'), {method: 'POST', body: d}) }
    if (b?.hasAttribute('data-show-all')) return cab.close(); document.activeElement?.blur(); visit('/cook?' + said()) });
  chosen.addEventListener('keydown', e => { if (e.key !== 'Enter' || !e.target.matches('.cabinet input')) return; e.preventDefault();
    if (e.target.name === 'pick-name') $('[name=pick-do][value=keep]').click(); else if (e.target.name === 'add') send(); else e.target.blur() });
  chosen.addEventListener('click', e => { const b = e.target.closest('button[data-section]'), a = e.target.closest('a[data-soft]'), set = e.target.closest('[data-set]'), side = e.target.closest('[data-side]'), fold = e.target.closest('[data-unfold]');
    if (set) { const slide = set.closest('.slide'); $('.number input', slide).value = set.dataset.set; show(slide, +set.dataset.set); send() }
    if (side) { const is = side.nextElementSibling; is.value = is.value === 'least' ? 'most' : 'least'; side.textContent = 'at ' + is.value; if ($('.number input', side.parentElement).value) send() }
    if (fold) { const box = $('#' + fold.dataset.unfold), on = !box.hasAttribute('data-open-now'); box.toggleAttribute('data-open-now', on); fold.setAttribute('aria-expanded', on) }
    if (b) { const from = openNow(), to = b.dataset.section; if (!cab.open) unfold(); section(to, cab); if (to === 'new' && from) send() }
    if (a && !(e.metaKey || e.ctrlKey || e.shiftKey)) { e.preventDefault(); visit(withOpen(a.getAttribute('href'))) } });
  if (cab.hasAttribute('data-show')) { unfold(); history.replaceState(null, '', chosen.dataset.here) }
  settle();
}

// the box in the kitchen: what stands with each food, and the order. The kitchen remembers it
const box = $('#look');
if (box) { const button = $('[data-unfold=look]');
  button.addEventListener('click', () => { const on = !box.hasAttribute('data-open-now'); box.toggleAttribute('data-open-now', on); button.setAttribute('aria-expanded', on) });
  box.addEventListener('click', e => { const b = e.target.closest('button[data-section]'); if (b) section(b.dataset.section, box) });
  box.addEventListener('change', () => { const f = $('form', box); $('#places').dataset.hide = $$('[name=show]', f).filter(i => !i.checked).map(i => i.value).join(' ');
    visit(f.action, {method: 'POST', body: new URLSearchParams(new FormData(f))}) }) }

// the AI
const form = $('#ask'); if (form) form.addEventListener('submit', async e => { e.preventDefault(); const out = $('#answer'), b = $('button', form); b.disabled = true; out.hidden = false; out.replaceChildren(make('p', 'Looking in your kitchen and the recipes. This can take a minute.', 'soft'));
  try { const r = await fetch('/ask', {method: 'POST', body: new URLSearchParams(new FormData(form))}), d = await r.json();
    if (d.off) out.replaceChildren(make('p', d.off, 'soft')); else { out.replaceChildren(make('span', 'AI', 'tag ai'), make('p', d.answer));
      if (d.idea) { const a = make('a', '', 'card idea'); a.href = '/idea/' + d.idea.id; a.append(make('b', d.idea.title), make('span', d.idea.why)); out.append(a) }
      if (d.cards.length) { out.append(make('p', 'Real recipes it looked at', 'soft')); const list = make('div', '', 'chips'); d.cards.forEach(c => { const a = make('a', c.title, 'chip'); a.href = '/recipe/' + c.id; list.append(a) }); out.append(list) }
      if (d.removed) out.append(make('p', `${d.removed} time or temperature had no source, so the app took it out.`, 'soft')) } }
  catch { out.replaceChildren(make('p', 'That did not work. Try again.', 'soft')) } b.disabled = false });
