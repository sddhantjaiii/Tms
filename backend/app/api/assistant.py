import re
import uuid
from datetime import date as date_t, datetime
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload
from app.agents.digest import generate_digest
from app.agents.extraction import extract_from_transcript
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage, is_manager, visible_user_ids
from app.db.models import (AiProposal, MonthlyReview, Standup, Task, Transcript,
                           User, utcnow)
from app.services.audit import log_audit
from app.services.dates import month_key, shift_date, today_key
from app.services.vtt import vtt_to_text

router = APIRouter(prefix="/api/assistant", tags=["assistant"])

TEAMS_DISABLED_MSG = (
    "Auto-fetch from Teams needs a connected Microsoft account, which arrives with "
    "the Integrations panel (Phase 2). Use the Paste / upload tab — same AI parsing.")


def match_user(name: str, members: list[User]) -> uuid.UUID | None:
    n = name.strip().lower()
    if not n:
        return None
    for m in members:
        if m.name.lower() == n:
            return m.id
    for m in members:
        ml = m.name.lower()
        if ml in n or n in ml:
            return m.id
    first = n.split()[0]
    for m in members:
        if m.name.lower().split()[0] == first:
            return m.id
    return None


def _require_manager(db: Session, me: User):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")


@router.get("/teams")
def teams_listing(days: int = 3, db: Session = Depends(get_db),
                  me: User = Depends(get_current_user)):
    _require_manager(db, me)
    return {"items": [], "error": TEAMS_DISABLED_MSG}


@router.post("/transcripts")
async def process_transcript(
    rawText: str = Form(default=""), kind: str = Form(default="morning"),
    meetingDate: str = Form(default=""), subject: str = Form(default="Standup"),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    _require_manager(db, me)
    raw = rawText.strip()
    source = "paste"
    if not raw and file is not None:
        raw = (await file.read()).decode("utf-8", errors="replace").strip()
        source = "upload"
    if not raw:
        raise HTTPException(400, "Paste a transcript or attach a .vtt/.txt file.")
    if re.search(r"^WEBVTT", raw, re.I | re.M) or "-->" in raw:
        raw = vtt_to_text(raw)
    kind = kind if kind in ("morning", "evening", "other") else "morning"
    mdate = date_t.fromisoformat(meetingDate) if meetingDate else today_key()
    month = month_key(mdate)

    members = db.execute(
        select(User).where(User.id.in_(visible_user_ids(db, me)), User.active)
    ).scalars().all()
    member_tasks = db.execute(
        select(Task).options(joinedload(Task.user))
        .where(Task.user_id.in_([m.id for m in members]), Task.month == month)
    ).scalars().all()

    t = Transcript(uploader_id=me.id, meeting_subject=subject, meeting_date=mdate,
                   kind=kind, source=source, raw_text=raw)
    db.add(t); db.commit(); db.refresh(t)

    try:
        extraction = extract_from_transcript(
            raw, kind, [m.name for m in members],
            [{"member": mt.user.name, "title": mt.title} for mt in member_tasks])
    except Exception as e:
        db.delete(t); db.commit()
        raise HTTPException(502, "AI extraction failed — check AWS credentials / "
                                 f"model access. Details: {str(e)[:300]}")

    proposals: list[AiProposal] = []
    for entry in extraction.entries:
        if not (entry.yesterday or entry.today or entry.blockers):
            continue
        proposals.append(AiProposal(
            transcript_id=t.id, user_id=match_user(entry.memberName, members),
            kind="standup",
            payload={"memberName": entry.memberName, "yesterday": entry.yesterday,
                     "today": entry.today, "blockers": entry.blockers}))
    for tu in extraction.taskUpdates:
        uid = match_user(tu.memberName, members)
        candidates = [x for x in member_tasks if not uid or x.user_id == uid]
        title = tu.taskTitle.lower()
        matched = next((x for x in candidates if x.title.lower() == title), None) or \
            next((x for x in candidates
                  if title in x.title.lower() or x.title.lower() in title), None)
        proposals.append(AiProposal(
            transcript_id=t.id, user_id=uid, kind="task_update",
            payload={"memberName": tu.memberName, "taskTitle": tu.taskTitle,
                     "matchedTaskId": str(matched.id) if matched else None,
                     "newStatus": tu.newStatus, "percentComplete": tu.percentComplete,
                     "update": tu.update, "blockers": tu.blockers}))
    for nt in extraction.newTasks:
        proposals.append(AiProposal(
            transcript_id=t.id, user_id=match_user(nt.memberName, members),
            kind="new_task",
            payload={"memberName": nt.memberName, "taskTitle": nt.taskTitle,
                     "note": nt.note}))
    db.add_all(proposals)
    t.summary = extraction.summary
    t.processed_at = utcnow()
    db.commit()
    log_audit(db, actor=me, action="transcript.process", entity="transcript",
              entity_id=str(t.id),
              detail={"subject": subject, "source": source, "proposals": len(proposals)})
    return {"ok": True, "transcriptId": str(t.id), "proposalCount": len(proposals)}


@router.get("/transcripts")
def recent_transcripts(limit: int = 10, db: Session = Depends(get_db),
                       me: User = Depends(get_current_user)):
    _require_manager(db, me)
    rows = db.execute(select(Transcript).order_by(desc(Transcript.created_at))
                      .limit(min(limit, 50))).scalars().all()
    counts = dict(db.execute(
        select(AiProposal.transcript_id, func.count())
        .where(AiProposal.transcript_id.in_([r.id for r in rows]))
        .group_by(AiProposal.transcript_id)).all()) if rows else {}
    return [{
        "id": str(r.id), "subject": r.meeting_subject, "date": r.meeting_date.isoformat(),
        "kind": r.kind, "source": r.source, "summary": r.summary,
        "proposalCount": counts.get(r.id, 0),
    } for r in rows]


@router.get("/proposals")
def list_proposals(status: str = "pending", transcriptId: uuid.UUID | None = None,
                   db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    _require_manager(db, me)
    q = (select(AiProposal)
         .options(joinedload(AiProposal.user), joinedload(AiProposal.transcript))
         .where(AiProposal.status == status).order_by(AiProposal.created_at))
    if transcriptId:
        q = q.where(AiProposal.transcript_id == transcriptId)
    rows = db.execute(q).unique().scalars().all()
    ids = set(visible_user_ids(db, me))
    out = []
    for p in rows:
        in_scope = me.is_admin or (p.user_id in ids) or \
                   (p.user_id is None and p.transcript.uploader_id == me.id)
        if not in_scope:
            continue
        out.append({
            "id": str(p.id), "transcriptId": str(p.transcript_id),
            "userId": str(p.user_id) if p.user_id else None,
            "userName": p.user.name if p.user else None,
            "kind": p.kind, "payload": p.payload, "status": p.status,
            "meetingDate": p.transcript.meeting_date.isoformat(),
            "meetingKind": p.transcript.kind,
            "subject": p.transcript.meeting_subject,
        })
    return out


def _apply_approval(db: Session, me: User, p: AiProposal):
    t = p.transcript
    payload = p.payload
    standup_kind = "evening" if t.kind == "evening" else "morning"
    month = month_key(t.meeting_date)
    if p.kind == "standup":
        stmt = pg_insert(Standup).values(
            user_id=p.user_id, date=t.meeting_date, kind=standup_kind,
            yesterday=payload.get("yesterday") or None,
            today=payload.get("today") or None,
            blockers=payload.get("blockers") or None,
            source="ai", transcript_id=t.id,
        ).on_conflict_do_update(
            index_elements=["user_id", "date", "kind"],
            set_={"yesterday": payload.get("yesterday") or None,
                  "today": payload.get("today") or None,
                  "blockers": payload.get("blockers") or None,
                  "source": "ai", "transcript_id": t.id,
                  "updated_at": utcnow()})
        db.execute(stmt)
    elif p.kind == "task_update" and payload.get("matchedTaskId"):
        task = db.get(Task, uuid.UUID(payload["matchedTaskId"]))
        # only mutate the matched task if it still belongs to the proposal's
        # assignee — a reassign after matching must not let an approval write
        # into another member's task
        if task and task.user_id == p.user_id:
            stamp = t.meeting_date.strftime("%m-%d")
            if payload.get("update"):
                task.weekly_update = "\n".join(
                    x for x in [task.weekly_update, f"[{stamp}] {payload['update']}"] if x)
            if payload.get("newStatus"):
                task.status = payload["newStatus"]
            if task.status == "Done":
                task.percent_complete = 100
            elif payload.get("percentComplete") is not None:
                task.percent_complete = payload["percentComplete"]
            if payload.get("blockers"):
                task.blockers = payload["blockers"]
            task.updated_at = utcnow()
    elif p.kind == "new_project":
        from sqlalchemy import select as _select
        from app.db.models import Project
        name = (payload.get("name") or "").strip()
        if name:
            exists = db.execute(_select(Project).where(Project.name == name)).scalar_one_or_none()
            if not exists:
                db.add(Project(name=name, description=payload.get("description"),
                               owner_id=p.user_id))
        # if name missing or already exists, approving just resolves the proposal
    elif p.kind == "badge_suggestion":
        import app.services.recognition
        from app.db.models import CompanyValue
        value = db.execute(select(CompanyValue)
                           .where(CompanyValue.key == payload.get("valueKey"))).scalar_one_or_none()
        if not value:
            p.status = "approved"; p.reviewed_by_id = me.id; p.reviewed_at = utcnow()
            return
        app.services.recognition.create_award(
            db, me, p.user_id, value, payload.get("note"), "public", source="ai",
            evidence={"sourceType": "transcript", "sourceId": str(t.id),
                      "quote": payload.get("evidenceQuote")})
    else:  # new_task, or unmatched task_update
        db.add(Task(
            user_id=p.user_id, month=month,
            title=payload.get("taskTitle") or "New task from standup",
            status=payload.get("newStatus") or "In Progress",
            percent_complete=payload.get("percentComplete") or 0,
            weekly_update=payload.get("update") or payload.get("note"),
            blockers=payload.get("blockers") or None,
            start_date=t.meeting_date))
    p.status = "approved"
    p.reviewed_by_id = me.id
    p.reviewed_at = utcnow()


def _load_proposal(db: Session, proposal_id: uuid.UUID) -> AiProposal:
    p = db.execute(select(AiProposal)
                   .options(joinedload(AiProposal.transcript))
                   .where(AiProposal.id == proposal_id)).unique().scalar_one_or_none()
    if not p:
        raise HTTPException(404, "Proposal not found")
    return p


@router.post("/proposals/{proposal_id}/approve")
def approve(proposal_id: uuid.UUID, db: Session = Depends(get_db),
            me: User = Depends(get_current_user)):
    p = _load_proposal(db, proposal_id)
    if p.status != "pending":
        return {"ok": True}
    if not p.user_id:
        raise HTTPException(400, "Assign this proposal to a member first")
    if not (p.user_id == me.id or can_manage(db, me, p.user_id) or me.is_admin):
        raise HTTPException(403, "Not allowed")
    _apply_approval(db, me, p)
    db.commit()
    log_audit(db, actor=me, via_ai=True, action=f"proposal.approve.{p.kind}",
              entity="ai_proposal", entity_id=str(p.id), detail=p.payload)
    return {"ok": True}


def _can_touch_proposal(db: Session, me: User, p: AiProposal) -> bool:
    """Caller may act on a proposal if it's theirs, about someone they manage,
    or unassigned from a transcript they uploaded. (Hardened beyond the original
    app, which left reject/reassign unguarded — caught by the Saket suite.)"""
    return (me.is_admin
            or p.user_id == me.id
            or (p.user_id is not None and can_manage(db, me, p.user_id))
            or (p.user_id is None and p.transcript.uploader_id == me.id))


@router.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: uuid.UUID, db: Session = Depends(get_db),
           me: User = Depends(get_current_user)):
    p = _load_proposal(db, proposal_id)
    if not _can_touch_proposal(db, me, p):
        raise HTTPException(403, "Not allowed")
    if p.status != "pending":
        return {"ok": True}
    p.status = "rejected"; p.reviewed_by_id = me.id; p.reviewed_at = utcnow()
    db.commit()
    log_audit(db, actor=me, action="proposal.reject", entity="ai_proposal",
              entity_id=str(p.id))
    return {"ok": True}


class ReassignIn(BaseModel):
    userId: uuid.UUID


@router.post("/proposals/{proposal_id}/reassign")
def reassign(proposal_id: uuid.UUID, body: ReassignIn, db: Session = Depends(get_db),
             me: User = Depends(get_current_user)):
    p = _load_proposal(db, proposal_id)
    # caller needs rights over the proposal itself AND over the new assignee —
    # checking only the target let a member steal foreign proposals by passing
    # their own id
    if not _can_touch_proposal(db, me, p):
        raise HTTPException(403, "Not allowed")
    if not (can_manage(db, me, body.userId) or body.userId == me.id):
        raise HTTPException(403, "Not allowed")
    p.user_id = body.userId
    db.commit()
    return {"ok": True}


@router.post("/transcripts/{transcript_id}/approve-all")
def approve_all(transcript_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    pend = db.execute(
        select(AiProposal).options(joinedload(AiProposal.transcript))
        .where(AiProposal.transcript_id == transcript_id,
               AiProposal.status == "pending")).unique().scalars().all()
    approved = 0
    for p in pend:
        if not p.user_id:
            continue
        if not (p.user_id == me.id or can_manage(db, me, p.user_id) or me.is_admin):
            continue
        _apply_approval(db, me, p)
        log_audit(db, actor=me, via_ai=True, action=f"proposal.approve.{p.kind}",
                  entity="ai_proposal", entity_id=str(p.id), detail=p.payload)
        approved += 1
    db.commit()
    return {"approved": approved}


@router.post("/digest")
def digest(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    _require_manager(db, me)
    ids = visible_user_ids(db, me)
    since = shift_date(today_key(), -7)
    members = db.execute(select(User).where(User.id.in_(ids), User.active)).scalars().all()
    standups = db.execute(
        select(Standup).options(joinedload(Standup.user))
        .where(Standup.user_id.in_(ids), Standup.date >= since)
        .order_by(desc(Standup.date)).limit(60)).scalars().all()
    reviews = db.execute(
        select(MonthlyReview).options(joinedload(MonthlyReview.user))
        .where(MonthlyReview.user_id.in_(ids),
               MonthlyReview.month == month_key())).scalars().all()
    context = "\n".join([
        f"Team ({len(members)}): " + ", ".join(f"{m.name} ({m.role_title})" for m in members),
        "", "This month's tracker:",
        *[f"- {r.user.name}: {r.status}, {r.tasks_completed}/{r.tasks_planned} tasks, "
          f"score {r.perf_score or 'n/a'}. {r.remarks or ''}" for r in reviews],
        "", "Standups (last 7 days):",
        *[f"- {s.date} {s.kind} {s.user.name}: did: {s.yesterday or '-'} | "
          f"next: {s.today or '-'} | blockers: {s.blockers or 'none'}" for s in standups],
    ])
    try:
        text = generate_digest(context)
    except Exception as e:
        raise HTTPException(502, f"Digest generation failed — check Bedrock credentials. {str(e)[:200]}")
    log_audit(db, actor=me, action="digest.generate", entity="digest")
    return {"text": text}
