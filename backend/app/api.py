import hashlib
import re
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import delete, func, select

from .ai import Settings, provider, totals
from .auth import DB, Admin, Member, access, check
from .matching import tables
from .models import (
    Candidate,
    Chunk,
    Config,
    Job,
    Page,
    Point,
    ProcessingIssue,
    Question,
    QuestionLink,
    Report,
    Source,
    Usage,
    User,
)
from .parsers import ACCEPT
from .repository import point, search
from .schemas import Reply, Strict
from .services.imports import lock
from .worker import root, run

router = APIRouter()


def source(db, id, user):
    s = check(db.get(Source, id))
    access(db, user, s.subject_id)
    check(not s.deleted and (user.role == "admin" or (s.kind == "raw" and s.state == "ready")))
    return s


def enqueue(db, s, uid, kind, bg, payload=None):
    check(
        not db.scalar(
            select(Job).where(Job.source_id == s.id, Job.state.in_(["queued", "running"]))
        ),
        "该文件正在处理中",
        409,
    )
    j = Job(user_id=uid, source_id=s.id, kind=kind, result=payload or {})
    db.add(j)
    db.commit()
    bg.add_task(run, j.id)
    return {"task_id": j.id, "source_id": s.id}


@router.post("/admin/upload")
def upload(
    db: DB,
    user: Admin,
    bg: BackgroundTasks,
    subject_id: int = Form(),
    file: UploadFile = File(),
    file_key: str = Form("", max_length=240),
):
    name = Path(file.filename or "").name
    suffix = Path(name).suffix.lower()
    check(suffix in ACCEPT, "暂不支持该扩展名", 415)
    check(not any(ord(c) < 32 for c in name + file_key), "文件标识无效", 422)
    content = file.file.read(40 * 1024 * 1024 + 1)
    check(0 < len(content) <= 40 * 1024 * 1024, "文件不能为空或超过 40 MB", 413)
    access(db, user, subject_id)
    db.scalar(select(func.pg_advisory_xact_lock(2348, subject_id)))
    digest = hashlib.sha256(content).hexdigest()
    old = db.scalar(select(Source).filter_by(subject_id=subject_id, digest=digest, deleted=False))
    if old:
        return dict(source_id=old.id, duplicate=True)
    key = file_key.strip() or name
    v = (
        db.scalar(select(func.max(Source.version)).filter_by(subject_id=subject_id, key=key)) or 0
    ) + 1
    path = root() / (uuid.uuid4().hex + suffix)
    path.write_bytes(content)
    try:
        s = Source(
            subject_id=subject_id,
            key=key,
            version=v,
            name=name,
            path=path.name,
            digest=digest,
            kind="raw",
        )
        db.add(s)
        db.flush()
        return enqueue(db, s, user.id, "parse", bg)
    except Exception:
        path.unlink(missing_ok=True)
        raise


@router.post("/admin/sources/{id}/{kind}")
def reprocess(
    id: int, kind: Literal["parse", "analyse", "embed"], db: DB, user: Admin, bg: BackgroundTasks
):
    s = source(db, id, user)
    check(kind == "parse" or s.state == "ready", "请先解析文件", 409)
    return enqueue(db, s, user.id, kind, bg)


@router.get("/admin/jobs")
def jobs(db: DB, user: Admin):
    return db.scalars(select(Job).order_by(Job.id.desc()).limit(100)).all()


@router.get("/admin/jobs/{id}")
def job(id: int, db: DB, user: Admin):
    return check(db.get(Job, id))


@router.get("/subjects/{sid}/sources")
def sources(sid: int, db: DB, user: Member):
    access(db, user, sid)
    query = select(Source).filter_by(subject_id=sid, deleted=False)
    if user.role != "admin":
        query = query.filter_by(kind="raw", current=True, state="ready")
    return [
        dict(
            id=s.id,
            key=s.key,
            name=s.name,
            version=s.version,
            kind=s.kind,
            state=s.state,
            current=s.current,
            created=s.created,
            affected=db.scalars(
                select(Point.body["knowledge_point"].astext)
                .join(Source)
                .where(Source.key == s.key, Point.subject_id == sid, Point.active)
            ).all(),
        )
        for s in db.scalars(query.order_by(Source.id.desc()))
    ]


@router.get("/sources/{id}/file")
def download(id: int, db: DB, user: Member):
    s = source(db, id, user)
    return FileResponse(
        root() / s.path,
        media_type="application/octet-stream",
        filename=(Path(s.key).stem + Path(s.path).suffix) if s.kind == "import" else s.name,
    )


@router.get("/sources/{id}/pages")
def pages(id: int, db: DB, user: Member):
    source(db, id, user)
    return db.scalars(select(Page).filter_by(source_id=id).order_by(Page.number)).all()


@router.delete("/admin/sources/{id}")
def archive(id: int, db: DB, user: Admin):
    s = source(db, id, user)
    lock(db, s.subject_id)
    s.deleted = True
    s.current = False
    db.execute(delete(Chunk).where(Chunk.source_id == id, Chunk.point_id.is_(None)))
    db.commit()
    return {"ok": True}


@router.get("/admin/reports/{sid}")
def reports(sid: int, db: DB, user: Admin):
    return db.scalars(
        select(Report)
        .join(Source)
        .where(Source.subject_id == sid, ~Source.deleted)
        .order_by(Report.id.desc())
    ).all()


@router.get("/admin/candidates/{sid}")
def candidates(sid: int, db: DB, user: Admin, report: int | None = None):
    q = (
        select(Candidate, Report.version, Source.id, Source.name)
        .select_from(Candidate)
        .join(Report, Candidate.report_id == Report.id)
        .join(Source, Report.source_id == Source.id)
        .where(Source.subject_id == sid, ~Source.deleted, Candidate.state != "deleted")
    )
    if report:
        q = q.where(Report.id == report)
    return [
        dict(
            id=c.id,
            name=c.body["knowledge_point"],
            state=c.state,
            conflict=c.conflict,
            version=v,
            source_id=i,
            filename=f,
            report_id=c.report_id,
            count=len(c.body["related_questions"]),
            level=c.body["importance_level"],
            origin=c.body["generation_source"],
        )
        for c, v, i, f in db.execute(q.order_by(Report.id.desc(), Candidate.id))
    ]


@router.get("/admin/candidate/{id}")
def detail(id: int, db: DB, user: Admin):
    c = check(db.get(Candidate, id))
    rep = db.get(Report, c.report_id)
    s = source(db, rep.source_id, user)
    before = db.scalar(
        select(Candidate)
        .join(Report)
        .join(Source)
        .where(Source.subject_id == s.subject_id, Candidate.key == c.key, Candidate.id < c.id)
        .order_by(Candidate.id.desc())
    )
    p = point(db, s.subject_id, c.key)
    page = db.scalar(select(Page.content).filter_by(source_id=s.id, number=c.body["source_page"]))
    return dict(
        body=c.body,
        original=c.original,
        previous=before.body if before else None,
        published=p.body if p else None,
        page=page,
        source_id=s.id,
        state=c.state,
        conflict=c.conflict,
    )


@router.get("/subjects/{sid}/points")
def points(sid: int, db: DB, user: Member):
    access(db, user, sid)
    return [
        dict(
            id=p.id,
            source_id=p.source_id,
            revision=p.revision,
            **{k: v for k, v in p.body.items() if k != "related_questions"},
        )
        for p in db.scalars(
            select(Point)
            .filter_by(subject_id=sid, active=True)
            .order_by(Point.chapter_id, Point.id)
        )
    ]


@router.get("/subjects/{sid}/questions")
def questions(sid: int, db: DB, user: Member, view: Literal["full", "training", "test"] = "full"):
    access(db, user, sid)
    from .review import signature

    links = {}
    for r in db.scalars(select(QuestionLink).join(Question).where(Question.subject_id == sid)):
        links.setdefault(r.question_id, []).append(r.point_id)
    rows = [
        {
            **q.body,
            "id": q.id,
            "question_id": q.id,
            "subject_id": sid,
            "point_id": p.id,
            "source_id": q.source_id,
            "knowledge_point_ids": [p.id] + links.get(q.id, []),
            "chapter_id": p.body["chapter_id"],
            "chapter_title": p.body["chapter_title"],
            "source_file_id": src.key,
            "source_page": q.body.get("source_page") or p.body["source_page"],
            "source_section": q.body.get("source_section") or p.body["chapter_title"],
            "source_question_number": q.body.get("source_question_number")
            or next(iter(re.findall(r"/ Q([\d.]+)", q.body["source_reference"])), ""),
            "explanation": q.body.get("explanation", ""),
            "question_type": q.kind,
            "content_type": q.kind,
            "question_content": q.body["question"],
            "correct_answer": q.body["standard_answer"],
            "translation_ready": bool(
                q.translation and q.translation.get("signature") == signature(q.body)
            ),
            "difficulty": q.body.get("difficulty") or p.body["difficulty_level"],
            "generation_source": "manually_edited"
            if q.body.get("manually_edited")
            else p.body["generation_source"],
        }
        for q, p, src in db.execute(
            select(Question, Point, Source)
            .select_from(Question)
            .join(Point, Point.id == Question.point_id)
            .join(Source, Source.id == Question.source_id)
            .where(Question.subject_id == sid, Question.active, Point.active)
            .order_by(Question.id)
        )
    ]

    if view == "full":
        return rows
    groups = tables(db, sid)
    rows = [
        {**r, **groups.get(r["id"], {})}
        for r in rows
        if r["id"] not in groups or groups[r["id"]]["match_ids"][0] == r["id"]
    ]
    fields = {
        "terms",
        "match_ids",
        "id",
        "kind",
        "language",
        "question",
        "options",
        "chapter_id",
        "chapter_title",
        "point_id",
        "knowledge_point_ids",
    }
    if view == "training":
        from .review import with_original

        rows = [with_original(db, sid, row) for row in rows]
        fields |= {"source_reference", "origin", "match_zh"}
    return [
        {
            k: v
            for k, v in row.items()
            if k in fields
            or (
                view == "training"
                and row["kind"] in ("short", "definition", "essay")
                and k
                in {
                    "standard_answer",
                    "original_excerpt",
                    "memory_points",
                    "answer_structure",
                    "essential_keywords",
                    "scoring_rubric",
                    "chinese_help",
                    "explanation",
                    "common_mistakes",
                }
            )
        }
        for row in rows
    ]


@router.delete("/admin/questions/{id}")
def hide(id: int, user: Admin, db: DB):
    q = check(db.get(Question, id))
    lock(db, q.subject_id)
    q.active = False
    q.body = {**q.body, "manually_edited": True}
    p = db.get(Point, q.point_id)
    from .services.imports import sync_questions

    sync_questions(db, p)
    p.revision += 1
    db.commit()
    return {"ok": True}


@router.get("/subjects/{sid}/search")
def find(
    sid: int,
    db: DB,
    user: Member,
    q: str = Query(min_length=1, max_length=250),
    mode: Literal["keyword", "vector", "hybrid"] = "hybrid",
    chapter: str = "",
):
    access(db, user, sid)
    return search(db, sid, user.id, q, mode, chapter=chapter)


class Ask(Strict):
    question: str = Field(min_length=1, max_length=500)


@router.post("/subjects/{sid}/ask")
def ask(sid: int, data: Ask, user: Member, db: DB):
    access(db, user, sid)
    hits = search(db, sid, user.id, data.question, limit=5)
    empty = dict(answer="当前科目资料中没有足够依据。", sources=[])
    if not hits:
        return empty
    out = provider.complete(
        user.id,
        "qa",
        "只依据给定资料片段回答，引用实际支持答案的片段 id 放入 citations。没有依据时 citations 为空，拒绝推测。使用提问的语言",
        dict(question=data.question, passages=hits),
        Reply,
    )
    used = [h for h in hits if h["id"] in out.citations]
    return dict(answer=out.answer, sources=used) if used else empty


@router.get("/admin/ai")
def ai_state(db: DB, user: Admin):
    import os

    return dict(
        settings=Settings(**db.get(Config, 1).settings),
        configured=bool(os.getenv("AI_API_KEY")),
        usage=totals(db),
        accounts=[dict(username=u.username, **totals(db, u.id)) for u in db.scalars(select(User))],
        logs=db.scalars(select(Usage).order_by(Usage.id.desc()).limit(50)).all(),
    )


@router.put("/admin/ai")
def save_settings(data: Settings, db: DB, user: Admin):
    db.get(Config, 1).settings = data.model_dump()
    db.commit()
    return data


class Retry(Strict):
    correction: dict | None = None


@router.get("/admin/issues/{sid}")
def failures(sid: int, db: DB, user: Admin):
    return db.scalars(
        select(ProcessingIssue)
        .join(Source)
        .where(Source.subject_id == sid, ~Source.deleted, ~ProcessingIssue.resolved)
        .order_by(ProcessingIssue.id.desc())
    ).all()


@router.post("/admin/issues/{id}/retry")
def retry_issue(id: int, body: Retry, db: DB, user: Admin, bg: BackgroundTasks):
    row = check(db.get(ProcessingIssue, id))
    check(not row.resolved, "已处理", 409)
    s = source(db, row.source_id, user)
    check(s.current, "请重试当前文件版本", 409)
    return enqueue(db, s, user.id, "retry", bg, {"issue_id": row.id, "correction": body.correction})
