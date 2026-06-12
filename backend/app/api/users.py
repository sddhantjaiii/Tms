import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, can_view, visible_user_ids
from app.db.models import User
from app.schemas import UserOut

router = APIRouter(prefix="/api", tags=["users"])


@router.get("/users")
def list_users(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    users = db.execute(
        select(User).options(joinedload(User.project), joinedload(User.manager))
        .where(User.id.in_(ids)).order_by(User.name)
    ).unique().scalars().all()
    return [
        UserOut.from_user(u).model_dump() | {
            "projectName": u.project.name if u.project else None,
            "managerName": u.manager.name if u.manager else None,
        } for u in users
    ]


@router.get("/users/{user_id}")
def get_user(user_id: uuid.UUID, db: Session = Depends(get_db),
             me: User = Depends(get_current_user)):
    if not can_view(db, me, user_id):
        raise HTTPException(403, "Not allowed")
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Not found")
    return UserOut.from_user(u).model_dump() | {
        "projectName": u.project.name if u.project else None,
        "managerName": u.manager.name if u.manager else None,
        "canManage": can_manage(db, me, user_id),
    }
