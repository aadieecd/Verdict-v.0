"""Transparent rubric; not fitted to historical contest outcomes."""
import re
WEIGHTS={'algorithm':25,'prerequisites':20,'insight':20,'implementation':15,'mathematics':10,'edge_cases':10}
PATTERNS={'algorithm':r'dynamic programming|segment tree|shortest path|maximum flow|suffix array|binary search|greedy|graph traversal','prerequisites':r'fenwick|segment tree|disjoint set|modular inverse|graph|recurrence|bitmask','insight':r'invariant|exchange argument|reduction|monotonic|optimal substructure|proof by contradiction','implementation':r'lazy propagation|coordinate compression|backtracking|multiple states|reconstruction','mathematics':r'combinatorics|number theory|modular inverse|gcd|probability|matrix exponentiation','edge_cases':r'overflow|duplicates|disconnected|empty|negative|boundary|zero'}
def estimate(p, ai=None):
    text=p.statement+'\n'+p.editorial
    factors=[]
    for name,weight in WEIGHTS.items():
        hits=sorted(set(re.findall(PATTERNS[name],text.lower())))
        value=min(4,len(hits)*1.25)
        factors.append(dict(name=name,weight=weight,value=value,evidence=hits))
    raw=sum(f['weight']*f['value']/4 for f in factors)
    basic=p.family in ('max','min','sum')
    known=basic or any(f['evidence'] for f in factors)
    if not known and not ai:
        return dict(low=None,high=None,reason='Insufficient recognised concepts; manual review required.',factors=factors,confidence='insufficient evidence',ai=ai,anchors=[])
    center=800+raw*27
    if ai: center=(center+ (ai['low']+ai['high'])/2)/2 if known else (ai['low']+ai['high'])/2
    radius=200 if basic and not raw else 400
    low=max(800,round((center-radius)/100)*100); high=min(3500,round((center+radius)/100)*100)
    return dict(low=low,high=high,reason='Weighted concept rubric'+(' blended with AI estimate' if ai else '')+'; keyword evidence is not proof of required concepts.',factors=factors,confidence='heuristic only',ai=ai,anchors=['800–1000: basic traversal','1200–1600: common search or greedy patterns','1800–2400: multi-concept algorithms','2500+: advanced combinations (illustrative bands)'])
