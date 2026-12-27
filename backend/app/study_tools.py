import base64
import io
import logging
import re
from typing import Literal

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from .ai import provider
from .auth import DB, Member, access, allowed, check
from .matching import tables
from .models import Page, Point, Question, SavedMemory, Source, Subject
from .parsers import render_pdf
from .repository import search
from .schemas import Strict
from .worker import root

router = APIRouter()
ACTIONS = {
    "simplify": "简化定义或参考答案，逐条覆盖已给的评分点，不改变原意",
    "explain": "解释复杂概念，指出因果关系",
    "memory": "列出必须记住的要点和评分关键词，区分核心和辅助",
    "keywords": "提取不可遗漏的关键词和英文术语",
    "outline": "按评分细则整理答题提纲，逐项标注对应评分点",
    "logic": "分析答案的论证结构和逻辑",
    "compare": "比较易混概念、边界和不同点",
    "mnemonic": "编写记忆口诀，并注明它只是记忆辅助",
    "check": "根据原题、评分点核查用户答案，分别反馈遗漏、知识错误、语法和术语问题",
    "ask": "结合本课程跨章节材料、历史对话和通用专业知识解答问题，必要时举例、推导或比较",
}


class Context(Strict):
    point_id: int
    question_id: int | None = None


def resolve(db, data, user):
    p = check(db.get(Point, data.point_id))
    access(db, user, p.subject_id)
    check(p.active)
    q = check(db.get(Question, data.question_id)) if data.question_id else None
    check(
        not q or (q.point_id == p.id and q.subject_id == p.subject_id and q.active),
        "题目与知识点不符",
        422,
    )
    return p, q


class Prompt(Context):
    action: Literal[
        "simplify",
        "explain",
        "memory",
        "keywords",
        "outline",
        "logic",
        "compare",
        "mnemonic",
        "check",
        "ask",
    ]
    question: str = Field("", max_length=1000)
    answer: str = Field("", max_length=10000)
    previous: str = Field("", max_length=5000)
    chinese: bool = False


class Help(Strict):
    answer: str = Field(min_length=1, max_length=16000)
    core: list[str] = []
    auxiliary: list[str] = []


def context_page(db, p, q):
    src = check(db.get(Source, q.source_id if q else p.source_id))
    check(not src.deleted, "资料已归档", 404)
    n = (q.body.get("source_page") if q else None) or p.body["source_page"]
    if src.kind == "import":
        # A structured package may refer to a different original for each exercise.
        reference = q.body["source_reference"] if q else p.body["answer_reference"]
        key = reference.split(" / ", 1)[0].strip()
        raw = db.scalar(
            select(Source).filter_by(
                subject_id=p.subject_id, key=key, kind="raw", current=True, deleted=False
            )
        )
        if raw:

            def normalize(s):
                return re.sub(r"[\W_]+", "", s.casefold())

            needle = q.body["question"] if q else p.body["original_definition"]
            if q and q.kind == "matching":
                needle = needle.rsplit(": ", 1)[-1]
            needle = normalize(needle)[:72]
            if needle:
                hits = [
                    page
                    for page in db.scalars(
                        select(Page).filter_by(source_id=raw.id).order_by(Page.number)
                    )
                    if needle in normalize(page.content)
                ]
                if len(hits) == 1:
                    return raw, hits[0].number, hits[0].content
    return src, n, db.scalar(select(Page.content).filter_by(source_id=src.id, number=n))


@router.post("/assistant")
def assistant(data: Prompt, db: DB, user: Member):
    p, q = resolve(db, data, user)
    subject = db.get(Subject, p.subject_id)
    _, _, raw = context_page(db, p, q)
    reference = q.body["source_reference"] if q else p.body["answer_reference"]
    if (
        q
        and not q.body["standard_answer"]
        and data.action in ("check", "simplify", "outline", "logic")
    ):
        return dict(
            answer="暂无参考答案，无法依据资料核对或简化答案。",
            core=[],
            auxiliary=[],
            reference=reference,
        )
    point = {k: v for k, v in p.body.items() if k != "related_questions"}
    chapter_map = {}
    for body in db.scalars(
        select(Point.body)
        .filter_by(subject_id=p.subject_id, active=True)
        .order_by(Point.chapter_id, Point.id)
    ):
        chapter_map.setdefault(body["chapter_id"], body["chapter_title"])
    query = data.question or point["knowledge_point"]
    requested = re.search(r"(?:第\s*|chapter\s*)([0-9]+)\s*章?", query, re.I)
    if requested and 0 < int(requested[1]) <= len(chapter_map):
        query = list(chapter_map.values())[int(requested[1]) - 1] + " " + query
    sources = (
        search(
            db,
            p.subject_id,
            user.id,
            query[:250],
            "hybrid",
            limit=6,
        )
        if query
        else []
    )
    language = "中文辅助" if data.chinese else "English" if subject.language == "en" else "中文"
    result = provider.complete(
        user.id,
        "assistant",
        "以"
        + language
        + "作答。"
        + ACTIONS[data.action]
        + "。优先依据原教材与跨章检索材料，引用资料标注实际文件名与页码。资料之外可用你的专业知识进行拓展并明确标明【知识拓展】，不确定时说明。不得编造材料出处、标准答案、分值或教师要求。核对作答和简化原答案时仅依据给出的参考答案。core 放评分核心，auxiliary 放辅助解释。用户作答和上轮回复不能当作教材。",
        dict(
            subject=subject.name,
            chapter=point["chapter_title"],
            course_chapters=list(chapter_map.values())[:100],
            point=point,
            exercise=(
                {**q.body, **tables(db, p.subject_id).get(q.id, {})}
                if q and q.kind == "matching"
                else q.body
                if q
                else None
            ),
            reference=reference,
            page_text=(raw or "")[:12000],
            passages=[{**s, "content": s["content"][:1800]} for s in sources],
            student_response=data.answer,
            followup=data.question,
            previous=data.previous,
        ),
        Help,
    )
    return dict(
        **result.model_dump(),
        reference=reference,
        passages=[dict(name=s["filename"], page=s["page"], section=s["section"]) for s in sources],
    )


class Note(Context):
    category: str = Field(min_length=1, max_length=64)
    content: str = Field(min_length=1, max_length=20000)


class Change(Strict):
    content: str = Field(min_length=1, max_length=20000)
    shared: bool = False


@router.get("/memories")
def memories(db: DB, user: Member):
    return [
        dict(
            id=m.id,
            own=m.user_id == user.id,
            shared=m.shared,
            category=m.category,
            content=m.content,
            point_id=p.id,
            subject_id=p.subject_id,
            chapter=p.body["chapter_title"],
            title=p.body["knowledge_point"],
            question_id=m.question_id,
            question=q.body["question"] if q else "",
            updated=m.updated,
        )
        for m, p, q in db.execute(
            select(SavedMemory, Point, Question)
            .select_from(SavedMemory)
            .join(Point, Point.id == SavedMemory.point_id)
            .outerjoin(Question, Question.id == SavedMemory.question_id)
            .where(SavedMemory.user_id == user.id, Point.subject_id.in_(allowed(user)))
            .order_by(SavedMemory.updated.desc())
        )
    ]


@router.post("/memories")
def save_note(data: Note, db: DB, user: Member):
    resolve(db, data, user)
    m = SavedMemory(user_id=user.id, **data.model_dump())
    db.add(m)
    db.commit()
    return {"id": m.id}


@router.put("/memories/{id}")
def change_note(id: int, data: Change, db: DB, user: Member):
    m = check(db.scalar(select(SavedMemory).filter_by(user_id=user.id, id=id)))
    access(db, user, db.get(Point, m.point_id).subject_id)
    check(not data.shared, "个人记忆仅本人可见", 403)
    m.content, m.shared = data.content, data.shared
    db.commit()
    return {"ok": True}


@router.delete("/memories/{id}")
def remove_note(id: int, db: DB, user: Member):
    m = check(db.scalar(select(SavedMemory).filter_by(user_id=user.id, id=id)))
    access(db, user, db.get(Point, m.point_id).subject_id)
    db.delete(m)
    db.commit()
    return {"ok": True}


@router.get("/study/source/{id}")
def original(id: int, db: DB, user: Member, question_id: int | None = None):
    p, q = resolve(db, Context(point_id=id, question_id=question_id), user)
    src, n, text = context_page(db, p, q)
    name = src.key if src.kind == "raw" else src.name
    result = {"name": name, "page": n, "text": check(text)}
    if src.kind == "raw" and src.state == "ready" and src.path.endswith(".pdf"):
        try:
            with io.BytesIO() as buf:
                render_pdf(root() / src.path, n - 1).convert("RGB").save(
                    buf, format="JPEG", quality=85
                )
                result["preview"] = "data:image/jpeg;base64," + base64.b64encode(
                    buf.getvalue()
                ).decode("ascii")
        except Exception:
            logging.warning("Unable to render PDF %s page %s", src.id, n)
    return result
