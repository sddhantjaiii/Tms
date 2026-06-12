import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.db.models import TalkingPoint, User

router = APIRouter(prefix="/api", tags=["talking-points"])


class TPIn(BaseModel):
    withUserId: uuid.UUID
    body: str


class TPPatch(BaseModel):
    resolved: bool


def tp_out(t: TalkingPoint) -> dict:
    return {"id": str(t.id), "withUserId": str(t.with_user_id), "body": t.body,
            "resolved": t.resolved, "sourceType": t.source_type,
            "createdAt": t.created_at.isoformat()}


@router.get("/talking-points")
def list_tps(withUserId: uuid.UUID | None = None, resolved: bool | None = None,
             db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    q = select(TalkingPoint).where(TalkingPoint.owner_id == me.id)
    if withUserId:
        q = q.where(TalkingPoint.with_user_id == withUserId)
    if resolved is not None:
        q = q.where(TalkingPoint.resolved.is_(resolved))
    q = q.order_by(TalkingPoint.created_at.desc())
    return [tp_out(t) for t in db.execute(q).scalars().all()]


@router.post("/talking-points")
def add_tp(body: TPIn, db: Session = Depends(get_db),
           me: User = Depends(get_current_user)):
    if not body.body.strip():
        raise HTTPException(400, "Talking point required")
    if not db.get(User, body.withUserId):
        raise HTTPException(400, "Unknown person")  # avoid a raw FK 500
    t = TalkingPoint(owner_id=me.id, with_user_id=body.withUserId, body=body.body.strip(),
                     source_type="manual")
    db.add(t); db.commit(); db.refresh(t)
    return tp_out(t)


@router.patch("/talking-points/{tp_id}")
def resolve_tp(tp_id: uuid.UUID, body: TPPatch, db: Session = Depends(get_db),
               me: User = Depends(get_current_user)):
    t = db.get(TalkingPoint, tp_id)
    if not t:
        raise HTTPException(404, "Not found")
    if t.owner_id != me.id:
        raise HTTPException(403, "Not your talking point")
    t.resolved = body.resolved
    db.commit()
    return {"ok": True}
