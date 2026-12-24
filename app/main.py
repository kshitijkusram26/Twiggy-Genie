from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from starlette.routing import Route

from app import auth, chat, mcp_server, services, shop
from app.db import SessionLocal
from app.models import Dish, Restaurant
from app.seed import seed


@asynccontextmanager
async def lifespan(app):
    seed()
    mcp = mcp_server.build_server()
    app.state.mcp_app = mcp_server.http_app(mcp)
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(shop.router)
app.include_router(chat.router)
app.router.routes.append(Route("/mcp", mcp_server.Endpoint()))


@app.get("/health")
def health():
    with SessionLocal() as db:
        return {"restaurants": db.query(Restaurant).count(), "dishes": db.query(Dish).count()}


@app.exception_handler(ValueError)
def bad_input(request, error):
    return JSONResponse({"detail": str(error)}, status_code=422)


@app.get("/search")
def search(city: str, diet: str = "nonveg", allergens: list[str] = Query([]), q: str | None = None,
           cuisine: str | None = None, max_price: int | None = None, min_rating: float | None = None,
           min_spice: int | None = None, max_eta: int | None = None, limit: int = Query(20, ge=1, le=50)):
    with SessionLocal() as db:
        return services.search(db, city, diet, allergens, q, cuisine, max_price,
                               min_rating, min_spice, max_eta, limit=limit)


@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, diet: str = "nonveg", allergens: list[str] = Query([])):
    with SessionLocal() as db:
        try:
            return services.menu(db, restaurant_id, diet, allergens)
        except LookupError as error:
            raise HTTPException(404, str(error))


@app.exception_handler(LookupError)
def not_found(request, error):
    return JSONResponse({"detail": str(error)}, status_code=404)


@app.get("/")
def home():
    return FileResponse("static/index.html")
