import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage
from app.db.models import BadgeAward, CompanyValue, User
from app.services import notify
from app.services.audit import log_audit
from app.services.recognition import (
    award_out, create_award, decide_award, leaderboard,
)

router = APIRouter(prefix="/api", tags=["badges"])


def _post_recognition(a: BadgeAward) -> None:
    """Announce an issued + public award to whichever chat webhooks are
    configured. Best-effort — never raises into the request."""
    if not (a.status == "issued" and a.visibility == "public"):
        return
    try:
        notify.post_recognition(
            f"{a.from_user.name} recognized {a.to_user.name} "
            f"with a {a.value.label} badge \U0001F389"
        )
    except Exception:
        pass


class AwardIn(BaseModel):
    toUserId: uuid.UUID
    valueId: uuid.UUID
    note: str | None = None
    visibility: str = "public"


class AwardDecision(BaseModel):
    approve: bool


@router.post("/awards")
def give_award(body: AwardIn, db: Session = Depends(get_db),
               me: User = Depends(get_current_user)):
    if body.toUserId == me.id:
        raise HTTPException(400, "You can't award yourself")
    value = db.get(CompanyValue, body.valueId)
    if not value:
        raise HTTPException(404, "Value not found")
    note = body.note.strip() if body.note else None
    a = create_award(db, me, body.toUserId, value, note, body.visibility)
    log_audit(db, actor=me, action="badge.award", entity="badge_award",
              entity_id=str(a.id), detail={"status": a.status})
    _post_recognition(a)
    return award_out(a)


@router.get("/awards")
def list_awards(toUserId: uuid.UUID | None = None, status: str | None = None,
                db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    q = select(BadgeAward).options(
        joinedload(BadgeAward.from_user), joinedload(BadgeAward.to_user),
        joinedload(BadgeAward.value),
    )
    if toUserId is not None:
        q = q.where(BadgeAward.to_user_id == toUserId)
    if status is not None:
        q = q.where(BadgeAward.status == status)
    awards = db.execute(q.order_by(BadgeAward.created_at.desc())).scalars().all()
    # scope in Python: anyone sees issued+public awards; a party (giver/recipient/
    # approver) sees their own awards regardless of status/visibility; private
    # awards are limited to giver + recipient + admin
    out = []
    for a in awards:
        party = a.from_user_id == me.id or a.to_user_id == me.id or a.approved_by_id == me.id
        if a.visibility == "private" and not (party or me.is_admin):
            continue
        if party or me.is_admin or (a.status == "issued" and a.visibility == "public"):
            out.append(award_out(a))
    return out


@router.get("/awards/pending")
def pending_awards(db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    q = (select(BadgeAward)
         .join(User, BadgeAward.to_user_id == User.id)
         .where(BadgeAward.status == "pending", User.manager_id == me.id)
         .options(joinedload(BadgeAward.from_user), joinedload(BadgeAward.to_user),
                  joinedload(BadgeAward.value))
         .order_by(BadgeAward.created_at.desc()))
    return [award_out(a) for a in db.execute(q).scalars().all()]


@router.post("/awards/{award_id}/decision")
def decide(award_id: uuid.UUID, body: AwardDecision, db: Session = Depends(get_db),
           me: User = Depends(get_current_user)):
    a = db.get(BadgeAward, award_id)
    if not a:
        raise HTTPException(404, "Not found")
    if not (me.is_admin or can_manage(db, me, a.to_user_id)):
        raise HTTPException(403, "Only the recipient's manager can decide")
    if not decide_award(db, me, a, body.approve):
        raise HTTPException(409, "This award has already been decided")
    log_audit(db, actor=me,
              action="badge.approve" if body.approve else "badge.reject",
              entity="badge_award", entity_id=str(a.id))
    if body.approve:
        _post_recognition(a)
    return {"ok": True}


@router.get("/leaderboard")
def get_leaderboard(scope: str = "org", db: Session = Depends(get_db),
                    me: User = Depends(get_current_user)):
    return leaderboard(db)
