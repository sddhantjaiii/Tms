import io
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload
from openpyxl import Workbook
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, is_manager, visible_user_ids
from app.db.models import MonthlyReview, User, utcnow
from app.services.audit import log_audit
from app.services.dates import shift_month

router = APIRouter(prefix="/api", tags=["reviews"])


class ReviewIn(BaseModel):
    userId: uuid.UUID
    month: date
    project: str | None = None
    coreTasks: str | None = None
    allocationPct: int = 100
    status: str = "On Track"
    tasksPlanned: int = 0
    tasksCompleted: int = 0
    perfScore: float | None = None
    remarks: str | None = None


def review_out(r: MonthlyReview) -> dict:
    return {
        "id": str(r.id), "userId": str(r.user_id), "userName": r.user.name,
        "userRole": r.user.role_title, "month": r.month.isoformat(),
        "project": r.project, "coreTasks": r.core_tasks,
        "allocationPct": r.allocation_pct, "status": r.status,
        "tasksPlanned": r.tasks_planned, "tasksCompleted": r.tasks_completed,
        "perfScore": float(r.perf_score) if r.perf_score is not None else None,
        "remarks": r.remarks,
    }


@router.get("/reviews")
def list_reviews(month: date | None = None, userId: uuid.UUID | None = None,
                 db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    q = (select(MonthlyReview).options(joinedload(MonthlyReview.user))
         .where(MonthlyReview.user_id.in_(ids)))
    if month:  # omit month → full history (the member page's perf-history table)
        q = q.where(MonthlyReview.month == month)
    if userId:
        if userId not in set(ids):
            raise HTTPException(403, "Not allowed")
        q = q.where(MonthlyReview.user_id == userId)
    q = q.order_by(MonthlyReview.month.desc())
    return [review_out(r) for r in db.execute(q).scalars().all()]


@router.put("/reviews")
def upsert_review(body: ReviewIn, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    if not can_manage(db, me, body.userId):
        raise HTTPException(403, "Manager access required")
    score = max(1.0, min(5.0, body.perfScore)) if body.perfScore is not None else None
    values = dict(
        user_id=body.userId, month=body.month, project=body.project,
        core_tasks=body.coreTasks,
        allocation_pct=max(0, min(100, body.allocationPct)),
        status=body.status or "On Track",
        tasks_planned=max(0, min(1000, body.tasksPlanned)),
        tasks_completed=max(0, min(1000, body.tasksCompleted)),
        perf_score=score, remarks=body.remarks, updated_at=utcnow(),
    )
    stmt = pg_insert(MonthlyReview).values(**values).on_conflict_do_update(
        index_elements=["user_id", "month"],
        set_={k: v for k, v in values.items() if k not in ("user_id", "month")},
    )
    db.execute(stmt); db.commit()
    log_audit(db, actor=me, action="review.upsert", entity="monthly_review",
              entity_id=f"{body.userId}/{body.month}",
              detail={"status": values["status"], "score": score})
    return {"ok": True}


class CopyIn(BaseModel):
    month: date


@router.post("/reviews/copy")
def copy_previous(body: CopyIn, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    prev = shift_month(body.month, -1)
    ids = visible_user_ids(db, me)
    prev_rows = db.execute(select(MonthlyReview).where(
        MonthlyReview.month == prev, MonthlyReview.user_id.in_(ids))).scalars().all()
    have = set(db.execute(select(MonthlyReview.user_id).where(
        MonthlyReview.month == body.month,
        MonthlyReview.user_id.in_(ids))).scalars())
    copied = 0
    for r in prev_rows:
        if r.user_id in have:
            continue
        db.add(MonthlyReview(user_id=r.user_id, month=body.month, project=r.project,
                             core_tasks=r.core_tasks, allocation_pct=r.allocation_pct,
                             status="On Track", tasks_planned=0, tasks_completed=0))
        copied += 1
    db.commit()
    if copied:
        log_audit(db, actor=me, action="review.copy_month", entity="monthly_review",
                  entity_id=str(body.month), detail={"copied": copied, "from": str(prev)})
    return {"copied": copied}


@router.get("/reviews/export")
def export_xlsx(month: date, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)
                         .order_by(User.name)).scalars().all()
    reviews = {r.user_id: r for r in db.execute(
        select(MonthlyReview).where(MonthlyReview.month == month,
                                    MonthlyReview.user_id.in_(ids))).scalars()}
    wb = Workbook()
    ws = wb.active
    ws.title = "Monthly Performance Tracker"
    ws.append(["IT Team Monthly Resource Allocation & Performance Tracker"])
    ws.append([f"Reporting Period: {month.strftime('%B %Y')}"])
    ws.append([])
    ws.append(["Resource Name", "Role", "Assigned Project",
               "Core Tasks / Key Responsibilities", "Allocation %", "Current Status",
               "Tasks Planned", "Tasks Completed", "Perf. Score (1-5)",
               "Completion Rate", "Key Blockers / Remarks"])
    planned = completed = 0
    scores: list[float] = []
    for m in members:
        r = reviews.get(m.id)
        rate = (r.tasks_completed / r.tasks_planned) if r and r.tasks_planned else None
        if r:
            planned += r.tasks_planned; completed += r.tasks_completed
            if r.perf_score:
                scores.append(float(r.perf_score))
        ws.append([m.name, m.role_title, r.project if r else "",
                   r.core_tasks if r else "",
                   (r.allocation_pct if r else m.allocation_pct) / 100,
                   r.status if r else "", r.tasks_planned if r else 0,
                   r.tasks_completed if r else 0,
                   float(r.perf_score) if r and r.perf_score else "",
                   rate if rate is not None else "", r.remarks if r else ""])
    ws.append(["Average / Total", "", "", "", "", "", planned, completed,
               round(sum(scores) / len(scores), 2) if scores else "",
               (completed / planned) if planned else "", ""])
    for col, w in zip("ABCDEFGHIJK", [22, 18, 22, 40, 12, 14, 12, 14, 14, 14, 40]):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf); buf.seek(0)
    fname = f"Pulse_Tracker_{month.strftime('%Y-%m')}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
