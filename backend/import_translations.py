"""Attach translations only to exact matches of the original source and answer key."""

import json
from pathlib import Path

from sqlalchemy import select

from app.db import Session
from app.models import Question
from app.review import checked, signature


def apply(path):
    translations = json.loads(Path(path).read_text(encoding="utf-8"))
    n = 0
    with Session.begin() as db:
        for q in db.scalars(
            select(Question).where(Question.active, Question.language == "en").with_for_update()
        ):
            digest = signature(q.body)
            if digest not in translations:
                continue
            if q.translation and q.translation.get("signature") == digest:
                continue
            q.translation = checked(q.body, translations[digest])
            n += 1
    return n


if __name__ == "__main__":
    import sys

    print("Stored", apply(sys.argv[1]))
