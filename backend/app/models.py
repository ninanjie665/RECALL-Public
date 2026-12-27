from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean as B
from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, Index, text
from sqlalchemy import Column as C
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy import UniqueConstraint as Unique
from sqlalchemy.dialects.postgresql import JSONB as J

from .db import Base


def now():
    return datetime.now(timezone.utc)


def fk(name, optional=False):
    return C(I, ForeignKey(name + ".id"), nullable=optional, index=True)


def data():
    return C(J, nullable=False, default=dict)


class Row(Base):
    __abstract__ = True
    id = C(I, primary_key=True)
    created = C(DateTime(timezone=True), default=now, nullable=False)


class User(Row):
    __tablename__ = "users"
    nickname = C(S(48), nullable=True)
    username = C(S(48), unique=True, nullable=False)
    password = C(S, nullable=False)
    role = C(S, CheckConstraint("role in ('admin','student')"), default="student", nullable=False)
    active = C(B, default=True)
    quota = C(I, default=40)
    recent = fk("subjects", True)


class Invitation(Row):
    __tablename__ = "invitations"
    created_by = fk("users")
    role = C(S, CheckConstraint("role in ('student','admin')"), nullable=False, default="student")
    nickname = C(S(48), nullable=True)
    username = C(S(48), nullable=False, index=True)
    digest = C(S(64), nullable=False, unique=True)
    suffix = C(S(6), nullable=False)
    expires = C(DateTime(timezone=True), nullable=False)
    revoked_at = C(DateTime(timezone=True))
    used_at = C(DateTime(timezone=True))
    used_by = C(I, ForeignKey("users.id"), unique=True)
    __table_args__ = (
        CheckConstraint(
            "(used_by IS NULL AND used_at IS NULL) OR "
            "(used_by IS NOT NULL AND used_at IS NOT NULL AND revoked_at IS NULL)",
            name="ck_invitation_redemption",
        ),
    )


DEVICE_LIMIT = 5


class Device(Row):
    __tablename__ = "devices"
    user_id = fk("users")
    digest = C(S, nullable=False, unique=True)
    code = C(S(10), nullable=False, unique=True)
    label = C(S(80), nullable=False)
    state = C(S, default="pending", nullable=False)
    slot = C(I)
    decided_by = fk("users", True)
    decided_at = C(DateTime(timezone=True))
    last_login = C(DateTime(timezone=True))
    __table_args__ = (
        Unique("user_id", "slot", name="uq_device_slot"),
        CheckConstraint(
            f"(state = 'approved' AND slot IS NOT NULL AND slot BETWEEN 1 AND {DEVICE_LIMIT}) OR "
            "(state IN ('pending','rejected','revoked') AND slot IS NULL)",
            name="ck_device_state_slot",
        ),
    )


class DeviceProof(Base):
    """Short-lived replay protection shared by all API workers."""

    __tablename__ = "device_proofs"
    digest = C(S(64), primary_key=True)
    expires = C(DateTime(timezone=True), index=True, nullable=False)


class Login(Row):
    __tablename__ = "sessions"
    user_id = fk("users")
    device_id = fk("devices", True)
    digest = C(S, unique=True, nullable=False)
    expires = C(DateTime(timezone=True), nullable=False)


class Subject(Row):
    __tablename__ = "subjects"
    icon = C(I, nullable=False, default=1, server_default="1")
    restricted = C(B, nullable=False, default=False, server_default="false")
    archived = C(B, nullable=False, default=False, server_default="false")
    name = C(S(80), unique=True, nullable=False)
    english = C(S, nullable=False)
    language = C(S, nullable=False)


class Chapter(Row):
    __tablename__ = "chapters"
    subject_id = fk("subjects")
    code = C(S, nullable=False)
    title = C(S, nullable=False)
    __table_args__ = (Unique("subject_id", "code"),)


class Source(Row):
    __tablename__ = "source_files"
    subject_id = fk("subjects")
    key = C(S, nullable=False)
    version = C(I, nullable=False)
    name = C(S, nullable=False)
    path = C(S, nullable=False)
    digest = C(S, index=True)
    kind = C(S)
    state = C(S, default="queued")
    deleted = C(B, default=False)
    current = C(B, default=False)
    __table_args__ = (Unique("subject_id", "key", "version"),)


class Page(Row):
    __tablename__ = "document_pages"
    source_id = fk("source_files")
    number = C(I)
    title = C(S)
    content = C(S)
    __table_args__ = (Unique("source_id", "number"),)


class Report(Row):
    __tablename__ = "analysis_reports"
    source_id = fk("source_files")
    version = C(I)
    origin = C(S)
    summary = data()
    __table_args__ = (Unique("source_id", "version"),)


class Point(Row):
    __tablename__ = "knowledge_points"
    subject_id = fk("subjects")
    chapter_id = fk("chapters")
    source_id = fk("source_files")
    key = C(S, nullable=False)
    revision = C(I, default=1)
    body = data()
    active = C(B, default=True)
    __table_args__ = (Unique("subject_id", "key"),)


class Candidate(Row):
    __tablename__ = "candidates"
    report_id = fk("analysis_reports")
    point_id = fk("knowledge_points", True)
    reviewer_id = fk("users", True)
    key = C(S, index=True)
    revision = C(I, default=0)
    original = data()
    body = data()
    state = C(S, index=True)
    conflict = C(B, default=False)


class Favorite(Base):
    __tablename__ = "question_favorites"
    user_id = C(I, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    question_id = C(I, ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True, index=True)
    created = C(DateTime(timezone=True), default=now, nullable=False)


class Question(Row):
    translation = C(J, nullable=True)
    __tablename__ = "questions"
    subject_id = fk("subjects")
    point_id = fk("knowledge_points")
    source_id = fk("source_files")
    key = C(S, nullable=False)
    kind = C(S)
    language = C(S)
    body = data()
    active = C(B, default=True)
    __table_args__ = (Unique("subject_id", "key"),)


class Chunk(Row):
    __tablename__ = "document_chunks"
    subject_id = fk("subjects")
    source_id = fk("source_files")
    chapter_id = fk("chapters")
    point_id = fk("knowledge_points", True)
    page_number = C(I)
    section_title = C(S)
    chunk_index = C(I)
    content = C(S, nullable=False)
    meta = C("metadata", J, default=dict)
    embedding = C(Vector())
    model = C(S)
    __table_args__ = (
        Index(
            "ix_chunks_fts",
            text("to_tsvector('simple'::regconfig, content)"),
            postgresql_using="gin",
        ),
    )


class Job(Row):
    __tablename__ = "ai_tasks"
    user_id = fk("users")
    source_id = fk("source_files")
    kind = C(S)
    state = C(S, default="queued")
    progress = C(I, default=0)
    detail = C(S, default="")
    result = data()


class Config(Row):
    __tablename__ = "ai_config"
    settings = data()


class Usage(Row):
    __tablename__ = "ai_usage_logs"
    user_id = fk("users")
    task = C(S)
    model = C(S)
    tokens = C(I, default=0)
    cost = C(Float, default=0)
    status = C(S)
    __table_args__ = (Index("ix_usage_day", "created", "user_id"),)


class Exam(Row):
    __tablename__ = "test_sessions"
    user_id = fk("users")
    subject_id = fk("subjects")
    mode = C(S)
    language = C(S)
    deadline = C(DateTime(timezone=True))
    submitted = C(DateTime(timezone=True))
    score = C(Float)
    settings = C(J, default=dict)


class Answer(Row):
    __tablename__ = "user_answers"
    user_id = fk("users")
    exam_id = fk("test_sessions")
    question_id = fk("questions")
    snapshot = data()
    value = C(S, default="")
    marked = C(B, default=False)
    grade = C(J)
    __table_args__ = (Unique("exam_id", "question_id"),)


class Progress(Row):
    __tablename__ = "user_progress"
    user_id = fk("users")
    point_id = fk("knowledge_points")
    attempts = C(I, default=0)
    correct = C(I, default=0)
    due = C(DateTime(timezone=True), default=now)
    __table_args__ = (Unique("user_id", "point_id"),)


class Review(Row):
    __tablename__ = "flashcard_reviews"
    user_id = fk("users")
    question_id = fk("questions")
    known = C(B)
    missing = C(J)


class QuestionLink(Row):
    __tablename__ = "question_links"
    question_id = fk("questions")
    point_id = fk("knowledge_points")
    __table_args__ = (Unique("question_id", "point_id"),)


class ProcessingIssue(Row):
    __tablename__ = "processing_issues"
    source_id = fk("source_files")
    page = C(I, nullable=False)
    kind = C(S, nullable=False)
    detail = C(S, nullable=False)
    payload = data()
    resolved = C(B, nullable=False, default=False)


class SavedMemory(Row):
    __tablename__ = "saved_memories"
    user_id = fk("users")
    point_id = fk("knowledge_points")
    question_id = fk("questions", True)
    category = C(S, nullable=False)
    content = C(S, nullable=False)
    shared = C(B, default=False, nullable=False)
    updated = C(DateTime(timezone=True), default=now, onupdate=now)


class Membership(Base):
    __tablename__ = "course_memberships"
    subject_id = C(I, ForeignKey("subjects.id"), primary_key=True)
    user_id = C(I, ForeignKey("users.id"), primary_key=True)
    enrolled = C(B, nullable=False, default=False)
    granted = C(B, nullable=False, default=False)


class TextTranslation(Base):
    __tablename__ = "course_translations"
    subject_id = C(I, ForeignKey("subjects.id"), primary_key=True)
    digest = C(S(64), primary_key=True)
    translated = C(S, nullable=False)
