from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.deps import get_current_user, get_db
from app.db.models import Project, User

router = APIRouter(prefix="/api", tags=["projects"])


@router.get("/projects")
def list_projects(db: Session = Depends(get_db), me: User = Depends(get_current_user)):
    rows = db.execute(select(Project).order_by(Project.name)).scalars().all()
    return [{"id": str(p.id), "name": p.name, "description": p.description,
             "status": p.status} for p in rows]
