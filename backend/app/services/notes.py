import uuid
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload
from app.db.models import PrivateNote, User


def note_out(n: PrivateNote) -> dict:
    return {"id": str(n.id), "subjectId": str(n.subject_id),
            "authorId": str(n.author_id), "authorName": n.author.name,
            "body": n.body, "noteDate": n.note_date.isoformat(),
            "sharedWithManager": n.shared_with_manager, "createdVia": n.created_via}


def visible_notes_about(db: Session, viewer: User, subject_id: uuid.UUID) -> list[PrivateNote]:
    """Notes the viewer may see about subject_id:
       - notes the viewer authored, OR
       - notes that are shared AND whose author reports DIRECTLY to the viewer.
       HARD INVARIANT: a note ABOUT the viewer that someone else wrote is never
       visible, no matter how the org chart is later rearranged (a reorg that
       makes the subject their author's manager must NOT expose the shared note).
       Only the subject's own self-authored notes (author == viewer) ever surface."""
    return db.execute(
        select(PrivateNote).options(joinedload(PrivateNote.author))
        .join(User, User.id == PrivateNote.author_id)
        .where(PrivateNote.subject_id == subject_id)
        .where(or_(
            PrivateNote.author_id == viewer.id,
            (PrivateNote.shared_with_manager.is_(True))
            & (User.manager_id == viewer.id)
            & (PrivateNote.subject_id != viewer.id),  # never a note about the viewer
        ))
        .order_by(PrivateNote.note_date.desc())
    ).scalars().all()
