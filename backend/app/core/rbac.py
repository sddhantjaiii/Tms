import uuid
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.db.models import User

SUBTREE_SQL = text("""
    WITH RECURSIVE subtree AS (
        SELECT id FROM users WHERE id = :root
        UNION ALL
        SELECT u.id FROM users u JOIN subtree s ON u.manager_id = s.id
    )
    SELECT id FROM subtree
""")


def visible_user_ids(db: Session, me: User) -> list[uuid.UUID]:
    if me.is_admin:
        return list(db.execute(select(User.id)).scalars())
    return list(db.execute(SUBTREE_SQL, {"root": str(me.id)}).scalars())


def can_view(db: Session, me: User, target_id: uuid.UUID) -> bool:
    if me.is_admin or me.id == target_id:
        return True
    return target_id in set(visible_user_ids(db, me))


def can_manage(db: Session, me: User, target_id: uuid.UUID) -> bool:
    if me.is_admin:
        return True
    if me.id == target_id:
        return False
    return target_id in set(visible_user_ids(db, me))


def is_manager(db: Session, me: User) -> bool:
    if me.is_admin:
        return True
    return len(visible_user_ids(db, me)) > 1
