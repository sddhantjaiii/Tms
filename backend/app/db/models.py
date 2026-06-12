import uuid
from datetime import datetime, date, timezone
from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, Text,
    UniqueConstraint, text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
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


MONTHLY_STATUSES = ["On Track", "Delayed", "At Risk", "Completed", "Not Started"]
TASK_STATUSES = ["Not Started", "In Progress", "Blocked", "Done"]
