from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids
from app.db.models import AuditLog, User

router = APIRouter(prefix="/api", tags=["audit"])


@router.get("/audit")
def list_audit(limit: int = 100, db: Session = Depends(get_db),
               me: User = Depends(get_current_user)):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    q = select(AuditLog).order_by(desc(AuditLog.created_at))
    # subtree-scope: a non-admin manager only sees actions by users in their
    # subtree (admins stay global). actor_id is NULL for System/AI rows, which a
    # non-admin's visible set never contains, so those are correctly excluded.
    if not me.is_admin:
        q = q.where(AuditLog.actor_id.in_(visible_user_ids(db, me)))
    rows = db.execute(q.limit(min(limit, 500))).scalars().all()
    return [{
        "id": str(a.id), "actorName": a.actor_name, "viaAi": a.via_ai,
        "action": a.action, "entity": a.entity, "entityId": a.entity_id,
        "detail": a.detail, "createdAt": a.created_at.isoformat(),
    } for a in rows]
