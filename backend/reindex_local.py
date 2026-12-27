"""Recompute local vectors without contacting any model provider."""
from sqlalchemy import select

from app.ai import local_vector
from app.db import Session
from app.models import Chunk

if __name__ == "__main__":
    with Session.begin() as db:
        rows = db.scalars(select(Chunk).filter_by(model="local-hash-384")).all()
        for ch in rows:
            ch.embedding = local_vector(ch.content)
        print(len(rows))
