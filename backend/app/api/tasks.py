import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, visible_user_ids
from app.db.models import TASK_STATUSES, Task, User, utcnow
from app.services.audit import log_audit
from app.services.dates import month_key

router = APIRouter(prefix="/api", tags=["tasks"])


class TaskCreate(BaseModel):
    userId: uuid.UUID | None = None
    title: str
    month: date | None = None
    projectId: uuid.UUID | None = None
    startDate: date | None = None
    endDate: date | None = None
    estimateHours: float | None = None
    actualHours: float | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    percentComplete: int | None = None
    weeklyUpdate: str | None = None
    blockers: str | None = None
    startDate: date | None = None
    endDate: date | None = None
    estimateHours: float | None = None
    actualHours: float | None = None


def task_out(t: Task) -> dict:
    estimate = float(t.estimate_hours) if t.estimate_hours is not None else None
    actual = float(t.actual_hours) if t.actual_hours is not None else None
    variance = (actual - estimate) if (estimate is not None and actual is not None) else None
    return {
        "id": str(t.id), "userId": str(t.user_id), "userName": t.user.name,
        "projectId": str(t.project_id) if t.project_id else None,
        "month": t.month.isoformat(), "title": t.title, "status": t.status,
        "startDate": t.start_date.isoformat() if t.start_date else None,
        "endDate": t.end_date.isoformat() if t.end_date else None,
        "percentComplete": t.percent_complete, "weeklyUpdate": t.weekly_update,
        "blockers": t.blockers, "managerComments": t.manager_comments,
        "estimateHours": estimate, "actualHours": actual, "hoursVariance": variance,
    }


def _load_task_checked(db: Session, me: User, task_id: uuid.UUID,
                       manager_only: bool = False) -> Task:
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    manages = can_manage(db, me, task.user_id)
    if manager_only:
        if not manages:
            raise HTTPException(403, "Manager access required")
    elif task.user_id != me.id and not manages:
        raise HTTPException(403, "Not allowed")
    return task


@router.get("/tasks")
def list_tasks(month: date, userId: uuid.UUID | None = None,
               db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    q = (select(Task).options(joinedload(Task.user))
         .where(Task.user_id.in_(ids), Task.month == month).order_by(Task.created_at))
    if userId:
        if userId not in set(ids):
            raise HTTPException(403, "Not allowed")
        q = q.where(Task.user_id == userId)
    return [task_out(t) for t in db.execute(q).scalars().all()]


@router.post("/tasks")
def create_task(body: TaskCreate, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    target = body.userId or me.id
    if target != me.id and not can_manage(db, me, target):
        raise HTTPException(403, "Not allowed")
    if not body.title.strip():
        raise HTTPException(400, "Title required")
    t = Task(user_id=target, title=body.title.strip(), month=body.month or month_key(),
             status="Not Started", project_id=body.projectId,
             start_date=body.startDate, end_date=body.endDate,
             estimate_hours=body.estimateHours, actual_hours=body.actualHours)
    db.add(t); db.commit(); db.refresh(t)
    log_audit(db, actor=me, action="task.create", entity="task", entity_id=str(t.id),
              detail={"title": t.title})
    return task_out(t)


@router.patch("/tasks/{task_id}")
def update_task(task_id: uuid.UUID, body: TaskUpdate, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    task = _load_task_checked(db, me, task_id)
    before = {"status": task.status, "pct": task.percent_complete}
    data = body.model_dump(exclude_unset=True)
    # empty/cleared title keeps the old one — the auto-save UI submits single
    # fields and relies on this (original app behavior)
    if "title" in data and (data["title"] or "").strip():
        task.title = data["title"].strip()
    if "status" in data and data["status"]:
        if data["status"] not in TASK_STATUSES:
            raise HTTPException(400, f"Invalid status: {data['status']}")
        task.status = data["status"]
    if task.status == "Done":
        task.percent_complete = 100
    elif "percentComplete" in data and data["percentComplete"] is not None:
        task.percent_complete = max(0, min(100, data["percentComplete"]))
    for src, dst in [("weeklyUpdate", "weekly_update"), ("blockers", "blockers"),
                     ("startDate", "start_date"), ("endDate", "end_date"),
                     ("estimateHours", "estimate_hours"), ("actualHours", "actual_hours")]:
        if src in data:
            setattr(task, dst, data[src])
    task.updated_at = utcnow()
    db.commit(); db.refresh(task)
    log_audit(db, actor=me, action="task.update", entity="task", entity_id=str(task.id),
              detail={"before": before,
                      "after": {"status": task.status, "pct": task.percent_complete}})
    return task_out(task)


class CommentIn(BaseModel):
    managerComments: str | None = None


@router.patch("/tasks/{task_id}/comment")
def update_comment(task_id: uuid.UUID, body: CommentIn, db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    task = _load_task_checked(db, me, task_id, manager_only=True)
    task.manager_comments = body.managerComments
    task.updated_at = utcnow()
    db.commit()
    log_audit(db, actor=me, action="task.comment", entity="task", entity_id=str(task.id))
    return {"ok": True}


@router.delete("/tasks/{task_id}")
def delete_task(task_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    task = _load_task_checked(db, me, task_id)
    title = task.title
    db.delete(task); db.commit()
    log_audit(db, actor=me, action="task.delete", entity="task", entity_id=str(task_id),
              detail={"title": title})
    return {"ok": True}
