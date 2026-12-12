from pathlib import Path
from datetime import datetime, timezone
from typing import Literal
import math,re,os,logging
from .ai_engine import review
from .runner import run, enabled
from .difficulty import estimate
from .adversarial import test
from fastapi import FastAPI, Query, Request, Response, Depends, HTTPException
from fastapi.responses import RedirectResponse
from . import auth, recovery
from . import database
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app=FastAPI(title='VERDICT API',version='0.15.0')
class Problem(BaseModel):
    title: str = Field(default='',max_length=200)
    statement: str = Field(default='',max_length=50000)
    constraints: str = Field(default='',max_length=10000)
    n: str | int = ''
    language: Literal['python','c','cpp']='python'
    code: str = Field(default='',max_length=50000)
    complexity: Literal['O(n)','O(n log n)','O(n²)','O(1)']='O(n)'
    rating: str | int = ''
    editorial: str = Field(default='',max_length=50000)
    family: Literal['max','min','sum','other']='other'
    sample: str = Field(default='',max_length=50000)
    output: str = Field(default='',max_length=1000)
    tests: str = Field(default='',max_length=100000)

def parse(s):
    tokens=s.split()
    if not tokens or any(not re.fullmatch(r'[+-]?\d{1,16}',x) for x in tokens): return None
    a=list(map(int,tokens))
    return a if all(abs(x)<=9007199254740991 for x in a) else None

def integer(s):
    try: return int(s) if re.fullmatch(r'[+-]?\d{1,16}',str(s).strip()) else None
    except ValueError: return None

@app.get('/api/health')
def health(): return {'status':'ok','engine':'python-rule-based','version':'0.13.0','execution_enabled':enabled(),'ai_configured':bool(os.getenv('GEMINI_API_KEY'))}

@app.post('/api/audit')
def audit(p:Problem, persist: bool = False, parent_id: int | None = Query(None, ge=1), owner_id:int=Depends(auth.current)):
    issues=[]
    def add(level,name,detail): issues.append(dict(level=level,name=name,detail=detail))
    if not p.statement.strip() or not p.constraints.strip(): add('critical','Missing problem information','Statement and constraints are required.')
    else: add('pass','Required fields','Statement and constraints are present.')
    if re.search(r'second[- ](?:largest|smallest)',p.statement,re.I) and not re.search(r'distinct|duplicate',p.statement,re.I): add('warning','Potential ambiguity','Clarify whether duplicate values count.')
    a=parse(p.sample); expected=None
    if a and p.family!='other':
        expected=str({'max':max,'min':min,'sum':sum}[p.family](a))
        if p.output.strip()==expected: add('pass','Sample output','Independent calculation agrees: '+expected)
        else: add('critical','Sample mismatch',f'Published: {p.output}; calculated: {expected}')
    else: add('warning','Sample not verified','No independent verifier for this input; AI review is not execution.')
    n=integer(p.n)
    if n is None or not 1<=n<=9007199254740991: add('warning','Constraint review','Enter a positive maximum N within supported range.')
    else:
        ops={'O(n²)':n*n,'O(n log n)':n*math.log2(n),'O(1)':1,'O(n)':n}[p.complexity]
        add('warning' if ops>1e8 else 'pass','Declared complexity',f'{round(ops):,} estimated operations; heuristic only, not a runtime guarantee.')
    rating=integer(p.rating)
    editorial=bool(re.search(r'complexity|O\(',p.editorial,re.I))
    add('pass' if editorial else 'warning','Editorial completeness','Complexity notation present; proof still needs review.' if editorial else 'Add complexity analysis and correctness reasoning.')
    tests=[a for line in p.tests.splitlines() if (a:=parse(line))]
    checks={'single element':any(len(t)==1 for t in tests),'all negative':any(all(x<0 for x in t) for t in tests),'zero':any(0 in t for t in tests),'duplicates':any(len(set(t))<len(t) for t in tests)}
    missing=[k for k,v in checks.items() if not v]
    if p.family!='other': add('warning' if missing else 'pass','Coverage categories','Not observed: '+', '.join(missing)+'. Include only if constraints permit.' if missing else 'Basic categories observed; coverage is not exhaustive.')
    execution=run(p.code,p.language,p.sample,p.output)
    status=execution['status']
    add('pass' if status=='passed' else 'warning' if status in ('unavailable','skipped') else 'critical','Reference code and proof', 'Execution: '+status+'. '+execution['detail']+' Sample agreement is not a proof of correctness.')
    ai_status='not configured'; model=None; difficulty=None
    if os.getenv('GEMINI_API_KEY'):
        try:
            result,model=review(p.model_dump())
            difficulty={'low':result.difficulty_low,'high':result.difficulty_high,'reason':result.difficulty_reason}
            for f in result.findings[:12]:
                issues.append(dict(level=f.severity,name=f.category+': '+f.title,detail=f.evidence,fix=f.recommendation,source='AI review — unverified'))
            ai_status='completed'
        except Exception as exc:
            logging.warning('AI review failed: %s',type(exc).__name__)
            ai_status='failed'
    difficulty=estimate(p,difficulty)
    if difficulty['low'] is None: add('warning','Difficulty','Insufficient evidence for a rating; manual review required.')
    elif rating is None or not difficulty['low']<=rating<=difficulty['high']: add('warning','Difficulty estimate',f"Setter rating outside heuristic range {difficulty['low']}–{difficulty['high']}; review manually.")
    else: add('pass','Difficulty estimate','Setter rating within heuristic range; not empirically validated.')
    adversarial=test(p)
    if adversarial['status']=='counterexample': add('warning','Adversarial counterexample','Reference failed a generated case; verify input assumptions before treating it as a confirmed bug.')
    elif adversarial['status']=='passed': add('pass','Adversarial tests','All generated cases passed; bounded coverage only.')
    score=max(0,100-sum({'critical':20,'warning':5,'pass':0}[i['level']] for i in issues))
    report = dict(title=p.title or 'Untitled',score=score,issues=issues,date=datetime.now(timezone.utc).isoformat(),expected=expected,problem=p.model_dump(),engine='hybrid-ai' if ai_status=='completed' else 'python-rule-based',ai_status=ai_status,model=model,difficulty=difficulty,execution=execution,adversarial=adversarial)

    return database.save(report,parent_id,owner_id) if persist else report

@app.get('/api/audits')
def list_audits(owner_id:int=Depends(auth.current)): return database.history(owner_id)

@app.get('/api/audits/{audit_id}')
def get_audit(audit_id:int,owner_id:int=Depends(auth.current)): return database.get(audit_id,owner_id)

@app.delete('/api/audits')
def clear_audits(owner_id:int=Depends(auth.current)):
    database.clear(owner_id)
    return {'status':'cleared'}

class Credentials(BaseModel):
    email:str=Field(max_length=254)
    password:str=Field(max_length=128)
@app.post('/api/auth/register')
def register(p:Credentials,response:Response,request:Request): return auth.authenticate(p.email,p.password,True,response,request)
@app.post('/api/auth/login')
def login(p:Credentials,response:Response,request:Request): return auth.authenticate(p.email,p.password,False,response,request)
@app.post('/api/auth/logout')
def logout(request:Request,response:Response): return auth.logout(request,response)
@app.get('/api/auth/me')
def me(owner_id:int=Depends(auth.current)): return {'id':owner_id}
class RecoveryRequest(BaseModel):
    email:str=Field(max_length=254)
class ResetRequest(BaseModel):
    token:str=Field(min_length=20,max_length=128)
    password:str=Field(min_length=10,max_length=128)
@app.post('/api/auth/forgot-password')
def forgot(p:RecoveryRequest): return recovery.request_reset(p.email)
@app.post('/api/auth/reset-password')
def reset_password(p:ResetRequest): return recovery.reset(p.token,p.password)
@app.middleware('http')
async def protect(request:Request,call_next):
    path=request.url.path
    if request.method in ('POST','DELETE','PUT','PATCH') and path.startswith('/api/'):
        origin=request.headers.get('origin')
        if origin and origin != str(request.base_url).rstrip('/'):
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail':'Origin rejected'},403)
    if path in ('/dashboard.html','/workspace.html','/analysis.html','/report.html','/revision.html','/history.html'):
        try: auth.current(request)
        except HTTPException: return RedirectResponse('/login.html',303)
    response=await call_next(request)
    if path.startswith('/api/') or path.endswith('.html'): response.headers['Cache-Control']='no-store'
    return response

app.mount('/',StaticFiles(directory=Path(__file__).resolve().parents[1]/'frontend',html=True),name='frontend')
