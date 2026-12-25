"""Search over a business's documents (the retrieval part of RAG).

Documents are split into chunks. Each chunk becomes a vector, and pgvector finds the closest ones.
"""

import math
import re
import uuid
import zlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EMBEDDING_SIZE, Chunk, Document

CHUNK_SIZE = 600
MIN_SCORE = 0.12
STOP_WORDS = set(
    """a an and are as at be been but by can could did do does for from get had has have hello hi how i if in is it
    its me my no not of on or our please so that the their them there they this to us was we were what when where
    which who why will with would you your""".split()
)


def words(text: str) -> list[str]:
    """Lower-case words with simple endings removed, so 'refunds' matches 'refund'."""
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w for w in found if w not in STOP_WORDS]


def embed(text: str) -> list[float]:
    """Turn text into a vector by hashing its words.

    This runs offline with no model download. It matches words, not meaning.
    To use a real embedding model, replace this one function and re-add the documents.
    """
    vector = [0.0] * EMBEDDING_SIZE
    for word in words(text):
        code = zlib.crc32(word.encode())
        vector[code % EMBEDDING_SIZE] += 1.0 if code & 0x80000000 else -1.0
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else vector


def split(text: str) -> list[str]:
    """Join paragraphs into chunks of about CHUNK_SIZE characters. Long paragraphs are cut by sentence."""
    pieces: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text.strip()):
        paragraph = paragraph.strip()
        pieces += [paragraph] if len(paragraph) <= CHUNK_SIZE else re.split(r"(?<=[.!?])\s+", paragraph)

    chunks: list[str] = []
    for piece in pieces:
        if chunks and len(chunks[-1]) + len(piece) < CHUNK_SIZE:
            chunks[-1] += "\n" + piece
        elif piece:
            chunks.append(piece)
    return chunks


def add_document(db: Session, business_id: uuid.UUID, title: str, content: str) -> Document:
    document = Document(business_id=business_id, title=title, content=content)
    document.chunks = [
        Chunk(business_id=business_id, text=text, embedding=embed(f"{title} {text}")) for text in split(content)
    ]
    db.add(document)
    return document


def search(db: Session, business_id: uuid.UUID, question: str, limit: int = 3) -> list[dict]:
    """Return the best matching chunks. The business filter keeps every tenant's data separate."""
    vector = embed(question)
    if not any(vector):
        return []
    distance = Chunk.embedding.cosine_distance(vector)
    rows = db.execute(
        select(Document.title, Chunk.text, distance)
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.business_id == business_id)
        .order_by(distance)
        .limit(limit)
    )
    results = [{"title": title, "text": text, "score": round(1 - gap, 2)} for title, text, gap in rows]
    return [result for result in results if result["score"] >= MIN_SCORE]
