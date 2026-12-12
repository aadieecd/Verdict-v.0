import hashlib, secrets, time, hmac, os, re
from fastapi import HTTPException, Request
from sqlalchemy import String, Integer, select, delete
from sqlalchemy.orm import Mapped, mapped_column, Session
from .database import Base, engine
class User(Base):
    __tablename__='users'
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(String(254),unique=True)
    password: Mapped[str]=mapped_column(String(200))
class LoginSession(Base):
    __tablename__='login_sessions'
    token: Mapped[str]=mapped_column(String(64),primary_key=True)
    user_id: Mapped[int]=mapped_column(Integer,index=True)
    expires: Mapped[int]=mapped_column(Integer)
Base.metadata.create_all(engine)
def digest(token): return hashlib.sha256(token.encode()).hexdigest()
def password_hash(password,salt): return hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1).hex()
def current(request:Request):
    token=request.cookies.get('verdict_session','')
    with Session(engine) as s:
        row=s.get(LoginSession,digest(token)) if token else None
        if not row or row.expires<=time.time(): raise HTTPException(401,'Sign in required')
        user=s.get(User,row.user_id)
        if not user: raise HTTPException(401,'Sign in required')
        return user.id

def authenticate(email,password,register,response,request):
    email=email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or not 10<=len(password)<=128: raise HTTPException(400,'Valid email and password of 10–128 characters required')
    with Session(engine) as s:
        user=s.scalar(select(User).where(User.email==email))
        if register:
            if user: raise HTTPException(409,'Account already exists')
            salt=secrets.token_bytes(16); user=User(email=email,password=salt.hex()+':'+password_hash(password,salt)); s.add(user)
            from sqlalchemy.exc import IntegrityError
            try: s.flush()
            except IntegrityError: raise HTTPException(409,'Account already exists')
        else:
            salt,expected=user.password.split(':') if user else ('00'*16,'0'*128)
            if not hmac.compare_digest(password_hash(password,bytes.fromhex(salt)),expected) or not user: raise HTTPException(401,'Invalid credentials')
        old=request.cookies.get('verdict_session')
        if old: s.execute(delete(LoginSession).where(LoginSession.token==digest(old)))
        s.execute(delete(LoginSession).where(LoginSession.expires<=int(time.time())))
        token=secrets.token_urlsafe(32); s.add(LoginSession(token=digest(token),user_id=user.id,expires=int(time.time())+86400)); s.commit()
    response.set_cookie('verdict_session',token,httponly=True,samesite='strict',secure=os.getenv('VERDICT_SECURE_COOKIE')=='1',max_age=86400)
    return {'status':'ok'}
def logout(request,response):
    with Session(engine) as s:
        s.execute(delete(LoginSession).where(LoginSession.token==digest(request.cookies.get('verdict_session','')))); s.commit()
    response.delete_cookie('verdict_session'); return {'status':'ok'}
