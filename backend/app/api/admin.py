import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.deps import get_db, require_admin
from app.core.security import hash_password
from app.db.models import Project, User
from app.services.audit import log_audit

router = APIRouter(prefix="/api/admin", tags=["admin"])


def would_create_cycle(db: Session, user_id: uuid.UUID,
                       manager_id: uuid.UUID | None) -> bool:
    current, hops = manager_id, 0
    while current and hops < 50:
        if current == user_id:
            return True
        current = db.execute(select(User.manager_id)
                             .where(User.id == current)).scalar_one_or_none()
        hops += 1
    return False


class UserCreate(BaseModel):
    name: str
    email: str
    password: str | None = None
    roleTitle: str | None = None
    managerId: uuid.UUID | None = None
    projectId: uuid.UUID | None = None


class UserPatch(BaseModel):
    name: str | None = None
    email: str | None = None
    roleTitle: str | None = None
    managerId: uuid.UUID | None = None
    projectId: uuid.UUID | None = None
    allocationPct: int | None = None
    isAdmin: bool | None = None
    active: bool | None = None
    newPassword: str | None = None


@router.post("/users")
def create_user(body: UserCreate, db: Session = Depends(get_db),
                me: User = Depends(require_admin)):
    if not body.name.strip() or not body.email.strip():
        raise HTTPException(400, "Name and email are required")
    if body.password and len(body.password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    # begin_nested BEFORE db.add so the savepoint is established first;
    # if flush raises IntegrityError the savepoint rollback won't kill the
    # outer test-fixture transaction.
    sp = db.begin_nested()
    try:
        u = User(name=body.name.strip(), email=body.email.lower().strip(),
                 password_hash=hash_password(body.password) if body.password else None,
                 role_title=body.roleTitle or "Team Member",
                 manager_id=body.managerId, project_id=body.projectId)
        db.add(u)
        db.flush()
        sp.commit()
        db.commit()
    except IntegrityError:
        sp.rollback()
        raise HTTPException(409, "That email is already in use")
    db.refresh(u)
    log_audit(db, actor=me, action="user.create", entity="user", entity_id=str(u.id),
              detail={"email": u.email})
    return {"id": str(u.id)}


@router.patch("/users/{user_id}")
def update_user(user_id: uuid.UUID, body: UserPatch, db: Session = Depends(get_db),
                me: User = Depends(require_admin)):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Not found")
    data = body.model_dump(exclude_unset=True)

    # Validate EVERYTHING before touching the ORM object, so a 400 can never
    # leave a partially-mutated identity-map entry (or a dangling savepoint).
    if "name" in data and not (data["name"] or "").strip():
        raise HTTPException(400, "Name can't be empty")
    if "email" in data and not (data["email"] or "").strip():
        raise HTTPException(400, "Email can't be empty")
    if "managerId" in data and data["managerId"] \
            and would_create_cycle(db, user_id, data["managerId"]):
        raise HTTPException(400, "That manager assignment would create a reporting cycle")
    if "allocationPct" in data:
        pct = data["allocationPct"]
        if pct is None or pct < 0 or pct > 100:
            raise HTTPException(400, "Allocation must be between 0 and 100")
    if user_id == me.id and (data.get("isAdmin") is False or data.get("active") is False):
        raise HTTPException(400,
            "You can't remove your own admin access or deactivate yourself")
    if data.get("newPassword") and len(data["newPassword"]) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")

    # All inputs valid — apply mutations inside a SAVEPOINT so an
    # IntegrityError on flush (duplicate email) only rolls back this
    # savepoint and leaves the outer test-fixture transaction intact.
    sp = db.begin_nested()
    if "name" in data:
        u.name = data["name"].strip()
    if "email" in data:
        u.email = data["email"].lower().strip()
    if "roleTitle" in data:
        u.role_title = data["roleTitle"] or "Team Member"
    if "managerId" in data:
        u.manager_id = data["managerId"]
    if "projectId" in data:
        u.project_id = data["projectId"]
    if "allocationPct" in data:
        u.allocation_pct = data["allocationPct"]
    if "isAdmin" in data:
        u.is_admin = bool(data["isAdmin"])
    if "active" in data:
        u.active = bool(data["active"])
    password_changed = False
    if data.get("newPassword"):
        u.password_hash = hash_password(data["newPassword"])
        password_changed = True
    try:
        db.flush()
        sp.commit()
        db.commit()
    except IntegrityError:
        sp.rollback()
        raise HTTPException(409, "That email is already in use")
    log_audit(db, actor=me,
              action="user.update+password_reset" if password_changed else "user.update",
              entity="user", entity_id=str(user_id))
    return {"ok": True, "passwordChanged": password_changed}


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


@router.post("/projects")
def create_project(body: ProjectCreate, db: Session = Depends(get_db),
                   me: User = Depends(require_admin)):
    if not body.name.strip():
        raise HTTPException(400, "Name required")
    # begin_nested BEFORE db.add so the savepoint is established first.
    sp = db.begin_nested()
    try:
        p = Project(name=body.name.strip(), description=body.description)
        db.add(p)
        db.flush()
        sp.commit()
        db.commit()
    except IntegrityError:
        sp.rollback()
        raise HTTPException(409, "Project already exists")
    db.refresh(p)
    log_audit(db, actor=me, action="project.create", entity="project",
              detail={"name": p.name})
    return {"id": str(p.id)}


@router.delete("/projects/{project_id}")
def delete_project(project_id: uuid.UUID, db: Session = Depends(get_db),
                   me: User = Depends(require_admin)):
    p = db.get(Project, project_id)
    if p:
        db.delete(p); db.commit()
        log_audit(db, actor=me, action="project.delete", entity="project",
                  entity_id=str(project_id))
    return {"ok": True}
