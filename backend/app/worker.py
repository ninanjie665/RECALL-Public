import logging
import os
import threading
from pathlib import Path

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select

from .ai import settings, vector
from .db import Session
from .models import Chunk, Job, Page, ProcessingIssue, Source
from .parsers import package, pages
from .schemas import Entry, Exercise
from .services.classify import base, chunk_sections, extract, model_extract, workbook
from .services.imports import index_source, issue, lock, stage

slots = threading.BoundedSemaphore(1 if os.getenv("RECALL_JOB_SLOTS") == "1" else 2)


def root():
    path = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
    path.mkdir(exist_ok=True, parents=True)
    return path


def reason(exc):
    if isinstance(exc, ValidationError):
        err = exc.errors()[0]
        return " / ".join(map(str, err["loc"])) + " " + err["msg"]
    if isinstance(exc, HTTPException):
        return str(exc.detail)
    if isinstance(exc, ValueError):
        return str(exc)[:300]
    return "处理失败 / " + type(exc).__name__


def structured(db, s, raw):
    items = []
    for obj in raw:
        try:
            if not isinstance(obj, dict):
                raise ValueError("知识点格式错误")
            exercise = []
            bad = []
            for q in obj.get("related_questions", []):
                try:
                    exercise.append(Exercise.model_validate(q))
                except Exception as exc:
                    bad.append((q, reason(exc)))
            entry = Entry.model_validate({**obj, "related_questions": exercise})
            if entry.subject_id != s.subject_id or entry.generation_source == "platform_ai":
                raise ValueError("科目或来源错误")
            for q, err in bad:
                issue(db, s, entry.source_page, "entry", err, {**obj, "related_questions": [q]})
            items.append(entry)
        except Exception as exc:
            issue(db, s, 1, "entry", reason(exc), obj if isinstance(obj, dict) else {"value": obj})
    return items


def collect(db, s, n, title, text, uid, use_ai):
    def problem(detail, raw):
        issue(db, s, n, "text", detail, {"title": title, "text": raw})

    items = []
    if text.strip():
        if use_ai:
            try:
                items = model_extract(
                    s,
                    n,
                    title,
                    text,
                    uid,
                    lambda msg, raw: issue(db, s, n, "model", msg, {"text": raw, "title": title}),
                )
            except Exception as exc:
                issue(db, s, n, "model", reason(exc), {"title": title, "text": text})
        try:
            local = extract(s, n, title, text, problem)
            # A labelled source answer takes priority over a model's missing or conflicting value.
            explicit = {
                q.question.casefold(): q
                for e in local
                for q in e.related_questions
                if q.standard_answer
            }
            for item in items:
                item.related_questions = [
                    explicit.get(q.question.casefold(), q) for q in item.related_questions
                ]
            known = {q.question.casefold() for e in items for q in e.related_questions}
            for e in local:
                if items and e.content_type == "other":
                    continue
                e.related_questions = [
                    q for q in e.related_questions if q.question.casefold() not in known
                ]
                if e.content_type != "questions" or e.related_questions:
                    items.append(e)
        except Exception as exc:
            problem(reason(exc), text)
        if not items:
            items = [base(s, n, title, text, "其他内容 · " + title, "other")]
    return items


def analyse(db, s, uid, notify, page_map):
    items = []
    use_ai = settings().enabled
    try:
        book = workbook(
            s, page_map, lambda n, t, x, d: issue(db, s, n, "text", d, {"title": t, "text": x})
        )
        if book:
            return stage(db, s, book, "platform_ai", uid)
    except (ValueError, IndexError, TypeError):
        logging.warning("Using general parser for source %s", s.id)
    title = s.name
    for i, (n, txt) in enumerate(page_map.items()):
        previous = title
        for title, section in chunk_sections(txt, previous):
            for start in range(0, len(section), 12000):
                part = section[start : start + 12000]
                items += collect(db, s, n, title, part, uid, use_ai)
        notify(45 + int(42 * (i + 1) / len(page_map)))
    return stage(db, s, items, "platform_ai", uid)


def retry(db, s, uid, job):
    row = db.get(ProcessingIssue, job.result["issue_id"], with_for_update=True)
    if not row or row.source_id != s.id or row.resolved:
        raise ValueError("失败项已处理")
    if not s.current:
        raise ValueError("请在当前版本重试")
    data = job.result.get("correction") or row.payload
    if row.kind == "embed":
        ch = db.scalar(
            select(Chunk).filter_by(source_id=s.id, point_id=None, chunk_index=data["index"])
        )
        ch.model, ch.embedding = vector(uid, ch.content)
        result = {"chunks": 1}
    else:
        if row.kind == "entry":
            items = [Entry.model_validate(data)]
        else:

            def fail(msg, txt):
                raise ValueError(msg)

            if row.kind == "model":
                items = model_extract(s, row.page, data["title"], data["text"], uid, fail)
            else:
                items = extract(s, row.page, data["title"], data["text"], fail)
        if not items:
            raise ValueError("未识别出有效内容")
        if row.kind == "text" and not db.scalar(
            select(Page.id).filter_by(source_id=s.id, number=row.page)
        ):
            db.add(Page(source_id=s.id, number=row.page, title=data["title"], content=data["text"]))
            db.flush()
        result = stage(db, s, items, "retry", uid)
        if (
            not result.get("published")
            and not result.get("questions")
            and not result.get("duplicates")
        ):
            raise ValueError("重试未通过校验，请检查正文及出处")
    row.resolved = True
    return result


def process(job_id):
    def notify(n):
        with Session.begin() as db:
            job = db.get(Job, job_id)
            job.state = "running"
            job.progress = n

    notify(3)
    try:
        with Session.begin() as db:
            job = db.get(Job, job_id)
            s = db.get(Source, job.source_id)
            lock(db, s.subject_id)
            db.refresh(s)
            if s.deleted:
                raise ValueError("资料已删除")
            if job.kind == "retry":
                res = retry(db, s, job.user_id, job)
            elif job.kind == "embed":
                rows = db.scalars(select(Chunk).filter_by(source_id=s.id)).all()
                for i, ch in enumerate(rows):
                    ch.model, ch.embedding = vector(job.user_id, ch.content)
                    if i % 10 == 0:
                        notify(10 + int(80 * (i + 1) / len(rows)))
                res = {"chunks": len(rows)}
            else:
                path = root() / s.path
                pkg = package(path, raw_data=True)
                if pkg is not None:
                    if (
                        not isinstance(pkg, dict)
                        or not isinstance(pkg.get("items"), list)
                        or not pkg["items"]
                        or not pkg.get("source_name")
                    ):
                        raise ValueError("导入包缺少来源或知识点")
                    if not any(
                        isinstance(i, dict) and i.get("subject_id") == s.subject_id
                        for i in pkg["items"]
                    ):
                        raise ValueError("科目不匹配")
                    page_map = {
                        int(n): t
                        for n, t in pkg["pages"].items()
                        if int(n) > 0 and isinstance(t, str)
                    }
                    s.kind = "import"
                    s.name = pkg["source_name"]
                elif job.kind == "analyse":
                    page_map = dict(
                        db.execute(
                            select(Page.number, Page.content)
                            .filter_by(source_id=s.id)
                            .order_by(Page.number)
                        ).all()
                    )
                else:
                    s.kind = "raw"
                    page_map = dict(enumerate(pages(path), 1))
                if sum(map(len, page_map.values())) > 12000000:
                    raise ValueError("文本过长，请拆分资料")
                res = {}
                if job.kind == "parse":
                    for n, txt in page_map.items():
                        if not txt.strip():
                            issue(
                                db,
                                s,
                                n,
                                "text",
                                "本页未提取到文字，请核查 OCR",
                                {"title": s.name, "text": ""},
                            )
                    res["chunks"] = index_source(
                        db, s, page_map, job.user_id, lambda n: notify(min(n, 42))
                    )
                    db.flush()
                if pkg is not None:
                    items = structured(db, s, pkg["items"])
                    res.update(
                        stage(
                            db,
                            s,
                            items,
                            items[0].generation_source if items else "codex_import",
                            job.user_id,
                        )
                    )
                else:
                    res.update(analyse(db, s, job.user_id, notify, page_map))
            db.flush()
            res["issues"] = db.scalar(
                select(func.count(ProcessingIssue.id)).filter_by(source_id=s.id, resolved=False)
            )
            job.result = res
            job.state = "done"
            job.progress = 100
    except Exception as exc:
        logging.warning("Task %s failed (%s)", job_id, type(exc).__name__)
        with Session.begin() as db:
            job = db.get(Job, job_id)
            job.detail = reason(exc)
            job.state = "failed"
            s = db.get(Source, job.source_id)
            if s.state == "queued":
                s.state = "failed"


def run(job_id):
    with slots:
        process(job_id)
