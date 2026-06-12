from datetime import date as date_t, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agents.classify import classify_meeting
from app.agents.extraction import extract_from_transcript
from app.agents.project_extract import detect_new_project
from app.agents.recognition_detect import detect_recognitions
from app.api.assistant import match_user  # reuse the fuzzy matcher
from app.core.rbac import visible_user_ids
from app.db.models import AiProposal, Meeting, Task, Transcript, User, utcnow
from app.services.chunks import embed_transcript
from app.services.dates import month_key


def ingest_transcript(db: Session, *, owner: User, raw_text: str, subject: str,
                      meeting_date: date_t, attendees: list[str] | None = None,
                      source: str = "manual", graph_event_id: str | None = None,
                      starts_at: datetime | None = None) -> dict:
    """Create meeting+transcript, classify, route extraction, embed. Returns summary dict.
    `owner` scopes which members the extractor maps speakers to (their subtree)."""
    members = db.execute(
        select(User).where(User.id.in_(visible_user_ids(db, owner)), User.active)
    ).scalars().all()

    cls = classify_meeting(subject, attendees or [m.name for m in members], raw_text)
    # transcript.kind: standup keeps morning/evening semantics; others store the class
    tkind = "morning" if cls.classification == "standup" else cls.classification
    transcript = Transcript(uploader_id=owner.id, meeting_subject=subject,
                            meeting_date=meeting_date, kind=tkind, source=source,
                            raw_text=raw_text)
    db.add(transcript); db.flush()

    meeting = Meeting(owner_id=owner.id, graph_event_id=graph_event_id, subject=subject,
                      starts_at=starts_at, attendees=attendees,
                      has_transcript=True, transcript_id=transcript.id,
                      classification=cls.classification, source=source, status="processed")
    db.add(meeting)

    proposals: list[AiProposal] = []
    if cls.classification == "standup":
        member_tasks = db.execute(
            select(Task).where(Task.user_id.in_([m.id for m in members]),
                               Task.month == month_key(meeting_date))).scalars().all()
        ex = extract_from_transcript(
            raw_text, "morning", [m.name for m in members],
            [{"member": next((m.name for m in members if m.id == t.user_id), ""),
              "title": t.title} for t in member_tasks])
        for entry in ex.entries:
            if not (entry.yesterday or entry.today or entry.blockers):
                continue
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=match_user(entry.memberName, members),
                kind="standup",
                payload={"memberName": entry.memberName, "yesterday": entry.yesterday,
                         "today": entry.today, "blockers": entry.blockers}))
        for tu in ex.taskUpdates:
            uid = match_user(tu.memberName, members)
            cands = [t for t in member_tasks if not uid or t.user_id == uid]
            tl = tu.taskTitle.lower()
            matched = next((t for t in cands if t.title.lower() == tl), None) or \
                next((t for t in cands if tl in t.title.lower() or t.title.lower() in tl), None)
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=uid, kind="task_update",
                payload={"memberName": tu.memberName, "taskTitle": tu.taskTitle,
                         "matchedTaskId": str(matched.id) if matched else None,
                         "newStatus": tu.newStatus, "percentComplete": tu.percentComplete,
                         "update": tu.update, "blockers": tu.blockers}))
        for nt in ex.newTasks:
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=match_user(nt.memberName, members),
                kind="new_task",
                payload={"memberName": nt.memberName, "taskTitle": nt.taskTitle,
                         "note": nt.note}))
        transcript.summary = ex.summary
    elif cls.classification == "project":
        dp = detect_new_project(raw_text)
        if dp.isNewProject and dp.name:
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=owner.id, kind="new_project",
                payload={"name": dp.name, "description": dp.description,
                         "sourceMeetingSubject": subject}))
        transcript.summary = dp.description or None

    # AI-detected recognition: for ANY classification, also scan for praise-worthy
    # moments and emit badge_suggestion proposals. A detection failure must never
    # break ingest, so wrap the whole pass.
    try:
        for kudos in detect_recognitions(raw_text, [m.name for m in members]):
            uid = match_user(kudos.memberName, members)
            if not uid:
                continue
            proposals.append(AiProposal(
                transcript_id=transcript.id, user_id=uid, kind="badge_suggestion",
                payload={"toMemberName": kudos.memberName, "valueKey": kudos.valueKey,
                         "note": kudos.note, "evidenceQuote": kudos.quote}))
    except Exception:
        pass

    if proposals:
        db.add_all(proposals)
    transcript.processed_at = utcnow()
    db.flush()
    n_chunks = embed_transcript(db, transcript)
    db.flush()
    return {"meetingId": str(meeting.id), "transcriptId": str(transcript.id),
            "classification": cls.classification, "proposalCount": len(proposals),
            "chunkCount": n_chunks}
