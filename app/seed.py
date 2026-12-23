import json
from pathlib import Path

from app.db import Base, SessionLocal, engine
from app.models import Dish, Restaurant

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def seed():
    Base.metadata.create_all(engine)
    with SessionLocal.begin() as db:
        if db.query(Restaurant).first():
            return  # already seeded
        db.add_all(Restaurant(**r) for r in load("restaurants.json"))
        db.flush()  # restaurants must exist before dishes (foreign key)
        db.add_all(Dish(**d) for d in load("dishes.json"))


if __name__ == "__main__":
    seed()
    with SessionLocal() as db:
        print("restaurants:", db.query(Restaurant).count(), "dishes:", db.query(Dish).count())
