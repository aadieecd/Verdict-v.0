import os, time, secrets, smtplib, ssl, logging
from email.message import EmailMessage
from urllib.parse import urlencode
from sqlalchemy import String, Integer, select, delete, update
from sqlalchemy.orm import Mapped, mapped_column, Session
from fastapi import HTTPException
from .database import Base, engine
from .auth import User, LoginSession, digest, password_hash

class ResetToken(Base):
    __tablename__ = 'password_reset_tokens'
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, unique=True)
    expires: Mapped[int] = mapped_column(Integer)
    issued: Mapped[int] = mapped_column(Integer)
Base.metadata.create_all(engine)

def deliver(email, token):
    base = os.getenv('VERDICT_PUBLIC_URL','http://127.0.0.1:8000').rstrip('/')
    link = base + '/reset-password.html#' + urlencode({'token':token})
    msg = EmailMessage()
    msg['Subject'] = 'Reset your VERDICT password'
    msg['From'] = os.environ['SMTP_FROM']
    msg['To'] = email
    msg.set_content('Reset your password within 15 minutes: '+link+'\nIgnore this email if you did not request a reset.')
    with smtplib.SMTP(os.environ['SMTP_HOST'], int(os.getenv('SMTP_PORT','587')), timeout=10) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        if os.getenv('SMTP_USER'): smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
        smtp.send_message(msg)

def request_reset(email):
    result={'message':'If an account exists, a reset link will be sent when email delivery is configured.'}
    now=int(time.time()); token=secrets.token_urlsafe(32)
    with Session(engine) as s:
        user=s.scalar(select(User).where(User.email==email.strip().lower()))
        if not user: return result
        uid=user.id
        old=s.scalar(select(ResetToken).where(ResetToken.user_id==uid))
        if old and now-old.issued<60: return result
        s.execute(delete(ResetToken).where(ResetToken.user_id==uid))
        s.add(ResetToken(token=digest(token),user_id=uid,expires=now+900,issued=now))
        try: s.commit()
        except Exception: s.rollback(); return result
    try: deliver(email.strip().lower(),token)
    except Exception:
        logging.getLogger(__name__).warning('Password reset email delivery failed')
    return result

def reset(token,password):
    if not 10<=len(password)<=128: raise HTTPException(400,'Password must be 10–128 characters')
    with Session(engine) as s:
        row=s.get(ResetToken,digest(token))
        if not row or row.expires<=int(time.time()): raise HTTPException(400,'Invalid or expired reset link')
        uid=row.user_id
        consumed=s.execute(delete(ResetToken).where(ResetToken.token==digest(token),ResetToken.expires>int(time.time())))
        if consumed.rowcount!=1: raise HTTPException(400,'Invalid or expired reset link')
        salt=secrets.token_bytes(16)
        s.execute(update(User).where(User.id==uid).values(password=salt.hex()+':'+password_hash(password,salt)))
        s.execute(delete(LoginSession).where(LoginSession.user_id==uid)); s.commit()
    return {'message':'Password updated. Sign in again.'}
