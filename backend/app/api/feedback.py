import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db, require_admin
from app.core.rbac import can_manage, visible_user_ids
from app.db.models import FEEDBACK_TYPES, Feedback, FeedbackRequest, User
from app.services.audit import log_audit
from app.services.recognition import feedback_out, request_out

router = APIRouter(prefix="/api", tags=["feedback"])


class FeedbackIn(BaseModel):
    toUserId: uuid.UUID
    projectId: uuid.UUID | None = None
    type: str
    ratings: dict | None = None
    body: str | None = None
    anonymous: bool = False


class RequestIn(BaseModel):
    targetId: uuid.UUID
    kind: str
    cycleLabel: str
    dueDate: date | None = None


class RequestPatch(BaseModel):
    status: str


@router.post("/feedback")
def submit_feedback(body: FeedbackIn, db: Session = Depends(get_db),
                    me: User = Depends(get_current_user)):
    if body.type not in FEEDBACK_TYPES:
        raise HTTPException(400, "Unknown feedback type")
    if body.toUserId == me.id:
        raise HTTPException(400, "You can't give feedback to yourself")
    f = Feedback(from_user_id=me.id, to_user_id=body.toUserId, project_id=body.projectId,
                 type=body.type, ratings=body.ratings, body=body.body,
                 anonymous=body.anonymous)
    db.add(f); db.commit(); db.refresh(f)
    log_audit(db, actor=me, action="feedback.submit", entity="feedback",
              entity_id=str(f.id), detail={"type": f.type, "anonymous": f.anonymous})
    db.refresh(f, attribute_names=["from_user", "to_user"])
    return feedback_out(f, me)


@router.get("/feedback")
def list_feedback(box: str = "received", toUserId: uuid.UUID | None = None,
                  type: str | None = None, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    stmt = select(Feedback).options(
        joinedload(Feedback.from_user), joinedload(Feedback.to_user))
    if box == "given":
        stmt = stmt.where(Feedback.from_user_id == me.id)
    else:  # received: to me OR to someone I manage
        manageable = [uid for uid in visible_user_ids(db, me) if uid != me.id]
        stmt = stmt.where(Feedback.to_user_id.in_([me.id, *manageable]))
    if toUserId is not None:
        stmt = stmt.where(Feedback.to_user_id == toUserId)
    if type is not None:
        stmt = stmt.where(Feedback.type == type)
    rows = db.execute(stmt.order_by(Feedback.created_at.desc())).scalars().all()
    # ALWAYS via feedback_out so anonymity masks for non-admin viewers
    return [feedback_out(f, me) for f in rows]


@router.get("/feedback/{feedback_id}/author")
def feedback_author(feedback_id: uuid.UUID, db: Session = Depends(get_db),
                    me: User = Depends(require_admin)):
    f = db.get(Feedback, feedback_id)
    if not f:
        raise HTTPException(404, "Not found")
    return {"fromUserId": str(f.from_user_id), "fromUserName": f.from_user.name}


@router.post("/feedback/requests")
def create_request(body: RequestIn, db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    r = FeedbackRequest(requester_id=me.id, target_id=body.targetId, kind=body.kind,
                        cycle_label=body.cycleLabel, due_date=body.dueDate)
    db.add(r); db.commit(); db.refresh(r)
    db.refresh(r, attribute_names=["requester", "target"])
    return request_out(r)


@router.get("/feedback/requests")
def list_requests(box: str = "incoming", db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    stmt = select(FeedbackRequest).options(
        joinedload(FeedbackRequest.requester), joinedload(FeedbackRequest.target))
    if box == "outgoing":
        stmt = stmt.where(FeedbackRequest.requester_id == me.id)
    else:  # incoming
        stmt = stmt.where(FeedbackRequest.target_id == me.id)
    rows = db.execute(stmt.order_by(FeedbackRequest.created_at.desc())).scalars().all()
    return [request_out(r) for r in rows]


REQUEST_STATUSES = {"pending", "submitted", "cancelled"}


@router.patch("/feedback/requests/{request_id}")
def update_request(request_id: uuid.UUID, body: RequestPatch, db: Session = Depends(get_db),
                   me: User = Depends(get_current_user)):
    r = db.get(FeedbackRequest, request_id)
    if not r:
        raise HTTPException(404, "Not found")
    if body.status not in REQUEST_STATUSES:
        raise HTTPException(400, "Invalid status")
    # only a party to the request may touch it (a third party must not flip it)
    if me.id not in (r.requester_id, r.target_id) and not me.is_admin:
        raise HTTPException(403, "Not allowed")
    if body.status == "submitted" and r.target_id != me.id:
        raise HTTPException(403, "Only the target can submit a feedback request")
    if body.status == "cancelled" and r.requester_id != me.id and not me.is_admin:
        raise HTTPException(403, "Only the requester can cancel")
    r.status = body.status
    db.commit()
    db.refresh(r, attribute_names=["requester", "target"])
    return request_out(r)
