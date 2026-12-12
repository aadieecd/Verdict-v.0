"""Bounded differential tests for explicitly supported flat integer arrays."""
import os, random, re
from .runner import run, enabled

def generate(p):
    # Require explicit bounds; never infer valid inputs from arbitrary prose.
    text=p.constraints.replace('≤','<=').replace('−','-')
    n=re.search(r'(\d+)\s*<=\s*N\s*<=\s*(\d+)',text,re.I)
    a=re.search(r'(-?\d+)\s*<=\s*A\[i\]\s*<=\s*(-?\d+)',text,re.I)
    if not n or not a: return []
    lo,hi=map(int,n.groups()); low,high=map(int,a.groups())
    if not 1<=lo<=hi or lo>256 or not -10**12<=low<=high<=10**12: return []
    size=min(hi,max(lo,8)); rng=random.Random(42); zero=max(low,min(high,0))
    candidates=[('minimum length',[low]*lo),('upper boundary',[high]*size),('lower boundary',[low]*size),('alternating extremes',[low if i%2==0 else high for i in range(size)]),('zero or nearest valid value',[zero]*size),('seeded random',[rng.randint(low,high) for _ in range(size)]),('descending',sorted([rng.randint(low,high) for _ in range(size)],reverse=True)),('bounded stress',[high]*min(hi,256))]
    seen=set(); result=[]
    for name,arr in candidates:
        key=tuple(arr)
        if key not in seen: seen.add(key); result.append((name,arr))
    return result[:6]

def test(p):
    result={'status':'skipped','cases':[],'detail':'Opt-in testing supports flat integer max/min/sum arrays only; additional constraints require manual review.'}
    if os.getenv('VERDICT_ADVERSARIAL','0')!='1' or not enabled() or not p.code.strip() or p.family not in ('max','min','sum'): return result
    cases=generate(p)
    if not cases: result['detail']='Explicit N and A[i] bounds required (minimum length at most 256).'; return result
    oracle={'max':max,'min':min,'sum':sum}[p.family]
    for name,arr in cases:
        sample=' '.join(map(str,arr)); expected=str(oracle(arr)); r=run(p.code,p.language,sample,expected)
        result['cases'].append(dict(name=name,input=sample,expected=expected,**{k:v for k,v in r.items() if k!='expected'}))
        if r['status']!='passed': break
    result['status']='passed' if all(c['status']=='passed' for c in result['cases']) else 'incomplete' if result['cases'][-1]['status'] in ('unavailable','skipped') else 'counterexample'
    result['detail']='Seed 42; at most six cases, 256 elements each; stops on first non-pass. Assumes only declared numeric bounds and flat array input. Passing is not a correctness proof.'
    return result
