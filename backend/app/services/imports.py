import re

from sqlalchemy import delete, func, select, update

from ..ai import local_vector, vector
from ..auth import check
from ..models import (
    Candidate,
    Chunk,
    Page,
    Point,
    ProcessingIssue,
    Question,
    QuestionLink,
    Report,
    Source,
)
from ..repository import chapter, key, point, question, raw_chapter
from .classify import chunk_sections as sections


def lock(db, sid):
    db.scalar(select(func.pg_advisory_xact_lock(2349, sid)))


def index_source(db, s, pages, uid, notify):
    db.execute(delete(Chunk).where(Chunk.source_id == s.id, Chunk.point_id.is_(None)))
    db.execute(delete(Page).where(Page.source_id == s.id))
    title = s.name
    i = 0
    for n, txt in pages.items():
        txt = txt.replace("\x00", "").strip()
        if not txt:
            continue
        previous_title = title
        for title, section in sections(txt, previous_title):
            ch = raw_chapter(db, s.subject_id, title)
            for start in range(0, len(section), 1150):
                content = section[start : start + 1300].strip()
                if not content:
                    continue
                try:
                    model, emb = vector(uid, content)
                except Exception:
                    model, emb = "local-hash-384", local_vector(content)
                    issue(db, s, n, "embed", "远程向量不可用，已启用本地向量", {"index": i})
                db.add(
                    Chunk(
                        subject_id=s.subject_id,
                        source_id=s.id,
                        chapter_id=ch.id,
                        page_number=n,
                        chunk_index=i,
                        section_title=title,
                        content=content,
                        embedding=emb,
                        model=model,
                        meta={"version": s.version, "kind": s.kind},
                    )
                )
                i += 1
                if i % 10 == 0:
                    notify(min(85, 10 + i // 2))
        db.add(Page(source_id=s.id, number=n, content=txt, title=title))
    if not i:
        raise ValueError("未提取到文字，扫描件需要安装 OCR 组件")
    newer = db.scalar(
        select(Source.id).where(
            Source.subject_id == s.subject_id,
            Source.key == s.key,
            Source.version > s.version,
            Source.current,
            ~Source.deleted,
        )
    )
    if not newer:
        db.execute(
            update(Source)
            .where(Source.subject_id == s.subject_id, Source.key == s.key, Source.id != s.id)
            .values(current=False)
        )
    s.current = not newer
    s.state = "ready"
    return i


def canonical_match(text):
    return re.sub(r"^match the term to its description \(ch \d+, set \d+\):\s*", "", text)


def qkey(item):
    text = key(item.question)
    if item.kind == "matching":
        text = canonical_match(text)
    if len(text) > 380:
        import hashlib

        text = hashlib.sha256(text.encode()).hexdigest()
    if item.options:
        import hashlib

        text += (
            " / " + hashlib.sha256(str(sorted(map(key, item.options))).encode()).hexdigest()[:16]
        )
    return text


def issue(db, src, n, kind, detail, payload):
    db.add(
        ProcessingIssue(
            source_id=src.id, page=max(1, n), kind=kind, detail=detail[:300], payload=payload
        )
    )


def index_point(db, p, uid):
    b = p.body
    db.execute(delete(Chunk).where(Chunk.point_id == p.id))
    text = "\n".join(
        [
            b["knowledge_point"],
            b["original_definition"],
            b["simplified_explanation"],
            " ".join(b["keywords"]),
            b["memory_method"],
        ]
    )
    model, emb = vector(uid, text, False)
    db.add(
        Chunk(
            subject_id=p.subject_id,
            source_id=p.source_id,
            chapter_id=p.chapter_id,
            point_id=p.id,
            page_number=b["source_page"],
            section_title=b["chapter_title"],
            chunk_index=0,
            content=text,
            embedding=emb,
            model=model,
            meta={"kind": "approved", "revision": p.revision},
        )
    )


def sync_questions(db, p):
    saved = db.scalars(
        select(Question.body)
        .where(Question.point_id == p.id, Question.active)
        .order_by(Question.id)
    ).all()
    p.body = {**p.body, "related_questions": list(saved)}


def stage(db, s, items, origin, uid=1):
    if not s.current:
        return {"history_only": True, "published": 0}
    ver = (db.scalar(select(func.max(Report.version)).where(Report.source_id == s.id)) or 0) + 1
    report = Report(source_id=s.id, version=ver, origin=origin)
    db.add(report)
    db.flush()
    pages = set(db.scalars(select(Page.number).where(Page.source_id == s.id)))
    stats = dict(published=0, questions=0, duplicates=0, conflicts=0)
    refs = []
    # Accommodate older imported matching keys without rewriting historical questions.
    aliases = {
        canonical_match(q.key): q
        for q in db.scalars(select(Question).filter_by(subject_id=s.subject_id, kind="matching"))
        if canonical_match(q.key) != q.key
    }
    for entry in items:
        original = entry.model_dump()
        try:
            with db.begin_nested():
                check(
                    entry.subject_id == s.subject_id and entry.source_page in pages,
                    "科目或出处页不匹配",
                    422,
                )
                entry.review_status = "approved"
                sid = s.subject_id
                title = entry.chapter_title
                ch = chapter(db, sid, entry.chapter_id, title)
                check(ch.title == title, "章节编号与原始章节名冲突", 422)
                k = key(entry.knowledge_point)
                p = point(db, sid, k)
                if (
                    p
                    and p.chapter_id != ch.id
                    and p.body.get("generation_source") != "manually_edited"
                ):
                    k = key(entry.chapter_id + " / " + k)
                    p = point(db, sid, k)
                is_new = not p
                old_body = p.body if p else None
                if not p:
                    p = Point(
                        subject_id=sid,
                        key=k,
                        chapter_id=ch.id,
                        source_id=s.id,
                        body=entry.model_dump(),
                    )
                    db.add(p)
                    db.flush()
                conflict = False
                changed = is_new
                if not is_new:
                    different = old_body["original_definition"] != entry.original_definition
                    conflict = (
                        different
                        or p.body.get("generation_source") == "manually_edited"
                        or not p.active
                    )
                    if (
                        different
                        and p.active
                        and old_body.get("generation_source")
                        not in ("manually_edited", "teacher_provided")
                        and db.get(Source, p.source_id).key == s.key
                    ):
                        p.body = entry.model_dump()
                        p.source_id = s.id
                        changed = True
                if p.active:
                    for item in entry.related_questions:
                        item.manually_edited = False
                        item.source_page = item.source_page or entry.source_page
                        item.source_section = item.source_section or title
                        if item.source_page not in pages:
                            issue(db, s, entry.source_page, "entry", "题目来源页不存在", original)
                            continue
                        old = question(db, sid, qkey(item))
                        if not old and item.kind == "matching":
                            old = aliases.get(qkey(item))
                        if old and (
                            not old.active
                            or old.body.get("manually_edited")
                            or old.body.get("origin") == "teacher"
                            or (
                                old.point_id == p.id
                                and old_body
                                and old_body.get("generation_source") == "teacher_provided"
                            )
                            or old.point_id != p.id
                            or old.body == item.model_dump()
                        ):
                            stats["duplicates"] += 1
                            conflict |= old.body.get("standard_answer") != item.standard_answer
                            if (
                                old.active
                                and old.point_id != p.id
                                and db.get(Point, old.point_id).chapter_id == p.chapter_id
                            ):
                                refs.append((old.id, p.id))
                            continue
                        if (
                            old
                            and old.body["standard_answer"]
                            and (
                                not item.standard_answer
                                or db.get(Source, old.source_id).key != s.key
                            )
                        ):
                            conflict |= old.body["standard_answer"] != item.standard_answer
                            continue
                        if not old:
                            old = Question(subject_id=sid, point_id=p.id, key=qkey(item))
                            db.add(old)
                        elif old.body["standard_answer"] != item.standard_answer:
                            conflict = True
                        old.body = item.model_dump()
                        old.kind = item.kind
                        old.language = item.language
                        old.source_id = s.id
                        db.flush()
                        for concept in item.related_concepts:
                            refs.append((old.id, concept))
                        changed = True
                        stats["questions"] += 1
                    if changed:
                        if not is_new:
                            p.revision += 1
                        sync_questions(db, p)
                        index_point(db, p, uid)
                stats["published" if changed else "duplicates"] += 1
                stats["conflicts"] += int(conflict)
                db.add(
                    Candidate(
                        report_id=report.id,
                        point_id=p.id,
                        revision=p.revision,
                        key=k,
                        original=original,
                        body=entry.model_dump(),
                        state="approved" if changed else "duplicate",
                        conflict=conflict,
                    )
                )
        except Exception as exc:
            issue(
                db,
                s,
                entry.source_page,
                "entry",
                str(getattr(exc, "detail", type(exc).__name__)),
                original,
            )
    for qid, name in refs:
        q = db.get(Question, qid)
        target = db.get(Point, name) if isinstance(name, int) else point(db, s.subject_id, name)
        if (
            q
            and target
            and target.subject_id == q.subject_id
            and target.id != q.point_id
            and not db.scalar(
                select(QuestionLink.id).filter_by(question_id=qid, point_id=target.id)
            )
        ):
            db.add(QuestionLink(question_id=qid, point_id=target.id))
    report.summary = stats
    return dict(report_id=report.id, **stats)
