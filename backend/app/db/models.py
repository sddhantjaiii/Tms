import uuid
from datetime import datetime, date, timezone
from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, Text,
    UniqueConstraint, text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


def utcnow() -> datetime:
    """Naive UTC timestamp — columns are TIMESTAMP WITHOUT TIME ZONE (psycopg3
    rejects tz-aware values there) and datetime.utcnow() is deprecated on 3.12."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def uuid_pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4,
                         server_default=text("gen_random_uuid()"))


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text)
    image: Mapped[str | None] = mapped_column(Text)
    role_title: Mapped[str] = mapped_column(Text, nullable=False, default="Team Member",
                                            server_default="Team Member")
    manager_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                           server_default=text("false"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                         server_default=text("true"))
    allocation_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100,
                                                server_default=text("100"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    allocation_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                                    server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    manager: Mapped["User | None"] = relationship(remote_side="User.id", foreign_keys=[manager_id])
    project: Mapped["Project | None"] = relationship()
    __table_args__ = (UniqueConstraint("email", name="users_email_idx"),)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="Active",
                                        server_default="Active")
    owner_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    # name matches the constraint Drizzle created in production
    __table_args__ = (UniqueConstraint("name", name="projects_name_unique"),)


class MonthlyReview(Base):
    __tablename__ = "monthly_reviews"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    month: Mapped[date] = mapped_column(Date, nullable=False)
    project: Mapped[str | None] = mapped_column(Text)
    core_tasks: Mapped[str | None] = mapped_column(Text)
    allocation_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100,
                                                server_default=text("100"))
    allocation_manual: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                                    server_default=text("true"))
    status: Mapped[str] = mapped_column(Text, nullable=False, default="On Track",
                                        server_default="On Track")
    tasks_planned: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                               server_default=text("0"))
    tasks_completed: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                                 server_default=text("0"))
    perf_score: Mapped[float | None] = mapped_column(Numeric(3, 1))
    remarks: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    user: Mapped[User] = relationship()
    __table_args__ = (UniqueConstraint("user_id", "month", name="monthly_user_month_idx"),)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    month: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="Not Started",
                                        server_default="Not Started")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    percent_complete: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                                  server_default=text("0"))
    weekly_update: Mapped[str | None] = mapped_column(Text)
    blockers: Mapped[str | None] = mapped_column(Text)
    manager_comments: Mapped[str | None] = mapped_column(Text)
    estimate_hours: Mapped[float | None] = mapped_column(Numeric(6, 1))
    actual_hours: Mapped[float | None] = mapped_column(Numeric(6, 1))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    user: Mapped[User] = relationship()
    project: Mapped[Project | None] = relationship()
    __table_args__ = (Index("tasks_user_month_idx", "user_id", "month"),)


class Standup(Base):
    __tablename__ = "standups"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # morning | evening
    yesterday: Mapped[str | None] = mapped_column(Text)
    today: Mapped[str | None] = mapped_column(Text)
    blockers: Mapped[str | None] = mapped_column(Text)
    mood: Mapped[int | None] = mapped_column(Integer)  # 1-5
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual",
                                        server_default="manual")
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    user: Mapped[User] = relationship()
    __table_args__ = (UniqueConstraint("user_id", "date", "kind",
                                       name="standup_user_date_kind_idx"),)


class Transcript(Base):
    __tablename__ = "transcripts"
    id: Mapped[uuid.UUID] = uuid_pk()
    uploader_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    meeting_subject: Mapped[str | None] = mapped_column(Text)
    meeting_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="morning",
                                      server_default="morning")
    source: Mapped[str] = mapped_column(Text, nullable=False, default="paste",
                                        server_default="paste")
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))


class AiProposal(Base):
    __tablename__ = "ai_proposals"
    id: Mapped[uuid.UUID] = uuid_pk()
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # standup | task_update | new_task
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending",
                                        server_default="pending")
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    transcript: Mapped[Transcript] = relationship()
    user: Mapped[User | None] = relationship()
    __table_args__ = (Index("proposals_status_idx", "status"),)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[uuid.UUID] = uuid_pk()
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actor_name: Mapped[str | None] = mapped_column(Text)
    via_ai: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                         server_default=text("false"))
    action: Mapped[str] = mapped_column(Text, nullable=False)
    entity: Mapped[str] = mapped_column(Text, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow,
                                                 server_default=text("now()"))
    __table_args__ = (Index("audit_created_idx", "created_at"),)


class Integration(Base):
    __tablename__ = "integrations"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)  # 'microsoft'
    access_token_enc: Mapped[str | None] = mapped_column(Text)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text)
    scopes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="connected",
                                        server_default="connected")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("user_id", "provider",
                                       name="integration_user_provider_idx"),)


class Meeting(Base):
    __tablename__ = "meetings"
    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    graph_event_id: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str | None] = mapped_column(Text)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime)
    attendees: Mapped[list | None] = mapped_column(JSONB)  # ["Name", ...]
    has_transcript: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                                 server_default=text("false"))
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="SET NULL"))
    classification: Mapped[str | None] = mapped_column(Text)  # standup|one_on_one|leadership|project|other
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual",
                                        server_default="manual")  # manual | graph
    status: Mapped[str] = mapped_column(Text, nullable=False, default="new",
                                        server_default="new")  # new | processed
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    owner: Mapped[User] = relationship()
    transcript: Mapped["Transcript | None"] = relationship()
    __table_args__ = (
        UniqueConstraint("owner_id", "graph_event_id", name="meeting_owner_graphevent_idx"),
        Index("meetings_owner_starts_idx", "owner_id", "starts_at"),
    )


_now = text("now()")  # alias to avoid name clash with TranscriptChunk.text column attribute


class TranscriptChunk(Base):
    __tablename__ = "transcript_chunks"
    id: Mapped[uuid.UUID] = uuid_pk()
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("transcripts.id", ondelete="CASCADE"), nullable=False)
    chunk_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1024))
    meta: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=_now)
    __table_args__ = (
        UniqueConstraint("transcript_id", "chunk_idx", name="chunk_transcript_idx_idx"),
    )


class PrivateNote(Base):
    __tablename__ = "private_notes"
    id: Mapped[uuid.UUID] = uuid_pk()
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    note_date: Mapped[date] = mapped_column(Date, nullable=False)
    shared_with_manager: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false"))
    created_via: Mapped[str] = mapped_column(Text, nullable=False, default="ui",
                                             server_default="ui")  # ui | chat
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    author: Mapped[User] = relationship(foreign_keys=[author_id])
    subject: Mapped[User] = relationship(foreign_keys=[subject_id])
    __table_args__ = (Index("notes_author_subject_idx", "author_id", "subject_id"),)


class TalkingPoint(Base):
    __tablename__ = "talking_points"
    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    with_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str | None] = mapped_column(Text)  # blocker | note | manual
    source_id: Mapped[str | None] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                           server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    owner: Mapped[User] = relationship(foreign_keys=[owner_id])
    with_user: Mapped[User] = relationship(foreign_keys=[with_user_id])
    __table_args__ = (Index("tp_owner_with_idx", "owner_id", "with_user_id"),)


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[uuid.UUID] = uuid_pk()
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)  # user | assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tool_calls: Mapped[list | None] = mapped_column(JSONB)  # [{tool, summary}]
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (Index("chatmsg_session_idx", "session_id", "created_at"),)


class CompanyValue(Base):
    __tablename__ = "company_values"
    id: Mapped[uuid.UUID] = uuid_pk()
    key: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    icon: Mapped[str] = mapped_column(Text, nullable=False)          # tabler icon name, e.g. "ti-heart"
    color_class: Mapped[str] = mapped_column(Text, nullable=False)   # e.g. "bdg-blue"
    tier: Mapped[str] = mapped_column(Text, nullable=False, default="standard",
                                      server_default="standard")     # standard | leadership
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                         server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0,
                                            server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("key", name="company_values_key_idx"),)


class BadgeAward(Base):
    __tablename__ = "badge_awards"
    id: Mapped[uuid.UUID] = uuid_pk()
    from_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    to_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    value_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("company_values.id", ondelete="CASCADE"), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict | None] = mapped_column(JSONB)  # {sourceType, sourceId, quote}
    status: Mapped[str] = mapped_column(Text, nullable=False, default="issued",
                                        server_default="issued")  # pending|approved|rejected|issued
    visibility: Mapped[str] = mapped_column(Text, nullable=False, default="public",
                                            server_default="public")  # public|private
    source: Mapped[str] = mapped_column(Text, nullable=False, default="manual",
                                        server_default="manual")  # manual|ai|copilot
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime)
    from_user: Mapped[User] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped[User] = relationship(foreign_keys=[to_user_id])
    value: Mapped["CompanyValue"] = relationship()
    __table_args__ = (Index("awards_to_status_idx", "to_user_id", "status"),
                      Index("awards_status_idx", "status"))


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[uuid.UUID] = uuid_pk()
    from_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    to_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    type: Mapped[str] = mapped_column(Text, nullable=False)  # top_down|peer|upward|kudos
    ratings: Mapped[dict | None] = mapped_column(JSONB)       # {valueKey: 1..5}
    body: Mapped[str | None] = mapped_column(Text)
    anonymous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False,
                                            server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    from_user: Mapped[User] = relationship(foreign_keys=[from_user_id])
    to_user: Mapped[User] = relationship(foreign_keys=[to_user_id])
    __table_args__ = (Index("feedback_to_type_idx", "to_user_id", "type"),)


class FeedbackRequest(Base):
    __tablename__ = "feedback_requests"
    id: Mapped[uuid.UUID] = uuid_pk()
    cycle_label: Mapped[str] = mapped_column(Text, nullable=False)
    requester_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # upward|peer
    due_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending",
                                        server_default="pending")  # pending|submitted
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    requester: Mapped[User] = relationship(foreign_keys=[requester_id])
    target: Mapped[User] = relationship(foreign_keys=[target_id])
    __table_args__ = (Index("freq_target_status_idx", "target_id", "status"),)


class Brief(Base):
    __tablename__ = "briefs"
    id: Mapped[uuid.UUID] = uuid_pk()
    recipient_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    brief_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)  # morning | evening
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    source_refs: Mapped[list | None] = mapped_column(JSONB)   # [{entity, entityId, label}]
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("recipient_id", "brief_date", "kind", name="briefs_recipient_date_kind_idx"),)


class Rollup(Base):
    __tablename__ = "rollups"
    id: Mapped[uuid.UUID] = uuid_pk()
    manager_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    roll_date: Mapped[date] = mapped_column(Date, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="evening", server_default="evening")
    summary_md: Mapped[str] = mapped_column(Text, nullable=False)
    source_standup_ids: Mapped[list | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="draft", server_default="draft")  # draft | approved
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, server_default=text("now()"))
    __table_args__ = (UniqueConstraint("manager_id", "roll_date", "kind", name="rollups_manager_date_kind_idx"),)


class UtilizationSignal(Base):
    __tablename__ = "utilization_signals"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    signal_date: Mapped[date] = mapped_column(Date, nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"))
    project_name: Mapped[str | None] = mapped_column(Text)
    effort_pct: Mapped[int] = mapped_column(Integer, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text)
    source_standup_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow, server_default=text("now()"))
    __table_args__ = (Index("utilsig_user_date_idx", "user_id", "signal_date"),)


class Goal(Base):  # OKRs / goals
    __tablename__ = "goals"
    id: Mapped[uuid.UUID] = uuid_pk()
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    target_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="active",
                                        server_default="active")  # active | done | dropped
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    owner: Mapped[User] = relationship()
    __table_args__ = (Index("goals_owner_status_idx", "owner_id", "status"),)


class GoalCheckin(Base):
    __tablename__ = "goal_checkins"
    id: Mapped[uuid.UUID] = uuid_pk()
    goal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("goals.id", ondelete="CASCADE"), nullable=False)
    by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False)  # 0-100
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    __table_args__ = (Index("checkins_goal_idx", "goal_id"),)


class AgentKey(Base):  # API keys for agent-filed standups
    __tablename__ = "agent_keys"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    key_hash: Mapped[str] = mapped_column(Text, nullable=False)  # sha256 of the raw key
    label: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True,
                                         server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False,
                                                 default=utcnow, server_default=text("now()"))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime)
    user: Mapped[User] = relationship()
    __table_args__ = (Index("agentkeys_user_idx", "user_id"),)


FEEDBACK_TYPES = ["top_down", "peer", "upward", "kudos"]
VALUE_TIERS = ["standard", "leadership"]
AWARD_STATUSES = ["pending", "approved", "rejected", "issued"]


MONTHLY_STATUSES = ["On Track", "Delayed", "At Risk", "Completed", "Not Started"]
TASK_STATUSES = ["Not Started", "In Progress", "Blocked", "Done"]
