import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.agents.copilot import run_copilot
from app.core.deps import get_current_user, get_db
from app.db.models import ChatMessage, ChatSession, User
from app.services.audit import log_audit

router = APIRouter(prefix="/api", tags=["chat"])


class ChatIn(BaseModel):
    message: str
    sessionId: uuid.UUID | None = None


@router.post("/chat")
def chat(body: ChatIn, db: Session = Depends(get_db),
         me: User = Depends(get_current_user)):
    if not body.message.strip():
        raise HTTPException(400, "Message required")
    if body.sessionId:
        session = db.get(ChatSession, body.sessionId)
        if not session or session.user_id != me.id:
            raise HTTPException(404, "Session not found")
    else:
        session = ChatSession(user_id=me.id, title=body.message[:60])
        db.add(session); db.flush()

    history = [{"role": m.role, "content": m.content} for m in db.execute(
        select(ChatMessage).where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at)).scalars().all()]

    result = run_copilot(db, me, body.message, history)

    db.add(ChatMessage(session_id=session.id, role="user", content=body.message))
    db.add(ChatMessage(session_id=session.id, role="assistant",
                       content=result["reply"], tool_calls=result["toolCalls"]))
    db.commit()
    # audit the turn (which tools fired) — never the note bodies, which the tools
    # already wrote and audited separately
    log_audit(db, actor=me, action="chat.turn", entity="chat_session",
              entity_id=str(session.id),
              detail={"tools": [t["tool"] for t in result["toolCalls"]]})
    return {"sessionId": str(session.id), "reply": result["reply"],
            "toolCalls": result["toolCalls"]}


@router.get("/chat/sessions/{session_id}")
def get_session(session_id: uuid.UUID, db: Session = Depends(get_db),
                me: User = Depends(get_current_user)):
    session = db.get(ChatSession, session_id)
    if not session or session.user_id != me.id:
        raise HTTPException(404, "Session not found")
    msgs = db.execute(select(ChatMessage).where(ChatMessage.session_id == session_id)
                      .order_by(ChatMessage.created_at)).scalars().all()
    return [{"id": str(m.id), "role": m.role, "content": m.content,
             "toolCalls": m.tool_calls or [], "createdAt": m.created_at.isoformat()}
            for m in msgs]
