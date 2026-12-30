// Works without this file too, except the AI box and the timers.
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const make = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e };

// names while you type: arrows and Enter work too
const ready = new WeakSet(), suggest = () => $$('[data-suggest]').filter(i => !ready.has(i)).forEach(input => { ready.add(input);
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
suggest();

// tap an item
document.addEventListener('click', e => { const b = e.target.closest('[data-open]'); if (b) return $('#' + b.dataset.open).showModal();
  const d = e.target.closest('dialog'); if (d && (e.target === d || e.target.closest('[data-close]'))) d.close() });

// another place in the kitchen, softly and without a new page. A change you make then brings you back to that place
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const soft = go => document.startViewTransition && !calm.matches ? document.startViewTransition(go).ready.catch(() => {}) : go();
function placeIn(a) { const to = a.dataset.in;
  soft(() => { $$('[data-in]').forEach(b => b === a ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
    $$('[data-place]').forEach(p => p.hidden = to ? p.dataset.place !== to : !$('.food', p)); $$('[data-stay]').forEach(i => i.value = a.getAttribute('href')); address(a.href) }) }

// The address without a new step back. Each step remembers how many changes there were, so an old page knows that it is old
const changes = () => { try { return +sessionStorage.getItem('changes') || 0 } catch { return 0 } };
const address = to => history.replaceState({...history.state, seen: changes()}, '', to);
// the line about what just happened is for once: not again when you go back
const once = url => { const u = new URL(url, location); ['said', 'undo', 'again'].forEach(x => u.searchParams.delete(x)); return u };
if (/[?&](said|undo|again)=/.test(location.search)) address(once(location))

// what this browser remembers. Private windows may refuse: then it works, but forgets
const recall = (k, other) => { try { return JSON.parse(localStorage.getItem(k)) ?? other } catch { return other } }, store = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch {} };

// timers keep their END time, so a locked screen or another page does not stop them
let ringing;
const beep = () => { try { const a = ringing ||= new AudioContext(); [0, .35, .7].forEach(t => { const o = a.createOscillator(), g = a.createGain(); o.frequency.value = 880; g.gain.value = .15; o.connect(g).connect(a.destination); o.start(a.currentTime + t); o.stop(a.currentTime + t + .2) }) } catch {} };
// They stand in the bar on top, so they never cover the page. On the page of the dish itself only the step is named
const shelf = make('div', '', 'timers'); $('.bar-top')?.append(shelf); let shown = '';
const left = end => { const s = Math.max(0, Math.round((end - Date.now()) / 1000)); return s >= 3600 ? `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min` : s ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : 'Time is up' };
const here = $('h1')?.textContent || '';
function tick() { const all = recall('timers', []).filter(t => Date.now() - t.end < 30 * 60000);   // a bell nobody answered goes away after half an hour

  document.body.classList.toggle('has-timers', all.length > 0);
  const now = all.map(t => t.id + t.end).join();   // the same timers: only the numbers change, so a tap is never lost
  if (now !== shown) { shown = now; shelf.replaceChildren(...all.map(t => { const box = make('div'), a = make('a'), x = make('button', '×'); a.href = t.page; x.setAttribute('aria-label', 'Stop this timer');
    const own = t.page.split(/[?#]/)[0] === location.pathname; a.append(make('b'), make('span', own && t.step ? t.step : [t.step, t.name].filter(Boolean).join(' · ')));
    x.onclick = () => { store('timers', recall('timers', []).filter(o => o.id !== t.id)); tick() }; box.append(a, x); return box })) }
  all.forEach((t, i) => { const box = shelf.children[i], over = t.end <= Date.now(); $('b', box).textContent = left(t.end); box.classList.toggle('done', over);
    if (over && !t.rung) { t.rung = true; store('timers', all); beep() } }) }
function startTimer(b) { ringing ||= new AudioContext(); const id = [location.pathname, b.dataset.step, b.dataset.timer].join('#'), all = recall('timers', []).filter(t => t.id !== id);
  store('timers', [...all, {id, step: b.dataset.step ? 'Step ' + b.dataset.step : '', name: here, page: location.pathname + location.search + (b.dataset.step ? '#step-' + b.dataset.step : ''), end: Date.now() + b.dataset.timer * 60000}]); tick() }
tick(); setInterval(tick, 1000);

// a step you tick is kept in your kitchen, so the phone and the laptop show the same. One after the other, so two quick taps do not cross
let kept = Promise.resolve();
document.addEventListener('click', e => { const l = e.target.closest('.steps li'); if (!l || e.target.closest('button,a,aside')) return; const list = l.closest('[data-remember]'); if (!list) return l.classList.toggle('past');
  if (e.target.closest('label') && !e.target.matches('input')) return; const on = !l.classList.contains('past'), show = x => { l.classList.toggle('past', x); setTimeout(() => $('input', l).checked = x) }; show(on);
  const body = new URLSearchParams({recipe: list.dataset.remember, step: l.id.slice(5), x: list.dataset.x, on: on ? '1' : ''});
  kept = kept.then(() => fetch('/cooking/tick', {method: 'POST', body, keepalive: true})).then(r => { if (!r.ok) throw 0; changed(); address(location.href) }).catch(() => { show(!on); say('That step was not kept. Is the server on?') }) });
if ($('[data-awake]') && 'wakeLock' in navigator) { const hold = () => { if (document.visibilityState === 'visible') navigator.wakeLock.request('screen').then(() => document.body.setAttribute('data-lit', '')).catch(() => {}) }; hold(); document.addEventListener('visibilitychange', hold) }

// The parts of a recipe: on a phone one at a time (app.css), on a laptop all of them. Without this file everything is in sight. to: something in the part you want
function parts(to) { const box = $('.parts'); if (!box) return; const part = [...box.children].find(s => to && s.contains(to))?.id || box.dataset.part || box.dataset.first; box.dataset.part = part;
  $$('.parts-nav a').forEach(a => a.hash === '#' + part ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current')) }
const aim = () => { try { return location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1))) } catch { return null } };
parts(aim()); if ($('.parts') && aim()) aim().scrollIntoView();

// ---- the filter. Every change goes to the server, and only what is different in its answer changes on the page, so everything can move softly
const EASE = 'cubic-bezier(.2,.8,.2,1)', move = (e, frames, ms = 240) => calm.matches || !e.animate ? null : e.animate(frames, {duration: ms, easing: EASE});
const keyOf = n => n.nodeType !== 1 ? '#' + n.nodeType : [n.tagName, n.id, n.dataset.key, n.dataset.pane, n.dataset.section, n.name, ['checkbox', 'radio'].includes(n.type) ? n.value : '', n.className.split?.(' ').find(c => c !== 'past')].join();
const OURS = new Set(['data-part', 'open', 'data-open-now', 'aria-expanded', 'data-show']);   // what this file keeps itself
const ours = n => n.closest?.('#look') && n.matches('[data-pane], .names button');
const mine = n => n.nodeType === 1 && n.matches('.suggest, .timers');
function patch(old, now) {
  if (old.nodeType !== 1) { if (old.nodeValue !== now.nodeValue) old.nodeValue = now.nodeValue; return }
  if (old.matches('[data-leave]') || ours(old)) return;
  const busy = old === document.activeElement;
  for (const a of [...old.attributes]) if (!now.hasAttribute(a.name) && !OURS.has(a.name)) old.removeAttribute(a.name);
  for (const a of now.attributes) if (!OURS.has(a.name) && old.getAttribute(a.name) !== a.value && !(busy && ['value', 'style'].includes(a.name))) old.setAttribute(a.name, a.value);
  if (old.tagName === 'INPUT') { old.checked = now.checked; if (!busy && !['checkbox', 'radio'].includes(old.type) && old.value !== now.value) old.value = now.value }
  if (old.tagName === 'TEXTAREA') { if (!busy) { old.value = now.value; old.style.height = '' } return }
  if (old.tagName === 'SELECT' && !busy) { patchAll(old, now); old.value = now.value; return }
  patchAll(old, now) }
// What is gone goes first, so the rest can stay where it is: an open window that is moved in the page would close
function patchAll(old, now) { const next = new Set([...now.childNodes].map(keyOf)), was = [...old.childNodes].filter(n => !mine(n) && (next.has(keyOf(n)) || n.remove())); let i = 0;
  for (const n of [...now.childNodes]) { const id = keyOf(n); let j = i; while (j < was.length && keyOf(was[j]) !== id) j++;
    if (j < was.length) { if (j !== i) { const same = was.splice(j, 1)[0]; old.insertBefore(same, was[i]); was.splice(i, 0, same) } patch(was[i], n); i++ }
    else { const at = was[i] || null; old.insertBefore(n, at); if (n.nodeType === 1 && !n.matches('.dish, .hit')) move(n, [{opacity: 0}, {opacity: 1}]) } }
  while (i < was.length) was[i++].remove() }
let turn = 0, wait;
const cards = () => new Map($$('.dish[data-key], .food[data-key], .hit[data-key]').map(e => [e.dataset.key, e.getBoundingClientRect()]));
// url: what to ask. A form that leads to another page opens that page. from: what you tapped, it stays where it is on the screen
async function visit(url, options, from) { const n = ++turn, sent = options?.method === 'POST'; clearTimeout(wait); waits(true);
  try { const r = await fetch(url, {cache: 'no-store', ...options}); if (sent) changed(); if (n !== turn) return; const to = once(r.url); if (r.ok && to.pathname !== location.pathname) return options?.alone ? alone(r.url) : location.href = r.url
    const page = new DOMParser().parseFromString(await r.text(), 'text/html'); if (n !== turn) return;
    const wrong = !r.ok && $('main [role=alert]', page);   // the same page again, with what was wrong: a password, an invite
    if (!r.ok && !wrong) { if (!sent) throw 0; return say($('h1', page)?.textContent + '. Nothing was changed.') }
    const was = cards(), at = from?.getBoundingClientRect().top, stood = $('.one-step')?.dataset.key; if (sent) $$('dialog[open]:not(#filter)').forEach(d => d.close());
    patch($('main'), $('main', page)); if ($('.tabs')) patch($('.tabs'), $('.tabs', page)); document.title = page.title; if (!wrong) address(to); door(); suggest(); settle(); parts(); tick();
    const step = $('.one-step'); if (step && step.dataset.key !== stood) { scrollTo({top: 0, behavior: 'instant'}); $('h2', step).focus({preventScroll: true}) }   // the next step starts at its top
    else if ((sent || from?.matches('.value')) && at && from.isConnected && scrollY > 80) scrollBy(0, from.getBoundingClientRect().top - at); const add = $('[name=add]'); if (add && String(url).includes('add=')) add.value = '';
    const here = $('#choose')?.dataset.here; if (here && !to.searchParams.has('page')) address(here);
    $$('.dish[data-key], .food[data-key], .hit[data-key]').forEach(e => { const a = was.get(e.dataset.key), b = e.getBoundingClientRect(); if (b.top > innerHeight + 200 || b.bottom < -200) return;
      if (!a) move(e, [{opacity: 0}, {opacity: 1}]); else if (a.left !== b.left || a.top !== b.top) move(e, [{transform: `translate(${a.left - b.left}px, ${a.top - b.top}px)`}, {transform: 'none'}]) }) }
  catch { if (n !== turn) return; if (sent) say('That did not work. Is the server on? Look first if it was done, before you try again.'); else if (options?.alone) say(OLD); else location.href = url } finally { if (n === turn) waits(false) } }
// To another page without a tap (you are signed out, for example). Never twice to the same address until you tap something: a page that keeps loading itself keeps the server busy for everybody
const OLD = 'This page may be old: the server did not answer. Load it again in a moment.';
function alone(url) { try { const been = JSON.parse(sessionStorage.getItem('alone') || '[]'); if (been.includes(url)) throw 0; sessionStorage.setItem('alone', JSON.stringify([...been, url])); location.href = url } catch { say('This page may be old. Load it again to see what changed.') } }
['click', 'submit'].forEach(x => document.addEventListener(x, () => { try { sessionStorage.removeItem('alone') } catch {} }, true));
const changed = () => { try { sessionStorage.setItem('changes', changes() + 1) } catch {} };
// In the open window when there is one: the page behind it is out of sight
function say(text) { const room = $$('dialog[open]').pop() || $('main'); $$('main > .said, dialog > .said').forEach(e => e.remove()); const line = make('div', '', 'said'); line.setAttribute('role', 'status'); line.append(make('span', text)); room.prepend(line) }
// Something is on its way: a thin line in the bar, but only when it takes longer than a moment
let slow; const waits = on => { clearTimeout(slow); if (on) slow = setTimeout(() => document.body.setAttribute('aria-busy', 'true'), 200); else document.body.removeAttribute('aria-busy') };

// ---- from page to page. All of it are plain links and forms, that work without this file as well
const again = performance.getEntriesByType('navigation')[0]?.type === 'back_forward';
if (!again || history.state?.seen === undefined) address(location.href);
const inside = () => window.navigation ? navigation.canGoBack : history.length > 1 && document.referrer.startsWith(location.origin + '/');
addEventListener('pagereveal', e => e.viewTransition?.ready.catch(() => {}));   // a page that cannot fade just opens. When app.css is not in the browser yet, Chrome still writes "Transition was aborted" once: no script can catch that
document.addEventListener('touchstart', () => {}, {passive: true});   // an iPhone shows a pressed button only when somebody listens
// the lit pill goes to the tab you tap. When the new page comes earlier, it goes on from there
function pick(a) { const from = $('.tabs a.on i')?.getBoundingClientRect(); $$('.tabs a, .me').forEach(x => x.classList.toggle('on', x === a)); const pill = $('i', a), to = pill?.getBoundingClientRect(); if (!from || !to || from.left === to.left) return;
  move(pill, [{transform: `translateX(${from.left - to.left}px) scaleX(${from.width / to.width})`, transformOrigin: '0 0'}, {transform: 'none', transformOrigin: '0 0'}]) }
document.addEventListener('click', e => { const timer = e.target.closest('[data-timer]'); if (timer) startTimer(timer);
  const a = e.target.closest('a[href]'); if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target || a.origin !== location.origin) return;
  if (a.matches('[data-in]')) { e.preventDefault(); return placeIn(a) }
  if (a.matches('[data-back]') && inside()) { e.preventDefault(); waits(true); return history.back() }
  if (a.hash && a.pathname === location.pathname && a.search === location.search) { const to = $('#' + CSS.escape(decodeURIComponent(a.hash.slice(1)))); if (!to) return; e.preventDefault(); address(a.href);
    return soft(() => { parts(to); const box = to.closest('.parts'); if (!box || to.parentNode !== box || $('.parts-nav').offsetParent === null) to.scrollIntoView({behavior: 'instant'}); else { const low = $('.bar-top').getBoundingClientRect().bottom + $('.parts-nav').offsetHeight, top = box.getBoundingClientRect().top; if (top < low || top > innerHeight / 2) scrollBy({top: top - low, behavior: 'instant'}) } to.tabIndex = -1; to.focus({preventScroll: true}) }) }
  if (a.matches('[data-swap]')) { e.preventDefault(); return visit(a.href, undefined, a) }
  if (a.matches('.tabs a, .me')) pick(a);   // you see at once that it heard you
  waits(true) });
document.addEventListener('submit', e => { const f = e.target, b = e.submitter; if (e.defaultPrevented || f.method === 'dialog') return;
  if (f.hasAttribute('data-plain')) return waits(true);   // its answer is shown once: do not ask for it twice
  if (f.method === 'get') { if (!f.matches('[data-swap]')) return waits(true); e.preventDefault(); document.activeElement?.blur(); return visit(f.action.split('?')[0] + '?' + new URLSearchParams(new FormData(f))) }
  e.preventDefault(); const d = new URLSearchParams(new FormData(f)), back = d.get('back'); if (b?.name) d.append(b.name, b.value); if (back === location.pathname) d.set('back', back + location.search);
  if (f.hasAttribute('data-sent')) return; f.setAttribute('data-sent', ''); document.activeElement?.blur();   // two quick taps are one
  visit(f.action, {method: 'POST', body: d}, f).finally(() => f.removeAttribute('data-sent')) });
// Back on a page from before a change: it comes at once as it was, and then only what is different changes
addEventListener('pageshow', e => { waits(false); if (e.persisted) tick(); 
  $$('.tabs a, .me').forEach(x => x.classList.toggle('on', x.hasAttribute('data-here')));
  if ((e.persisted || again) && history.state?.seen !== changes()) visit(location.href, {alone: true}) });

// a part of the filter: its choices come in sight, and the lit block slides to its name
function section(id, box) { const pane = $(`[data-pane="${id}"]`, box); if (!pane) return; const before = $('.names [aria-current]', box), at = {new: 'basics', map: 'cuisine'}[id] || id;
  $$('[data-pane]', box).forEach(p => p.hidden = p !== pane); $$('.names button', box).forEach(b => b.dataset.section === at ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current'));
  $('.panes', box).scrollTop = 0; move(pane, [{opacity: 0}, {opacity: 1}]); const now = $('.names [aria-current]', box);
  if (before && now && before !== now && !calm.matches) { const a = before.getBoundingClientRect(), b = now.getBoundingClientRect();
    now.animate([{transform: `translate(${a.left - b.left}px, ${a.top - b.top}px)`, width: a.width + 'px', height: a.height + 'px'}, {transform: 'none', width: b.width + 'px', height: b.height + 'px'}], {duration: 240, easing: EASE, pseudoElement: '::before'}) } }
// Europe is half on when only Greek is on. The browser knows no word for that in the page itself
const settle = () => $$('.branch input').forEach(i => { const inside = $$('input', i.closest('.branch').nextElementSibling?.matches('.fold') ? i.closest('.branch').nextElementSibling : make('i')); i.indeterminate = !i.checked && inside.some(x => x.checked) });

const chosen = $('#choose');
if (chosen) {
  const cab = $('#filter'), unfold = () => { cab.showModal(); cab.focus() }, openNow = () => cab.open ? $('[data-pane]:not([hidden])', cab)?.dataset.pane : '';
  const said = () => { const d = new FormData(chosen), q = new URLSearchParams(); const off = $$('[name=tool]').filter(t => !t.checked).map(t => t.value);
    for (const [k, v] of d) if (!k.startsWith('pick-') && k !== 'tool' && (v || k === 'diet' || k === 'meal')) q.append(k, v);
    off.forEach(t => q.append('lack', t)); if (openNow()) q.set('open', openNow()); return q };
  const send = (ms = 0) => { turn++; clearTimeout(wait); wait = setTimeout(() => visit(chosen.getAttribute('action') + '?' + said()), ms) };
  const withOpen = href => { const u = new URL(href, location); if (cab.open && !u.searchParams.has('open')) u.searchParams.set('open', openNow()); return u.pathname + u.search };
  // the slider and the box beside it say the same
  const show = (slide, minutes) => { const steps = slide.dataset.steps.split(' ').map(Number), range = $('[type=range]', slide), word = $('[data-now]', slide), at = steps.findIndex(s => s >= minutes), pos = !minutes ? 0 : at < 0 ? steps.length : at + 1; slide.classList.toggle('set', !!minutes);
    if (range !== document.activeElement || +range.value !== pos) range.value = pos; range.setAttribute('style', `--share:${(pos - range.min) / (steps.length - range.min) * 100}%`); if (word) word.textContent = minutes ? word.dataset.text.replace('#', minutes) : word.dataset.any;
    $$('[data-set]', slide).forEach(b => +b.dataset.set === minutes ? b.setAttribute('aria-current', 'true') : b.removeAttribute('aria-current')) };
  chosen.addEventListener('input', e => { const slide = e.target.closest('.slide'); if (!slide) return; const box = $('.number input', slide);
    if (e.target.type === 'range') { box.value = slide.dataset.steps.split(' ')[e.target.value - 1] || ''; show(slide, +box.value); send(140) } else { show(slide, parseFloat(box.value.replace(',', '.')) || 0); send(350) } });
  chosen.addEventListener('change', e => { const t = e.target; if (t.closest('.slide') || t.name === 'q' || t.name?.startsWith('pick-')) return;
    if (t.name === 'cuisine') { const branch = t.closest('.branch'), fold = branch.nextElementSibling; if (fold?.matches('.fold')) $$('input', fold).forEach(i => i.checked = t.checked);
      if (!t.checked) for (let f = branch.closest('.fold'); f; f = f.parentElement.closest('.fold')) $('input', f.previousElementSibling).checked = false; settle() }
    send() });
  chosen.addEventListener('submit', e => { const b = e.submitter; e.preventDefault();
    if (b?.formAction && b.hasAttribute('formaction')) { const d = said(); for (const [k, v] of new FormData(chosen)) if (k.startsWith('pick-')) d.append(k, v); d.append(b.name, b.value); return visit(b.getAttribute('formaction'), {method: 'POST', body: d}) }
    if (b?.hasAttribute('data-show-all')) return cab.close(); document.activeElement?.blur(); visit(chosen.getAttribute('action') + '?' + said()) });
  chosen.addEventListener('keydown', e => { if (e.key !== 'Enter' || !e.target.matches('.cabinet input')) return; e.preventDefault();
    if (e.target.name === 'pick-name') $('[name=pick-do][value=keep]').click(); else if (e.target.name === 'add') send(); else e.target.blur() });
  chosen.addEventListener('click', e => { const b = e.target.closest('button[data-section]'), a = e.target.closest('a[data-soft]'), set = e.target.closest('[data-set]'), side = e.target.closest('[data-side]'), fold = e.target.closest('[data-unfold]');
    if (set) { const slide = set.closest('.slide'); $('.number input', slide).value = set.dataset.set; show(slide, +set.dataset.set); send() }
    if (side) { const is = side.nextElementSibling; is.value = is.value === 'least' ? 'most' : 'least'; side.textContent = 'at ' + is.value; if ($('.number input', side.parentElement).value) send() }
    if (fold) { const box = $('#' + fold.dataset.unfold), on = !box.hasAttribute('data-open-now'); box.toggleAttribute('data-open-now', on); fold.setAttribute('aria-expanded', on) }
    if (b) { const from = openNow(), to = b.dataset.section; if (!cab.open) unfold(); section(to, cab); if (to === 'new' && from) send() }
    if (a && !(e.metaKey || e.ctrlKey || e.shiftKey)) { e.preventDefault(); visit(withOpen(a.getAttribute('href'))) } });
  if (cab.hasAttribute('data-show')) { unfold(); address(chosen.dataset.here) }
  settle();
}

// the box in the kitchen: what stands with each food, and the order. The kitchen remembers it
const box = $('#look');
if (box) { const button = $('[data-unfold=look]');
  button.addEventListener('click', () => { const on = !box.hasAttribute('data-open-now'); box.toggleAttribute('data-open-now', on); button.setAttribute('aria-expanded', on) });
  box.addEventListener('click', e => { const b = e.target.closest('button[data-section]'); if (b) section(b.dataset.section, box) });
  box.addEventListener('change', () => { const f = $('form', box); $('#places').dataset.hide = $$('[name=show]', f).filter(i => !i.checked).map(i => i.value).join(' ');
    visit(f.action, {method: 'POST', body: new URLSearchParams(new FormData(f))}) }) }

// ---- the start page, an invite and your account. The code of an invite is behind the # of its link: it goes in the form, and out of the address
// What the invite says. Only the browser knows its code, so the page cannot have this by itself
let seen; async function look(code) { const box = $('#invite'), token = code.value; if (!box || !token || token === seen) return; seen = token;
  let r; try { r = await (await fetch('/join/look', {method: 'POST', body: new URLSearchParams({token})})).json() } catch { return } if (token !== code.value || !r.says) return;
  if (r.says !== 'good') { code.closest('label').hidden = false; return box.replaceChildren(make('p', {full: 'All places of this invite are taken.', 'too old': 'This invite is too old.'}[r.says] || 'This invite does not work, or not any more.', 'warn'), make('p', 'Ask for a new link.')) }
  const day = new Date(r.until + 'T12:00').toLocaleDateString('en-GB', {day: 'numeric', month: 'long'});
  box.replaceChildren(...(r.note ? [make('blockquote', r.note)] : []), make('p', `This link works until ${day}.` + (r.group ? ` ${r.left} place${r.left === 1 ? '' : 's'} left.` : ''), 'soft')) }
function door() { const code = $('main.door [name=token]'), keys = window.passkeys; if (code && location.hash.length > 1) { code.value = location.hash.slice(1); history.replaceState(history.state, '', location.pathname) }
  if (code) { code.closest('label').hidden = !!code.value && !$('main [role=alert]'); look(code) }
  $$('[data-passkey]').forEach(b => b.hidden = !keys?.supported); $$('[data-copy]').forEach(b => b.hidden = !navigator.clipboard); $$('[data-share]').forEach(b => b.hidden = !navigator.share) }
door(); addEventListener('hashchange', door);
document.addEventListener('change', e => { if (e.target.matches('main.door [name=token]')) e.target.value = e.target.value.trim().split('#').pop(), look(e.target) });
const device = () => /iPhone|iPad|Android|Mac|Windows/.exec(navigator.userAgent)?.[0] || 'This device';
document.addEventListener('click', async e => { const b = e.target.closest('[data-passkey], [data-copy], [data-share]'); if (!b) return; const link = $('#' + (b.dataset.copy || b.dataset.share || 'main')).textContent;
  if (b.dataset.copy) return navigator.clipboard.writeText(link).then(() => { b.textContent = 'Copied' }, () => say('Copying did not work. Select the link yourself.'));
  if (b.dataset.share) return navigator.share({url: link}).catch(() => {});
  b.disabled = true; const adding = b.dataset.passkey === 'add', r = await (adding ? passkeys.add(device()) : passkeys.signIn()); b.disabled = false;
  if (!r.ok) return r.error && say(r.error); changed(); if (adding && location.pathname === '/me') { await visit(location.href); return say('Done. Next time you can sign in here with Face ID or fingerprint.') }
  const to = new URL($('[name=back]')?.value || '/', location.origin); location.href = to.origin === location.origin ? to.href : '/' });

// the AI
const form = $('#ask'); if (form) form.addEventListener('submit', async e => { e.preventDefault(); const out = $('#answer'), b = $('button', form); b.disabled = true; out.hidden = false; out.replaceChildren(make('p', 'Looking in your kitchen and the recipes. This can take a minute.', 'soft'));
  try { const r = await fetch('/ask', {method: 'POST', body: new URLSearchParams(new FormData(form))}), d = await r.json();
    if (d.off) out.replaceChildren(make('p', d.off, 'soft')); else { out.replaceChildren(make('span', 'AI', 'tag ai'), make('p', d.answer));
      if (d.idea) { const a = make('a', '', 'card idea'); a.href = '/idea/' + d.idea.id; a.append(make('b', d.idea.title), make('span', d.idea.why)); out.append(a) }
      if (d.cards.length) { out.append(make('p', 'Real recipes it looked at', 'soft')); const list = make('div', '', 'chips'); d.cards.forEach(c => { const a = make('a', c.title, 'chip'); a.href = '/recipe/' + c.id; list.append(a) }); out.append(list) }
      if (d.removed) out.append(make('p', `${d.removed} time or temperature had no source, so the app took it out.`, 'soft')) } }
  catch { out.replaceChildren(make('p', 'That did not work. Try again.', 'soft')) } b.disabled = false });
