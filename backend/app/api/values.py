import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db, require_admin
from app.db.models import VALUE_TIERS, CompanyValue, User
from app.services.audit import log_audit
from app.services.recognition import value_out

router = APIRouter(prefix="/api", tags=["values"])


class ValueIn(BaseModel):
    key: str
    label: str
    icon: str
    colorClass: str
    tier: str = "standard"
    sortOrder: int = 0
    active: bool = True


class ValuePatch(BaseModel):
    label: str | None = None
    icon: str | None = None
    colorClass: str | None = None
    tier: str | None = None
    sortOrder: int | None = None
    active: bool | None = None


@router.get("/values")
def list_values(active: bool | None = None, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    q = select(CompanyValue).order_by(CompanyValue.sort_order)
    if active is not None:
        q = q.where(CompanyValue.active == active)
    return [value_out(v) for v in db.execute(q).scalars().all()]


@router.post("/values")
def create_value(body: ValueIn, db: Session = Depends(get_db),
                 me: User = Depends(require_admin)):
    if not body.key.strip() or not body.label.strip():
        raise HTTPException(400, "Key and label are required")
    if body.tier not in VALUE_TIERS:
        raise HTTPException(400, "Invalid tier")
    # begin_nested BEFORE db.add so the savepoint is established first.
    sp = db.begin_nested()
    try:
        v = CompanyValue(key=body.key.strip(), label=body.label.strip(),
                         icon=body.icon, color_class=body.colorClass,
                         tier=body.tier, sort_order=body.sortOrder, active=body.active)
        db.add(v)
        db.flush()
        sp.commit()
        db.commit()
    except IntegrityError:
        sp.rollback()
        raise HTTPException(409, "A value with that key already exists")
    db.refresh(v)
    log_audit(db, actor=me, action="value.create", entity="value", entity_id=str(v.id),
              detail={"key": v.key})
    return {"id": str(v.id)}


@router.patch("/values/{value_id}")
def update_value(value_id: uuid.UUID, body: ValuePatch, db: Session = Depends(get_db),
                 me: User = Depends(require_admin)):
    v = db.get(CompanyValue, value_id)
    if not v:
        raise HTTPException(404, "Not found")
    data = body.model_dump(exclude_unset=True)
    if "label" in data and not (data["label"] or "").strip():
        raise HTTPException(400, "Label can't be empty")
    if "tier" in data and data["tier"] not in VALUE_TIERS:
        raise HTTPException(400, "Invalid tier")
    if "label" in data:
        v.label = data["label"].strip()
    if "icon" in data:
        v.icon = data["icon"]
    if "colorClass" in data:
        v.color_class = data["colorClass"]
    if "tier" in data:
        v.tier = data["tier"]
    if "sortOrder" in data:
        v.sort_order = data["sortOrder"]
    if "active" in data:
        v.active = bool(data["active"])
    db.commit()
    log_audit(db, actor=me, action="value.update", entity="value", entity_id=str(value_id))
    return {"ok": True}


@router.delete("/values/{value_id}")
def delete_value(value_id: uuid.UUID, db: Session = Depends(get_db),
                 me: User = Depends(require_admin)):
    v = db.get(CompanyValue, value_id)
    if v:
        db.delete(v); db.commit()
        log_audit(db, actor=me, action="value.delete", entity="value",
                  entity_id=str(value_id))
    return {"ok": True}
