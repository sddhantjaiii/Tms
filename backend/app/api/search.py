from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.core.rbac import visible_user_ids
from app.db.models import Transcript, User
from app.services.chunks import search_chunks

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search")
def search(q: str = Query(min_length=1), limit: int = Query(default=8, ge=1, le=25),
           db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    ids = visible_user_ids(db, me)
    tids = list(db.execute(
        select(Transcript.id).where(Transcript.uploader_id.in_(ids))).scalars())
    return search_chunks(db, q, tids, limit)
