from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import delete, func, select, update

from .auth import DB, Admin, check
from .models import Candidate, Chapter, Chunk, Point, Question, QuestionLink, Report
from .repository import key
from .schemas import Entry, Exercise, Strict
from .services.imports import index_point, lock, qkey, sync_questions

router = APIRouter(prefix="/admin")


def audit(db, p, before, uid):
    v = (db.scalar(select(func.max(Report.version)).filter_by(source_id=p.source_id)) or 0) + 1
    report = Report(
        source_id=p.source_id, version=v, origin="manually_edited", summary={"updated": 1}
    )
    db.add(report)
    db.flush()
    p.revision += 1
    db.add(
        Candidate(
            report_id=report.id,
            point_id=p.id,
            key=p.key,
            reviewer_id=uid,
            revision=p.revision,
            original=before,
            body=p.body,
            state="approved" if p.active else "deleted",
        )
    )


class Correction(Strict):
    question: str = Field(min_length=1, max_length=16000)
    kind: str
    options: list[str]
    standard_answer: str
    explanation: str = ""
    point_id: int
    knowledge_point_ids: list[int] = []
    language: str
    difficulty: int = Field(ge=1, le=5)
    scoring_rubric: list[dict] = []


@router.put("/questions/{id}")
def edit_question(id: int, body: Correction, db: DB, user: Admin):
    q = check(db.get(Question, id))
    lock(db, q.subject_id)
    db.refresh(q)
    check(q.active, "题目已删除", 409)
    src = db.get(Point, q.point_id)
    p = check(db.get(Point, body.point_id))
    check(p.active and p.subject_id == q.subject_id, "请选择同一科目的知识点", 422)
    before = src.body
    target_before = p.body
    raw = {
        **q.body,
        **body.model_dump(exclude={"point_id", "knowledge_point_ids"}),
        "manually_edited": True,
        "confidence": 1,
    }
    try:
        item = Exercise.model_validate(raw)
    except ValueError as exc:
        check(False, str(exc).splitlines()[2][:180], 422)
    conflict = db.scalar(
        select(Question).where(
            Question.id != id,
            Question.subject_id == q.subject_id,
            Question.active,
            Question.key == qkey(item),
        )
    )
    check(not conflict, "该题已存在", 409)
    q.point_id = p.id
    q.body = item.model_dump()
    q.language = item.language
    q.kind = item.kind
    db.execute(delete(QuestionLink).where(QuestionLink.question_id == id))
    for pid in set(body.knowledge_point_ids) - {p.id}:
        other = check(db.get(Point, pid))
        check(other.subject_id == q.subject_id and other.active, "知识点与题目科目不符", 422)
        db.add(QuestionLink(question_id=q.id, point_id=pid))
    sync_questions(db, p)
    audit(db, p, target_before, user.id)
    if p.id != src.id:
        sync_questions(db, src)
        audit(db, src, before, user.id)
    db.commit()
    return {"ok": True}


class PointEdit(Strict):
    knowledge_point: str = Field(min_length=1, max_length=180)
    chapter_id: str
    chapter_title: str
    original_definition: str = Field(min_length=1, max_length=16000)
    simplified_explanation: str = Field(min_length=1, max_length=16000)
    importance_level: int = Field(ge=1, le=5)
    difficulty_level: int = Field(ge=1, le=5)
    memory_method: str = Field(min_length=1)


@router.put("/points/{id}")
def edit_point(id: int, body: PointEdit, db: DB, user: Admin):
    p = check(db.get(Point, id))
    lock(db, p.subject_id)
    db.refresh(p)
    before = p.body
    check(p.active, "知识点已删除", 409)
    ch = check(
        db.scalar(
            select(Chapter).filter_by(
                subject_id=p.subject_id, code=body.chapter_id, title=body.chapter_title
            )
        ),
        "请选择本学科的章节",
        422,
    )
    check(
        not db.scalar(
            select(Point.id).where(
                Point.subject_id == p.subject_id,
                Point.id != id,
                Point.key == key(body.knowledge_point),
                Point.active,
            )
        ),
        "名称重复",
        409,
    )
    p.chapter_id = ch.id
    p.body = Entry.model_validate(
        {
            **p.body,
            **body.model_dump(),
            "generation_source": "manually_edited",
            "review_status": "modified",
        }
    ).model_dump()
    audit(db, p, before, user.id)
    index_point(db, p, user.id)
    db.commit()
    return {"ok": True}


@router.delete("/points/{id}")
def remove_point(id: int, db: DB, user: Admin):
    p = check(db.get(Point, id))
    lock(db, p.subject_id)
    p.active = False
    db.execute(update(Question).where(Question.point_id == p.id).values(active=False))
    db.execute(delete(Chunk).where(Chunk.point_id == p.id))
    audit(db, p, p.body, user.id)
    db.commit()
    return {"ok": True}
