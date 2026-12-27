import random
import re
from collections import Counter
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import func, select

from .auth import DB, Member, access, allowed, check
from .matching import tables, valid
from .models import (
    Answer,
    Exam,
    Favorite,
    Point,
    Progress,
    Question,
    Review,
    now,
)
from .review import with_original
from .schemas import Strict
from .services.study import finish, record

router = APIRouter()


class FavoriteChange(Strict):
    saved: bool


@router.get("/favorites")
def favorites(db: DB, user: Member):
    return list(
        db.scalars(
            select(Favorite.question_id)
            .join(Question, Question.id == Favorite.question_id)
            .join(Point, Point.id == Question.point_id)
            .where(
                Favorite.user_id == user.id,
                Question.active,
                Point.active,
                Question.subject_id.in_(allowed(user)),
            )
            .order_by(Favorite.created.desc())
        )
    )


@router.post("/favorites/{qid}")
def set_favorite(qid: int, change: FavoriteChange, db: DB, user: Member):
    from sqlalchemy import delete
    from sqlalchemy.dialects.postgresql import insert

    q = check(db.get(Question, qid))
    access(db, user, q.subject_id)
    check(q.active and db.get(Point, q.point_id).active, "题目已下架")
    if q.kind == "matching":
        qid = tables(db, q.subject_id).get(qid, {"match_ids": [qid]})["match_ids"][0]
    if change.saved:
        db.execute(
            insert(Favorite).values(user_id=user.id, question_id=qid).on_conflict_do_nothing()
        )
    else:
        db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.question_id == qid))
    db.commit()
    return {"question_id": qid, "saved": change.saved}


class Allocation(Strict):
    chapter: str = ""
    kind: str = ""
    count: int = Field(ge=1, le=100)


class Draw(Strict):
    subject_id: int
    mode: Literal["practice", "exam", "memory"] = "practice"
    minutes: int = Field(30, ge=1, le=240)
    count: int = Field(5, ge=1, le=100)
    chapter: str = ""
    language: Literal["zh", "en", "both"] = "both"
    kind: str = ""
    point_id: int = 0
    question_id: int = 0
    chapters: list[str] = Field(default_factory=list, max_length=200)
    smart: bool = False
    include_seen: bool = True
    include_mistakes: bool = True
    allocations: list[Allocation] = Field(default_factory=list, max_length=100)
    weights: list[int] = Field(default_factory=lambda: [30, 50, 20], min_length=3, max_length=3)
    difficulty: int = Field(0, ge=0, le=5)
    focus: Literal["", "important", "difficult", "mistakes", "weak"] = ""


def owned(db, id, user):
    uid = user.id
    e = check(db.scalar(select(Exam).filter_by(id=id, user_id=uid).with_for_update()))
    access(db, user, e.subject_id)
    return e


def wrong(uid):
    return select(Answer.question_id).where(
        Answer.user_id == uid,
        (Answer.grade["score"].as_float() < 8)
        | (Answer.snapshot.has_key("terms") & (Answer.grade["score"].as_float() < 10)),
    )


@router.post("/exams")
def start(data: Draw, db: DB, user: Member):
    sid = data.subject_id
    access(db, user, sid)
    query = (
        select(Question, Point)
        .join(Point, Point.id == Question.point_id)
        .where(Question.active, Point.active, Question.subject_id == sid, Point.subject_id == sid)
    )
    if data.language != "both":
        query = query.where(Question.language == data.language)
    if data.chapter:
        query = query.where(Point.body["chapter_id"].astext == data.chapter)
    if data.chapters:
        query = query.where(Point.body["chapter_id"].astext.in_(data.chapters))
    groups = tables(db, sid)

    def expand(ids):
        return {member for i in ids for member in (groups[i]["match_ids"] if i in groups else [i])}

    if not data.include_seen:
        query = query.where(
            Question.id.notin_(
                expand(db.scalars(select(Answer.question_id).where(Answer.user_id == user.id)))
            )
        )
    if not data.include_mistakes:
        query = query.where(Question.id.notin_(expand(db.scalars(wrong(user.id)))))
    if data.point_id:
        query = query.where(Point.id == data.point_id)
    if data.question_id:
        query = query.where(
            Question.id
            == (
                groups[data.question_id]["match_ids"][0]
                if data.question_id in groups
                else data.question_id
            )
        )

    diff = Point.body["difficulty_level"].as_integer()
    if data.difficulty:
        query = query.where(
            func.coalesce(Question.body["difficulty"].as_integer(), diff) == data.difficulty
        )
    if data.focus == "important":
        query = query.where(Point.body["importance_level"].as_integer() >= 4)
    if data.focus == "difficult":
        query = query.where(diff >= 4)
    if data.focus == "mistakes":
        query = query.where(Question.id.in_(expand(db.scalars(wrong(user.id)))))
    if data.focus == "weak":
        good = select(Progress.point_id).where(
            Progress.user_id == user.id,
            Progress.due > now(),
            Progress.correct * 2 >= Progress.attempts,
        )
        query = query.where(Point.id.notin_(good))
    available = [
        (q, p)
        for q, p in db.execute(query)
        if q.id not in groups or q.id == groups[q.id]["match_ids"][0]
    ]
    random.shuffle(available)
    rules = data.allocations or [Allocation(kind=data.kind, count=data.count)]
    total = sum(r.count for r in rules)
    check(
        total <= 100 and min(data.weights) >= 0 and sum(data.weights) > 0,
        "题数上限 100，难度权重需非负且总和大于零",
        422,
    )
    rows = []
    covered = Counter()
    by_chapter = Counter()
    targets = [n * total / sum(data.weights) for n in data.weights]
    levels = Counter()

    def level(q, p):
        value = q.body.get("difficulty") or p.body["difficulty_level"]
        return 0 if value <= 2 else 1 if value == 3 else 2

    def fits(kind, q):
        if not kind:
            return True
        if kind == "subjective":
            return q.kind in ("short", "definition", "essay")
        if kind == "objective":
            return q.kind in ("choice", "multiple", "matching", "blank", "boolean")
        return q.kind == kind

    def priority(pair):
        q, p = pair
        lvl = level(q, p)
        return (
            levels[lvl] - targets[lvl],
            covered[p.id],
            by_chapter[p.chapter_id],
            q.body["origin"] != "teacher",
            -p.body["importance_level"],
        )

    for r in sorted(
        rules, key=lambda x: (not x.chapter, not x.kind, x.kind in ("subjective", "objective"))
    ):
        pool = [
            (q, p)
            for q, p in available
            if fits(r.kind, q) and (not r.chapter or p.body["chapter_id"] == r.chapter)
        ]
        if data.smart or data.allocations:
            check(
                len(pool) >= r.count,
                f"题量不足，本组需要 {r.count} 道，符合条件且未重复的有 {len(pool)} 道。请调整组卷设置。",
                422,
            )
        for _ in range(min(len(pool), r.count)):
            pair = min(pool, key=priority) if data.smart or data.allocations else pool[0]
            pool.remove(pair)
            available.remove(pair)
            q, p = pair
            rows.append(pair)
            covered[p.id] += 1
            by_chapter[p.chapter_id] += 1
            levels[level(q, p)] += 1
    check(rows, "暂无符合条件的题目，请调整筛选条件", 422)
    exam = build_exam(db, user, data, rows, groups)
    db.commit()
    return {"id": exam.id, "count": len(rows), "requested": total, "shortage": total - len(rows)}


def build_exam(db, user, data, rows, groups):
    sid = data.subject_id
    exam = Exam(
        user_id=user.id,
        subject_id=sid,
        mode=data.mode,
        settings=data.model_dump(),
        language=data.language,
        deadline=now() + timedelta(minutes=data.minutes) if data.mode == "exam" else None,
    )
    db.add(exam)
    db.flush()
    for q, p in rows:
        snap = {
            **with_original(db, sid, q.body),
            **groups.get(q.id, {}),
            "point_id": p.id,
            "source_id": q.source_id,
            "point": p.body["knowledge_point"],
            "definition": p.body["original_definition"],
            "chapter": p.body["chapter_title"],
        }
        db.add(Answer(user_id=user.id, exam_id=exam.id, question_id=q.id, snapshot=snap))
    user.recent = sid
    db.flush()
    return exam


class Attempt(Strict):
    value: str = Field(min_length=1, max_length=10000)


@router.post("/practice/{id}")
def practice(id: int, body: Attempt, db: DB, user: Member):
    q = check(db.get(Question, id))
    access(db, user, q.subject_id)
    p = check(db.get(Point, q.point_id))
    check(q.active and p.active and p.subject_id == q.subject_id)
    settings = Draw(subject_id=q.subject_id, question_id=id, count=1, language=q.language)
    groups = tables(db, q.subject_id) if q.kind == "matching" else {}
    if id in groups:
        check(
            id == groups[id]["match_ids"][0] and valid(body.value, True, len(groups[id]["terms"])),
            "请完成全部配对并确保每项只使用一次",
            422,
        )
    exam = build_exam(db, user, settings, [(q, p)], groups)
    aid = db.scalar(select(Answer.id).filter_by(exam_id=exam.id, user_id=user.id))
    write(db, exam, Draft(id=aid, value=body.value))
    finish(db, exam)
    return detail(db, exam)["answers"][0]


def detail(db, e):
    rows = db.scalars(
        select(Answer).filter_by(exam_id=e.id, user_id=e.user_id).order_by(Answer.id)
    ).all()
    answers = [
        dict(
            id=a.id,
            question_id=a.question_id,
            value=a.value,
            marked=a.marked,
            grade=a.grade,
            **(
                (
                    a.snapshot
                    if a.snapshot.get("original_excerpt")
                    else with_original(db, e.subject_id, a.snapshot)
                )
                if e.submitted
                else {
                    k: a.snapshot[k]
                    for k in ("question", "language", "kind", "options", "origin", "terms")
                    if k in a.snapshot
                }
            ),
        )
        for a in rows
    ]
    return dict(
        id=e.id,
        subject_id=e.subject_id,
        deadline=e.deadline,
        server_time=now(),
        mode=e.mode,
        language=e.language,
        submitted=e.submitted,
        score=e.score,
        answers=answers,
    )


@router.get("/exams/{id}")
def resume(id: int, db: DB, user: Member):
    e = owned(db, id, user)
    if not e.submitted and e.deadline and e.deadline <= now():
        finish(db, e)
    return detail(db, e)


class Draft(Strict):
    id: int
    value: str = Field(max_length=10000)
    marked: bool = False


def write(db, e, data):
    a = check(db.scalar(select(Answer).filter_by(id=data.id, exam_id=e.id, user_id=e.user_id)))
    check(
        a.snapshot["language"] != "en" or not re.search(r"[\u3400-\u9fff]", data.value),
        "英文题请使用英文作答",
        422,
    )
    if a.snapshot.get("terms"):
        check(valid(data.value, size=len(a.snapshot["terms"])), "配对选项无效或重复", 422)
    elif a.snapshot["kind"] == "multiple":
        values = data.value.splitlines()
        check(
            len(set(values)) == len(values) and set(values) <= set(a.snapshot["options"]),
            "请选择有效选项",
            422,
        )
    elif a.snapshot["options"]:
        check(not data.value or data.value in a.snapshot["options"], "请选择有效选项", 422)
    a.value = data.value
    a.marked = data.marked


@router.put("/exams/{id}")
def save(id: int, data: Draft, db: DB, user: Member):
    e = owned(db, id, user)
    check(not e.submitted and (not e.deadline or e.deadline > now()), "已交卷或已到截止时间", 409)
    write(db, e, data)
    db.commit()
    return {"saved": True}


@router.post("/exams/{id}/submit")
def submit(id: int, drafts: list[Draft], db: DB, user: Member):
    e = owned(db, id, user)
    if not e.submitted and (not e.deadline or e.deadline > now()):
        for data in drafts:
            write(db, e, data)
    if e.score is None:
        finish(db, e)
    return detail(db, e)


class Flip(Strict):
    known: bool


@router.post("/cards/{id}")
def mark_card(id: int, data: Flip, user: Member, db: DB):
    q = check(db.get(Question, id))
    access(db, user, q.subject_id)
    check(q.active)
    record(
        db, user.id, q.point_id, id, data.known, [] if data.known else q.body["essential_keywords"]
    )
    db.commit()
    return {"ok": True}


@router.get("/records")
def records(db: DB, user: Member):
    uid = user.id
    visible = list(db.scalars(allowed(user)))
    progress = [
        dict(
            point_id=p.id,
            subject_id=p.subject_id,
            name=p.body["knowledge_point"],
            attempts=r.attempts,
            correct=r.correct,
            due=r.due,
            ready=r.due <= now(),
        )
        for r, p in db.execute(
            select(Progress, Point)
            .join(Point)
            .where(Progress.user_id == uid, Point.subject_id.in_(visible))
            .order_by(Progress.due)
        )
    ]
    wrongs = [
        dict(
            id=a.id,
            question_id=a.question_id,
            exam_id=a.exam_id,
            question=a.snapshot["question"],
            subject_id=e.subject_id,
            score=a.grade["score"],
            value=a.value,
            missing=a.grade["missing"],
        )
        for a, e in db.execute(
            select(Answer, Exam)
            .join(Exam)
            .where(
                Answer.user_id == uid,
                Exam.user_id == uid,
                Exam.subject_id.in_(visible),
                (Answer.grade["score"].as_float() < 8)
                | (Answer.snapshot.has_key("terms") & (Answer.grade["score"].as_float() < 10)),
            )
            .order_by(Answer.id.desc())
        )
    ]
    cards = []
    seen = set()
    for r, q in db.execute(
        select(Review, Question)
        .join(Question)
        .where(Review.user_id == uid, Question.active, Question.subject_id.in_(visible))
        .order_by(Review.id.desc())
    ):
        if q.id in seen:
            continue
        seen.add(q.id)
        cards.append(
            dict(
                question_id=q.id,
                subject_id=q.subject_id,
                known=r.known,
                missing=r.missing,
                question=q.body["question"],
            )
        )
    counts = []
    groups = tables(db)
    grouped_counts = Counter(
        db.scalars(
            select(Question.subject_id).where(
                Question.id.in_([i for i, g in groups.items() if g["match_ids"][0] != i])
            )
        )
    )
    for sid in sorted(visible):

        def count(model, sid=sid):
            query = select(func.count(model.id)).filter_by(subject_id=sid, active=True)
            if model is Point:
                query = query.where(Point.body["content_type"].astext.is_distinct_from("questions"))
            return db.scalar(query)

        counts.append(
            dict(id=sid, points=count(Point), questions=count(Question) - grouped_counts[sid])
        )
    results = {}
    mistake_ids = set()
    for a in db.scalars(
        select(Answer)
        .join(Exam)
        .where(Exam.subject_id.in_(visible), Answer.user_id == uid, Answer.grade.is_not(None))
        .order_by(Answer.id)
    ):
        if a.grade:
            score = a.grade.get("score")
            if (a.value or "").strip() and score is not None and score < 10:
                mistake_ids.add(
                    groups[a.question_id]["match_ids"][0]
                    if a.question_id in groups
                    else a.question_id
                )
            if a.question_id in groups:
                group = groups[a.question_id]
                canonical = group["match_ids"][0]
                if a.snapshot.get("terms"):
                    results[canonical] = a.grade.get("score") if a.grade.get("score") == 10 else 0
                elif canonical not in results or a.grade.get("score") == 0:
                    results[canonical] = 0 if a.grade.get("score") == 0 else None
            else:
                results[a.question_id] = a.grade.get("score")
    return dict(
        results=results,
        progress=progress,
        mistakes=wrongs,
        mistake_ids=sorted(mistake_ids),
        cards=cards,
        subjects=counts,
        exams=db.scalars(
            select(Exam)
            .filter_by(user_id=uid)
            .where(Exam.subject_id.in_(visible))
            .order_by(Exam.id.desc())
        ).all(),
    )
