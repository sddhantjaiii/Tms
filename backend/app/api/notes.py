import uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import can_manage
from app.db.models import PrivateNote, User, utcnow
from app.services.audit import log_audit
from app.services.dates import today_key
from app.services.notes import note_out, visible_notes_about

router = APIRouter(prefix="/api", tags=["notes"])


class NoteIn(BaseModel):
    subjectId: uuid.UUID
    body: str
    sharedWithManager: bool = False
    noteDate: date | None = None


class NotePatch(BaseModel):
    body: str | None = None
    sharedWithManager: bool | None = None


@router.get("/notes")
def list_notes(subjectId: uuid.UUID, db: Session = Depends(get_db),
               me: User = Depends(get_current_user)):
    return [note_out(n) for n in visible_notes_about(db, me, subjectId)]


@router.post("/notes")
def create_note(body: NoteIn, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    if not body.body.strip():
        raise HTTPException(400, "Note body required")
    if not can_manage(db, me, body.subjectId):
        raise HTTPException(403, "You can only note people you manage")
    n = PrivateNote(author_id=me.id, subject_id=body.subjectId, body=body.body.strip(),
                    note_date=body.noteDate or today_key(),
                    shared_with_manager=body.sharedWithManager, created_via="ui")
    db.add(n); db.commit(); db.refresh(n)
    # audit records the ACT only — never the body AND never the subject, so the
    # org-wide audit log can't reveal to a manager-subject that a note exists
    # about them (spec §3 hard rule)
    log_audit(db, actor=me, action="note.create", entity="private_note",
              entity_id=str(n.id), detail={"shared": body.sharedWithManager})
    db.refresh(n, attribute_names=["author"])
    return note_out(n)


@router.patch("/notes/{note_id}")
def update_note(note_id: uuid.UUID, body: NotePatch, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    n = db.get(PrivateNote, note_id)
    if not n:
        raise HTTPException(404, "Not found")
    if n.author_id != me.id:
        raise HTTPException(403, "Only the author can edit a private note")
    data = body.model_dump(exclude_unset=True)
    if "body" in data and data["body"] is not None:
        if not data["body"].strip():
            raise HTTPException(400, "Note body required")
        n.body = data["body"].strip()
    if "sharedWithManager" in data and data["sharedWithManager"] is not None:
        n.shared_with_manager = data["sharedWithManager"]
    n.updated_at = utcnow()
    db.commit()
    log_audit(db, actor=me, action="note.update", entity="private_note", entity_id=str(n.id))
    return {"ok": True}


@router.delete("/notes/{note_id}")
def delete_note(note_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    n = db.get(PrivateNote, note_id)
    if not n:
        raise HTTPException(404, "Not found")
    if n.author_id != me.id:
        raise HTTPException(403, "Only the author can delete a private note")
    db.delete(n); db.commit()
    log_audit(db, actor=me, action="note.delete", entity="private_note", entity_id=str(note_id))
    return {"ok": True}
