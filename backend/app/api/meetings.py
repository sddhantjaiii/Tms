import re
import uuid
from datetime import date as date_t, datetime, time
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload
from app.core.deps import get_current_user, get_db
from app.core.rbac import is_manager, visible_user_ids
from app.db.models import AiProposal, Meeting, Transcript, User
from app.services.audit import log_audit
from app.services.dates import today_key
from app.services.ingest import ingest_transcript
from app.services.vtt import vtt_to_text

router = APIRouter(prefix="/api", tags=["meetings"])


@router.get("/meetings")
def list_meetings(date_from: date_t | None = Query(default=None, alias="from"),
                  date_to: date_t | None = Query(default=None, alias="to"),
                  db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    q = (select(Meeting).options(joinedload(Meeting.owner))
         .where(Meeting.owner_id.in_(ids)))
    if date_from:
        q = q.where(Meeting.starts_at >= datetime.combine(date_from, time.min))
    if date_to:
        q = q.where(Meeting.starts_at <= datetime.combine(date_to, time.max))
    q = q.order_by(desc(Meeting.created_at)).limit(100)
    rows = db.execute(q).scalars().all()
    return [{
        "id": str(m.id), "subject": m.subject, "ownerName": m.owner.name,
        "startsAt": m.starts_at.isoformat() if m.starts_at else None,
        "classification": m.classification, "hasTranscript": m.has_transcript,
        "transcriptId": str(m.transcript_id) if m.transcript_id else None,
        "source": m.source, "status": m.status,
    } for m in rows]


@router.post("/meetings/import")
async def import_meeting(
    rawText: str = Form(default=""), subject: str = Form(default="Meeting"),
    meetingDate: str = Form(default=""), attendees: str = Form(default=""),
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db), me: User = Depends(get_current_user),
):
    if not is_manager(db, me):
        raise HTTPException(403, "Manager access required")
    raw = rawText.strip()
    if not raw and file is not None:
        raw = (await file.read()).decode("utf-8", errors="replace").strip()
    if not raw:
        raise HTTPException(400, "Paste a transcript or attach a .vtt/.txt file.")
    if re.search(r"^WEBVTT", raw, re.I | re.M) or "-->" in raw:
        raw = vtt_to_text(raw)
    try:
        mdate = date_t.fromisoformat(meetingDate) if meetingDate else today_key()
    except ValueError:
        raise HTTPException(400, "meetingDate must be YYYY-MM-DD")
    att = [a.strip() for a in attendees.split(",") if a.strip()] or None
    try:
        result = ingest_transcript(db, owner=me, raw_text=raw, subject=subject,
                                   meeting_date=mdate, attendees=att, source="manual")
    except Exception as e:
        db.rollback()
        raise HTTPException(502, f"Meeting processing failed — check AWS access. {str(e)[:300]}")
    db.commit()
    log_audit(db, actor=me, action="meeting.import", entity="meeting",
              entity_id=result["meetingId"],
              detail={"classification": result["classification"],
                      "proposals": result["proposalCount"]})
    return result


@router.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    m = db.get(Meeting, meeting_id)
    if not m or m.owner_id not in set(visible_user_ids(db, me)):
        raise HTTPException(404, "Not found")
    pc = db.execute(select(func.count()).select_from(AiProposal)
                    .where(AiProposal.transcript_id == m.transcript_id)).scalar_one() \
        if m.transcript_id else 0
    summary = None
    if m.transcript_id:
        tr = db.get(Transcript, m.transcript_id)
        summary = tr.summary if tr else None
    return {"id": str(m.id), "subject": m.subject, "classification": m.classification,
            "startsAt": m.starts_at.isoformat() if m.starts_at else None,
            "attendees": m.attendees, "summary": summary,
            "transcriptId": str(m.transcript_id) if m.transcript_id else None,
            "proposalCount": pc, "source": m.source, "status": m.status}
