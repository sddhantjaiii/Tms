"""Utilization routes (B1).

GET  /api/utilization?userId=&month=  -> derived_allocation (self or manager-of)
POST /api/utilization/recompute?userId=&date=  -> {signals} (manager-of)
"""
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, can_view
from app.db.models import User
from app.services.audit import log_audit
from app.services.dates import month_key, today_key
from app.services.util_svc import compute_utilization_for_user, derived_allocation

router = APIRouter(prefix="/api", tags=["utilization"])


@router.get("/utilization")
def get_utilization(userId: uuid.UUID, month: date | None = Query(default=None),
                    db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    if not can_view(db, me, userId):
        raise HTTPException(403, "Not allowed")
    return derived_allocation(db, userId, month_key(month))


@router.post("/utilization/recompute")
def recompute(userId: uuid.UUID, date: date | None = Query(default=None),
              db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    if not can_manage(db, me, userId):
        raise HTTPException(403, "Manager access required")
    user = db.get(User, userId)
    if not user:
        raise HTTPException(404, "User not found")
    day = date or today_key()
    count = compute_utilization_for_user(db, user, day)
    log_audit(db, actor=me, action="utilization.recompute", entity="user",
              entity_id=str(userId), detail={"date": day.isoformat(), "signals": count})
    return {"signals": count}
