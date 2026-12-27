"""Present a complete matching table as one question without changing source IDs."""

import re
from collections import defaultdict

from sqlalchemy import select

from .models import Point, Question


def tables(db, sid=None):
    from .review import bundled, signature

    query = (
        select(Question)
        .join(Point, Question.point_id == Point.id)
        .where(Question.active, Point.active, Question.kind == "matching")
    )
    if sid is not None:
        query = query.where(Question.subject_id == sid)
    groups = defaultdict(list)
    for q in db.scalars(query):
        b = q.body
        number = b.get("source_question_number") or b["source_reference"].rsplit("/ Q", 1)[-1]
        parsed = re.fullmatch(r"(\d+)\.(\d+)", str(number))
        if not parsed:
            parsed = re.fullmatch(r"Q(\d+)-(\d+)", str(number))
            if parsed:
                groups[q.subject_id, q.point_id, q.source_id, "Q" + parsed[1]].append(
                    (int(parsed[2]), q)
                )
            continue
        groups[q.subject_id, q.point_id, q.source_id, parsed[1]].append((int(parsed[2]), q))
    out = {}
    for (*_, part), members in groups.items():
        members.sort(key=lambda x: x[0])
        qs = [q for _, q in members]
        first = qs[0].body
        opts = first["options"]
        if (
            len(opts) not in (4, 5)
            or [n for n, _ in members] != list(range(1, len(opts) + 1))
            or any(q.body["options"] != opts for q in qs)
        ):
            continue
        answers = [q.body["standard_answer"] for q in qs]
        if len(set(answers)) != len(opts) or set(answers) != set(opts):
            continue
        terms = [
            re.sub(r"^Match the term to its description \(.+?\):\s*", "", q.body["question"])
            for q in qs
        ]
        zh = []
        for q in qs:
            digest = signature(q.body)
            t = q.translation or {}
            zh.append(t if t.get("signature") == digest else bundled().get(digest, {}))
        extra = part.startswith("Q")
        part = part.removeprefix("Q")
        label = f"Supplementary Question {part}" if extra else f"Question {part}"
        if not extra and " / Ch " in first["source_reference"]:
            label = first["source_reference"].split(" / ")[1] + " · " + label
        group = dict(
            question=f"{label} · Match each term to its description.",
            terms=terms,
            match_ids=[q.id for q in qs],
            standard_answer="".join("ABCDE"[opts.index(a)] for a in answers),
            source_reference=(
                first["source_reference"].rsplit(" / pair ", 1)[0]
                if " / pair " in first["source_reference"]
                else first["source_reference"].rsplit("/ Q", 1)[0] + f" / Q{part}"
            ),
            scoring_rubric=[],
            explanation="",
            pair_explanations=[q.body.get("explanation", "") for q in qs],
            pair_notes=[t.get("supplement", "") for t in zh],
        )
        if all(t.get("question") and len(t.get("options", [])) == len(opts) for t in zh):
            group["match_zh"] = dict(
                question=f"第 {part} 组 · 将每个术语与对应的描述配对。",
                terms=[t["question"].rsplit(" · ", 1)[-1] for t in zh],
                options=zh[0]["options"],
            )
        for q in qs:
            out[q.id] = group
    return out


def valid(value, complete=False, size=5):
    if not value:
        return not complete
    used = value.replace("-", "")
    return (
        len(value) == size
        and (not complete or len(used) == size)
        and set(used) <= set("ABCDE"[:size])
        and len(used) == len(set(used))
    )
