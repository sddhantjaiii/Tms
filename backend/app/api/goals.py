"""Goals / OKRs router.

GET /api/goals?ownerId=   self or manager-of-owner (via can_view)
POST /api/goals           create one's own goal (owner_id = me)
PATCH /api/goals/{id}     owner edits title/description/targetDate/status
POST /api/goals/{id}/checkin   owner or manager-of-owner records progress
"""
import uuid
from datetime import date
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.db.models import User
from app.services import goals_svc

router = APIRouter(prefix="/api", tags=["goals"])


class GoalCreate(BaseModel):
    title: str
    description: str | None = None
    targetDate: date | None = None


class GoalUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    targetDate: date | None = None
    status: str | None = None


class CheckinIn(BaseModel):
    progressPct: int
    note: str | None = None


@router.get("/goals")
def list_goals(ownerId: uuid.UUID | None = None, db: Session = Depends(get_db),
               me: User = Depends(get_current_user)):
    return goals_svc.list_goals_for(db, me, ownerId)


@router.post("/goals")
def create_goal(body: GoalCreate, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    return goals_svc.create_goal(db, me, body.title, body.description, body.targetDate)


@router.patch("/goals/{goal_id}")
def update_goal(goal_id: uuid.UUID, body: GoalUpdate, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    return goals_svc.update_goal(db, me, goal_id, body.model_dump(exclude_unset=True))


@router.post("/goals/{goal_id}/checkin")
def checkin_goal(goal_id: uuid.UUID, body: CheckinIn, db: Session = Depends(get_db),
                 me: User = Depends(get_current_user)):
    return goals_svc.checkin_goal(db, me, goal_id, body.progressPct, body.note)
