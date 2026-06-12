import uuid
from datetime import timedelta
from sqlalchemy import and_, select
from sqlalchemy.orm import Session, joinedload
from app.core.rbac import can_manage
from app.db.models import BadgeAward, CompanyValue, Feedback, FeedbackRequest, User, utcnow


def value_out(v: CompanyValue) -> dict:
    return {"id": str(v.id), "key": v.key, "label": v.label, "icon": v.icon,
            "colorClass": v.color_class, "tier": v.tier, "active": v.active,
            "sortOrder": v.sort_order}


def award_out(a: BadgeAward) -> dict:
    return {"id": str(a.id), "fromUserId": str(a.from_user_id),
            "fromUserName": a.from_user.name, "toUserId": str(a.to_user_id),
            "toUserName": a.to_user.name, "valueId": str(a.value_id),
            "valueKey": a.value.key, "valueLabel": a.value.label,
            "valueIcon": a.value.icon, "valueColorClass": a.value.color_class,
            "note": a.note, "evidence": a.evidence, "status": a.status,
            "visibility": a.visibility, "source": a.source,
            "createdAt": a.created_at.isoformat(),
            "issuedAt": a.issued_at.isoformat() if a.issued_at else None}


def feedback_out(f: Feedback, viewer: User) -> dict:
    """Anonymity mask: an anonymous entry hides its author from everyone EXCEPT
    an admin (who can unmask for abuse/HR)."""
    unmasked = (not f.anonymous) or viewer.is_admin
    return {"id": str(f.id), "toUserId": str(f.to_user_id), "toUserName": f.to_user.name,
            "projectId": str(f.project_id) if f.project_id else None,
            "type": f.type, "ratings": f.ratings, "body": f.body,
            "anonymous": f.anonymous, "createdAt": f.created_at.isoformat(),
            "fromUserId": str(f.from_user_id) if unmasked else None,
            "fromUserName": f.from_user.name if unmasked else "Anonymous"}


def request_out(r: FeedbackRequest) -> dict:
    return {"id": str(r.id), "cycleLabel": r.cycle_label,
            "requesterId": str(r.requester_id), "requesterName": r.requester.name,
            "targetId": str(r.target_id), "targetName": r.target.name,
            "kind": r.kind, "dueDate": r.due_date.isoformat() if r.due_date else None,
            "status": r.status, "createdAt": r.created_at.isoformat()}


def award_needs_approval(db: Session, awarder: User, recipient_id: uuid.UUID,
                         value: CompanyValue) -> bool:
    """Auto-issue when the awarder manages the recipient (or is admin) AND the value
    is standard AND it isn't a repeat of the same awarder→recipient→value in 30 days.
    Otherwise the recipient's manager must approve."""
    if value.tier == "leadership":
        return True
    if not can_manage(db, awarder, recipient_id):
        return True
    since = utcnow() - timedelta(days=30)
    repeat = db.execute(select(BadgeAward.id).where(and_(
        BadgeAward.from_user_id == awarder.id, BadgeAward.to_user_id == recipient_id,
        BadgeAward.value_id == value.id, BadgeAward.created_at >= since))).first()
    return repeat is not None


def create_award(db, awarder, to_user_id, value, note, visibility="public", source="manual", evidence=None):
    needs = award_needs_approval(db, awarder, to_user_id, value)
    a = BadgeAward(from_user_id=awarder.id, to_user_id=to_user_id, value_id=value.id, note=note, visibility=visibility, source=source, evidence=evidence, status="pending" if needs else "issued", issued_at=None if needs else utcnow())
    db.add(a); db.commit(); db.refresh(a); return a


def decide_award(db, approver, award, approve) -> bool:
    # only a pending award can be decided — never re-flip an already issued/rejected one
    if award.status != "pending":
        return False
    award.status = "issued" if approve else "rejected"
    award.approved_by_id = approver.id
    if approve:
        award.issued_at = utcnow()
    db.commit()
    return True


def leaderboard(db):
    from sqlalchemy.orm import joinedload
    rows = db.execute(select(BadgeAward).options(joinedload(BadgeAward.to_user), joinedload(BadgeAward.value)).where(BadgeAward.status=="issued", BadgeAward.visibility=="public")).scalars().all()
    agg={}
    for a in rows:
        e=agg.setdefault(a.to_user_id, {"userId":str(a.to_user_id),"userName":a.to_user.name,"count":0,"byValue":{}}); e["count"]+=1; e["byValue"][a.value.key]=e["byValue"].get(a.value.key,0)+1
    return sorted(agg.values(), key=lambda x:-x["count"])
