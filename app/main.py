from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import SessionLocal
from app.models import Dish, Restaurant
from app.seed import seed


@asynccontextmanager
async def lifespan(app):
    seed()
    yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)


@app.get("/health")
def health():
    with SessionLocal() as db:
        return {"restaurants": db.query(Restaurant).count(), "dishes": db.query(Dish).count()}
