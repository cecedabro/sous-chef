"""Which ingredient pairs return in many cuisines, and is that more than chance?

Used for docs/06-engine.md, section 5. Needs data/knowledge.db (tools/build_knowledge.py).
'shuffled' = the same recipes with the ingredients dealt out again at random, as a comparison.
"""
# In how many cuisines is a pair used together clearly more than chance? (log-odds z>1.64, seen in >=3 recipes there)
import sqlite3,os,math,collections as C,itertools
c=sqlite3.connect(os.path.join(os.path.dirname(__file__),'..','data','knowledge.db'))
ing=C.defaultdict(set)
for r,i in c.execute("select distinct recipe_id,ingredient_id from recipe_line_ingredient"): ing[r].add(i)
cu=C.defaultdict(set)
for r,k in c.execute("select recipe_id,cuisine from recipe_cuisine"):
    if r in ing: cu[k].add(r)
cu={k:v for k,v in cu.items() if len(v)>=25}
print({k:len(v) for k,v in cu.items()})
import random
def run(shuffle=False,seed=0):
    rnd=random.Random(seed);hits=C.defaultdict(list)
    for k,rs in cu.items():
        L=[sorted(ing[r]) for r in rs]
        if shuffle: # keep recipe sizes and ingredient popularity, break the pairs
            cols=[set(x) for x in L]
            for _ in range(30*sum(map(len,L))):
                a,b=rnd.sample(range(len(L)),2)
                x=rnd.choice(tuple(cols[a])) if cols[a] else None;y=rnd.choice(tuple(cols[b])) if cols[b] else None
                if x and y and x not in cols[b] and y not in cols[a]: cols[a]-={x};cols[a]|={y};cols[b]-={y};cols[b]|={x}
            L=[sorted(x) for x in cols]
        n=len(L);f=C.Counter(i for x in L for i in x);p=C.Counter(q for x in L for q in itertools.combinations(x,2))
        for (a,b),o in p.items():
            if o<3: continue
            e=f[a]*f[b]/n;s=math.sqrt(e*(1-f[a]/n)*(1-f[b]/n)) or 9e9
            if (o-e)/s>1.64: hits[a,b].append((k,round(o/e,1)))
    return hits
h=run()
def dist(h): return sorted(C.Counter(len(v) for v in h.values()).items())
print('real',dist(h))
for s in range(5): print('shuffled',dist(run(True,s)))
for (a,b),v in sorted(h.items(),key=lambda x:-len(x[1]))[:22]: print(a,'+',b,len(v),', '.join(k for k,_ in v))
one=[(max(x for _,x in v),a,b,v[0][0]) for (a,b),v in h.items() if len(v)==1 and v[0][0] in('thai','japanese','indian','mexican','italian')]
print(sorted(one,reverse=True)[:12])
