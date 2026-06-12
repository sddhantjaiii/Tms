from sqlalchemy.orm import Session
from app.db.models import AuditLog, User


def log_audit(db: Session, *, actor: User | None, action: str, entity: str,
              entity_id: str | None = None, detail: dict | None = None,
              via_ai: bool = False) -> None:
    try:
        db.add(AuditLog(
            actor_id=actor.id if actor else None,
            actor_name=actor.name if actor else ("AI (approved)" if via_ai else "System"),
            via_ai=via_ai, action=action, entity=entity,
            entity_id=entity_id, detail=detail,
        ))
        db.commit()
    except Exception:  # audit must never break the request
        db.rollback()
