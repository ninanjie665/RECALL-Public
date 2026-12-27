"""Chapter reading and bilingual practice. Machine output is separate from original material."""

import base64
import zipfile
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from .ai import provider
from .auth import DB, Member, access, check
from .models import Answer, Exam, Page, Point, Question, Source, TextTranslation
from .schemas import Strict
from .services.classify import chunk_sections
from .worker import root

router = APIRouter()
subjective = {"short", "essay", "definition"}


@lru_cache(maxsize=6)
def document(path, digest, level="Heading 1"):
    from docx import Document
    from docx.table import Table

    groups = {}
    blocks = []
    for item in Document(path).iter_inner_content():
        if isinstance(item, Table):
            blocks.append(
                dict(type="table", rows=[[c.text for c in row.cells] for row in item.rows])
            )
            continue
        value = item.text.strip()
        if not value:
            continue
        style = item.style.name or ""
        if level == "numbered" and style == "Heading 1":
            blocks = []
            continue
        if style == level or (
            level == "numbered" and style == "Heading 2" and re.match(r"^\d+\.\d+\s", value)
        ):
            blocks = []
            title = re.sub(r"^Chapter\s+\d+\s*[:—.-]\s*", "", value, flags=re.I)
            groups[title.casefold()] = blocks
            groups[value.casefold()] = blocks
        else:
            kind = (
                "heading"
                if style.startswith("Heading")
                else "bullet"
                if style.startswith("List Bullet")
                else "text"
            )
            blocks.append(dict(type=kind, text=value))
    return groups


def with_original(db, sid, body):
    """Expose the referenced passage separately from an inferred model answer."""
    if body.get("kind") not in subjective or body.get("origin") != "inferred":
        return body
    reference = body.get("source_reference", "")
    section = re.search(r"§(\d+(?:\.\d+)+)\b", reference)
    if not section:
        return body
    original = db.scalar(
        select(Source).filter_by(
            subject_id=sid,
            key=reference.split(" / ", 1)[0],
            kind="raw",
            current=True,
            deleted=False,
        )
    )
    if not original or not original.path.endswith(".docx"):
        return body
    try:
        sections = document(root() / original.path, original.digest, "numbered")
    except (ValueError, KeyError, OSError):
        return body
    blocks = next((v for k, v in sections.items() if k.split(maxsplit=1)[0] == section[1]), [])
    lines = []
    for block in blocks:
        if "text" in block:
            lines.append(block["text"])
        else:
            lines.extend(" | ".join(row) for row in block["rows"])
    return {**body, "original_excerpt": "\n".join(lines)} if lines else body


def plain_blocks(text):
    blocks = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if " | " in line:
            if not blocks or blocks[-1]["type"] != "table":
                blocks.append(dict(type="table", rows=[]))
            blocks[-1]["rows"].append(line.split(" | "))
        else:
            blocks.append(
                dict(
                    type="heading" if re.match(r"^(?:#{1,6} |[0-9]+\.[0-9]+ )", line) else "text",
                    text=line,
                )
            )
    return blocks


def reading_path(source):
    if source.digest and re.fullmatch("[0-9a-f]{64}", source.digest):
        return root() / "reading" / (source.digest + ".zip")


def prepared(source):
    path = reading_path(source)
    if path and path.is_file():
        with zipfile.ZipFile(path) as book:
            return json.loads(book.read("blocks.json"))
    return []


@router.get("/study/figures/{source_id}/{asset}")
def figure(source_id: int, asset: str, db: DB, user: Member):
    src = check(db.get(Source, source_id))
    access(db, user, src.subject_id)
    check(src.current and not src.deleted and src.state == "ready" and src.kind == "raw")
    check(re.fullmatch(r"[0-9]+[.](?:png|jpg)", asset))
    path = reading_path(src)
    check(path and path.is_file())
    with zipfile.ZipFile(path) as book:
        check(asset in book.namelist())
        mime = "image/png" if asset.endswith(".png") else "image/jpeg"
        return {"url": "data:" + mime + ";base64," + base64.b64encode(book.read(asset)).decode()}


@router.get("/study/chapters/{point_id}")
def chapter_text(point_id: int, db: DB, user: Member):
    p = check(db.get(Point, point_id))
    access(db, user, p.subject_id)
    check(p.active)
    title = p.body["chapter_title"]
    points = db.scalars(
        select(Point)
        .filter_by(chapter_id=p.chapter_id, subject_id=p.subject_id, active=True)
        .order_by(Point.id)
    ).all()
    parts = []
    seen = set()
    for point in points:
        if point.body.get("content_type") == "questions":
            continue
        src = db.get(Source, point.source_id)
        if src.deleted:
            continue
        original = src
        if src.kind == "import":
            original = (
                db.scalar(
                    select(Source).filter_by(
                        subject_id=p.subject_id,
                        key=src.name,
                        current=True,
                        deleted=False,
                        kind="raw",
                    )
                )
                or src
            )
        if original.id in seen:
            continue
        seen.add(original.id)
        blocks = []
        if original.path.lower().endswith((".html", ".htm")):
            # Only consume preprocessed structured blocks, never execute uploaded HTML.
            try:
                chapters = prepared(original)
                if isinstance(chapters, dict) and isinstance(chapters.get(title), list):
                    blocks = chapters[title]
            except (OSError, ValueError, KeyError, zipfile.BadZipFile):
                pass  # Use the existing text extraction below.
        if original.path.endswith(".docx"):
            try:
                level = (
                    "Heading 2" if point.body.get("source_section") == "Heading 2" else "Heading 1"
                )
                blocks = document(root() / original.path, original.digest, level).get(
                    title.casefold(), []
                )
            except (ValueError, KeyError, OSError):
                pass
        if original.path.endswith(".pptx") and point.body.get("source_section") == "slides":
            blocks = prepared(original)
            if not blocks:
                for page in db.scalars(
                    select(Page).filter_by(source_id=src.id, title=title).order_by(Page.number)
                ):
                    lines = page.content.splitlines()
                    blocks.append(dict(type="heading", text=f"{page.number:02d} · {lines[0]}"))
                    blocks.extend(
                        dict(type="text", text=line) for line in lines[1:] if line.strip()
                    )
        if not blocks and src.kind == "raw":
            # Mirror the ingestion parser, preserving sections that span pages.
            previous = src.name
            pages = db.scalars(select(Page).filter_by(source_id=src.id).order_by(Page.number))
            for page in pages:
                for heading, text in chunk_sections(page.content, previous):
                    previous = heading
                    if heading == title:
                        blocks.extend(plain_blocks(text))
        if not blocks and src.kind == "import":
            page = db.scalar(
                select(Page.content).filter_by(source_id=src.id, number=point.body["source_page"])
            )
            if page and title.casefold() in page[:180].casefold():
                blocks = plain_blocks(page)
                original = src
        if blocks:
            parts.append(
                dict(name=original.name, source_id=src.id, blocks=blocks, version=original.version)
            )
    return parts


def signature(body):
    fields = ["question", "options", "standard_answer", "explanation", "kind", "language"]
    return hashlib.sha256(
        json.dumps([body.get(k) or "" for k in fields], ensure_ascii=False).encode()
    ).hexdigest()


class Chinese(Strict):
    question: str = Field(min_length=1, max_length=12000)
    options: list[str]
    answer: str = ""
    explanation: str = ""
    supplement: str = ""


def checked(body, payload):
    t = Chinese.model_validate(payload)
    opts = body.get("options") or []
    check(len(opts) == len(t.options) and all(o.strip() for o in t.options), "翻译选项不完整", 422)
    ans = body.get("standard_answer", "")
    if opts and ans:
        check(all(a in opts for a in ans.splitlines()), "答案与选项不一致", 422)
        t.answer = "\n".join(t.options[opts.index(a)] for a in ans.splitlines())
    if body.get("kind") in subjective:
        t.supplement = ""
    if not ans:
        t.answer = t.supplement = ""
    check(not ans or t.answer.strip(), "答案译文缺失", 422)
    if not body.get("explanation"):
        t.explanation = ""
    elif not t.explanation.strip():
        check(False, "原始解析译文缺失", 422)
    return dict(**t.model_dump(), signature=signature(body))


@lru_cache(maxsize=1)
def bundled():
    return {}


@router.post("/study/translation/{qid}")
def translate(qid: int, db: DB, user: Member, attempt: int | None = None, training: bool = False):
    # PostgreSQL FOR NO KEY UPDATE serializes cache writers but allows the
    # foreign-key check when the student submits while translation is running.
    q = check(
        db.scalar(select(Question).filter_by(id=qid, active=True).with_for_update(key_share=True))
    )
    access(db, user, q.subject_id)
    check(q.language == "en" and db.get(Point, q.point_id).active)
    if attempt:
        row = check(
            db.scalar(
                select(Answer)
                .join(Exam)
                .where(
                    Answer.id == attempt,
                    Answer.question_id == q.id,
                    Answer.user_id == user.id,
                    Exam.user_id == user.id,
                    Exam.submitted.is_not(None),
                )
            )
        )
        check(signature(row.snapshot) == signature(q.body), "题目有更新，请重新作答", 409)
    t = q.translation
    if not t or t.get("signature") != signature(q.body):
        payload = bundled().get(signature(q.body))
        if not payload:
            prompt = "将软件工程等专业原题准确翻译成简体中文。question 保留填空和否定。options 按原顺序逐条翻译。answer 仅翻译给出的答案，explanation 仅翻译原解析。原文缺失时留空。supplement 依据给定答案说明判断条件、关联知识和干扰项，依据不足明确说明，不得编造答案或来源。"
            if q.kind in subjective:
                prompt = "完整逐句翻译题干、原始参考答案及原始解析为简体中文。保留逻辑、专业术语、编号、公式和段落。禁止概括、补全或解题。原文缺失对应字段留空，options 为空数组，supplement 为空字符串。"
            result = provider.complete(
                user.id,
                "assistant",
                prompt,
                {
                    k: q.body.get(k)
                    for k in ("question", "options", "standard_answer", "explanation", "kind")
                },
                Chinese,
            )
            payload = result.model_dump()
        t = checked(q.body, payload)
        q.translation = t
        db.commit()
    return {
        k: t.get(k, "")
        for k in ("question", "options", "answer", "explanation", "supplement")
        if attempt or (training and q.kind in subjective) or k in ("question", "options")
    }


class Lines(Strict):
    lines: list[str]


def chapter_lines(db, p, user):
    texts = [p.body["chapter_title"]]
    parts = chapter_text(p.id, db, user)
    for part in parts:
        for block in part["blocks"]:
            if block["type"] in ("code", "image") or block.get("zh"):
                continue
            if "text" in block:
                texts.append(block["text"])
            for i, row in enumerate(block.get("rows", [])):
                supplied = block.get("translations")
                if supplied and any(supplied[i]):
                    continue
                texts.extend(row)
    for point in db.scalars(
        select(Point).filter_by(subject_id=p.subject_id, chapter_id=p.chapter_id, active=True)
    ):
        if point.body.get("content_type") == "questions":
            continue
        if (
            not parts
            or point.body.get("generation_source") == "manually_edited"
            or not any(
                part["source_id"] == point.source_id
                or part["name"] == point.body.get("answer_reference", "").split(" / ")[0]
                for part in parts
            )
        ):
            texts.extend(
                point.body.get(k, "")
                for k in ("knowledge_point", "original_definition", "simplified_explanation")
            )
    return {
        hashlib.sha256(t.encode()).hexdigest(): t
        for t in texts
        if t and re.search("[a-zA-Z]{2}", t)
    }


@router.post("/study/chapters/{point_id}/translate")
def translate_chapter(point_id: int, db: DB, user: Member):
    from sqlalchemy import func

    p = check(db.get(Point, point_id))
    access(db, user, p.subject_id)
    check(p.active)
    texts = chapter_lines(db, p, user)
    sid = p.subject_id
    db.execute(select(func.pg_advisory_xact_lock(53761, p.chapter_id)))
    cache = {
        r.digest: r.translated
        for r in db.scalars(
            select(TextTranslation).where(
                TextTranslation.subject_id == sid, TextTranslation.digest.in_(texts)
            )
        )
    }
    batch = {}
    for digest, t in texts.items():
        if digest in cache:
            continue
        if batch and (sum(map(len, batch.values())) + len(t) > 3800 or len(batch) >= 48):
            break
        batch[digest] = t
    if batch:
        chunks = [(k, v[i : i + 3000]) for k, v in batch.items() for i in range(0, len(v), 3000)]
        result = provider.complete(
            user.id,
            "assistant",
            "将课程的英文标题、段落、表格逐项完整翻译成简体中文。保留所有公式、数字、缩写与条件，术语保持一致。只输出 lines 字符串数组，顺序和数量与输入完全相同，不要合并或概括。",
            dict(chapter=p.body["chapter_title"], lines=[v for k, v in chunks]),
            Lines,
        )
        check(
            len(result.lines) == len(chunks) and all(v.strip() for v in result.lines),
            "译文与原文数量不符，请重试",
            502,
        )
        for (digest, _), value in zip(chunks, result.lines, strict=True):
            cache[digest] = cache.get(digest, "") + value
        for digest in batch:
            db.add(TextTranslation(subject_id=sid, digest=digest, translated=cache[digest]))
        db.commit()
    return dict(
        translations={texts[k]: v for k, v in cache.items()},
        remaining=len(texts) - len(cache),
        total=len(texts),
    )
