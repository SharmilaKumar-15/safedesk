from sqlalchemy import select

from app import knowledge
from app.db import SessionLocal
from app.models import Business


def business_id(db, slug):
    return db.scalar(select(Business.id).where(Business.slug == slug))


def test_split_keeps_every_word_and_the_size_limit():
    text = "\n\n".join(f"Paragraph {number}. " + "Some words here. " * 30 for number in range(5))
    chunks = knowledge.split(text)
    assert max(map(len, chunks)) <= knowledge.CHUNK_SIZE
    assert " ".join(chunks).split() == text.split()


def test_search_finds_the_right_document():
    with SessionLocal() as db:
        shop = business_id(db, "urban-cart")
        assert knowledge.search(db, shop, "How long does delivery take?")[0]["title"] == "Delivery"
        assert knowledge.search(db, shop, "is there a warranty on electronics")[0]["title"] == "Warranty"
        assert knowledge.search(db, shop, "quantum physics lecture") == []
        assert knowledge.search(db, shop, "???") == []


def test_search_never_returns_another_business():
    with SessionLocal() as db:
        found = knowledge.search(db, business_id(db, "harbor-hotel"), "refund delivery warranty")
        assert not {item["title"] for item in found} & {"Refund policy", "Delivery", "Warranty"}
