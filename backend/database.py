from pathlib import Path
import os
from sqlalchemy import create_engine, Integer, String, JSON, ForeignKey, select, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from fastapi import HTTPException

path = Path(os.getenv('VERDICT_DB_PATH', str(Path(__file__).resolve().parents[1]/'data'/'verdict.db'))).resolve()
path.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine('sqlite:///'+str(path), connect_args={'timeout': 15})
class Base(DeclarativeBase): pass
class Audit(Base):
    __tablename__='owned_audits'
    owner_id: Mapped[int]=mapped_column(Integer,index=True)
    id: Mapped[int]=mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int|None]=mapped_column(ForeignKey('owned_audits.id'), nullable=True)
    title: Mapped[str]=mapped_column(String(200))
    report: Mapped[dict]=mapped_column(JSON)
    __table_args__={'sqlite_autoincrement':True}
Base.metadata.create_all(engine)
def save(report, parent_id=None, owner_id=None):
    with Session(engine) as s:
        if parent_id is not None:
            parent=s.get(Audit,parent_id)
            if parent is None or parent.owner_id != owner_id: raise HTTPException(404,'Revision parent not found')
            report['baseline']={k:parent.report[k] for k in ('title','score','date')}
        row=Audit(owner_id=owner_id,title=report['title'],report=report,parent_id=parent_id)
        s.add(row); s.commit(); s.refresh(row)
        return dict(row.report,id=row.id,parent_id=row.parent_id)
def history(owner_id):
    with Session(engine) as s:
        return [dict(r.report,id=r.id,parent_id=r.parent_id) for r in s.scalars(select(Audit).where(Audit.owner_id==owner_id).order_by(Audit.id.desc()))]
def get(audit_id,owner_id):
    with Session(engine) as s:
        r=s.get(Audit,audit_id)
        if r is None or r.owner_id != owner_id: raise HTTPException(404,'Audit not found')
        return dict(r.report,id=r.id,parent_id=r.parent_id)
def clear(owner_id):
    with Session(engine) as s:
        s.execute(delete(Audit).where(Audit.owner_id==owner_id)); s.commit()
