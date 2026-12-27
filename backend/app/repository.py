import hashlib
import re
import unicodedata

from fastapi import HTTPException
from sqlalchemy import and_, func, literal_column, or_, select

from .ai import local_vector, vector
from .models import Chapter, Chunk, Point, Question, Source


def key(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s).strip().casefold())


def chapter(db, sid, code, title):
    row = db.scalar(select(Chapter).filter_by(subject_id=sid, code=code))
    if not row:
        row = Chapter(subject_id=sid, code=code, title=title)
        db.add(row)
        db.flush()
    return row


def raw_chapter(db, sid, title):
    return chapter(db, sid, hashlib.sha256(title.encode()).hexdigest()[:16], title)


def point(db, sid, name):
    return db.scalar(select(Point).filter_by(subject_id=sid, key=key(name)))


def question(db, sid, name):
    return db.scalar(select(Question).filter_by(subject_id=sid, key=key(name)))


def search(db, sid, uid, q, mode="hybrid", limit=8, chapter=""):
    fields = (
        select(Chunk, Source.name, Source.version)
        .join(Source, Source.id == Chunk.source_id)
        .where(
            Chunk.subject_id == sid,
            Source.subject_id == sid,
            Source.deleted.is_(False),
            or_(Chunk.point_id.is_not(None), and_(Source.current, Source.kind == "raw")),
        )
    )
    if chapter:
        fields = fields.where(
            Chunk.chapter_id.in_(select(Chapter.id).filter_by(subject_id=sid, code=chapter))
        )
    combined = {}

    def merge(rows):
        for rank, (chunk, name, version, *_) in enumerate(rows):
            hit = combined.setdefault(
                chunk.id,
                dict(
                    id=chunk.id,
                    point_id=chunk.point_id,
                    source_id=chunk.source_id,
                    filename=name,
                    version=version,
                    page=chunk.page_number,
                    section=chunk.section_title,
                    content=chunk.content,
                    score=0,
                ),
            )
            hit["score"] += 1 / (10 + rank)

    if mode != "vector":
        ts = func.to_tsvector(literal_column("'simple'::regconfig"), Chunk.content)
        query = func.plainto_tsquery("simple", q)
        contains = Chunk.content.icontains(q, autoescape=True)
        merge(
            db.execute(
                fields.where(or_(ts.op("@@")(query), contains))
                .order_by(contains.desc(), func.ts_rank(ts, query).desc(), Chunk.id)
                .limit(3 * limit)
            )
        )
    if mode != "keyword":
        try:
            model, values = vector(uid, q)
        except HTTPException:
            if mode == "vector":
                raise
            model, values = "local-hash-384", local_vector(q)
        variants = [(model, values)]
        if model != "local-hash-384":
            variants.append(("local-hash-384", local_vector(q)))
        for model, values in variants:
            dist = Chunk.embedding.cosine_distance(values)
            threshold = 0.94 if model == "local-hash-384" else 0.72
            merge(
                db.execute(
                    fields.where(
                        Chunk.model == model,
                        func.vector_dims(Chunk.embedding) == len(values),
                        dist < threshold,
                    )
                    .order_by(dist, Chunk.id)
                    .limit(2 * limit)
                )
            )
    return sorted(combined.values(), key=lambda r: -r["score"])[:limit]
