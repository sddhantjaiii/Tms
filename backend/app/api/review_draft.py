"""AI review-cycle drafts — roll a month's feedback + the manager's own private
notes into a draft monthly review for a managed user.

POST /api/reviews/draft?userId=&month= gathers, for one managed user and one
month: the feedback given TO them, the manager's OWN private notes about them,
their tasks, and any existing review — assembles a CONTEXT markdown bundle, calls
the review-draft agent, and returns {remarks, suggestedScore, rationale, evidence}.

Privacy invariant: only notes the MANAGER (me) authored ever enter the context.
We pull notes via app.services.notes.visible_notes_about (with me as the viewer)
and then keep only author_id == me.id, so a note someone else wrote about the
user can never reach the draft — even one shared up the chain to me.

The draft is NOT persisted: the manager reads it, then edits the real review.
"""
import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from app.agents.review_draft import draft_review
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage
from app.db.models import Feedback, MonthlyReview, Task, User
from app.services.dates import shift_month
from app.services.notes import visible_notes_about

router = APIRouter(prefix="/api", tags=["review-draft"])


def _fmt_ratings(ratings: dict | None) -> str:
    if not ratings:
        return ""
    return " (" + ", ".join(f"{k}: {v}" for k, v in ratings.items()) + ")"


@router.post("/reviews/draft")
def draft_monthly_review(
    userId: uuid.UUID = Query(...),
    month: date = Query(...),
    db: Session = Depends(get_db),
    me: User = Depends(get_current_user),
):
    if not can_manage(db, me, userId):
        raise HTTPException(403, "Manager access required")

    subject = db.get(User, userId)
    if not subject:
        raise HTTPException(404, "User not found")

    month = month.replace(day=1)
    next_month = shift_month(month, 1)
    evidence: list[dict] = []
    lines: list[str] = [f"# Draft review for {subject.name} — {month.isoformat()}", ""]

    # --- this month's feedback TO the user (feedback has only created_at, no month col)
    feedback = db.execute(
        select(Feedback).options(joinedload(Feedback.from_user))
        .where(Feedback.to_user_id == userId)
        .where(Feedback.created_at >= month)
        .where(Feedback.created_at < next_month)
        .order_by(Feedback.created_at.asc())
    ).scalars().all()
    lines.append("## Feedback received this month")
    if feedback:
        for f in feedback:
            who = "Anonymous" if f.anonymous else f.from_user.name
            body = (f.body or "").strip()
            lines.append(f"- [{f.type}] from {who}{_fmt_ratings(f.ratings)}: {body}")
            evidence.append({"entity": "feedback", "entityId": str(f.id),
                             "label": f"{f.type} feedback from {who}"})
    else:
        lines.append("- (none)")
    lines.append("")

    # --- the manager's OWN private notes about the user.
    # visible_notes_about may also surface notes shared up to me by my reports;
    # we keep ONLY me-authored ones so a foreign note never enters the draft.
    notes = [n for n in visible_notes_about(db, me, userId) if n.author_id == me.id]
    lines.append("## Your private notes (manager-only)")
    if notes:
        for n in notes:
            lines.append(f"- {n.note_date.isoformat()}: {n.body.strip()}")
            evidence.append({"entity": "note", "entityId": str(n.id),
                             "label": f"Your note from {n.note_date.isoformat()}"})
    else:
        lines.append("- (none)")
    lines.append("")

    # --- the user's tasks for the month
    tasks = db.execute(
        select(Task).where(Task.user_id == userId, Task.month == month)
        .order_by(Task.created_at.asc())
    ).scalars().all()
    lines.append("## Tasks this month")
    if tasks:
        for t in tasks:
            bits = f"{t.title} — {t.status}, {t.percent_complete}%"
            if (t.weekly_update or "").strip():
                bits += f"; update: {t.weekly_update.strip()}"
            if (t.blockers or "").strip():
                bits += f"; blockers: {t.blockers.strip()}"
            lines.append(f"- {bits}")
            evidence.append({"entity": "task", "entityId": str(t.id),
                             "label": t.title})
    else:
        lines.append("- (none)")
    lines.append("")

    # --- any existing review for the month
    review = db.execute(
        select(MonthlyReview).where(
            MonthlyReview.user_id == userId, MonthlyReview.month == month)
    ).scalar_one_or_none()
    lines.append("## Existing review")
    if review:
        score = float(review.perf_score) if review.perf_score is not None else None
        lines.append(
            f"- status: {review.status}; planned {review.tasks_planned}, "
            f"completed {review.tasks_completed}; score: {score}")
        if (review.remarks or "").strip():
            lines.append(f"- remarks: {review.remarks.strip()}")
        evidence.append({"entity": "review", "entityId": str(review.id),
                         "label": f"Existing review for {month.isoformat()}"})
    else:
        lines.append("- (none yet)")

    context_md = "\n".join(lines)
    draft = draft_review(context_md)
    return {
        "remarks": draft.remarks,
        "suggestedScore": draft.suggestedScore,
        "rationale": draft.rationale,
        "evidence": evidence,
    }
