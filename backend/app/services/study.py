from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select

from ..ai import provider
from ..models import Answer, Progress, Review, now
from ..repository import key
from ..schemas import Result


def record(db, uid, pid, qid, known, missing):
    row = db.scalar(select(Progress).filter_by(user_id=uid, point_id=pid).with_for_update())
    if not row:
        row = Progress(user_id=uid, point_id=pid, attempts=0, correct=0)
        db.add(row)
    row.attempts += 1
    row.correct += int(known)
    days = max(1, min(30, 2 ** min(5, max(0, 2 * row.correct - row.attempts))))
    row.due = now() + timedelta(days=days if known else 0)
    db.add(Review(user_id=uid, question_id=qid, known=known, missing=missing))


def grade(uid, snapshot, value):
    if snapshot.get("terms"):
        pairs = [
            a == b
            for a, b in zip(
                value or "-" * len(snapshot["terms"]), snapshot["standard_answer"], strict=True
            )
        ]
        return dict(
            score=10 * sum(pairs) / len(pairs),
            pairs=pairs,
            reasons=[f"配对正确 {sum(pairs)} / {len(pairs)}"],
            missing=[],
            knowledge_errors=[],
            language_errors=[],
            suggestion="",
            uncertain=False,
            method="program",
        )
    if not snapshot.get("standard_answer"):
        return dict(
            score=None,
            reasons=["暂无参考答案，本题不计入得分"],
            missing=[],
            knowledge_errors=[],
            language_errors=[],
            suggestion="",
            uncertain=True,
            method="unanswered",
        )
    if not value.strip() or snapshot["kind"] not in ("short", "definition", "essay"):
        correct = bool(value.strip()) and key(value) == key(snapshot["standard_answer"])
        if snapshot["kind"] == "multiple":
            correct = set(value.splitlines()) == set(snapshot["standard_answer"].splitlines())
        return dict(
            score=10 if correct else 0,
            reasons=[
                (
                    "与 AI 参考答案一致"
                    if snapshot.get("origin") == "inferred"
                    else "答案与资料答案键一致"
                )
                if correct
                else "未作答"
                if not value.strip()
                else (
                    "与 AI 参考答案不符"
                    if snapshot.get("origin") == "inferred"
                    else "与资料答案键不符"
                )
            ],
            missing=[] if correct else snapshot["essential_keywords"],
            knowledge_errors=[],
            language_errors=[],
            suggestion="",
            uncertain=False,
            method="program",
        )
    try:
        out = provider.complete(
            uid,
            "grade",
            "按每项评分细则评分并说明每项得分和依据，满分10。只看语义、完整性与逻辑，允许正确的替代表达。逐项指出遗漏、概念错误、逻辑错误和冗余，区分语言语法和专业术语错误。英文题反馈与推荐表达用英文。missing 只含遗漏术语。无法确定时 uncertain 为 true。",
            dict(reference=snapshot, student_answer=value),
            Result,
        )
        result = out.model_dump()
        if out.uncertain:
            result["score"] = None
        return dict(**result, method="ai")
    except HTTPException as exc:
        return dict(
            score=None,
            reasons=[exc.detail],
            missing=[],
            knowledge_errors=[],
            language_errors=[],
            suggestion="可先对照参考答案自查，服务恢复后重试评分。",
            uncertain=True,
            method="pending",
        )


def finish(db, exam):
    answers = db.scalars(
        select(Answer).filter_by(exam_id=exam.id, user_id=exam.user_id).order_by(Answer.id)
    ).all()
    if not exam.submitted:
        exam.submitted = now()
    for a in answers:
        if a.grade and a.grade["score"] is not None:
            continue
        a.grade = grade(exam.user_id, a.snapshot, a.value)
        score = a.grade["score"]
        if score is not None:
            record(
                db,
                exam.user_id,
                a.snapshot["point_id"],
                a.question_id,
                score >= (10 if a.snapshot.get("terms") else 8),
                a.grade["missing"],
            )
    scores = [a.grade["score"] for a in answers if a.grade["method"] != "unanswered"]
    exam.score = None if not scores or None in scores else round(sum(scores) * 10 / len(scores), 1)
    db.commit()
