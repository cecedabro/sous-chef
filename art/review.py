#!/usr/bin/env python3
"""Look at the paintings yourself, one by one, and say yes, or what must be different. Your words go to the painter.

    python3 art/review.py FOLDER [FOLDER ...]      then open http://localhost:8790

FOLDER is one of art/dish_pictures.py. Every click is saved at once in FOLDER/<dish>/review.json: stop when you like and go on later. "Paint my feedback"
runs `dish_pictures.py redo`: the model that sees rewrites the description with your words first, the painter makes two new ones, and they come back here.
Only this computer can open the page.
"""
import json, re, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dish_pictures as d

PORT = 8790
SAVING = threading.Lock()


def tries(dish):
    """Every painting of this dish, the newest first: '4-7'"""
    found = [f.parent.name for f in dish.parent.glob(f'paintings/*/{dish.name}.png') if re.fullmatch(r'\d+-\d+', f.parent.name)]
    return sorted(found, key=lambda x: (-int(x.split('-')[0]), int(x.split('-')[1])))


def recipe(path):
    """{'ingredients': [line], 'steps': [line]} of our recipe, as it is written. A line that starts with # is a heading"""
    out, part = {'ingredients': [], 'steps': []}, None
    for line in (d.ROOT/path).read_text(encoding='utf-8').splitlines() if path else ():
        line = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', line).replace('**', '').strip()
        if re.match(r'## ', line):
            part = 'ingredients' if 'ngredient' in line else 'steps' if re.search(r'rocedure|teps|ereiding|irections|ethod|erkwijze', line) else None
        elif part and line and not re.match(r'\|[-| :]+$', line):
            if line.startswith('|'):                             # a table: the cells that are filled
                line = ' · '.join(x.strip() for x in line.strip('|').split('|') if x.strip())
                if re.match(r'(Ingredient|Total)\b', line):
                    continue
            out[part].append(re.sub(r'^#+\s*', '# ', re.sub(r'^([-*]|\d+\.)\s+', '', line)))
    return out


def item(dish):
    x, r, all_ = d.read(dish/'dish.json'), d.read(dish/'review.json'), tries(dish)
    checks = {n: c for n in d.ROUNDS if (c := d.read(dish/f'check-{n}.json'))}
    seen = {f'{n}-{s}': v['wrong'] for n, c in checks.items() for s, v in c['paintings'].items()}
    best = next((c['best'] for c in checks.values() if c['best']), None)
    first = x.get('first') or best or min(seen, key=lambda t: (len(seen[t]), -int(t.split('-')[0])), default=None)
    state = 'new'
    if r:
        state = {'yes': 'yes', 'no': 'no', 'again': 'sent' if d.waiting(dish) else 'back'}[r['verdict']]
        if state == 'back' and all_ and int(all_[0].split('-')[0]) <= d.ROUNDS[-1]:
            state = 'sent'                                       # described again, not painted yet
        first = all_[0] if state == 'back' and all_ else r['painting']
    look = d.read(dish/'look-1.json') or {}
    return {**recipe(x.get('recipe')), 'name': dish.name, 'title': x['title'], 'state': state, 'show': first if first in all_ else (all_ or [None])[0], 'tries': all_, 'said': r['said'] if r else [],
            'photo': look.get('photo') or (x['photos'][0]['file'] if x['photos'] else None),
            'checker': 'The checker approved this.' if best else 'The checker refused this: ' + '; '.join(seen.get(first) or ['the photo was not this dish']) if 'photos' in look else ''}


def save(dish, verdict, painting, text):
    if verdict not in ('yes', 'again', 'no') or painting is not None and painting not in tries(dish) or verdict == 'yes' and not painting:
        raise ValueError('not a verdict')
    if verdict == 'again' and not text.strip():
        raise ValueError('say what must be different')
    with SAVING:
        said = (d.read(dish/'review.json') or {}).get('said', [])
        if verdict == 'again':
            said = [*said, {'painting': painting, 'text': text.strip()[:1000]}]
        d.write(dish/'review.json', {'verdict': verdict, 'painting': painting, 'said': said})


class Painter:
    """`redo` in the background, one at a time, for one folder after the other"""
    def __init__(self, folders):
        self.folders, self.line, self.busy = folders, '', False

    def start(self):
        with SAVING:
            if self.busy:
                return
            self.busy, self.line = True, 'Starting. The first answer can take some minutes.'
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try:
            for f in self.folders:
                p = subprocess.Popen([sys.executable, '-u', d.__file__, 'redo', str(f)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
                for line in p.stdout:
                    if line.strip() and not line.startswith('{'):
                        self.line = line.strip()[-300:]
                if p.wait():
                    return
            self.line = 'Done. The new paintings are back in the list.'
        except OSError as e:
            self.line = f'It did not start: {e}'
        finally:
            self.busy = False


PAGE = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Look at the paintings</title><style>
body{background:#1a1612;color:#efe4d0;font:17px system-ui;margin:0 auto;max-width:1440px;padding:14px}button,select,textarea{font:inherit;color:inherit;background:#2b241d;border:1px solid #6b5a45;border-radius:8px;padding:9px 14px}
button{cursor:pointer}button:disabled{opacity:.45}button:focus-visible,textarea:focus-visible{outline:3px solid #d9a85c}.row{display:flex;gap:9px;flex-wrap:wrap;align-items:center;margin:10px 0}.grow{flex:1}
.big{display:grid;grid-template-columns:1fr 1fr;gap:12px}.big.three{grid-template-columns:1fr 1fr minmax(250px,.72fr)}.list{max-height:min(46vh,560px);overflow:auto;background:#2b241d;border-radius:8px;padding:4px 14px}.list h2{font-size:17px;margin:8px 0 4px}.list h3{font-size:14px;margin:8px 0 2px;color:#d9a85c}.list ul,.list ol{margin:0;padding-left:18px;font-size:15px;line-height:1.4}.list summary{cursor:pointer;margin:10px 0 6px}.big figure{margin:0}.big img{width:100%;height:min(46vh,560px);object-fit:contain;background:#100d0a;border-radius:8px}figcaption,small{color:#c9b796;font-size:14px}
.chips button{font-size:14px;padding:5px 10px}.tries img{width:64px;height:64px;object-fit:cover;border-radius:6px;display:block}.tries button{padding:3px}.on{outline:3px solid #d9a85c}textarea{width:100%;box-sizing:border-box;min-height:48px}.yes{background:#2f5a33}.go{background:#7a5420}h1{font-size:24px;margin:4px 0}
@media(max-width:900px){.big.three{grid-template-columns:1fr 1fr}.big.three .list{grid-column:1/-1;max-height:none}}
@media(max-width:640px){.big,.big.three{grid-template-columns:1fr}.big img{height:auto;max-height:44vh}}</style>
<div class="row"><select id="folder" aria-label="Which pictures"></select><select id="which" aria-label="Which to show"><option value="todo">To look at</option><option value="sent">Waiting for the painter</option><option value="yes">Approved</option><option value="no">No picture</option><option value="all">All</option></select><span id="count" class="grow"></span><button id="paint" class="go"></button></div><div id="line" role="status"></div>
<main id="main"></main>
<script>
const $=x=>document.getElementById(x), chips=['Looks raw, must be cooked','Must be mashed or smooth, no loose pieces','Wrong shape','Wrong colour','Wrong plate or pan','Something is missing: ','This does not belong: ','Too little of it','Make it like the photo'];
let all=[],folder=0,name=null,show=null,was=false;
const todo=x=>x.state=='new'||x.state=='back', fits=x=>({todo:todo(x),all:true})[$('which').value]??x.state==$('which').value;
const el=(t,o={},...k)=>{const e=Object.assign(document.createElement(t),o);e.append(...k);return e};
const url=(x,p)=>`/picture/${folder}/${encodeURIComponent(x.name)}/${p}`;
async function load(){const r=await(await fetch('/items')).json();all=r.folders;if(!$('folder').options.length)all.forEach((f,i)=>$('folder').append(new Option(f.name,i)));job(r)}
function job(r){$('line').textContent=r.line;const n=all.flatMap(f=>f.items).filter(x=>x.state=='sent').length;$('paint').textContent=r.busy?'Painting…':`Paint my feedback (${n})`;$('paint').disabled=r.busy||!n;was=r.busy}
const list=()=>all[folder].items.filter(x=>fits(x)||x.name==name);
function go(step){const l=list(),i=l.findIndex(x=>x.name==name);name=(l[(i+step+l.length)%l.length]||{}).name??null;show=null;draw()}
function next(){const old=all[folder].items,i=old.findIndex(x=>x.name==name);name=([...old.slice(i+1),...old.slice(0,i)].find(fits)||{}).name??null;show=null;draw()}
function draw(){const items=all[folder].items;$('count').textContent=`${items.filter(todo).length} to look at, ${items.filter(x=>x.state=='yes').length} approved, ${items.filter(x=>x.state=='sent').length} waiting for the painter`;
 if(!items.some(x=>x.name==name))name=(items.find(fits)||{}).name??null;const x=items.find(y=>y.name==name),m=$('main');m.replaceChildren();if(!x){m.append(el('h1',{textContent:'Nothing here. All done!'}));return}
 show=show||x.show;const box=el('textarea',{id:'text',placeholder:'What must be different? English or Dutch. Enter sends it back.'});box.setAttribute('aria-label','What must be different');
 box.onkeydown=e=>{if(e.key=='Enter'&&!e.shiftKey){e.preventDefault();say('again')}};
 m.append(el('h1',{textContent:x.title}),el('small',{textContent:({back:'New painting after your feedback. ',yes:'You approved this. ',no:'You chose no picture. ',sent:'Waiting for the painter. '}[x.state]||'')+x.checker}));
 const fig=(p,t)=>el('figure',{},p?el('img',{src:url(x,p),alt:t}):el('p',{textContent:'No '+t.toLowerCase()+' yet'}),el('figcaption',{textContent:t}));
 const lines=(all,tag)=>{const out=[];let box=null;all.forEach(t=>{if(t[0]=='#'){out.push(el('h3',{textContent:t.slice(2)}));box=null;return}if(!box)out.push(box=el(tag));box.append(el('li',{textContent:t}))});return out};
 const list=x.ingredients.length?[el('div',{className:'list',tabIndex:0},el('h2',{textContent:'In our recipe'}),...lines(x.ingredients,'ul'),...(x.steps.length?[el('details',{},el('summary',{textContent:'The steps'}),...lines(x.steps,'ol'))]:[]))]:[];
 m.append(el('div',{className:'big'+(x.photo&&list.length?' three':'')},...(x.photo?[fig('photo','Photo')]:[]),fig(show,'Painting'),...list));
 x.said.forEach(s=>m.append(el('div',{},el('small',{textContent:'You said: '+s.text}))));
 m.append(box,el('div',{className:'row'},el('button',{textContent:'← Back',onclick:()=>go(-1)}),el('button',{className:'yes',textContent:'Approve (A)',disabled:!show,onclick:()=>say('yes')}),el('button',{className:'go',textContent:'Send back with my words (Enter)',onclick:()=>say('again')}),el('button',{textContent:'No picture',onclick:()=>say('no')}),el('button',{textContent:'Later →',onclick:()=>go(1)})),el('div',{id:'oops',role:'alert'}),el('div',{className:'row chips'},...chips.map(c=>el('button',{textContent:c.replace(': ','…'),onclick:()=>{box.value+=(box.value.trim()?'. ':'')+c;box.focus()}}))));
 if(x.tries.length>1)m.append(el('div',{className:'row tries'},el('small',{textContent:'Other tries:'}),...x.tries.map(t=>{const b=el('button',{className:t==show?'on':'',onclick:()=>{const v=box.value;show=t;draw();$('text').value=v}},el('img',{src:url(x,t),alt:'Try '+t,loading:'lazy'}));return b})));}
async function post(to,what){return fetch(to,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(what)})}
async function say(verdict){const text=$('text').value;if(verdict=='again'&&!text.trim()){$('oops').textContent='Write or tap what must be different first.';$('text').focus();return}
 const r=await post('/say',{folder,name,verdict,painting:show,text});if(!r.ok){$('oops').textContent='Not saved: '+await r.text();return}await load();next()}
$('folder').onchange=()=>{folder=+$('folder').value;name=show=null;draw()};$('which').onchange=()=>{name=show=null;draw()};$('paint').onclick=async()=>{await post('/paint',{});job(await(await fetch('/items')).json())};
document.onkeydown=e=>{if(/TEXTAREA|SELECT/.test(e.target.tagName)||e.metaKey||e.ctrlKey||!$('text'))return;if(e.key=='a')say('yes');else if(e.key=='ArrowRight')go(1);else if(e.key=='ArrowLeft')go(-1)};
setInterval(async()=>{if(!was)return;const r=await(await fetch('/items')).json();all=r.folders;job(r);if(!r.busy&&!($('text')||{}).value)draw()},5000);
load().then(draw);
</script></html>"""


def handler(folders, painter):
    class Handler(BaseHTTPRequestHandler):
        def answer(self, body, kind='application/json', code=200):
            body = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            for k, v in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff')):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def ours(self):                                          # another website open in the same browser may not use this page
            return self.headers.get('Host', '').rsplit(':', 1)[0] in ('localhost', '127.0.0.1')

        def dish(self, folder, name):
            return next(x for x in d.dishes(folders[int(folder)]) if x.name == name)

        def do_GET(self):
            if not self.ours():
                return self.answer('no', 'text/plain', 403)
            if self.path == '/':
                return self.answer(PAGE, 'text/html; charset=utf-8')
            if self.path == '/items':
                return self.answer(json.dumps({'folders': [{'name': f.name, 'items': [item(x) for x in d.dishes(f)]} for f in folders], 'busy': painter.busy, 'line': painter.line}))
            try:
                _, _, folder, name, what = unquote(self.path).split('/')
                dish = self.dish(folder, name)
                f = dish/item(dish)['photo'] if what == 'photo' else d.painting(dish, *what.split('-')) if what in tries(dish) else None
                return self.answer(f.read_bytes(), 'image/png' if f.suffix == '.png' else 'image/jpeg')
            except (ValueError, IndexError, StopIteration, AttributeError, TypeError, OSError):
                return self.answer('not found', 'text/plain', 404)

        def do_POST(self):
            if not self.ours() or self.headers.get('Content-Type') != 'application/json':
                return self.answer('no', 'text/plain', 403)
            try:
                x = json.loads(self.rfile.read(min(int(self.headers['Content-Length']), 20000)))
                if self.path == '/paint':
                    painter.start()
                else:
                    save(self.dish(x['folder'], x['name']), x['verdict'], x['painting'], x['text'])
            except (ValueError, KeyError, IndexError, StopIteration, TypeError, AttributeError) as e:
                return self.answer(str(e) or 'unknown', 'text/plain', 400)
            self.answer('{}')

        def log_message(self, *_): pass
    return Handler


def server(folders, port=PORT):
    folders = [Path(f).expanduser().resolve() for f in folders]
    return ThreadingHTTPServer(('127.0.0.1', port), handler(folders, Painter(folders)))


if __name__ == '__main__':
    if len(sys.argv) < 2 or not all(d.dishes(Path(f).expanduser()) for f in sys.argv[1:]):
        sys.exit(__doc__)
    s = server(sys.argv[1:])
    print(f'Open http://localhost:{PORT}  (stop with Ctrl+C)', flush=True)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        pass
